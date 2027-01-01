# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "mcp>=2.3,<3", "sqlite-vec>=0.1.9", "starlette>=1,<2", "uvicorn>=0.40", "numpy>=2", "tokenizers>=1,<2", "htpy>=26.12,<27", "tzdata",
#   "onnxruntime>=1.20; sys_platform != 'darwin' or platform_machine == 'arm64'", "pytest",
# ]
# ///
"""End-to-end tests: a real server process, real MCP clients over HTTP.  Run: uv run test_server.py"""
import asyncio, concurrent.futures, hashlib, html, http.server, json, os, re, pathlib, select, shutil, sqlite3, socket, subprocess, sys, threading, time, tomllib, urllib.error, urllib.parse, urllib.request

import httpx2
import pytest
from mcp.client.client import Client
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client

HERE = pathlib.Path(__file__).parent


PORT = int(os.environ.get("MEMORAISE_TEST_PORT", 7499))        # another one lets parts of the tests run side by side
EMBED_PORT = PORT - 1
GITHUB_PORT = PORT + 2000
os.environ["MEMORAISE_GITHUB"] = f"http://127.0.0.1:{GITHUB_PORT}"         # so no test ever reaches the real one


class FakeEmbeddings(http.server.BaseHTTPRequestHandler):
    """Puts database-like words on one axis and food on another, so synonyms match without shared words."""
    axes = (("duckdb", "persistence", "storage"), ("pasta", "lunch"))
    def do_POST(self):
        text = json.loads(self.rfile.read(int(self.headers["content-length"])))["input"].lower()
        if len(text) > 1500: self.send_error(400); return                  # like a model with a small batch size
        v = [*(float(sum(w in text for w in axis)) for axis in self.axes), 0.01]
        body = json.dumps({"data": [{"embedding": v}]}).encode()
        self.send_response(200); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass


class FakeSubjects(FakeEmbeddings):
    axes = (("duckdb", "crawled data"), ("robots",), ("fast", "speed"), ("render",), ("port",), ("retries", "tried"))


VERSION = re.search(r"^## \[(\d[^\]]*)\]", (HERE / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)[1]          # what a page that is up to date sends along


class Hub:
    def __init__(self, tmp, vectors=False, built_in=False):
        self.config, self.port, self.proc, self.cookie = tmp / "test.toml", PORT, None, ""
        self.configure("t.db", vectors, built_in)
    def configure(self, database, vectors=False, built_in=False):
        self.config.write_text(f"""
[server]
host = "127.0.0.1"
port = {PORT}
[storage]
database = "{database}"
[search]
vectors = {str(vectors).lower()}
embedding_url = "http://127.0.0.1:{EMBED_PORT}/v1/embeddings"
embedding_model = "stand-in"
embedding_timeout = 5
built_in_model = {str(built_in).lower()}
built_in_url = "http://127.0.0.1:{EMBED_PORT}"
""")
    def run(self, *a):
        return subprocess.run([sys.executable, HERE / "server.py", "--config", self.config, *a], capture_output=True, text=True)
    def cli(self, *a):
        r = self.run(*a)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()
    def start(self):
        self.proc = subprocess.Popen([sys.executable, HERE / "server.py", "--config", self.config, "serve"])
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", self.port), 1).close(); return self
            except OSError: time.sleep(0.1)
        raise RuntimeError("server did not start")
    def stop(self): self.proc.terminate(); self.proc.wait()
    def sign_in(self, name="admin", password=None):
        self.cookie = self.raw("login", {"name": name, "password": password or self.cli("admin-password")})[2].split(";")[0]
        return self.cookie
    def raw(self, action, data, headers=None):
        """status, answer, cookie of a dashboard request"""
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/{action}", json.dumps(data).encode(),
                                     {"Content-Type": "application/json", "Cookie": self.cookie} | (headers or {}))
        try: res = urllib.request.urlopen(req)
        except urllib.error.HTTPError as e: res = e
        return res.status, json.loads(res.read()), res.headers.get("set-cookie")
    def ui(self, action, **data):
        status, answer, _ = self.raw(action, data)
        return answer if status == 200 else {"status": status, **answer}
    def html(self, what, browser=None, /, **values):
        """A page, window or part of the dashboard: status and text"""
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/html/{what}", json.dumps({"values": values, "browser": {"origin": "http://hub", "zone": "Europe/Rome", "version": VERSION} | (browser or {})}).encode(),
                                     {"Content-Type": "application/json", "Cookie": self.cookie})
        try: res = urllib.request.urlopen(req)
        except urllib.error.HTTPError as e: res = e
        menu = lambda m: re.sub(r'<span>([^<]+)</span><span class="count">([^<]+)</span>', r"\1 (\2)", m[0])
        return res.status, re.sub(r'<nav class="views".*?</nav>', menu, res.read().decode())           # the menus as text
    def connect(self, what, key="", **data):
        """What a computer asks without a login. A dict, with status = the HTTP status if it was refused."""
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/connect/{what}", json.dumps(data).encode(), {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {key}"} if key else {}))
        try: return json.loads(urllib.request.urlopen(req).read())
        except urllib.error.HTTPError as e: return {"status": e.code, **json.loads(e.read())}
    def memory(self, path, label="laptop"):
        self.ui("new-project", project=path)
        return self.file(path, label)
    def computer(self, name): return next((c for c in self.ui("computers")["computers"] if c["name"] == name), None)
    def file(self, project, name, **more):
        """Lets a computer use a project, and returns what its project file holds."""
        c = self.computer(name) or {"id": self.ui("add-computer", name=name, projects=[])["id"], "projects": []}
        self.ui("change-computer", id=c["id"], projects=[p["project"] for p in c["projects"] if p["project"] != project] + [project])
        return (project, self.ui("project-file", id=c["id"], project=project, **more)["token"])
    async def acall(self, access, tool, **args):
        path, token, *agent = access                    # the agent's name, which its connector sends
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"} | ({"X-MemorAIse-Agent": agent[0]} if agent else {}), timeout=30) as h:
            async with Client(streamable_http_client(f"http://127.0.0.1:{self.port}/mcp/{path}", http_client=h)) as c:
                return answer(await c.call_tool(tool, args))
    def call(self, *a, **k): return asyncio.run(self.acall(*a, **k))
    def status(self, path, headers):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/mcp/{path}", b"{}", {"Content-Type": "application/json", "X-MemorAIse-Connector": VERSION} | headers)
        try: return urllib.request.urlopen(req).status
        except urllib.error.HTTPError as e: return e.code


def answer(r):
    text = r.content[0].text
    return {"error": text} if r.is_error else json.loads(text)


@pytest.fixture
def hub(tmp_path):
    h = Hub(tmp_path).start()
    try:
        h.sign_in()
        h.a = h.memory("crawler")
        h.b = h.file("crawler", "desktop")
        yield h
    finally: h.stop()


def test_decision_travels_and_stale_agent_is_stopped(hub):
    one = hub.call(hub.a, "save", topic="Database", content="Use FalkorDB", reason="graph queries")
    assert hub.call(hub.b, "get_context")["decisions"][0]["content"] == "Use FalkorDB"
    # A replaces it; B still holds the old id
    two = hub.call(hub.a, "save", topic="database", content="Use DuckDB", replaces=one["id"])
    stale = hub.call(hub.b, "save", topic="database", content="Tune FalkorDB", replaces=one["id"])
    assert stale["status"] == "conflict" and stale["current"]["content"] == "Use DuckDB"
    assert hub.call(hub.b, "save", topic="database", content="x")["status"] == "conflict"
    assert [d["id"] for d in hub.call(hub.b, "get_context")["decisions"]] == [two["id"]]
    assert hub.call(hub.b, "search", query="FalkorDB")["results"] == []
    assert len(hub.call(hub.b, "search", query="FalkorDB", include_retired=True)["results"]) == 1
    v = hub.call(hub.b, "history", topic="database")["versions"]
    assert [x["status"] for x in v] == ["current", "replaced"] and v[1]["replaced_by"] == two["id"] and v[0]["author"] == "laptop"


def test_simultaneous_changes_leave_one_winner(hub):
    first = hub.call(hub.a, "save", topic="t", content="v0")
    async def race():
        return await asyncio.gather(*(hub.acall(hub.a if i % 2 else hub.b, "save", topic="t",
                                                content=f"v{i}", replaces=first["id"]) for i in range(1, 21)))
    results = [r["status"] for r in asyncio.run(race())]
    assert results.count("saved") == 1 and results.count("conflict") == 19
    assert len(hub.call(hub.a, "get_context")["decisions"]) == 1


def test_read_and_append(hub):
    assert hub.call(hub.a, "append", topic="Findings", content="A" * 200)["status"] == "created"
    assert hub.call(hub.b, "append", topic="findings", content="robots.txt is missing")["status"] == "appended"
    assert hub.call(hub.b, "append", topic="findings", content="robots.txt is missing")["status"] == "unchanged"
    e = hub.call(hub.a, "read", topic="findings")["entry"]
    assert e["content"] == "A" * 200 + "\nrobots.txt is missing" and e["kind"] == "note" and e["author"] == "desktop"
    assert len(hub.call(hub.a, "history", topic="findings")["versions"]) == 2
    assert [r["topic"] for r in hub.call(hub.a, "search", query="robots")["results"]] == ["findings"]
    async def together():
        return await asyncio.gather(*(hub.acall(hub.a if i % 2 else hub.b, "append", topic="log", content=f"line {i}") for i in range(20)))
    asyncio.run(together())
    assert sorted(hub.call(hub.a, "read", topic="log")["entry"]["content"].split("\n")) == sorted(f"line {i}" for i in range(20))
    # decisions keep their rule, and a full note loses nothing
    d = hub.call(hub.a, "save", topic="db", content="DuckDB")
    assert f"replaces={d['id']}" in hub.call(hub.b, "append", topic="db", content="or Postgres")["error"]
    assert hub.call(hub.a, "read", topic="db")["entry"]["content"] == "DuckDB"
    assert "8000" in hub.call(hub.a, "append", topic="findings", content="x" * 7900)["error"]
    assert hub.call(hub.a, "read", topic="findings")["entry"]["id"] == e["id"]
    hub.call(hub.a, "retire", id=d["id"], reason="x")
    gone = hub.call(hub.a, "read", topic="db")
    assert gone["status"] == "not_found" and gone["topics"] == ["findings", "log"]


def test_memories_are_separate(hub):
    acme = hub.memory("Clients / Acme")
    assert [m["project"] for m in hub.ui("projects")["projects"]] == ["clients/acme", "crawler"]
    acme = ("clients/acme", acme[1])
    hub.call(acme, "save", topic="plan", content="secret plan")
    hub.call(hub.a, "save", topic="plan", content="crawler plan")
    assert [r["content"] for r in hub.call(hub.a, "search", query="plan")["results"]] == ["crawler plan"]
    assert len(hub.call(hub.a, "get_context")["decisions"]) == 1
    bearer = {"Authorization": f"Bearer {hub.a[1]}"}
    assert hub.status("crawler", bearer) == 406                             # let in; the message itself is what's wrong
    assert hub.status("clients/acme", bearer) == 403
    assert hub.status("crawler", {}) == 401 and hub.status("crawler", {"Authorization": "Bearer nope"}) == 401
    assert hub.status("crawler", {"Authorization": hub.a[1]}) == 401
    laptop, desktop = hub.computer("laptop"), hub.computer("desktop")
    assert [p["project"] for p in laptop["projects"]] == ["clients/acme", "crawler"] and laptop["projects"][1]["last_used"]
    hub.ui("change-computer", id=laptop["id"], projects=["clients/acme", "crawler"])       # nothing changes for its files
    assert hub.status("crawler", bearer) == 406
    hub.ui("change-computer", id=laptop["id"], projects=["clients/acme"])
    assert hub.status("clients/acme", {"Authorization": f"Bearer {acme[1]}"}) == 406
    assert "may not use" in hub.ui("project-file", id=laptop["id"], project="crawler")["error"]
    assert hub.status("crawler", bearer) == 401 and hub.status("crawler", {"Authorization": f"Bearer {hub.b[1]}"}) == 406
    # a computer that has a file is only given a new one on request. The one in use works until the new one is used, and one that was never used ends at once
    def works(token): return hub.status("crawler", {"Authorization": f"Bearer {token}"}) == 406
    def refused(): return bool(hub.computer("desktop")["projects"][0]["refused_at"])
    assert hub.ui("project-file", id=desktop["id"], project="crawler") == {"status": "exists", "used": True}
    unused, new = (hub.ui("project-file", id=desktop["id"], project="crawler", replace=True)["token"] for _ in range(2))
    assert works(hub.b[1]) and not refused() and not works(unused) and refused() and hub.computer("desktop")["projects"][0]["last_used"] and works(hub.b[1])
    assert "is connected" not in hub.html("tested", id=str(desktop["id"]), project="crawler")[1]
    assert works(new) and not works(hub.b[1]) and works(new) and refused() and not hub.computer("desktop")["projects"][0]["new_file"]
    assert "is an old one" in hub.html("page", path="crawler", tab="settings&computers")[1] and "can&#39;t use crawler" in hub.html("page")[1]
    last = hub.ui("project-file", id=desktop["id"], project="crawler", replace=True)["token"]        # access that is removed ends both at once
    hub.ui("change-computer", id=desktop["id"], projects=[]); assert not works(new) and not works(last)
    hub.ui("change-computer", id=desktop["id"], projects=["crawler"]); assert not works(new) and not works(last) and not refused()
    new = hub.ui("project-file", id=desktop["id"], project="crawler")["token"]
    hub.b = ("crawler", new)
    assert next(p for p in hub.ui("projects")["projects"] if p["project"] == "crawler")["weeks"] == [0] * 11 + [1]
    assert [(k["name"], k["has_file"]) for k in hub.ui("open", project="crawler")["computers"]] == [("desktop", True)]
    spare = hub.ui("add-computer", name="spare", projects=["crawler"])["id"]
    assert not hub.computer("spare")["projects"][0]["has_file"]             # allowed, but nothing can sign in as it yet
    assert hub.ui("add-computer", name="Spare", projects=[])["status"] == 400 and hub.ui("add-computer", name=" ", projects=[])["status"] == 400
    assert hub.ui("add-computer", name="half", projects=["missing"])["status"] == 400 and not hub.computer("half")
    file = hub.ui("project-file", id=spare, project="crawler")["token"]
    hub.ui("remove-computer", id=spare)
    assert hub.status("crawler", {"Authorization": f"Bearer {file}"}) == 401 and not hub.computer("spare")
    # deleting one leaves nothing of it behind, and the other untouched
    assert hub.ui("delete", project="clients/acme") == {}
    assert hub.status("clients/acme", {"Authorization": f"Bearer {acme[1]}"}) == 401
    assert hub.call(hub.b, "get_context")["decisions"][0]["content"] == "crawler plan"
    hub.cli("backup", str(hub.config.parent / "copy.db"))
    con = sqlite3.connect(hub.config.parent / "copy.db")
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'memory_2%'").fetchone()
    con.close()
    assert b"secret plan" not in (hub.config.parent / "copy.db").read_bytes()
    assert hub.call(hub.memory("clients/acme"), "get_context")["decisions"] == []


def test_dashboard_access(hub):
    signed_in = hub.cookie
    hub.cookie = ""
    assert hub.raw("projects", {})[0] == 401 and hub.raw("login", {"name": "admin", "password": "nope"})[0] == 401
    hub.cookie = signed_in
    assert hub.raw("projects", {}, {"Content-Type": "text/plain"})[0] == 415  # what another site's form could send
    assert hub.ui("new-project", project="Crawler")["status"] == 400
    assert [m["project"] for m in hub.ui("projects")["projects"]] == ["crawler"]
    assert hub.ui("entries", project="missing")["status"] == 400 and hub.ui("entries")["status"] == 400
    page = urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/")
    assert "script-src 'self'" in page.headers["content-security-policy"] and b"<script>" not in page.read()
    def get(name, host=None): return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{hub.port}/{name}", headers={"Host": host} if host else {})).read()
    for name in ("connect.py", "memories.py"): assert get(name) == (HERE / name).read_bytes()
    for name, empty in (("setup.sh", b'\nSERVER=""'), ("setup.ps1", b"\n$Server = ''")):          # with the address it was asked at, and never anything that a shell would run
        text = (HERE / name).read_bytes(); assert text.count(empty) == 1
        assert get(name, "hub.lan:7400") == text.replace(empty, empty[:-1] + b"http://hub.lan:7400" + empty[-1:])
        for host in ('x";id;"', "$(id)", "x'y", "a b"): assert get(name, host) == text
    hub.cli("admin-password")                                                # a new password ends old sessions
    assert hub.raw("projects", {})[0] == 401
    hub.sign_in(); assert hub.raw("projects", {})[0] == 200
    hub.ui("logout"); assert hub.raw("projects", {})[0] == 401


def test_people_reach_only_their_projects(hub):
    hub.memory("other")
    hub.call(hub.a, "save", topic="db", content="DuckDB")
    made = hub.ui("add-person", name="Anna", projects=["crawler"])
    assert made["name"] == "anna" and hub.ui("add-person", name="ANNA", projects=[])["status"] == 400
    assert hub.ui("add-person", name="admin", projects=[])["status"] == 400 and hub.ui("add-person", name="bo", projects=["missing"])["status"] == 400
    (person,) = hub.ui("people")["people"]                                  # so "bo" was not half added
    assert person["projects"] == ["crawler"]
    admin = hub.cookie
    for name, password in (("anna", "nope"), ("nobody", made["password"]), ("admin", made["password"])):
        assert hub.raw("login", {"name": name, "password": password})[0] == 401
    anna = hub.sign_in("Anna", made["password"])

    # her own project: everything but managing it
    assert {k: hub.ui("me")[k] for k in ("name", "admin")} == {"name": "anna", "admin": False}
    assert [p["project"] for p in hub.ui("projects")["projects"]] == ["crawler"] and hub.ui("computers") == {"computers": [], "possible": ["crawler"]}
    assert hub.ui("save", project="crawler", topic="queue", content="SQLite")["status"] == "saved"
    assert hub.call(hub.a, "search", query="SQLite")["results"][0]["author"] == "anna (dashboard)"
    hers = hub.file("crawler", "anna-laptop")
    assert len(hub.call(hers, "get_context")["decisions"]) == 2
    assert hub.computer("anna-laptop")["person"] == "anna"
    hub.cookie = admin; laptop, anna_laptop = hub.computer("laptop")["id"], hub.computer("anna-laptop")["id"]
    assert "owner has no access" in hub.ui("change-computer", id=anna_laptop, projects=["other"])["error"]
    hub.cookie = anna
    for action in ("change-computer", "remove-computer", "project-file"):   # someone else's computer
        assert "no longer there" in hub.ui(action, id=laptop, project="crawler", projects=[], replace=True)["error"], action
    assert "decisions" in hub.call(hub.a, "get_context")
    assert hub.ui("change-computer", id=anna_laptop, projects=["other"])["status"] == 400
    assert hub.ui("add-computer", name="sneaky", projects=["other"])["status"] == 400

    # nothing else, for every action there is
    for action in ("open", "entries", "history", "save", "retire", "settle", "project-file"):
        for project in ("other", "Other/", "missing"):
            assert hub.ui(action, project=project, topic="t", content="c", id=anna_laptop, use=False)["status"] == 403, action
    for action in ("new-project", "delete", "people", "add-person", "change-access", "new-password", "remove-person"):
        assert hub.ui(action, project="crawler", id=person["id"], name="x", projects=["other"])["status"] == 403, action

    # the admin replaces her file, and it stays hers
    hub.cookie = admin
    hers = hub.file("crawler", "anna-laptop", replace=True)
    renewed = hub.ui("new-password", id=person["id"])["password"]
    hub.cookie = anna
    assert hub.raw("me", {})[0] == 401
    anna = hub.sign_in("anna", renewed)
    # a project taken away: no dashboard, no agents. Other computers go on
    hub.cookie = admin
    hub.ui("change-access", id=person["id"], projects=["other"])
    assert hub.status("crawler", {"Authorization": f"Bearer {hers[1]}"}) == 401 and "decisions" in hub.call(hub.a, "get_context")
    hub.cookie = anna
    assert [p["project"] for p in hub.ui("projects")["projects"]] == ["other"] and hub.ui("open", project="crawler")["status"] == 403
    hers = hub.file("other", "anna-laptop")
    hub.cookie = admin
    hub.ui("remove-person", id=person["id"])
    assert hub.status("other", {"Authorization": f"Bearer {hers[1]}"}) == 401
    hub.cookie = anna
    assert hub.raw("me", {})[0] == 401 and hub.raw("login", {"name": "anna", "password": renewed})[0] == 401


def test_allowing_a_computer(hub):
    """The requests themselves: who gets the token, and who may allow what."""
    hub.memory("other")
    r = hub.connect("ask", name="new \u202elaptop\n", folder="crawler")
    assert set(r) == {"secret", "code", "minutes"} and hub.connect("wait", secret=r["secret"]) == {"status": "waiting"}
    (seen,) = hub.ui("requests")["requests"]
    assert (seen["name"], seen["code"], seen["computer"], seen["address"]) == ("new laptop", r["code"], None, "127.0.0.1") and r["secret"] not in str(seen)
    assert hub.ui("projects")["requests"] == 1
    # the code is not enough to collect anything, and nothing works without a login
    for wrong in (r["code"], r["code"].replace("-", ""), "", "x"): assert hub.connect("wait", secret=wrong) == {"status": "gone"}
    admin, hub.cookie = hub.cookie, ""
    for action in ("requests", "allow-computer", "refuse-computer"): assert hub.ui(action, code=r["code"], name="x", project="crawler", projects=[])["status"] == 401
    hub.cookie = admin
    for wrong in ({"name": "laptop"}, {"name": "new", "project": "missing"}, {"name": " "}, {"computer": 999}):       # taken, no project, no name, no computer
        assert hub.ui("allow-computer", **{"code": r["code"], "project": "crawler", "projects": [], **wrong})["status"] == 400, wrong
    assert hub.connect("wait", secret=r["secret"]) == {"status": "waiting"} and hub.computer("new") is None
    assert "id" in hub.ui("allow-computer", code=r["code"].lower(), name="new laptop", project="crawler", projects=[])
    assert hub.ui("requests")["requests"] == [] and hub.ui("allow-computer", code=r["code"], name="again", project="crawler", projects=[])["status"] == 400
    got = hub.connect("wait", secret=r["secret"])
    assert got["status"] == "allowed" and got == hub.connect("wait", secret=r["secret"]) and got["computer"] == "new laptop"        # again, if the first answer got lost
    assert "decisions" in hub.call(("crawler", got["token"]), "get_context")

    # the key gets files for allowed projects, and opens nothing itself
    key = got["key"]
    assert hub.connect("projects", key) == {"computer": "new laptop", "projects": ["crawler"]} and hub.connect("projects", got["token"])["status"] == 401 and hub.connect("projects")["status"] == 401
    assert hub.status("crawler", {"Authorization": f"Bearer {key}"}) == 401 and hub.connect("file", key, project="other")["status"] == 400
    assert hub.connect("file", key, project="crawler") == {"status": "exists", "used": True} and hub.connect("file", key, project="crawler", token=got["token"])["token"] == got["token"]
    renewed = hub.connect("file", key, project="crawler", replace=True)["token"]
    assert "decisions" in hub.call(("crawler", renewed), "get_context") and hub.status("crawler", {"Authorization": f"Bearer {got['token']}"}) == 401
    c = hub.computer("new laptop"); hub.ui("change-computer", id=c["id"], projects=["crawler", "other"])
    assert "decisions" in hub.call(("other", hub.connect("file", key, project="other")["token"]), "get_context")

    # a computer that was added by hand: its other files keep working, and it may be recognised by its key
    laptop = hub.computer("laptop")["id"]; hub.ui("change-computer", id=laptop, projects=["crawler"])
    r = hub.connect("ask", name="whatever", folder="other")
    assert hub.ui("allow-computer", code=r["code"], computer=laptop, project="other", projects=[])["id"] == laptop
    got = hub.connect("wait", secret=r["secret"])
    assert got["computer"] == "laptop" and "decisions" in hub.call(hub.a, "get_context") and "decisions" in hub.call(("other", got["token"]), "get_context")
    r = hub.connect("ask", got["key"], name="whatever", folder="x")
    assert hub.ui("requests")["requests"][0]["computer"] == {"id": laptop, "name": "laptop"}
    hub.ui("refuse-computer", code=r["code"]); assert hub.connect("wait", secret=r["secret"]) == {"status": "refused"}
    hub.ui("remove-computer", id=laptop); assert hub.connect("projects", got["key"])["status"] == 401

    # Anna sees a request only with its code, allows only her own projects and only to her own computers
    password = hub.ui("add-person", name="anna", projects=["crawler"])["password"]
    mine = hub.connect("ask", key, name="new laptop", folder="x"); r = hub.connect("ask", name="hers", folder="crawler")
    hub.sign_in("anna", password)
    assert hub.ui("requests")["requests"] == [] and hub.ui("projects")["requests"] == 0 and hub.ui("requests", code=mine["code"])["requests"] == []
    assert [q["name"] for q in hub.ui("requests", code=r["code"].lower())["requests"]] == ["hers"]
    for more in ({"project": "other"}, {"projects": ["other"]}, {"computer": c["id"]}): assert hub.ui("allow-computer", **{"code": r["code"], "name": "hers", "project": "crawler", "projects": [], **more})["status"] == 400, more
    for action in ("allow-computer", "refuse-computer"): assert hub.ui(action, code=mine["code"], name="hers", project="crawler", projects=[])["status"] == 400
    hub.ui("allow-computer", code=r["code"], name="hers", project="crawler", projects=[])
    assert hub.computer("hers")["person"] == "anna" and hub.connect("wait", secret=r["secret"])["status"] == "allowed"

    # limits for those without a login
    for _ in range(10): last = hub.connect("ask", name="flood", folder="")
    assert last["status"] == 400 and "too many" in last["error"]
    assert hub.connect("ask", name="x" * 5000, folder="")["status"] == 413 and hub.connect("nothing")["status"] == 404 and hub.connect("ask")["status"] == 400
    for bad in ({"secret": 1}, {"secret": None}, {}): assert hub.connect("wait", **bad)["status"] == 400
    req = urllib.request.Request(f"http://127.0.0.1:{hub.port}/connect/ask", b'{"name":"x","folder":"y"}', {"Content-Type": "text/plain"})
    with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
    assert e.value.code == 415


def test_allowed_without_a_project(hub):
    hub.memory("other")
    # it gets a key and no token, and can be given projects later
    r = hub.connect("ask", name="bare", folder="x"); n = hub.ui("allow-computer", code=r["code"], name="bare", project=None, projects=[])["id"]
    bare = hub.connect("wait", secret=r["secret"]); assert bare["status"] == "allowed" and bare["project"] is None and "token" not in bare
    assert hub.connect("projects", bare["key"]) == {"computer": "bare", "projects": []}
    hub.ui("change-computer", id=n, projects=["other"]); assert hub.connect("projects", bare["key"])["projects"] == ["other"]
    r = hub.connect("ask", bare["key"], name="bare", folder="x"); hub.ui("allow-computer", code=r["code"], project=None, projects=[])      # what it had stays
    assert hub.connect("projects", hub.connect("wait", secret=r["secret"])["key"])["projects"] == ["other"]


def test_requests_expire(tmp_path, monkeypatch):
    """A clock that is moved by hand, in the server's own functions."""
    import server
    monkeypatch.setitem(server.cfg, "storage", {"database": str(tmp_path / "t.db")}); server.init(); server.requests.clear()
    clock = [1000.0]; monkeypatch.setattr(server.time, "time", lambda: clock[0])
    r = server.ask_to_connect({"name": "a", "folder": "b"}, "", "1.1.1.1")
    for _ in range(29): clock[0] += 20; assert server.wait_for_answer(r)["status"] == "waiting"
    clock[0] += 25; assert server.wait_for_answer(r)["status"] == "gone"                  # 10 minutes are over
    r = server.ask_to_connect({"name": "a", "folder": "b"}, "", "1.1.1.1")
    clock[0] += 31; assert server.wait_for_answer(r)["status"] == "gone"                  # its computer went silent
    for n in range(20): server.ask_to_connect({"name": "a", "folder": "b"}, "", f"1.1.1.{n}")
    with pytest.raises(server.ToolError): server.ask_to_connect({"name": "a", "folder": "b"}, "", "2.2.2.2")
    server.requests.clear()


class Terminal:
    """A person at a real terminal: runs a command in a folder and types answers."""
    def __init__(self, command, folder, env):
        import pty
        pid, self.fd = pty.fork()
        if not pid:
            os.chdir(folder); os.execvpe(command[0], command, env)
        self.pid, self.text = pid, ""
    def until(self, words, seconds=30):
        end = time.time() + seconds
        while words not in self.text:
            assert time.time() < end and self.more(end - time.time()), f"{words!r} never came: {self.text}"
        before, _, self.text = self.text.partition(words); return before + words
    def more(self, seconds):
        if not select.select([self.fd], [], [], max(0, seconds))[0]: return False
        try: data = os.read(self.fd, 9000)
        except OSError: return False
        self.text += data.decode(errors="replace").replace("\r\n", "\n"); return bool(data)
    def type(self, text): os.write(self.fd, (text + "\n").encode())
    def end(self):
        while self.more(30): pass
        os.close(self.fd); return os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1]), self.text


def rows(said):
    """What the connect command says of each agent."""
    return dict(re.findall(r"^  \S+ ((?:Claude|Qwen|Mistral|Fourth)(?: \w+)?)  +(.+)$", re.sub(r"\x1b\[\d+m", "", said.replace("\r", "")), re.M))


def test_connect_command_updates_what_is_connected(hub, tmp_path):
    """The command that the dashboard shows names no agent. vibe and qwen are stand-ins."""
    home = tmp_path / "home"; (home / "bin").mkdir(parents=True); folder = home / "code/crawler"; folder.mkdir(parents=True)
    for name in ("vibe", "qwen"): (home / "bin" / name).write_text("#!/bin/sh\n"); (home / "bin" / name).chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:{home / 'py'}:/usr/bin:/bin"}
    (home / "py").mkdir(); (home / "py/python3").symlink_to(sys.executable)
    url, version = f"http://127.0.0.1:{hub.port}", re.search(r"^## \[(\d[^\]]*)", (HERE / "CHANGELOG.md").read_text(), re.M)[1]
    subprocess.run(["git", "init", "-q", folder], check=True)
    def run(f=folder): return Terminal(["bash", "-c", f"curl -fsSL {url}/setup.sh | bash"], f, env)
    def connect(*a): return subprocess.run([home / "py/python3", home / ".local/share/MemorAIse/connect.py", *a], cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    def there(): return json.loads(sqlite3.connect(tmp_path / "t.db").execute("SELECT agents FROM tokens JOIN computers c ON c.id=computer_id WHERE c.name='Fedora'").fetchone()[0])
    t = run(); t.until("Which agents"); t.until("Numbers"); t.type("0"); status, said = t.end(); assert status == 0 and "Nothing was changed." in said and not list(folder.glob("*.toml")), said
    (home / ".local/share/MemorAIse/connect.py").unlink(); t = run(); first = t.until("Which agents"); assert first.lstrip().startswith(f"MemorAIse! ver {version}\nOn the server at {url}\n\n"), first
    shown = t.until("Numbers"); assert "  0  Exit" in shown; t.type(re.search(r"(\d)  Mistral Vibe", shown)[1])
    t.until("Its code is"); hub.ui("allow-computer", code=t.until("Open the").split()[0], name="Fedora", project="crawler", projects=[])
    status, said = t.end(); assert status == 0 and rows(said) == {"Mistral Vibe": "connected"} and "Connected to crawler, as Fedora" in said and "Then try:" in said and there() == ["vibe"], said

    had, hooks, sub = home / ".local/share/MemorAIse/version", home / ".vibe/hooks.toml", folder / "sub"; sub.mkdir(); assert had.read_text() == version + "\n"
    def older(): had.write_text("0.1.0\n")
    def unknown():                                      # connected by a version that noted nothing, here or on the server
        had.unlink(); con = sqlite3.connect(tmp_path / "t.db"); con.execute("UPDATE tokens SET agents=NULL"); con.commit(); con.close()
    for f, before, last in ((folder, lambda: None, "up to date"), (sub, older, f"updated to version {version}"), (folder, unknown, f"updated to version {version}"),
                                   (folder, lambda: hooks.write_text(""), f"updated to version {version}")):          # connected already: no question, and nothing for the other agent
        before(); status, said = run(f).end()
        assert status == 0 and said.lstrip().startswith(f"MemorAIse! ver {version}\nOn the server at {url}\n\n") and "This folder is connected to crawler, as Fedora" in said and rows(said) == {"Mistral Vibe": last}, said
        assert ("All is up to date." in said) == (last == "up to date") == ("Next: restart Mistral Vibe if open in this folder." not in said) == ("Updated." not in said), said
        assert "Which agents" not in said and "Then try" not in said and "Still to do once  /import-memories in Mistral Vibe\n" in said.replace("\r", "") and "setup.sh | bash -s -- agents" in said and "python" not in said and len(said.strip().splitlines()) <= 16, said
        assert "connect.py start vibe" in hooks.read_text() and there() == ["vibe"]

    (folder / "TODO.md").write_text("- [ ] Which database?\n"); sent = subprocess.run([home / "py/python3", home / ".local/share/MemorAIse/memories.py", "import", "TODO.md"], cwd=folder, env=env, capture_output=True, text=True); assert sent.returncode == 0, sent
    assert run().end()[0] == 0
    r = connect("setup", "qwen"); assert r.returncode == 0 and rows(r.stdout) == {"Qwen Code": "connected"} and "setup vibe" not in r.stdout and there() == ["qwen", "vibe"], r
    status, said = run().end(); assert rows(said) == {"Qwen Code": "up to date", "Mistral Vibe": "up to date"} and "Add an agent" not in said and "/import-memories in Qwen Code and Mistral Vibe" in said, said
    con = sqlite3.connect(tmp_path / "t.db"); con.execute("UPDATE tokens SET imported='{\"vibe\": \"2026-12-30T09:00:00Z\"}'"); con.commit(); con.close(); said = run().end()[1]; assert "/import-memories in Qwen Code\n" in said.replace("\r", ""), said          # done in one agent, still to do in the other
    (home / "bin/qwen").unlink(); status, said = run().end(); assert status == 0 and rows(said) == {"Mistral Vibe": "up to date"} and there() == ["qwen", "vibe"] and "/import-memories" not in said, said       # not here any more: no failure
    r = connect("remove", "vibe"); assert r.returncode == 0; r = connect("remove", "qwen"); assert "there is no qwen command" in r.stdout
    (home / "bin/qwen").write_text("#!/bin/sh\n"); (home / "bin/qwen").chmod(0o755); assert connect("remove", "qwen").returncode == 0 and there() == []
    t = run(); t.until("Which agents"); t.type(""); assert t.end()[0]                   # none is left: it asks again


def test_connect_command_asks_to_be_allowed(hub, tmp_path):
    """The whole command as people paste it, from the server, in a terminal. vibe is a stand-in; everything else is real."""
    hub.memory("shop"); home = tmp_path / "home"; (home / "bin").mkdir(parents=True)
    (home / "bin/vibe").write_text("#!/bin/sh\n"); (home / "bin/vibe").chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:{os.environ['PATH']}"}
    url = f"http://127.0.0.1:{hub.port}"
    def folder(name): f = home / "code" / name; f.mkdir(parents=True); subprocess.run(["git", "init", "-q", f], check=True); return f
    def run(f, command=f"bash -s -- connect {url} vibe"): return Terminal(["bash", "-c", f"curl -fsSL {url}/setup.sh | {command}"], f, env)
    def token(f): return tomllib.loads((f / "MemorAIse.project.toml").read_text())
    def works(f): return hub.status(token(f)["project"], {"Authorization": f"Bearer {token(f)['token']}"}) == 406
    crawler, shop, again = folder("crawler"), folder("shop"), folder("copy/crawler")

    t = run(crawler); t.until("Its code is"); code = t.until("Open the dashboard").split()[0]
    (r,) = hub.ui("requests")["requests"]; assert r["code"] == code and r["folder"] == "crawler" and not (crawler / "MemorAIse.project.toml").exists()
    hub.ui("allow-computer", code=code, name="Fedora", project="crawler", projects=["shop"])
    status, said = t.end()
    assert status == 0 and "Connected to crawler, as Fedora" in said and rows(said) == {"Mistral Vibe": "connected"} and "?access=Fedora" in said, said
    primer = said.split("Next: open vibe in this folder.")[1]; assert [l.split()[0] for l in primer.splitlines() if l.startswith("  /")] == ["/list-memories", "/import-memories", "/import-questions", "/add-memory"], primer
    con = sqlite3.connect(tmp_path / "t.db"); con.execute("UPDATE tokens SET imported=json_object('vibe', ?) WHERE memory_id=1", (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),)); con.commit(); con.close()
    assert works(crawler) and token(crawler)["url"] == url and (crawler / "MemorAIse.project.toml").stat().st_mode & 0o777 == 0o600
    store = home / ".local/share/MemorAIse/computer.json"; assert store.stat().st_mode & 0o777 == 0o600
    assert subprocess.run(["git", "-C", crawler, "status", "--porcelain", "-uall"], capture_output=True, text=True).stdout == ""

    def here(t): t.until("What do you want to do? [1]: "); t.type(""); return t      # connects the folder it runs in
    t = here(run(shop)); t.until("Number [2]")                                                     # shop was allowed along: no code
    t.type(""); status, said = t.end()
    assert status == 0 and "Connected to shop" in said and "Its code is" not in said and works(shop) and works(crawler), said
    (again / "api").mkdir(); t = here(run(again)); t.until("Number [1]"); t.type(""); t.until("subfolders"); t.until("[y/N]"); t.type("y"); assert t.end()[0] == 0 and token(again).pop("areas") == "subfolders"
    (again / "MemorAIse.project.toml").unlink(); (again / "api").rmdir()
    t = here(run(again)); t.until("Number [1]"); t.type(""); assert t.end()[0] == 0                # a second copy of a project shares its token
    assert token(again) == token(crawler) and works(crawler)
    t = run(crawler); status, said = t.end(); assert status == 0 and "allowed" not in said and "/import-memories" not in said          # it has a file: no question at all

    # its kept token no longer counts: asks before it cuts off the other folder
    c = hub.computer("Fedora"); other = hub.ui("project-file", id=c["id"], project="shop", replace=True)["token"]; third = folder("third")
    assert works(shop) and hub.status("shop", {"Authorization": f"Bearer {other}"}) == 406 and not works(shop)
    t = here(run(third)); t.until("Number: "); t.type("2"); t.until("[y/N]"); t.type(""); assert t.end()[0] and not (third / "MemorAIse.project.toml").exists()
    t = here(run(third)); t.until("Number: "); t.type("2"); t.until("[y/N]"); t.type("y"); assert t.end()[0] == 0 and works(third)

    # the file in a folder is no longer accepted: the command says so and repairs it, and asks first if the newer one is in use elsewhere
    (shop / "MemorAIse.project.toml").write_text((shop / "MemorAIse.project.toml").read_text() + 'areas = "subfolders"\n'); dead = token(shop); assert not works(shop)
    kept = json.loads(store.read_text()); store.write_text(json.dumps({url: {**kept[url], "tokens": {}}}))
    t = run(shop); t.until("doesn't accept"); t.until("[y/N]"); t.type(""); status, said = t.end(); assert status and "Not connected" in said and "Nothing was changed" in said and not rows(said) and token(shop) == dead
    store.write_text(json.dumps(kept)); before = (shop / "MemorAIse.project.toml").read_text(); t = run(shop); assert t.end()[0] == 0 and token(shop)["token"] == token(third)["token"] and works(third)          # the other folder's file is good here too
    (shop / "MemorAIse.project.toml").write_text(before); hub.ui("change-computer", id=c["id"], projects=["crawler"]); hub.ui("change-computer", id=c["id"], projects=["crawler", "shop"])
    hub.ui("project-file", id=c["id"], project="shop")                                       # made in the dashboard and never used: no question
    t = run(shop); status, said = t.end(); assert status == 0 and "doesn't accept" in said and "[y/N]" not in said and rows(said) == {"Mistral Vibe": "connected"} and "Connected to shop, as Fedora" in said and "?access=Fedora" in said, said
    assert works(shop) and token(shop)["areas"] == "subfolders" and (shop / "MemorAIse.project.toml").stat().st_mode & 0o777 == 0o600 and [f.name for f in shop.glob("*.toml")] == ["MemorAIse.project.toml"]

    # another project needs an Allow, and the server knows who asks. Refused: nothing is written
    hub.ui("new-project", project="new"); new = folder("new")
    t = here(run(new)); t.until("Number: "); t.type("3"); t.until("Its code is"); code = t.until("Open the").split()[0]
    assert hub.ui("requests")["requests"][0]["computer"]["name"] == "Fedora"
    hub.ui("refuse-computer", code=code); status, said = t.end(); assert status and "refused in the dashboard" in said and not (new / "MemorAIse.project.toml").exists()

    # removed: asks from the start, as a new computer. Allowed without a project: the folder stays as it is, and the next run asks again
    hub.ui("remove-computer", id=c["id"])
    t = here(run(new)); t.until("Its code is"); hub.ui("allow-computer", code=t.until("Open the").split()[0], name="Bare", project=None, projects=[]); status, said = t.end()
    assert status == 0 and "allowed, as Bare" in said and "isn't paired" in said and "Next: open" not in said and not rows(said), said
    assert [f.name for f in new.iterdir()] == [".git"]
    t = here(run(new)); t.until("Its code is"); code = t.until("Open the").split()[0]; assert hub.ui("requests")["requests"][0]["computer"]["name"] == "Bare"
    hub.ui("allow-computer", code=code, project="new", projects=[]); assert t.end()[0] == 0 and works(new)
    (new / "MemorAIse.project.toml").unlink(); hub.ui("remove-computer", id=hub.computer("Bare")["id"])
    t = here(run(new)); t.until("Its code is"); code = t.until("Open the").split()[0]; assert hub.ui("requests")["requests"][0]["computer"] is None
    os.write(t.fd, b"\x03"); status, said = t.end(); assert status and "Traceback" not in said
    for f in (crawler, shop, again, third): (f / "MemorAIse.project.toml").unlink()                # nothing is connected here any more: no list
    # as the sign-in page shows it, the script asks only what it must, and never installs a server
    def stops_at_code(t):
        t.until("Its code is"); os.write(t.fd, b"\x03"); assert t.end()[0]
        for _ in range(80):             # stopped right after the code, the command may not take its request back, and then the server drops it after 30 seconds
            if not hub.ui("requests")["requests"]: return
            time.sleep(.5)
        assert False, "the request stays"
    t = run(new, "bash"); t.until("Which agents"); t.type("1"); stops_at_code(t)
    for odd in ("connect\u00a0" + url, f"connect\u200b {url}", f"\u00a0connect {url}\r", "connect"): stops_at_code(run(new, f"bash -s -- '{odd}' vibe"))
    t = run(home, "bash"); t.until("Which project's folder?"); t.until("]: "); t.type("/missing"); t.until("There is no folder /missing"); t.until("]: "); t.type(str(new)); t.until("Which agents"); t.type("1"); stops_at_code(t)
    (home / "setup.sh").write_bytes(urllib.request.urlopen(f"{url}/setup.sh").read())
    t = Terminal(["bash", str(home / "setup.sh")], new, env); t.until("Which project's folder?"); t.type("/missing"); t.until("There is no folder /missing"); t.type(""); t.until("Which agents"); t.type("1"); stops_at_code(t)
    t = Terminal(["bash", str(home / "setup.sh"), "--lan"], new, env); status, said = t.end(); assert status and "only connects computers" in said and not (home / "MemorAIse").exists()
    # the home folder itself is refused
    t = run(home); t.until("Which project's folder?"); t.until("]: "); t.type(""); status, said = t.end(); assert status and "home folder" in said and "Its code is" not in said


def test_agents_on_a_connected_computer(hub, tmp_path):
    """connected with a downloaded file, so without a key, and the command runs in another folder. The agents are stand-ins."""
    home = tmp_path / "home"; (home / "bin").mkdir(parents=True); url = f"http://127.0.0.1:{hub.port}"
    for name in ("vibe", "qwen"): (home / "bin" / name).write_text("#!/bin/sh\n"); (home / "bin" / name).chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:/usr/bin:/bin:{pathlib.Path(sys.executable).parent}"}
    crawler, elsewhere, new = home / "code" / "crawler", home / "Downloads" / "MemorAIse", home / "code" / "new"
    for f in (crawler, elsewhere, new): f.mkdir(parents=True)
    def run(f, command="bash"): return Terminal(["bash", "-c", f"curl -fsSL {url}/setup.sh | {command}"], f, env)
    def agents():
        req = urllib.request.Request(f"{url}/connected/crawler", b'{"add": true, "agents": []}', {"Content-Type": "application/json", "Authorization": f"Bearer {hub.a[1]}"})
        return json.loads(urllib.request.urlopen(req).read())["agents"]
    file = crawler / "MemorAIse.project.toml"; file.write_text(f'url = "{url}"\nproject = "crawler"\ntoken = "{hub.a[1]}"\n')
    t = run(crawler, f"bash -s -- connect {url} vibe"); status, said = t.end(); assert status == 0 and "Which agents" not in said and rows(said) == {"Mistral Vibe": "connected"}, said
    store = json.loads((home / ".local/share/MemorAIse/computer.json").read_text())[url]; assert "key" not in store          # this is how a connected computer has none
    assert agents() == ["vibe"]

    # elsewhere: says so before it asks for agents, and updates in the right folder without a code
    t = run(elsewhere); first = t.until("[1]: "); assert "~/Downloads/MemorAIse is a new folder: it has no project yet." in first and "2  Go to ~/code/crawler, which has crawler" in first and "Which agents" not in first
    t.type("2"); status, said = t.end(); assert status == 0 and "Its code is" not in said and "In ~/code/crawler:" in said and rows(said) == {"Mistral Vibe": "up to date"} and f"cd ~/code/crawler; curl -fsSL {url}/setup.sh | bash -s -- agents" in said and "python" not in said, said
    assert not list(elsewhere.iterdir()) and hub.ui("requests")["requests"] == []
    # the agent is named, as the dashboard's window does: not asked for, and the others stay
    t = run(elsewhere, f"bash -s -- connect {url} qwen"); t.until("[1]: "); t.type("2"); status, said = t.end()
    assert status == 0 and "Which agents" not in said and "Its code is" not in said and rows(said) == {"Qwen Code": "connected"} and "Next: open qwen in ~/code/crawler." in said and agents() == ["qwen", "vibe"], said
    t = run(elsewhere); t.until("[1]: "); t.type("0"); assert t.end()[0] == 0 and not list(elsewhere.iterdir())
    t = run(home); assert "Your home folder can't be a project" in t.until("[1]: "); t.type("2"); status, said = t.end(); assert status == 0 and "Its code is" not in said

    # another project still needs an Allow, whatever file is here. The server only knows who asks
    hub.ui("new-project", project="new"); t = run(new, f"bash -s -- connect {url} vibe"); t.until("[1]: "); t.type("1")
    said = t.until("Its code is"); code = t.until("Open the").split()[0]; assert "new is a new folder on laptop. Choose or create its project" in said and hub.ui("requests")["requests"][0]["computer"]["name"] == "laptop"
    assert hub.connect("projects", hub.a[1])["status"] == 401 and hub.connect("file", hub.a[1], project="new")["status"] == 401
    hub.ui("allow-computer", code=code, project="new", projects=[]); assert t.end()[0] == 0 and [c["name"] for c in hub.ui("computers")["computers"]] == ["desktop", "laptop"]
    assert tomllib.loads(file.read_text())["token"] == hub.a[1] and hub.status("crawler", {"Authorization": f"Bearer {hub.a[1]}"}) == 406
    # a folder outside the home folder is known once it was connected. A file for another server, or one that is gone, isn't offered
    far = tmp_path / "far"; far.mkdir(); (far / file.name).write_text(file.read_text()); assert run(far).end()[0] == 0
    other = home / "code" / "other"; other.mkdir(); (other / file.name).write_text('url = "http://127.0.0.1:1"\nproject = "x"\ntoken = "y"\n'); (new / file.name).unlink()
    t = run(elsewhere); first = t.until("[1]: "); t.type("0"); t.end(); assert str(far) in first and "code/other" not in first, first
    # where nobody can answer, nothing is guessed
    r = subprocess.run(["bash", "-c", f"curl -fsSL {url}/setup.sh | setsid timeout 8 bash -s -- connect {url} vibe"], cwd=elsewhere, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert "~/code/crawler  (crawler)" in r.stdout and "Its code is" in r.stdout and not list(elsewhere.iterdir()), r
    # allowed for a project that another folder here has already: the new token ends the one there, so it goes there too
    deny = home / "code" / "second"; deny.mkdir(); t = run(deny, f"bash -s -- connect {url} vibe"); t.until("[1]: "); t.type("1"); t.until("Number: "); t.type("3"); t.until("Its code is"); code = t.until("Open the").split()[0]
    before = file.read_text(); hub.ui("allow-computer", code=code, computer=hub.computer("laptop")["id"], project="crawler", projects=[]); status, said = t.end(); assert status == 0 and "~/code/crawler belongs to crawler too" in said and str(far) in said, said
    token = tomllib.loads(file.read_text())["token"]; assert hub.status("crawler", {"Authorization": f"Bearer {hub.a[1]}"}) == 401 and hub.status("crawler", {"Authorization": f"Bearer {token}"}) == 406
    assert file.read_text() == before.replace(hub.a[1], token) and token in (deny / file.name).read_text() and token in (far / file.name).read_text()
    r = subprocess.run([sys.executable, home / ".local/share/MemorAIse/connect.py", "setup", "vibe"], cwd=crawler, env=env, capture_output=True, text=True); assert r.returncode == 0 and re.match(rf"\nMemorAIse! ver \d[\d.]*\nOn the server at {url}\n\n", r.stdout), r


def test_new_folder_on_an_allowed_computer(hub, tmp_path):
    """allowed by IP address, then a first-time project with localhost, while an entry from before 0.36.1 is still there. vibe is a stand-in."""
    home = tmp_path / "home"; (home / "bin").mkdir(parents=True); url, local = f"http://127.0.0.1:{hub.port}", f"http://localhost:{hub.port}"
    (home / "bin/vibe").write_text("#!/bin/sh\n"); (home / "bin/vibe").chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:/usr/bin:/bin:{pathlib.Path(sys.executable).parent}"}
    known, new = home / "code/known", home / "code/Web-Crawler"; known.mkdir(parents=True); new.mkdir()
    store = home / ".local/share/MemorAIse/computer.json"; store.parent.mkdir(parents=True); store.write_text(json.dumps({local: {"computer": "Fedora", "tokens": {"old": "t"}}}))
    def run(f, at): return Terminal(["bash", "-c", f"curl -fsSL {at}/setup.sh | bash -s -- connect {at} vibe"], f, env)
    t = run(known, url); assert "This computer is new to the server" in t.until("Its code is"); hub.ui("allow-computer", code=t.until("Open the").split()[0], name="Fedora", project="crawler", projects=[]); assert t.end()[0] == 0
    looks = lambda: re.search('data-state="([^"]*)"', hub.html("unused_soon")[1])[1]; assert 'data-soon' in hub.html("unused_soon")[1]

    t = run(new, local); first = t.until("[1]: "); assert "~/code/Web-Crawler is a new folder" in first and "Go to ~/code/known, which has crawler" in first; t.type("")
    asks = t.until("Number: "); assert "Which project is in ~/code/Web-Crawler?" in asks and "2  A new project" in asks; t.type("2")
    said = t.until("Its code is"); assert "Web-Crawler is a new folder on Fedora. Choose or create its project" in said; code = t.until("Open the").split()[0]
    window = hub.html("allow", code=code)[1]; assert "Connect a new folder?" in window and "Create a new project" in window and "Which computer is it?" not in window
    part = hub.html("pair", code=code, project="+", changed="project")[1]; assert 'name="new_project"' in part and 'value="web-crawler"' in part
    assert hub.ui("allow-computer", code=code, project="+", new_project="crawler", projects=[])["status"] == 400 and len(hub.ui("requests")["requests"]) == 1          # taken: nothing happens
    before = looks(); hub.ui("allow-computer", code=code, project="+", new_project="Web-Crawler", projects=[]); given = looks(); assert given != before          # the open page knows at once, before there is a file
    status, said = t.end(); assert status == 0 and "Connected to web-crawler, as Fedora" in said and looks() != given, said
    kept = json.loads(store.read_text()); assert [*kept] == [local] and kept[local]["tokens"].keys() == {"old", "crawler", "web-crawler"} and [c["name"] for c in hub.ui("computers")["computers"]].count("Fedora") == 1
    assert run(known, url).end()[0] == 0


def test_one_agent_fails(hub, tmp_path):
    """Claude Code's file in the project can't be written. claude and qwen are stand-ins."""
    home = tmp_path / "home"; (home / "bin").mkdir(parents=True); url = f"http://127.0.0.1:{hub.port}"; folder = home / "code/crawler"; (folder / ".claude").mkdir(parents=True)
    for name in ("claude", "qwen"): (home / "bin" / name).write_text("#!/bin/sh\n"); (home / "bin" / name).chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "CLAUDE_CONFIG_DIR")}, "HOME": str(home), "PATH": f"{home / 'bin'}:/usr/bin:/bin:{pathlib.Path(sys.executable).parent}"}
    (folder / "MemorAIse.project.toml").write_text(f'url = "{url}"\nproject = "crawler"\ntoken = "{hub.a[1]}"\n'); script = home / ".local/share/MemorAIse/connect.py"
    def run(*names): return subprocess.run(["bash", "-c", f"curl -fsSL {url}/setup.sh | setsid bash -s -- connect {url} {' '.join(names)}"], cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    r = run("claude", "qwen"); assert r.returncode == 0, r
    answers = folder / ".claude/settings.local.json"; answers.write_text("{ // mine\n}"); (home / ".claude/settings.json").unlink()
    r = run(); assert r.returncode == 1 and "\u2717 Claude Code was not updated. This folder is connected to crawler, as laptop" in r.stdout and "\u2717 Claude Code   .claude/settings.local.json is not valid JSON" in r.stdout and "\u2713 Qwen Code" in r.stdout and r.stdout.count("Next: ") == 1 and str(folder) not in r.stdout, r.stdout
    assert "connect.py" in (home / ".claude/settings.json").read_text()                    # the rest is done all the same
    failed = lambda: {f["agent"]: f["why"] for f in hub.computer("laptop")["projects"][0]["failed"]}
    assert failed()["claude"].startswith(".claude/settings.local.json is not valid JSON") and "qwen" not in failed()
    assert "Claude Code could not be connected: .claude/settings.local.json is not valid JSON" in hub.html("page", path="", tab="access")[1]
    r = run(); assert "Qwen Code     up to date" in r.stdout and "\u2717 Claude Code" in r.stdout and answers.read_text() == "{ // mine\n}", r.stdout
    # what a person can do about rights. Tests may run as root, which may write everything
    said = lambda *stat: subprocess.run([sys.executable, "-c", "import sys, pathlib, os; sys.path.insert(0, sys.argv[1]); import connect; os.getuid = lambda: int(sys.argv[3]); p = connect.cannot_change(pathlib.Path(sys.argv[2]), PermissionError(13, 'x')); print(p, '|', p.fix)", script.parent, answers, *map(str, stat)], cwd=folder, env=env, capture_output=True, text=True).stdout.strip()
    me = answers.stat().st_uid; assert said(me) == ".claude/settings.local.json is read-only | chmod u+rwX .claude/settings.local.json" and said(me + 1) == ".claude/settings.local.json belongs to another user | sudo chown -R $USER .claude/settings.local.json"
    answers.unlink(); r = run(); assert r.returncode == 0 and "Claude Code" in r.stdout and "MemorAIse" in answers.read_text() and not failed(), r.stdout


def test_read_only_file(tmp_path, monkeypatch):
    """A settings file that is only read-only is made writable after a yes, and only then. The refusal is a stand-in, as root may write everything."""
    monkeypatch.syspath_prepend(str(pathlib.Path(__file__).parent)); import connect, types
    f, agent, asked = tmp_path / "settings.json", types.SimpleNamespace(NAME="Qwen Code"), []; f.write_text("{}"); f.chmod(0o444)
    monkeypatch.chdir(tmp_path); monkeypatch.setattr(connect.sys, "stdin", types.SimpleNamespace(isatty=lambda: True))
    def write():
        if not f.stat().st_mode & 0o200: raise connect.cannot_change(f, PermissionError())
        return "written"
    monkeypatch.setattr("builtins.input", lambda q: asked.append(q) or "n")
    with pytest.raises(connect.Problem, match="settings.json is read-only"): connect.unlocked(agent, write)
    assert f.stat().st_mode & 0o777 == 0o444 and len(asked) == 1
    monkeypatch.setattr("builtins.input", lambda q: "")
    assert connect.unlocked(agent, write) == "written" and f.stat().st_mode & 0o777 == 0o644


def test_change_agents(hub, tmp_path):
    """The list of agents, with setup.sh only. The agents are stand-ins."""
    home = tmp_path / "home"; (home / "bin").mkdir(parents=True); url = f"http://127.0.0.1:{hub.port}"; folder = home / "crawler"; folder.mkdir()
    for name in ("vibe", "qwen"): (home / "bin" / name).write_text("#!/bin/sh\n"); (home / "bin" / name).chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:/usr/bin:/bin:{pathlib.Path(sys.executable).parent}"}
    (folder / "MemorAIse.project.toml").write_text(f'url = "{url}"\nproject = "crawler"\ntoken = "{hub.a[1]}"\n')
    def run(*words, script=f"curl -fsSL {url}/setup.sh | bash -s --"): return Terminal(["bash", "-c", f"{script} {' '.join(words)}"], folder, env)
    agents = lambda: hub.computer("laptop")["projects"][0]["agents"]
    status, said = run("connect", "vibe").end(); assert status == 0 and agents() == ["vibe"], said
    t = run("agents"); first = t.until("such as 1 or 1 2: "); assert re.search(r"1  Qwen Code +not connected\n  2  Mistral Vibe +connected\n  0  Exit", first), first
    t.type("1 2"); status, said = t.end(); assert status == 0 and "disconnected" in said and agents() == ["qwen"], said
    t = run("agents"); t.until("1 2: "); t.type(""); status, said = t.end(); assert status == 0 and "Nothing was changed." in said and agents() == ["qwen"], said
    status, said = run("remove", "qwen", script=f"bash {pathlib.Path(__file__).parent / 'setup.sh'}").end(); assert status == 0 and agents() == [], said          # the address comes from the folder's file
    status, said = run("remove").end(); assert status and "name the agents to remove" in said, said


OLD_TOKENS = """
ALTER TABLE tokens RENAME TO new_tokens;
CREATE TABLE tokens(id INTEGER PRIMARY KEY, memory_id INTEGER NOT NULL, label TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL, last_used TEXT, person_id INTEGER, UNIQUE(memory_id, label));
INSERT INTO tokens SELECT t.id, memory_id, name, token_hash, t.created_at, last_used, person_id FROM new_tokens t JOIN computers c ON c.id=computer_id;
DROP TABLE new_tokens; DROP TABLE computers; PRAGMA user_version=2;
"""
NO_MODELS = """ALTER TABLE memory_{0} DROP COLUMN status; ALTER TABLE memory_{0} DROP COLUMN agent_version; ALTER TABLE memory_{0} DROP COLUMN model; ALTER TABLE memory_{0} DROP COLUMN retired_model;
  ALTER TABLE memory_{0}_conflicts DROP COLUMN agent_version; ALTER TABLE memory_{0}_conflicts DROP COLUMN model;"""
NO_AREAS = "ALTER TABLE memory_{0} DROP COLUMN area; ALTER TABLE memory_{0}_conflicts DROP COLUMN area;"


@pytest.mark.parametrize("version", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19])
def test_older_data(hub, tmp_path, version):
    """Tables as 0.5 and 0.6 (1), 0.7 (2), 0.8 to 0.9 (3), 0.10 to 0.16 (4), 0.17 (5), 0.18 to 0.19 (6), 0.20 to 0.21 (7), 0.22 to 0.25 (8) 0.26 to 0.31 (9), 0.32 to 0.33 (10), 0.34 (11), 0.35 (12), 0.36.1 (14), 0.37.0 to 0.37.4 (15), 0.37.5 to 0.38 (16) , 0.39 (17) and 0.40 to 0.41 (18) made them, updated at the start and after a restore."""
    hub.call(hub.a, "save", topic="db", content="DuckDB")
    shop = hub.memory("shop")
    hub.ui("add-person", name="anna", projects=["crawler"])
    hub.stop()
    con = sqlite3.connect(tmp_path / "t.db"); con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_2_overlaps DROP COLUMN kept_at; ALTER TABLE memory_2_overlaps DROP COLUMN shared; ALTER TABLE memory_2_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; ALTER TABLE memory_2_questions DROP COLUMN important; ALTER TABLE memory_2_questions DROP COLUMN said; ALTER TABLE memory_2_questions DROP COLUMN unclear; ALTER TABLE memory_2_questions DROP COLUMN times; ALTER TABLE memory_2_proposals DROP COLUMN important; ALTER TABLE tokens DROP COLUMN questions_by; ALTER TABLE tokens DROP COLUMN failed; ALTER TABLE memory_1_proposals DROP COLUMN dropped; ALTER TABLE memory_2_proposals DROP COLUMN dropped; DROP TABLE holds; ALTER TABLE github DROP COLUMN label; ALTER TABLE github DROP COLUMN label_problem; ALTER TABLE github DROP COLUMN blocked; DROP TABLE depends; PRAGMA user_version=20")
    kept = lambda n, who, topic: con.execute(f"INSERT INTO memory_{n}(topic,kind,content,reason,author,created_at) VALUES(?,'note','x','',?,'2026-12-01T00:00:00Z')", (topic, who))
    if version >= 12: kept(1, "laptop (claude-code), chosen by admin", "brought"); kept(2, "laptop (qwen)", "own"); con.execute("INSERT INTO memory_2_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at) VALUES('g','note','G','','','laptop (mistral-vibe)','','','2026-12-28T09:00:00Z')")
    con.executescript("""ALTER TABLE tokens DROP COLUMN imported; ALTER TABLE tokens ADD COLUMN imported_at TEXT; UPDATE tokens SET imported_at='2026-12-30T09:00:00Z';
        UPDATE memory_1 SET origin='{"from": "laptop (claude-code)", "file": "", "at": "2026-12-01T00:00:00Z"}' WHERE topic='brought'; PRAGMA user_version=19""")
    if version in (14, 15): con.execute("INSERT INTO memory_1_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at,state,source) VALUES('f','question','F?','','','desktop (qwen)','','','2026-12-29T09:00:00+00:00','dropped','TODO.md')")
    kept(1, "old-box (qwen), chosen by admin", "from-import")
    if version == 19: con.execute("""UPDATE memory_1 SET origin='{"from": "old-box (qwen)"}' WHERE topic='from-import'"""); con.execute("""INSERT INTO memory_1(topic,kind,content,reason,author,created_at,origin) VALUES('of-a-file','note','x','','admin (dashboard)','2026-12-02T00:00:00Z','{"from": "desktop (qwen)", "file": "TODO.md"}')"""); con.commit()
    if version < 19: con.executescript("".join(f"ALTER TABLE memory_{n}{x} DROP COLUMN {c};" for n in (1, 2) for x, c in (("", "origin"), ("_conflicts", "origin"), ("_questions", "origin"), ("_proposals", "decided_on"))) + "PRAGMA user_version=18")
    if version < 18: con.executescript("ALTER TABLE memory_1_questions DROP COLUMN area; ALTER TABLE memory_2_questions DROP COLUMN area; PRAGMA user_version=17")
    if version < 17: con.executescript("ALTER TABLE memories DROP COLUMN apart; PRAGMA user_version=16")
    if version < 16: con.executescript("ALTER TABLE tokens DROP COLUMN questions_at; PRAGMA user_version=15")
    if version < 15: con.executescript("ALTER TABLE tokens DROP COLUMN imported_at; ALTER TABLE memories ADD COLUMN agent_imported INTEGER NOT NULL DEFAULT 0; PRAGMA user_version=14")
    if version < 14: con.executescript("DROP TRIGGER access_ends; DROP TABLE earlier_tokens; ALTER TABLE memories DROP COLUMN agent_imported;" + "".join(f"ALTER TABLE memory_{n}_proposals DROP COLUMN {c};" for n in (1, 2) for c in ("state", "source")) + "PRAGMA user_version=12")
    if version < 14: con.executescript("".join(f"ALTER TABLE github DROP COLUMN {c};" for c in ("every", "every_more", "scanned_at", "seen")))
    if version < 12:
        con.executescript("DROP TABLE memory_1_proposals; DROP TABLE memory_2_proposals; PRAGMA user_version=11")
    if version < 11:
        con.executescript("ALTER TABLE tokens DROP COLUMN agents; PRAGMA user_version=10")
    if version < 10:
        con.executescript("DROP TABLE github;" + "".join(f"ALTER TABLE memory_{n}{x} DROP COLUMN issues;" for n in (1, 2) for x in ("", "_conflicts", "_questions")) + "PRAGMA user_version=9")
    if version < 9:
        con.executescript("ALTER TABLE computers DROP COLUMN key_hash; PRAGMA user_version=8")
    if version < 8:
        con.executescript("".join(f"DROP TABLE memory_{n}_questions; ALTER TABLE memory_{n}_conflicts DROP COLUMN question;" for n in (1, 2)) + "PRAGMA user_version=7")
    if version < 7:
        con.executescript("".join(f"DROP TABLE memory_{n}_claims; DROP TABLE memory_{n}_git;" for n in (1, 2)) + "PRAGMA user_version=6")
    if version < 6:
        con.executescript("DROP TABLE memory_1_overlaps; DROP TABLE memory_2_overlaps; PRAGMA user_version=5")
    if version < 5:
        con.executescript(NO_MODELS.format(1) + NO_MODELS.format(2) + "PRAGMA user_version=4")
    if version < 4:
        con.executescript(NO_AREAS.format(1) + NO_AREAS.format(2) + "PRAGMA user_version=3")
    if version < 3:
        con.executescript(OLD_TOKENS)
    if version == 1:
        con.executescript("ALTER TABLE tokens DROP COLUMN person_id; DROP TABLE people; DROP TABLE access; PRAGMA user_version=1")
    elif version == 2:                                                      # 0.7 let two people use one name in different projects
        con.execute("UPDATE tokens SET person_id=1 WHERE memory_id=1 AND label='laptop'"); con.commit()
    con.close()
    old = tmp_path / "old.db"
    old.write_bytes((tmp_path / "t.db").read_bytes())
    for update in (lambda: None, lambda: hub.cli("restore", old)):
        update(); hub.start()
        assert hub.call(hub.a, "get_context")["decisions"][0]["author"] == "laptop" and "decisions" in hub.call(shop, "get_context")
        assert hub.status("crawler", {"Authorization": f"Bearer {hub.b[1]}"}) == 406
        with sqlite3.connect(tmp_path / "t.db") as con: found = [(name, m, json.loads(i)) for name, m, i in con.execute("SELECT name, memory_id, imported FROM tokens JOIN computers c ON c.id=computer_id ORDER BY name, memory_id")]
        assert found == [("desktop", 1, {}), ("laptop", 1, {"claude": "2026-12-01T00:00:00Z"} if version >= 12 else {}), ("laptop", 2, {"vibe": "2026-12-28T09:00:00Z"} if version >= 12 else {})], found          # only what a trace of the agent is left of
        with sqlite3.connect(tmp_path / "t.db") as con: assert con.execute("SELECT name, questions_at FROM tokens JOIN computers c ON c.id=computer_id WHERE questions_at IS NOT NULL").fetchall() == ([("desktop", "2026-12-29T09:00:00+00:00")] if version in (14, 15) else [])
        assert hub.call(shop, "save", topic="x", content="y", area="a")["status"] in ("saved", "unchanged")
        assert hub.call(shop, "questions") == {"open": []} and hub.call(shop, "save", topic="x", content="z")["status"] == "conflict"
        assert hub.call(shop, "claim", title="New work")["status"] in ("claimed", "renewed")
        assert hub.call(shop, "propose", topic="p", content="q", kind="note")["status"] in ("proposed", "known")
        hub.sign_in(); assert hub.connect("ask", name="n", folder="f")["code"]
        assert "Found on old-box (qwen). Kept by admin, " in hub.html("opened", project="crawler", topic="from-import")[1]
        assert [(c["name"], c["person"], [p["project"] for p in c["projects"]]) for c in hub.ui("computers")["computers"]] == [
            ("desktop", None, ["crawler"])] + ([("laptop", None, ["crawler", "shop"])] if version != 2 else
            [("laptop", None, ["shop"]), ("laptop", "anna", ["crawler"])])
        hub.stop()
    hub.start()


class Computer:
    """One simulated computer: its own home folder, connector and clone. Agents work on it only through connect.py, as real ones do."""
    def __init__(self, hub, tmp, name, access, remote):
        self.home, self.repo = tmp / name, tmp / name / "code" / "crawler"
        self.home.mkdir(); self.script = self.home / "connect.py"
        self.script.write_bytes((HERE / "connect.py").read_bytes()); shutil.copytree(HERE / "agents", self.home / "agents")
        self.env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"HOME": str(self.home), "USERPROFILE": str(self.home)}
        subprocess.run(["git", "clone", "-q", remote, self.repo], check=True, capture_output=True)
        self.git("remote", "set-url", "origin", f"https://anna:s3cret@github.com/Acme/Crawler.git" if name == "laptop" else "git@github.com:acme/crawler.git")
        self.git("config", "url." + str(remote) + ".insteadOf", self.git("config", "--get", "remote.origin.url").strip())
        (self.repo / "MemorAIse.project.toml").write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "{access[0]}"\ntoken = "{access[1]}"\n')
    def git(self, *a, folder=None):
        r = subprocess.run(["git", "-C", folder or self.repo, "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, env=self.env)
        assert r.returncode == 0, r.stderr
        return r.stdout
    def commit(self, title, file="a.py", folder=None):
        (pathlib.Path(folder or self.repo) / file).open("a").write(title); self.git("add", "-A", folder=folder); self.git("commit", "-q", "-m", title, folder=folder)
    def hook(self, what, session="s", agent="claude", folder=None):
        r = subprocess.run([sys.executable, self.script, what, agent], cwd=folder or self.repo, env=self.env, input=json.dumps({"cwd": str(folder or self.repo), "session_id": session}), capture_output=True, text=True)
        assert r.returncode == 0 and "not reported" not in r.stderr, r.stderr
        return ((json.loads(r.stdout or "{}").get("hookSpecificOutput")) or {}).get("additionalContext", "")
    def start(self, client="claude-code", folder=None, **args):
        """The claim call of an agent, as a process that can run beside others."""
        lines = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": client, "version": "1"}}},
                 {"id": 2, "method": "tools/call", "params": {"name": args.pop("tool", "claim"), "arguments": args}}]
        p = subprocess.Popen([sys.executable, self.script], cwd=folder or self.repo, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p.stdin.write("".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in lines)); p.stdin.close()
        return p
    def end(self, p):
        reply = json.loads(p.stdout.read().splitlines()[-1]); p.wait()
        return {"error": reply["result"]["content"][0]["text"]} if reply["result"].get("isError") else json.loads(reply["result"]["content"][0]["text"])
    def call(self, **args): return self.end(self.start(**args))
    def claim(self, title, issue=None, **more): return self.call(title=title, **({"issue": issue} if issue else {}), **more)


@pytest.fixture
def two(hub, tmp_path):
    """A laptop and a desktop with clones of one repository."""
    remote, seed = tmp_path / "remote.git", tmp_path / "seed"
    for a in (["init", "-q", "--bare", "-b", "main", remote], ["clone", "-q", remote, seed], ["-C", seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "Start"],
              ["-C", seed, "push", "-q", "origin", "HEAD:main"]):
        subprocess.run(["git", *a], check=True, capture_output=True)
    return Computer(hub, tmp_path, "laptop", hub.a, remote), Computer(hub, tmp_path, "desktop", hub.b, remote)


def ongoing(hub): return {(i["issue"] or i["title"]): i for i in hub.ui("work", project="crawler")["ongoing"]}


def test_claims_between_computers(hub, two):
    """The same feature can't be started twice, and the second computer learns who has it."""
    laptop, desktop = two
    one = laptop.claim("Add login", 12)
    assert one["status"] == "claimed" and "others_are_building" not in one
    no = desktop.claim("Sign-in page", 12)
    assert no["status"] == "taken" and not no["claimed"] and no["by"][0]["claimed_by"] == "laptop (claude-code)" and no["by"][0]["folder"] == "~/code/crawler"
    assert desktop.claim("add LOGIN!")["status"] == "taken"                     # no number, but the same title
    assert laptop.claim("Add login", 12, client="qwen-code")["status"] == "taken"         # another agent on the same computer
    again = laptop.claim("Add login", 12, branch="12-login")
    assert again["status"] == "renewed" and again["id"] == one["id"] and ongoing(hub)[12]["claim"]["branch"] == "12-login"

    # without a number and with another title it can't be recognised, so the agent gets the list to compare
    other = desktop.claim("Rate limits")
    assert other["claimed"] and other["others_are_building"][0]["issue"] == 12 and "ask the user" in other["message"]
    assert desktop.claim("Rate limits", 20)["id"] == other["id"] and ongoing(hub)[20]["claim"]["computer"] == "desktop"       # the number came later

    # only the owner or a person releases, and then it is free
    assert "claim of laptop" in desktop.call(tool="release", id=one["id"], done=True)["error"]
    assert laptop.call(tool="release", id=one["id"], done=False)["status"] == "released" and laptop.call(tool="release", id=one["id"], done=False)["status"] == "already_ended"
    two_ = desktop.claim("Login", 12); assert two_["claimed"]
    assert hub.ui("release", project="crawler", id=two_["id"], done=True)["status"] == "released"
    ended = hub.ui("work", project="crawler")["finished"]
    assert [(e["how"], e["by"]) for e in ended] == [("done", "admin (dashboard)"), ("dropped", "laptop (claude-code)")]

    # the user can overrule it, and the history says so
    three = laptop.claim("Export", 30); assert desktop.claim("Export", 30, take_over=True)["claimed"]
    assert next(e for e in hub.ui("work", project="crawler")["finished"] if e["issue"] == 30)["how"] == "taken over" and three["id"]
    for bad in ({"title": " "}, {"title": "x", "issue": 0}, {"title": "!!"}, {"title": "x" * 201}): assert "error" in laptop.call(**bad)


def test_simultaneous_claims_leave_one_winner(hub, two):
    for issue in (1, 2, 3):
        started = [(c, c.start(title=f"Feature {n}", issue=issue, client=a)) for n, (c, a) in enumerate([(c, a) for c in two for a in ("claude-code", "qwen-code", "mistral-vibe")])]
        results = [c.end(p)["status"] for c, p in started]
        assert sorted(results) == ["claimed"] + ["taken"] * 5
    async def race():
        return await asyncio.gather(*(hub.acall(hub.a if n % 2 else hub.b, "claim", title=f"T{n}", issue=99) for n in range(20)))
    # without a connector all calls from one computer look like the same agent, so that one keeps its claim
    results = [r["status"] for r in asyncio.run(race())]
    assert results.count("claimed") == 1 and results.count("taken") == 10 and results.count("renewed") == 9


def test_claims_expire(hub, two, tmp_path):
    laptop, desktop = two
    one = laptop.claim("Add login", 12)
    def age(days):
        con = sqlite3.connect(tmp_path / "t.db"); con.execute("UPDATE memory_1_claims SET active_at=strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now', ?)", (f"-{days} days",)); con.commit(); con.close()
    age(2.9); assert desktop.claim("Login", 12)["status"] == "taken"
    age(3.1); assert ongoing(hub)[12]["claim"]["expired"]
    laptop.hook("stop"); assert not ongoing(hub)[12]["claim"]["expired"]         # a session in its folder renews it
    age(3.1); assert desktop.claim("Login", 12)["claimed"]
    assert hub.ui("work", project="crawler")["finished"][0]["how"] == "expired" and laptop.claim("Add login", 12)["status"] == "taken"


def test_git_reports(hub, two):
    """Branches of both computers, also unpushed ones, become one list, without any code or password in it."""
    laptop, desktop = two
    laptop.hook("start"); desktop.hook("start")
    assert ongoing(hub) == {} and [c["name"] for c in hub.ui("work", project="crawler")["computers"] if c["reported_at"]] == ["desktop", "laptop"]
    laptop.git("switch", "-q", "-c", "12-login"); laptop.commit("Add the form\n\nSECRETBODY"); (laptop.repo / "new.py").write_text("SECRETCODE")
    laptop.hook("stop"); b = ongoing(hub)[12]["branches"][0]
    assert (b["computer"], b["name"], b["ahead"], b["changed"], b["pushed"], b["title"], b["folder"]) == ("laptop", "12-login", 1, 1, False, "Add the form", "~/code/crawler")

    # nobody claimed it and nothing was pushed, and still the other computer is stopped
    no = desktop.claim("Login", 12)
    assert no["status"] == "started_elsewhere" and "laptop: branch 12-login" in no["found"][0]
    assert "#12 Add the form: nobody claimed it. laptop: branch 12-login, 1 commit, 1 uncommitted file, not pushed" in desktop.hook("start")
    assert laptop.claim("Login", 12)["claimed"]                                  # its own branch is no obstacle
    laptop.hook("stop"); assert ongoing(hub)[12]["claim"]["branch"] == "12-login"

    # the same issue on two computers under two branch names is shown as such; a number in a commit counts too
    tree = desktop.home / "tree"; desktop.git("worktree", "add", "-q", "-b", "sign-in", tree); desktop.commit("Sign-in page for #12, see other/repo#77", folder=tree)
    desktop.hook("stop"); i = ongoing(hub)[12]
    assert i["twice"] and {(b["computer"], b["name"]) for b in i["branches"]} == {("laptop", "12-login"), ("desktop", "sign-in")} and 77 not in ongoing(hub)
    assert [b["folder"] for b in i["branches"] if b["computer"] == "desktop"] == ["~/tree"]
    # the same branch on both is one piece of work
    desktop.git("worktree", "remove", "--force", tree); desktop.git("branch", "-D", "sign-in"); laptop.git("push", "-q", "-u", "origin", "12-login")
    desktop.git("fetch", "-q"); desktop.git("switch", "-q", "12-login"); laptop.hook("stop"); desktop.hook("stop"); i = ongoing(hub)[12]
    assert not i["twice"] and len(i["branches"]) == 2 and all(b["pushed"] for b in i["branches"])
    desktop.git("switch", "-q", "main"); desktop.git("branch", "-D", "12-login")

    # merged with a commit that names the issue: the claim ends by itself, and a second computer is told
    laptop.git("add", "-A"); laptop.git("commit", "-q", "-m", "Finish"); laptop.git("switch", "-q", "main"); laptop.git("merge", "-q", "--no-ff", "-m", "Login\n\nFixes #12", "12-login"); laptop.git("push", "-q", "origin", "main")
    laptop.hook("stop"); w = hub.ui("work", project="crawler")
    assert w["ongoing"] == []                                                    # also the desktop's copy, which hasn't fetched the merge
    desktop.hook("stop"); w = hub.ui("work", project="crawler"); assert w["ongoing"] == [] and w["finished"][0]["issue"] == 12 and "its fix was merged" in w["finished"][0]["by"]
    assert desktop.claim("Login", 12)["status"] == "already_fixed" and desktop.claim("Login again", 12, take_over=True)["claimed"]

    assert w["github"] == ["acme/crawler"]
    text = b"".join(f.read_bytes() for f in hub.config.parent.glob("t.db*"))
    assert b"acme/crawler" in text and not any(x in text for x in (b"SECRETBODY", b"SECRETCODE", b"s3cret"))


def test_branch_names_and_states(hub, two):
    laptop, _ = two; laptop.hook("start")
    import connect
    for name, issues in {"12-login": [12], "fix/12": [12], "feature/issue-12-login": [12], "gh-12": [12], "anna/#12": [12], "2026-12-29-notes": [], "v2-1": [], "login": [], "release-3": [], "python3-port": []}.items():
        assert [int(a or b) for a, b in connect.IN_BRANCH.findall(name)] == issues, name
    laptop.git("branch", "5-later"); laptop.git("switch", "-q", "-c", "6-now"); laptop.hook("stop")
    assert list(ongoing(hub)) == [6]                                             # a branch without commits counts once somebody has it open
    laptop.git("switch", "-q", "main"); laptop.commit("Straight on main, for #7"); laptop.hook("stop")
    assert [(b["name"], b["ahead"]) for b in ongoing(hub)[7]["branches"]] == [("main", 1)]
    # squash-merged and deleted on GitHub: the remote branch is gone
    laptop.git("push", "-q", "origin", "main"); laptop.git("switch", "-q", "-c", "8-gone"); laptop.commit("x"); laptop.git("push", "-q", "-u", "origin", "8-gone")
    c = laptop.claim("Gone", 8, branch="8-gone"); laptop.git("push", "-q", "origin", ":8-gone"); laptop.git("fetch", "-q", "--prune"); laptop.hook("stop")
    assert 8 not in ongoing(hub) and "deleted on the remote" in hub.ui("work", project="crawler")["finished"][0]["by"] and c["claimed"]
    # another repository of the same project has its own numbers
    laptop.claim("Here", 40); laptop.git("remote", "set-url", "origin", "git@github.com:acme/website.git"); assert laptop.claim("There", 40)["status"] == "claimed"


def test_open_sessions_hear_of_claims(hub, two):
    laptop, desktop = two
    assert "claim" in desktop.hook("start"); desktop.hook("message")
    one = laptop.claim("Add login", 12); text = desktop.hook("message")
    assert "Others have just started" in text and "#12 Add login: laptop (claude-code)" in text and desktop.hook("message") == "" and laptop.hook("start") and laptop.hook("message") == ""
    desktop.claim("Mine", 13); assert desktop.hook("message") == "" and f"claim id {one['id']}" in desktop.hook("start")
    work = hub.call(hub.b, "get_context")["work"]; assert {w["issue"] for w in work} == {12, 13}


class Chat:
    """One session of an agent, which hears and says what a real one would, through the hooks."""
    def __init__(self, computer, agent="claude", session="s"): self.c, self.agent, self.session = computer, agent, session
    def hook(self, what, **given):
        r = subprocess.run([sys.executable, self.c.script, what, self.agent], cwd=self.c.repo, env=self.c.env, input=json.dumps({"cwd": str(self.c.repo), "session_id": self.session, **given}), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        out = json.loads(r.stdout or "{}")
        return out.get("reason") or next(iter((out.get("hookSpecificOutput") or out.get("hook_specific_output") or {"": ""}).values() if self.agent == "vibe" else [(out.get("hookSpecificOutput") or {}).get("additionalContext", "")]), "")
    def says(self, text, **more): return self.hook("stop", **{"response_text" if self.agent == "vibe" else "last_assistant_message": text}, **more)
    def hears(self): return self.hook("message")
    def starts(self): return self.hook("start")
    def works(self, later=True, **given):
        """A tool of the agent ended, half a minute after the last look or right away"""
        for f in (pathlib.Path(self.c.script).parent / "state").glob(self.session + ".looked") if later else (): os.utime(f, (time.time() - 40,) * 2)
        return self.hook("work", **given)


def test_open_questions(hub, two):
    """Asked on one computer, seen and answered on another. The tools can't create one."""
    laptop, desktop = two
    def waiting(): return hub.call(hub.b, "questions")["open"]
    chat = Chat(laptop); chat.starts()
    assert chat.says("Done.\n\n**Open question [Data Base]:** DuckDB or Postgres? I recommend DuckDB, and assume it until then.\n") == ""
    (q,) = waiting()
    assert (q["topic"], q["question"], q["author"]) == ("data-base", "DuckDB or Postgres? I recommend DuckDB, and assume it until then.", "laptop (claude)")
    assert hub.call(hub.a, "get_context")["questions"] == [q]
    # the other computer starts with it; the one that asked is reminded at the next message, once
    other = Chat(desktop, "vibe"); text = other.starts()
    assert "Open questions, which the user hasn't answered yet" in text and f"[question {q['id']}] data-base: DuckDB or Postgres?" in text
    text = chat.hears(); assert f"[question {q['id']}]" in text and "call answer with its id" in text and chat.hears() == ""
    # no tool creates one
    async def tools():
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {hub.a[1]}"}) as h:
            async with Client(streamable_http_client(f"http://127.0.0.1:{hub.port}/mcp/crawler", http_client=h)) as c: return {t.name for t in (await c.list_tools()).tools}
    assert asyncio.run(tools()) == {"get_context", "read", "append", "save", "search", "history", "retire", "claim", "release", "hold", "suggest_order", "questions", "answer", "propose", "import_memories", "import_questions"}
    # asked again in other words: still one question, and the earlier words stay
    other.says("Open question [data-base]: Which database?")
    (again,) = waiting(); assert again["id"] == q["id"] and again["question"] == "Which database?" and again["author"] == "desktop (vibe)"
    hub.sign_in(); assert [e["question"] for e in hub.ui("questions", project="crawler")["open"][0]["earlier"]] == [q["question"]]
    assert hub.ui("open", project="crawler")["questions"] == 1 and hub.ui("projects")["projects"][0]["questions"] == 1
    # the answer is the current decision, everybody hears it, and the question is closed
    done = desktop.call(tool="answer", id=q["id"], answer="Use DuckDB", reason="no server")
    assert done["status"] == "answered" and waiting() == [] and "The answer: Use DuckDB (Why: no server)" in chat.hears()
    (d,) = hub.call(hub.a, "get_context")["decisions"]; assert d["id"] == done["id"] and "questions" not in hub.call(hub.a, "get_context")
    (closed,) = hub.call(hub.a, "questions", closed=True)["closed"]
    assert closed["answer"] == {"id": done["id"], "content": "Use DuckDB", "status": "current"} and closed["closed_by"].startswith("desktop")
    chat.says("As I asked:\nOpen question [data-base]: Which database?"); assert waiting() == []          # its own words again don't open it again
    assert "no question 99" in hub.call(hub.a, "answer", id=99, answer="x")["error"]


@pytest.mark.parametrize("agent", ["claude", "qwen", "vibe"])
def test_answers_while_working(hub, two, agent):
    """The session that asked goes on with an assumption, and hears the answer before it is done. Everything else that changed too."""
    laptop, _ = two; hub.sign_in(); chat = Chat(laptop, agent); colleague = Chat(laptop, agent, "colleague")
    def ask(topic, words="What about"): assert chat.says(f"Open question [{topic}]: {words} {topic}?") == ""; return next(q["id"] for q in hub.call(hub.b, "questions")["open"] if q["topic"] == topic)
    def answer(id, text, **more): r = hub.ui("answer", project="crawler", id=id, answer=text, **more); assert r["status"] == "answered", r; return r["id"]
    settled = "A question that you asked the user is settled"
    chat.starts(); assert chat.works() == ""                                # no message yet
    a = ask("db"); chat.hears(); colleague.starts(); colleague.hears()
    assert chat.works() == ""                                               # nothing changed, nothing said
    chat.works(); d = answer(a, "Postgres", area="storage"); assert hub.call(hub.a, "read", topic="db")["entry"]["area"] == "storage"
    assert chat.works(later=False) == "" and chat.works(agent_id="sub") == "" and chat.works(parent_session_id="p") == ""      # too soon, and subagents
    text = chat.works(); assert settled in text and f"What about db?\n  The answer: Postgres By" in text and f"decision {d}." in text and text.count("Postgres") == 1 and "check now what you did" in text
    assert chat.works() == "" and chat.says("Done.") == "" and chat.hears() == ""       # once
    text = colleague.works(); assert "db" in text and "Postgres" in text and settled not in text and "put right what you did already" in text      # it didn't ask
    # a tool that ends at the end of the turn, or none at all: before it finishes
    b = ask("port"); chat.hears(); hub.call(hub.b, "save", topic="other", content="Other news"); answer(b, "7400")
    text = chat.says("Done."); assert settled in text and "The answer: 7400" in text and "Other news" not in text
    assert chat.says("Checked.", stop_hook_active=True) == ""; text = chat.hears(); assert "Other news" in text and "7400" not in text
    # dropped, and an answer that only confirms the decision
    c = ask("name"); chat.hears(); hub.ui("drop-question", project="crawler", id=c, reason="Not needed"); assert "The user dropped it: Not needed" in chat.works()
    c = ask("db", "Still the same"); chat.hears(); assert hub.call(hub.b, "answer", id=c, answer="Postgres")["status"] == "answered"; assert "The answer: Postgres" in chat.works()
    # its own answer is no news; nor is anything when the server is away
    c = ask("own"); chat.hears(); hub.call(hub.a, "questions"); r = laptop.call(tool="answer", client={"claude": "claude-code", "qwen": "qwen-code", "vibe": "mistral-vibe"}[agent], id=c, answer="Mine"); assert r["status"] == "answered", r
    assert chat.works() == "" and chat.says("Saved.") == "" and chat.hears() == ""
    c = ask("away"); chat.hears(); answer(c, "Later"); hub.stop(); assert chat.works() == "" == chat.says("Done.") == chat.works(); hub.start(); hub.sign_in()
    for f in (pathlib.Path(laptop.script).parent / "state").glob("*.down"): f.unlink()
    assert "The answer: Later" in chat.works()
    # several tools that end at once: one of them looks
    c = ask("many"); chat.hears(); answer(c, "Once")
    for f in (pathlib.Path(laptop.script).parent / "state").glob("s.looked"): os.utime(f, (time.time() - 40,) * 2)
    with concurrent.futures.ThreadPoolExecutor(8) as pool: said = list(pool.map(lambda _: chat.works(later=False), range(8)))
    assert sum("The answer: Once" in s for s in said) == 1 and sum(map(bool, said)) == 1
    page = hub.html("answer", project="crawler", id=ask("window"))[1]; assert 'name="reason"' not in page and "saved in Agent Memory, as the decision on" in page and 'name="area"' in page


def test_options_of_a_question(hub, two):
    """The first question is one that an agent asked"""
    from dashboard.pages import options
    real = "should I correct the two spelling mistakes before it goes live? Options: (a) correct them first, then put it live, (b) put it live now and correct them later. I recommend (a), because the two mistakes are on the first page and take a minute; until you answer I assume it waits."
    asked = "should I correct the two spelling mistakes before it goes live?"
    assert options(real) == (asked, [("a", "Correct them first, then put it live", True), ("b", "Put it live now and correct them later", False)],
        "I recommend (a), because the two mistakes are on the first page and take a minute; until you answer I assume it waits.")
    short = lambda q: [(t, best) for _, t, best in options(q)[1]]
    assert short("Which log? (1) one file; (2) one per day, e.g. in logs/ (max. 5 MB); or (3) none. My preference is open.") == [("One file", False), ("One per day, e.g. in logs/ (max. 5 MB)", False), ("None", False)]
    assert short("Which?\n- (a) DuckDB\n- (b) Postgres\nI recommend option (b)") == [("DuckDB", False), ("Postgres", True)]
    assert short("Quale? Opzioni: a) un file, b) due file. Consiglio (b), perché è più chiaro.") == [("Un file", False), ("Due file", True)]
    assert short("Which? (a) this or (b) that. I don't recommend (a).") == [("This", False), ("That", False)]
    for plain in ("DuckDB or Postgres? I recommend DuckDB.", "Shall I pick (a) or (b)?", "Does f(a) (see part b) hold?", "Do (b) x, (c) y?", "Only (a) this?", ""): assert options(plain) == (plain, [], "")
    hub.sign_in(); chat = Chat(two[0]); chat.starts(); chat.says(f"Open question [faults]: {real}"); chat.says("Open question [db]: DuckDB or Postgres? I recommend DuckDB.")
    hub.ui("open-again", project="crawler", id=hub.call(hub.a, "questions", closed=True)["closed"][0]["id"])        # it is about a step of the work, so it was closed at once
    ids = {q["topic"]: q["id"] for q in hub.call(hub.a, "questions")["open"]}; page = lambda t: hub.html("answer", project="crawler", id=ids[t])[1]
    assert page("faults").count("data-fill=") == 2 and page("faults").count(">Recommended<") == 1 and 'data-fill="Put it live now and correct them later."' in page("faults") and "until you answer I assume it waits" in page("faults")
    assert "data-fill" not in page("db") and "DuckDB or Postgres? I recommend DuckDB." in page("db")


STEPS = """should I correct the two spelling mistakes before it goes live? Options: (a) correct them first, then put it live, (b) put it live now and correct them later. I recommend (a)
Shall I merge PR 121 now, or wait for the second review?
Do you want me to run the full test suite before I commit?
Should I push this branch and open a pull request?
Can I delete the old worktree now that the branch is merged?
The build passes. Shall I deploy it to the test server, (a) now or (b) after the backup? I recommend (b).
Which of the four open review comments should I take first? I recommend the one about the login.
Should I continue with issue #14 next, or finish the docs first?
One test still fails on the last run. Should I look into it now or leave it for a later PR?
Do you want me to rebase onto main before merging?
The migration ran on your laptop. Should I run it on the desktop too?
Is it okay to restart the server now? Two sessions are still open.
Should I split this PR in two before the review? I recommend yes, because it has 900 lines.
Shall I revert the last commit and try the other fix?
The three warnings are harmless. Do I silence them in this PR or leave them?
Ready to release 2.4? The changelog is written and all checks are green.
I found a typo in the README while working on this. Should I correct it in the same commit?
Should I wait for the CI before I start on the second part?
Do we go live tonight or tomorrow morning?
Should I also update the screenshots now, or do you do it?
Want me to close issue #88, since the fix is merged?
Shall I squash these 14 commits before I push?
The branch has a conflict in app.js. Should I take your version or mine?
Do I start with the server part or with the dashboard?
Should I test the drag on a real phone before we merge, or is the emulator enough this time?
Devo correggere i due errori prima di pubblicare? Consiglio di sì.
Vuoi che faccia il merge adesso?
Should I remove the debug logging that I added for this bug?
The review found two naming nits. Fix them now, or skip?
Should I install the missing dependency on this machine?""".split("\n")
LASTING = """DuckDB or Postgres for the crawl results? I recommend DuckDB, because no server is needed.
Should the crawler follow links in rel=nofollow? (a) yes, but mark them, (b) no. I recommend (a).
Do we still support Python 3.9? I recommend to drop it.
Skip pages behind a login, or store the client's credentials? I recommend skipping them.
The client wants fresher prices. Should we go to four requests a second on their own site?
Parquet or CSV for the monthly export? I recommend Parquet, because it keeps the column types.
Should I store the timestamps in UTC or in local time? I recommend UTC.
How long do we keep raw HTML? (a) 30 days, (b) until the next crawl. I recommend (a).
Must every release have a migration test? I recommend yes.
Should title differences between the two crawlers count as a fault, or only be listed?
Which licence do we publish it under?
Should I use the system's Chrome or ship our own?
Do we merge pull requests with squash or with a merge commit?
Should error pages with status 200 be counted as soft 404?
Should we fix security findings before every release, even if they are low?
Tabs or bottom bar for the phone menu? I recommend the bottom bar.
Should the import run at night only? (a) yes, from 2 to 5, (b) any time. I recommend (a).
What happens to a user's data when they delete the account?
Should I put the settings in TOML or in the database? I recommend TOML.
Do we test on Windows before a release, or only on Linux?
Should deleted projects be recoverable, and for how long?
Is the public API allowed to break between minor versions?
May agents delete branches by themselves once they are merged?
Quale database usiamo per lo storico? Consiglio SQLite.
Should the check for duplicates run at import or when somebody opens the page?
Which browsers do we support, and from which version?
Should I write the parser by hand or use tree-sitter? I recommend tree-sitter.
Who may merge to main: only you, or also the agents after a green check?
Should a failed crawl restart by itself, and how often?
Do we show prices with or without VAT?
Should I update the settings file in place or write a new one?
Should I delete the rows or only mark them as deleted?
Should I remove the tables of a project at once or after 30 days?
Should I close the connection after a request or keep it open?
Should I split the parser into two modules?
Should I rename the column to started_at?
Should I test the parser with real pages or with small made-up files?
Should I run the crawler as a service or from cron?
Can I delete old log files automatically after a week?
Should I check the robots.txt again when a crawl resumes?
Shall I push updates to the browser or let it ask?
Should I commit the generated files to the repository?
Should I merge duplicates by address or by content?
Should I start with one worker process or one for each core?
Do I continue the crawl when a page fails, or stop it?
Should I fix the port at 7400 or choose a free one?
Should the server wait for the model or answer without it?
Should I restart a crawl from the beginning after a crash?
Shall I review texts with the small model before they are shown?
Should I squash the history of old entries to save space?
Do we release the plug-in with the server or by itself?
Should tests run in this pull request template by default?""".split("\n")


def test_questions_about_a_step(hub, two):
    """What is over with the work at hand doesn't stay open: not when it arrives, not after an answer in the chat, and old ones go in one step after a look"""
    from connect import only_for_now
    assert [q for q in LASTING if only_for_now(q)] == [] and sum(map(only_for_now, STEPS)) >= len(STEPS) - 3
    hub.sign_in(); chat = Chat(two[0]); chat.starts(); waiting = lambda: [q["topic"] for q in hub.call(hub.a, "questions")["open"]]
    closed = lambda: {q["topic"]: q for q in hub.ui("questions", project="crawler")["closed"]}; page = lambda name, **v: hub.html(name, project="crawler", **v)[1]
    # it arrives, and is closed at once. The agent isn't reminded of it. An open question on the topic stays as it is
    chat.says("Open question [faults]: Should I correct the two spelling mistakes before it goes live?"); chat.says("Open question [database]: DuckDB or Postgres?"); chat.says("Open question [database]: Should I merge this PR now?")
    assert waiting() == ["database"] and hub.call(hub.a, "questions")["open"][0]["question"] == "DuckDB or Postgres?" and "only about a step" in closed()["faults"]["dropped"] and "faults" not in chat.hears()
    # no reminder for such a question either
    assert "check: your answer ends" not in chat.says("All done.\n\nShould I merge this PR now?") and "check: your answer ends" in Chat(two[0], session="r").says("I looked. Which database do we use?")
    # opened again by a person, and closed by an answer that is no decision
    id = closed()["faults"]["id"]; assert "Open again" in page("answer", id=id); hub.ui("open-again", project="crawler", id=id); assert waiting() == ["faults", "database"]
    assert "can be opened again" in hub.ui("open-again", project="crawler", id=id)["error"]
    r = hub.call(hub.a, "answer", id=id, answer="Yes, fix them", for_now=True); assert r["status"] == "closed" and not r["saved"] and waiting() == ["database"]
    assert "Yes, fix them" in closed()["faults"]["dropped"] and hub.call(hub.a, "get_context").get("decisions", []) == [] and hub.call(hub.a, "answer", id=id, answer="x", for_now=True)["status"] == "closed"
    # old ones, from before this version: together on the page, those about a step ticked
    old = "Shall I merge PR 121 now?", "Do you want me to run the full test suite before I commit?"
    for n, q in enumerate(old): chat.says(f"Open question [old-{n}]: Which {n}?")
    con = sqlite3.connect(hub.tmp / "MemorAIse.db" if hasattr(hub, "tmp") else next(two[0].home.parent.rglob("*.db")), timeout=9)
    with con: [con.execute("UPDATE memory_1_questions SET question=? WHERE topic=?", (q, f"old-{n}")) for n, q in enumerate(old)]
    assert parts_of(hub.html("page", path="crawler", tab="questions")[1]) == {"Agents' questions": 1, "Probably over": 2, "Closed": 1}; now = hub.html("page", path="crawler", tab="questions&passing")[1]
    assert now.count('name="ids"') == 2 == len(re.findall(r'<input[^>]*name="ids"[^>]* checked', now)) and ">database<" not in now
    ids = [q["id"] for q in hub.ui("questions", project="crawler")["open"] if q.get("passing")]; assert "Drop 2 questions" in page("drop-passing", ids=ids)
    hub.ui("mark-important", project="crawler", of="question", id=ids[0], important=True); assert [q["id"] for q in hub.ui("questions", project="crawler")["open"] if q.get("passing")] == ids[1:]
    assert hub.ui("drop-passing", project="crawler", ids=ids)["dropped"] == 2 and waiting() == ["database"] and "error" in hub.ui("drop-passing", project="crawler", ids=[])


def test_a_repeated_question_is_counted(hub, two):
    """Asked again it stays one question with the times, also if the agent recommends or assumes something in other words, and what older versions kept twice is put together at the start"""
    from server import what_it_asks
    asks = "When two bakers share an oven and one cake needs longer, what should they do? (a) Leave it in and wait with the bread, (b) Take it out and log the lost cake."
    first, second = f"{asks} I recommend (a), and until you answer I assume (a) but won't merge it.", f"{asks} I recommend (a), and until you answer I assume (a), but nothing gets merged."
    assert what_it_asks(first) == what_it_asks(second) == asks and what_it_asks("I recommend DuckDB.") == "I recommend DuckDB."
    for other in (asks.replace("two", "three"), asks.replace("log", "count"), f"{asks} This is only for clients in Italy. I recommend (a)."): assert what_it_asks(other) != asks
    chat = Chat(two[0]); other = Chat(two[1], "vibe"); hub.sign_in(); page = lambda: hub.html("page", path="crawler", tab="questions")[1]
    open_ = lambda: hub.ui("questions", project="crawler")["open"]
    chat.says(f"Open question [shared-oven]: {first}"); assert open_()[0]["times"] == [] and "Asked " not in page()
    chat.says(f"Open question [shared-oven]: {second}"); other.says(f"Open question [shared-oven]: {first}")
    (q,) = open_(); assert len(q["times"]) == 2 and q["earlier"] == [] and q["question"] == first and q["author"] == "desktop (vibe)" and "Asked 3 times" in page()
    other.says(f"Open question [slow-cake]: {second}"); (q,) = open_(); assert q["topic"] == "shared-oven" and len(q["times"]) == 3         # under another name too
    chat.says("Open question [shared-oven]: Should the bread wait for a cake?"); (q,) = open_(); assert q["times"] == [] and len(q["earlier"][0]["times"]) == 3 and "Asked 4 times" in page()
    other.says(f"Open question [shared-oven]: {first}"); (q,) = open_(); assert len(q["times"]) == 4 and [e["question"] for e in q["earlier"]] == ["Should the bread wait for a cake?"]
    for topic in ("one", "two"): chat.says(f"Open question [{topic}]: Should that be kept?")
    assert len(open_()) == 3                    # it can mean something else there
    # as 0.70.0 left it: both wordings below a third one, and the same question on another topic
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db"); day = "2027-01-01T06:4{}:00+00:00".format
    old = [{"question": x, "author": "laptop (claude)", "at": day(n)} for n, x in ((1, first), (3, second), (5, "Which one?"))]
    con.execute("UPDATE memory_1_questions SET earlier=?, question='Should the bread wait for a cake?' WHERE topic='shared-oven'", (json.dumps(old),))
    con.execute("UPDATE memory_1_questions SET question=? WHERE topic='one'", (first,)); con.execute("UPDATE memory_1_questions SET question=? WHERE topic='two'", (second,)); con.commit()
    con.executescript("ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_2_overlaps DROP COLUMN kept_at; ALTER TABLE memory_2_overlaps DROP COLUMN shared; ALTER TABLE memory_2_overlaps DROP COLUMN score; ALTER TABLE memory_2_questions DROP COLUMN times; PRAGMA user_version=32" if con.execute("SELECT count(*) FROM memories").fetchone()[0] > 1 else "ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; PRAGMA user_version=32"); con.close()
    hub.start(); hub.sign_in(); a, b = open_()
    assert [(e["question"], e.get("times")) for e in a["earlier"]] == [(second, [day(1)]), ("Which one?", None)] and "Asked 2 times" in page()
    assert b["topic"] == "one" and len(b["times"]) == 1 and hub.ui("questions", project="crawler")["closed"][0]["dropped"] == "the same question is open on one"


def test_questions_bring_their_context(hub, two):
    """A question that only its session can understand is asked again, can be sent back to the agents, and never becomes a decision that says nothing"""
    from html import unescape
    from connect import no_context, says_nothing
    lost = "Should I sort that list by date? (a) Yes, (b) Leave it as it is. I recommend (a), because people look for the newest ones; I assume no change until you answer."
    clear = "The crawl report lists redirects by address in redirects.csv, and people look for the newest ones. Which order? (a) Sort the redirects in the crawl report by date, newest first, (b) Keep the redirects in the crawl report sorted by address. I recommend (a)."
    for q in (lost, "Should I rename it?", "Do we keep them in the database?", "Should those pages be skipped?", "How should that be stored?", "Dobbiamo tenere questa regola?", "Lo dividiamo in due?"): assert no_context(q), q
    for q in (clear, "Should the crawler skip sites that the client owns?", "Should the API return 404 for a project that users can't see?", "Is this project meant for clients only?", "Do we want that every user can export?", "Does a page that redirects count as broken?"): assert not no_context(q), q
    assert sum(map(no_context, LASTING)) <= 1 and all(map(says_nothing, ("Yes", "no.", "(a)", "Option b", "Sì", "OK", "Leave it as it is"))) and not any(map(says_nothing, ("DuckDB", "No logs", "90 days", "Both engines")))
    hub.sign_in(); chat = Chat(two[0]); chat.starts(); ui = lambda name, **v: hub.ui(name, project="crawler", **v); page = lambda: unescape(hub.html("page", path="crawler", tab="questions")[1])
    one = lambda: ui("questions")["open"][0]; window = lambda: unescape(hub.html("answer", project="crawler", id=one()["id"])[1])
    # the agent is asked once to write it again, and what it wrote with it is kept, with the names that stood between backticks
    heard = chat.says(f"I looked at `report.py`. The list `redirects.csv` is sorted by address.\n\nOpen question [redirect-order]: {lost}")
    assert "can't be answered by somebody who hasn't seen this session: it doesn't say what it is about, and its options aren't decisions yet" in heard and "[redirect-order]" in heard and "redirects.csv is sorted by address" in one()["said"] and "Open question" not in one()["said"]
    assert "hasn't seen this session" not in chat.says(f"Open question [redirect-order]: {lost}") and "hasn't seen" not in Chat(two[0], session="c").says("Open question [db]: Which database holds the crawls? (a) Keep the crawls in DuckDB, (b) Keep the crawls in Postgres")
    hub.ui("drop-question", project="crawler", id=next(q["id"] for q in ui("questions")["open"] if q["topic"] == "db"), reason="x")
    # such a question on the page: no button fills in Yes, and Yes isn't saved, from nobody
    w = window(); assert "doesn't say what it is about" in w and "Ask an agent to explain it" in w and "data-fill" not in w and "is sorted by address" in w and "doesn't say what it is about" in page()
    assert "says nothing" in ui("answer", id=one()["id"], answer="Yes.")["error"] and "says nothing" in hub.call(hub.a, "answer", id=one()["id"], answer="Yes")["error"] and one()["topic"] == "redirect-order"
    # sent back: the next agent hears it once, looks it up and asks again. Then it can be answered
    assert "don't say what they are about" not in chat.hears(); assert ui("explain-question", id=one()["id"]) == {} and "An agent was asked to look it up" in window() and "Ask an agent to explain it" not in window()
    other = Chat(two[1]); start = other.starts(); assert "don't say what they are about" in start and "redirect-order" in start and "don't say what they are about" not in other.hears()
    assert "don't say what they are about" in chat.hears() and hub.call(hub.a, "questions")["open"][0]["needs_context"]
    assert "hasn't seen" not in other.says(f"Found it.\n\nOpen question [redirect-order]: {clear}"); q = one()
    assert not q["unclear"] and not q["no_context"] and q["earlier"][0]["question"] == lost and "needs_context" not in hub.call(hub.a, "questions")["open"][0] and "doesn't say what it is about" not in page()
    w = window(); text = "Sort the redirects in the crawl report by date, newest first."; assert f'data-fill="{text}"' in w and "as the decision on <b>redirect-order</b>" in w and "Save the decision" in w
    sent = {"id": q["id"], "answer": text}; done = ui("answer", **sent); assert done["status"] == "answered" and hub.call(hub.a, "read", topic="redirect-order")["entry"]["content"] == text
    told = hub.html("page", path="crawler", tab="questions", after={"action": "answer", "sent": sent, "answer": done})[1]; assert "Saved as the decision on" in told and ">redirect-order</button>" in told and text in chat.hears()
    # options that are only words: without the text model the word is filled in, and the page says what to add
    chat.says("Open question [store]: Which database holds the crawl results? (a) DuckDB, (b) Postgres"); w = window(); assert 'data-fill="DuckDB."' in w and "Then add what it is about" in w and "data-draft=" not in w
    assert "error" in ui("explain-question", id=q["id"])


def test_duplicates_are_kept(tmp_path):
    """The list is made when somebody asks, and stays as it is, also after a restart. The next search needs the model only for new texts. What changed in the meantime can't be settled with the old text."""
    h = Hub(tmp_path, vectors=True); h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"')); asked = []; import io
    class Counts(FakeSubjects):
        axes = (*FakeSubjects.axes, *((f"rule{n} ",) for n in range(5)))
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])); asked.append(json.loads(body)["input"]); self.rfile = io.BytesIO(body); super().do_POST()
    ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), Counts); threading.Thread(target=ep.serve_forever, daemon=True).start()
    try:
        h.start(); h.sign_in(); a, b = h.memory("crawler"), h.file("crawler", "desktop"); ui = lambda x, **k: h.ui(x, project="crawler", **k); page = lambda tab="doubles", **k: h.html("page", path="crawler", tab=tab, **k)[1]
        send = lambda who, topic, text: h.call(who, "propose", topic=topic, content=text, kind="decision")["status"]; groups = lambda: {g["topics"][0]: g for g in ui("doubles")["groups"]}; key = lambda g: "-".join(map(str, g["ids"]))
        for who, last in ((a, ""), (b, " today")):
            for topic, text in (("database", "The crawled data is kept in DuckDB"), ("robots", "We always obey the robots file"), ("speed", "Be fast"), ("render", "Render once"), ("port", "The port is 7400"), ("retries", "A page is tried twice"), *((f"rule-{n}", f"Rule{n} holds for all crawls") for n in range(5))): assert send(who, topic, text + last) == "proposed"
        # nothing is compared before somebody asks, and no page does it
        asked.clear(); assert ui("doubles") == {"groups": [], "compared": True, "made_at": None, "since": 22} and "Nobody has looked for duplicates" in page() and "search-doubles" in page("questions") and "Look for duplicates" in h.html("same_ones", project="crawler", ids=[1])[1] and not asked
        with concurrent.futures.ThreadPoolExecutor(3) as pool: assert {r["groups"] for r in pool.map(lambda _: ui("search-doubles"), range(3))} == {11}
        texts = [x for x in asked if x != "ping"]; assert texts and len(texts) == len(set(texts)); made = ui("doubles")["made_at"]; first = groups()
        # read as often as you like, after a restart too, and new items don't move it
        h.stop(); h.start(); h.sign_in(); asked.clear(); assert groups() == first and ui("doubles")["made_at"] == made and "List made" in page() and not asked
        send(a, "fonts", "No web fonts in the files"); d = ui("doubles"); assert d["since"] == 1 and {g["topics"][0] for g in d["groups"]} == set(first) and "1 imported item came or changed since then and is not compared yet" in page()
        # pages: the button says that it settles only the page that one sees
        one = page(); assert one.count('name="ids"') == 10 and "Remove selected duplicates" in one and one.count("Keep this text") == 10 and "Select all on this page" in one and "Page 1 of 2" in one and "doubles&amp;2" in one
        rest = page("doubles&2"); assert rest.count('name="ids"') == 1 and "Page 2 of 2" in rest and "doubles&amp;2&quot;" not in rest
        # what is settled leaves the list, and Undo brings it back
        g = first["speed"]; done = ui("settle-doubles", ids=[key(g)], **{f"text-{key(g)}": "Be fast, but polite"}); assert set(groups()) == set(first) - {"speed"} and ui("doubles")["since"] == 1; told = page(after={"action": "settle-doubles", "sent": {}, "answer": done}); assert "Removed 1 duplicate. " in told and "Undo" in told
        ui("settle-doubles", undo=done); assert set(groups()) == set(first) and not groups()["speed"]["changed"]
        # changed or settled elsewhere: it says so, and the old text can't be used
        i = next(i for i in ui("proposals")["items"] if i["content"] == "Be fast"); ui("edit-proposal", id=i["id"], topic="speed", kind="decision", content="Be slow"); g = groups()["speed"]
        assert g["changed"] and "Changed since" in page() + page("doubles&2") and sum(page(x).count('name="ids"') for x in ("doubles", "doubles&2")) == 10 and "changed after the search" in ui("settle-doubles", ids=[key(g)], **{f"text-{key(g)}": g["text"]})["error"] and ui("doubles")["since"] == 2
        i = next(i for i in ui("proposals")["items"] if i["content"] == "Render once"); ui("choose", do="drop", id=i["id"]); assert set(groups()) == set(first) - {"render"}
        # the next search asks the model only for what is new
        asked.clear(); ui("search-doubles"); assert {x for x in asked if x != "ping"} <= {"No web fonts in the files", "Be slow"} and "Be slow" in asked and ui("doubles")["since"] == 0 and not any(g["changed"] for g in groups().values())
        # an entry that said it already, and then no longer
        h.call(a, "save", topic="port", content="The port is 7400 today, on all computers"); ui("search-doubles"); g = groups()["port"]; assert g["entry"] and not g["changed"]; h.call(a, "save", topic="port", content="Any free port", replaces=g["entry"]["id"]); g = groups()["port"]
        assert g["changed"] and "error" in ui("settle-doubles", ids=[key(g)])
        asked.clear(); ui("search-doubles"); at = len(asked); ui("search-doubles"); assert [x for x in asked[at:] if x != "ping"] == []
        h.ui("delete", project="crawler"); con = sqlite3.connect(tmp_path / "t.db"); assert [con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("doubles", "compared")] == [0, 0]; con.close()
    finally: ep.shutdown(); ep.server_close(); h.stop()


def test_one_group_of_duplicates_is_settled_by_itself(tmp_path):
    """Its own buttons: kept at once as the current entry, later, both, or the current entry replaced. The others stay as they are."""
    ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeSubjects); threading.Thread(target=ep.serve_forever, daemon=True).start(); h = Hub(tmp_path, vectors=True); h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"')); h.start()
    try:
        h.sign_in(); h.ui("new-project", project="crawler"); a, b = ((*h.file("crawler", f"pc-{n}"), "claude-code") for n in "ab"); ui = lambda n, **v: h.ui(n, project="crawler", **v)
        for who, last in ((a, ""), (b, " today")):
            for topic, text in (("database", "The crawled data is kept in DuckDB"), ("robots", "We always obey the robots file"), ("speed", "Be fast")): assert h.call(who, "propose", topic=topic, content=text + last, kind="decision", reason="Rule in the project's CLAUDE.md.")["status"] == "proposed"
        ui("search-doubles"); groups = lambda: {g["topics"][0]: g for g in ui("doubles")["groups"]}; key = lambda g: "-".join(map(str, g["ids"])); g = groups(); assert set(g) == {"database", "robots", "speed"}
        entries = lambda: {e["topic"]: e["content"] for e in ui("entries")["entries"]}; page = lambda after=None: h.html("page", path="crawler", tab="doubles", after=after)[1]
        k = key(g["database"]); v = {"only": k, "ids": [key(g["speed"])], f"text-{k}": "All crawled data is in DuckDB", f"topic-{k}": "database"}
        done = ui("settle-doubles", keep=True, **v); assert done["kept"]["entries"] == 1 and entries() == {"database": "All crawled data is in DuckDB"} and set(groups()) == {"robots", "speed"} and {i["topic"] for i in ui("proposals")["items"]} == {"robots", "speed"}
        assert "has this text as its current entry now" in page({"action": "settle-doubles", "sent": {}, "answer": done})
        # a topic that holds something else: nothing happens before the person saw it
        k = key(g["robots"]); v = {"only": k, f"text-{k}": "Obey robots", f"topic-{k}": "database"}; before = ui("proposals"); assert ui("settle-doubles", keep=True, **v) == {"status": "taken", "topic": "database"} and ui("proposals") == before
        window = h.html("replace-with-double", project="crawler", **v)[1]; assert "Replace the current entry?" in window and "All crawled data is in DuckDB" in window.replace("<mark>", "").replace("</mark>", "")
        e = next(e for e in ui("entries")["entries"]); ui("settle-doubles", keep=True, replaces=[e["id"]], **v); assert entries() == {"database": "Obey robots"}
        k = key(g["speed"]); ui("settle-doubles", only=k, **{f"text-{k}": "Be fast"}); assert [i["content"] for i in ui("proposals")["items"]] == ["Be fast"] and entries() == {"database": "Obey robots"}
        # what the current entry says already
        h.call(a, "propose", topic="port", content="The port is 7400", kind="decision", reason="CLAUDE.md"); ui("save", topic="port", kind="decision", content="The port is 7400 on all computers", reason="Firewall"); ui("search-doubles"); g = groups()["port"]; assert g["entry"]
        said = page(); assert all(x in said for x in ("Keep the current entry", "Replace it with the imported text", "Edit the current entry", "Keep both", "Stays"))
        assert "The port is 7400 on all computers" in h.html("edit-beside", project="crawler", topic="port", ids=g["ids"])[1] and 'value="port-2"' in h.html("own-topics", project="crawler", ids=g["ids"], beside="port")[1]
    finally: ep.shutdown(); ep.server_close(); h.stop()


def test_an_answered_question_stays_answered(hub, github, tmp_path):
    """Asked again in the same words, it stays closed: under another topic, in earlier words, and after its decision was merged. The agent hears the answer. What looks open on Work says what it waits for."""
    hub.sign_in(); ui = lambda n, **v: hub.ui(n, project="crawler", **v); page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    ask = lambda topic, q, **v: httpx2.post(f"http://127.0.0.1:{hub.port}/questions/crawler", json={"topic": topic, "question": q, **v}, headers={"Authorization": f"Bearer {hub.a[1]}"}).json()
    opened = lambda: {q["topic"]: q for q in ui("questions")["open"]}; on_work = lambda: [q for i in ui("work")["not_started"] for q in i.get("questions", [])]
    answers = lambda topic, text: ui("answer", id=opened()[topic]["id"], answer=text, replaces=(opened()[topic].get("current") or {}).get("id"))
    ui("connect-github", repo="acme/crawler", token="github_pat_good"); ui("check-github")
    # another topic
    rate = "How many pages a second may the crawler ask one website for, if robots.txt says nothing?"; id = ask("crawl-rate", rate, issues=[14])["id"]; assert answers("crawl-rate", "Two pages a second at most")["status"] == "answered"
    assert ask("speed-limit", rate, issues=[14]) == {"status": "closed", "id": id, "answered": True} and not opened() and not on_work()
    ask("speed-limit", "Does the night crawl get a limit of its own?"); assert ask("speed-limit", rate)["answered"] and opened()["speed-limit"]["question"] == "Does the night crawl get a limit of its own?"          # the other question there stays as it is
    short = "Which format?"; ask("exports", short); answers("exports", "Excel files for clients"); assert ask("backups", short)["status"] == "open"                # a short one can mean something else
    # earlier words, and a merged decision
    ask("images", "Do we keep the images?"); ask("images", "Are images of products stored, or only their addresses?"); answers("images", "Only the addresses of images"); assert ask("images", "Do we keep the images?")["answered"] and "images" not in opened()
    where = "Where do we keep the crawl results, in DuckDB or in SQLite?"; ask("storage", where); answers("storage", "DuckDB holds the results"); hub.call(hub.a, "save", topic="database", content="One DuckDB file")
    ui("merge-topics", ids=[e["id"] for e in ui("entries")["entries"] if e["topic"] in ("storage", "database")], topic="database", content="DuckDB, one file", reason=""); assert ask("storage", where)["answered"] and "storage" not in opened()
    e = next(e for e in ui("entries")["entries"] if e["topic"] == "database"); hub.call(hub.a, "retire", id=e["id"], reason="Not any more"); assert ask("storage", where)["status"] == "open"                   # nothing answers it now
    # in other words it may be another question, so it stays, with what was decided and one click to close it
    assert ask("crawl-rate", "What is the highest speed for one website?")["status"] == "open" and opened()["crawl-rate"]["answered_at"]; text = page("questions"); assert "Asked again in other words after the answer of" in text and "The current decision answers it" in text
    n = opened()["crawl-rate"]; assert ui("answer", id=n["id"], answer=n["current"]["content"])["id"] == n["current"]["id"] and "crawl-rate" not in opened()
    # an imported copy goes with the answer. One in other words says that the topic was answered
    name = "Which name does the crawler send to a website, AcmeBot or the name of a browser?"; hub.call(hub.a, "propose", topic="user-agent", content=name, kind="question"); hub.call(hub.a, "propose", topic="agent-name", content="Under which name does the crawler introduce itself?", kind="question")
    ask("agent-name", name); answers("agent-name", "The crawler calls itself AcmeBot"); i, = ui("proposals")["items"]; assert (i["topic"], i["there"], i["answer"]["content"]) == ("agent-name", "answered", "The crawler calls itself AcmeBot")
    assert ui("proposals", dropped=True)["items"][0]["dropped"] == "Answered already on agent-name" and "Topic was answered" in page("questions&clash")
    # one that was open again in an older version is closed at the next start, and comes back with a star if a person wants it
    con = sqlite3.connect(tmp_path / "t.db"); hub.stop()
    con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES('pace',?,'laptop (qwen-code)','','','2027-01-01T10:00:00+00:00','2027-01-01T10:00:00+00:00')", (rate,)); con.commit(); con.close(); hub.start(); hub.sign_in()
    assert "pace" not in opened(); q = next(q for q in ui("questions")["closed"] if q["topic"] == "pace"); assert q["dropped"] == "the same question was answered on crawl-rate" and ask("pace", rate)["answered"]
    ui("open-again", id=q["id"]); assert opened()["pace"]["important"]; hub.stop(); hub.start(); hub.sign_in(); assert "pace" in opened(); ui("drop-question", id=q["id"], reason="Not needed")
    # an answer that waits on Conflicts
    hub.call(hub.a, "save", topic="render", content="No JavaScript"); ask("render", "Does the crawler run JavaScript on shops?", issues=[12]); hub.call(hub.b, "answer", id=opened()["render"]["id"], answer="Yes, on shops only")
    assert on_work()[0]["conflict"] and "Answers differ: choose one" in page("work&not-started")
    # "It isn't on hold" counts until somebody says something new
    unsure = lambda: [x["issue"] for x in ui("work")["connection"]["to_confirm"]]; hold = "Issue #14 is on hold until the client answers. Do we wait?"
    ask("login", hold); assert unsure() == [14]; ui("hold", do="no", issue=14); assert not unsure(); time.sleep(1.1); ask("login", hold); assert not unsure()
    hub.call(hub.a, "save", topic="note", content="Issue #14 is on hold until the client answers.", kind="note"); assert unsure() == [14]; ui("hold", do="no", issue=14); time.sleep(1.1); hub.call(hub.a, "append", topic="note", content="More."); assert not unsure()


def test_conflicting_answers(hub, two):
    chat = Chat(two[0]); hub.sign_in()
    def ask(topic): chat.says(f"Open question [{topic}]: What about {topic}?"); return next(q["id"] for q in hub.call(hub.a, "questions")["open"] if q["topic"] == topic)
    def conflicts(): return hub.ui("open", project="crawler")["conflicts"]
    def decision(topic): return hub.call(hub.a, "read", topic=topic)["entry"]["content"]
    # two computers answer differently, one after the other
    q = ask("db"); one = hub.call(hub.a, "answer", id=q, answer="DuckDB"); two_ = hub.call(hub.b, "answer", id=q, answer="Postgres")
    assert two_["status"] == "conflict" and two_["current"]["content"] == "DuckDB" and f"replaces={one['id']}" in two_["message"]
    (c,) = conflicts(); assert [r["content"] for r in c["rejected"]] == ["Postgres"] and decision("db") == "DuckDB"
    assert hub.call(hub.b, "answer", id=q, answer="DuckDB")["status"] == "answered"                       # the same answer is none
    assert hub.call(hub.b, "answer", id=q, answer="Postgres", replaces=one["id"])["status"] == "answered" and conflicts() == [] and decision("db") == "Postgres"
    # ... or at the same moment
    q = ask("race")
    async def both(): return await asyncio.gather(*[hub.acall(x, "answer", id=q, answer=w) for x, w in ((hub.a, "Race A"), (hub.b, "Race B"))])
    assert sorted(r["status"] for r in asyncio.run(both())) == ["answered", "conflict"] and len(conflicts()) == 1
    settle(hub, conflicts()[0])
    # an answer against a decision that was there before the question: it stays open until a person chooses
    for use in (False, True):
        topic = f"port-{use}".lower(); old = hub.call(hub.a, "save", topic=topic, content="7400"); q = ask(topic)
        assert hub.call(hub.b, "questions")["open"][0]["current_decision"] == old["id"] and f"id {old['id']}: check it first" in chat.hears()
        assert hub.call(hub.b, "answer", id=q, answer="8000")["status"] == "conflict"
        assert "conflict" in hub.call(hub.a, "questions")["open"][0] and hub.ui("questions", project="crawler")["open"][0]["conflict"]
        (c,) = conflicts(); settle(hub, c, 0 if use else None)
        assert decision(topic) == ("8000" if use else "7400") and hub.call(hub.a, "questions")["open"] == [] and conflicts() == []
        assert hub.ui("questions", project="crawler")["closed"][0]["answer"]["content"] == decision(topic)
    # in the dashboard: an answer, a late answer, dropping, and a plain decision on the topic
    q = ask("ui"); assert hub.ui("answer", project="crawler", id=q, answer="Use htpy", reason="r")["status"] == "answered" and decision("ui") == "Use htpy"
    assert hub.ui("answer", project="crawler", id=q, answer="Use Jinja")["status"] == "conflict" and len(conflicts()) == 1
    q = ask("gone"); assert "say why" in hub.ui("drop-question", project="crawler", id=q, reason=" ")["error"]
    hub.ui("drop-question", project="crawler", id=q, reason="Not needed")
    late = hub.call(hub.a, "answer", id=q, answer="x"); assert late["status"] == "closed" and "Not needed" in late["message"] and hub.call(hub.a, "read", topic="gone")["status"] == "not_found"
    both = hub.html("page", path="crawler", tab="questions&open&closed")[1]; assert "<h2>" not in both and "Import from a file" in both and "Dropped by admin" in both          # nothing imported yet
    page = hub.html("page", path="crawler", tab="questions&closed")[1]; assert "Dropped by admin (dashboard): Not needed" in page and "See the entry" in page and ">Use htpy<" not in page and parts_of(page)["Agents' questions"] == 0
    alone = hub.html("addressed", project="crawler", word="question", value=str(q))[1]; assert "Closed question" in alone and "Not needed" in alone and "<textarea" not in alone
    q = ask("plain"); hub.call(hub.a, "append", topic="plain-note", content="x"); assert len(hub.call(hub.a, "questions")["open"]) == 1
    hub.call(hub.b, "save", topic="plain", content="Settled"); assert hub.call(hub.a, "questions")["open"] == []
    q = ask("later"); e = hub.call(hub.a, "answer", id=q, answer="x"); hub.call(hub.a, "retire", id=e["id"], reason="over")
    assert hub.call(hub.a, "answer", id=q, answer="y")["status"] == "closed" and ask("later") != q           # asked again, now that nothing answers it
    hub.ui("delete", project="crawler"); assert hub.ui("new-project", project="crawler") == {"project": "crawler"}


def test_catching_questions(hub, two, tmp_path):
    """What counts as an open question in an agent's answer, for each agent, and what happens when the server is away."""
    def topics(): return [q["topic"] for q in hub.call(hub.a, "questions")["open"]]
    for n, agent in enumerate(("claude", "qwen", "vibe")):
        chat = Chat(two[0], agent, agent); chat.starts()
        chat.says(f"Text\n- **Open question** [one-{n}]: A or B?\n2. open question [two-{n}]: è C?\n> *Open question [three-{n}]: D?*")
        assert topics()[-3:] == [f"one-{n}", f"two-{n}", f"three-{n}"]
    before = topics(); chat = Chat(two[0])
    for text in ("```\nOpen question [code]: x?\n```\nDone.", "Write `Open question [code]: x?` in a line.", "The open question [here] is hard.", "Open question []: x.", None, 5): assert chat.says(text) == ""
    assert Chat(two[0], "vibe").says("Open question [sub]: x?", parent_session_id="p") == "" and topics() == before
    # an unmarked question: the agent is asked once, not when it was just asked, and not again within ten minutes
    ask = "your answer ends with a question"
    assert ask in chat.says("Shall we use **Redis?**") and chat.says("Shall we?", stop_hook_active=True) == "" and chat.says("Shall we?") == ""
    assert Chat(two[0], session="n").says("Is it? Yes.") == "" and ask in Chat(two[0], "vibe", "v").says("Va bene così？")
    # the server is away: nothing is lost, nothing is sent twice, and other projects' tokens don't work
    hub.stop(); began = time.time()
    assert chat.says("Open question [offline]: Kept?") == "" and chat.hears() == "" and time.time() - began < 5
    hub.start(); assert topics() == before
    (down,) = (two[0].home / "state").glob("*.down"); os.utime(down, (1, 1))
    assert "offline: Kept?" in chat.hears() and topics() == before + ["offline"] and list((two[0].home / "state").glob("*.question")) == []
    for headers, name, body, code in (({}, "crawler", {}, 401), ({"Authorization": f"Bearer {hub.a[1]}"}, "other", {}, 403), ({"Authorization": f"Bearer {hub.a[1]}"}, "crawler", {"topic": "x"}, 400),
                                      ({"Authorization": f"Bearer {hub.a[1]}"}, "crawler", {"topic": "project-brief", "question": "x"}, 400)):
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{hub.port}/questions/{name}", json.dumps(body).encode(), headers))
        assert e.value.code == code
    for i in range(12): chat.says(f"Open question [many-{i}]: {'x' * 400}?")
    text = Chat(two[1]).starts(); assert len(text) < 10000 and "more, call questions" in text


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    """Answers as docs.github.com describes: pages, pull requests among the issues, tokens, a renamed repository and errors."""
    issues, asked, broken, labels, blocked = {}, [], 0, [], {}
    def do_GET(self):
        path, _, query = self.path.partition("?"); token = self.headers.get("authorization", ""); FakeGitHub.asked.append((self.command, self.path, token, self.headers["user-agent"]))
        page = int(dict(x.split("=") for x in query.split("&")).get("page", 1)); repo = path.removeprefix("/repos/").removesuffix("/issues")
        status, more = 200, {}
        if FakeGitHub.broken: status = FakeGitHub.broken
        elif token == "Bearer wrong": status = 401
        elif token == "Bearer norights": status = 403
        elif token == "Bearer busy": status, more = 403, {"x-ratelimit-remaining": "0"}
        elif path == "/user/repos": repo = "/user/repos"
        elif found := re.fullmatch(r"/repos/acme/crawler/issues/(\d+)/dependencies/blocked_by", path):
            return self.answers(200, [next((i for i in self.issues["acme/crawler"] if i["number"] == n), {"number": n, "title": f"Issue {n}", "state": "open"}) | {"repository_url": f"https://api.github.com/repos/{repo}"} for repo, n in FakeGitHub.blocked.get(int(found[1]), ())])
        elif path.endswith("/labels"): return self.answers(200, [{"name": x} for x in FakeGitHub.labels] if page == 1 else [])
        elif repo == "acme/old": status, more = 301, {"location": f"http://127.0.0.1:{GITHUB_PORT}/repos/acme/open/issues?{query}"}
        elif repo == "acme/away": status, more = 302, {"location": f"http://localhost:{GITHUB_PORT}/repos/acme/open/issues?{query}"}
        elif repo not in self.issues or repo == "acme/crawler" and token not in ("Bearer github_pat_good", "Bearer github_pat_write"): status = 404
        rows = [i for i in self.issues.get(repo, ()) if ("state=open" not in query or i.get("state", "open") == "open") and i.get("updated_at", "") >= dict(x.split("=") for x in query.split("&")).get("since", "")]
        body = json.dumps(rows[(page - 1) * 100:page * 100] if status == 200 else {"message": "x"}).encode()
        self.send_response(status); [self.send_header(*h) for h in more.items()]; self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def answers(self, status, data):
        body = json.dumps(data).encode(); self.send_response(status); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        """Only labels. The token github_pat_good reads only, github_pat_write may write."""
        path, token = urllib.parse.unquote(self.path), self.headers.get("authorization", ""); data = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or "null"); FakeGitHub.asked.append(("ONLY ASKS" if data == {} else self.command, path, token, self.headers["user-agent"]))
        if FakeGitHub.broken: return self.answers(FakeGitHub.broken, {"message": "x"})
        if token != "Bearer github_pat_write": return self.answers(403, {"message": "Resource not accessible by personal access token"})
        if path == "/repos/acme/crawler/labels" and self.command == "POST":
            if "name" not in data: return self.answers(422, {"message": "Invalid request. \"name\" wasn't supplied."})
            if data["name"].lower() in [x.lower() for x in FakeGitHub.labels]: return self.answers(422, {"message": "Validation Failed", "errors": [{"resource": "Label", "code": "already_exists", "field": "name"}]})
            FakeGitHub.labels.append(data["name"]); return self.answers(201, data)
        found = re.fullmatch(r"/repos/acme/crawler/issues/(\d+)/labels(?:/(.+))?", path); issue = found and next((i for i in self.issues["acme/crawler"] if i["number"] == int(found[1])), None)
        if not issue: return self.answers(404, {"message": "Not Found"})
        names = [x["name"] for x in issue["labels"]]
        if self.command == "DELETE" and found[2] not in names: return self.answers(404, {"message": "Label does not exist"})
        issue["labels"] = [{"name": x} for x in ([n for n in names if n != found[2]] if self.command == "DELETE" else dict.fromkeys(names + data["labels"]))]
        self.answers(200, issue["labels"])
    do_DELETE = do_PATCH = do_PUT = do_POST
    def log_message(self, *a): pass


def an_issue(n, title, labels=(), pull=False, assigned=()):
    return {"number": n, "title": title, "labels": [{"name": x} for x in labels], "assignees": [{"login": x} for x in assigned], "updated_at": f"2026-12-{1 + n % 28:02}T10:00:00Z", "state": "open"} | ({"pull_request": {"url": "x"}} if pull else {})


@pytest.fixture
def github():
    FakeGitHub.issues = {"acme/crawler": [an_issue(14, "Limit requests", ["bug"]), an_issue(13, "A pull request", pull=True), an_issue(12, "Add login", assigned=["anna"]), an_issue(11, "<img src=x> Dark mode")],
                         "acme/open": [an_issue(n, f"Issue {n}") for n in range(230, 0, -1)],
                         "/user/repos": [{"full_name": "Acme/Crawler", "private": True}, *({"full_name": f"acme/repo-{n}", "private": False} for n in range(120))]}
    FakeGitHub.asked, FakeGitHub.broken, FakeGitHub.labels, FakeGitHub.blocked = [], 0, ["bug"], {}
    s = http.server.ThreadingHTTPServer(("127.0.0.1", GITHUB_PORT), FakeGitHub); threading.Thread(target=s.serve_forever, daemon=True).start()
    yield FakeGitHub
    s.shutdown(); s.server_close()


def test_connecting_github(hub, github, tmp_path):
    connect = lambda repo, token="", **k: hub.ui("connect-github", project="crawler", repo=repo, token=token, **k)
    for repo, token, says in (("acme/crawler", "", "needs a token"), ("acme/crawler", "wrong", "doesn't accept"), ("acme/crawler", "norights", "Read-only"), ("acme/crawler", "busy", "no more requests"), ("acme/none", "github_pat_good", "this token may read"),
                              ("acme", "", "owner/name"), ("acme/crawler", "a b", "not a GitHub token"), ("acme/crawler", "a\r\nX: y", "not a GitHub token"), ("../crawler/x y", "", "owner/name"), ("acme/away", "secrettoken", "302")):
        assert says in connect(repo, token)["error"], (repo, token)
    assert "data-saves" not in hub.html("page", path="crawler", tab="settings&github")[1]
    assert not hub.ui("github", project="crawler")["connected"] and not any("localhost" in a[1] for a in github.asked)
    for repo in ("https://github.com/Acme/Crawler", "git@github.com:acme/crawler.git", "acme/crawler"):
        assert connect(repo, "github_pat_good") == {}
    g = hub.ui("github", project="crawler"); assert g["repo"] == "acme/crawler" and [i["issue"] for i in g["issues"]] == [14, 12, 11] and "github_pat" not in json.dumps(g)
    assert {a[0] for a in github.asked} == {"GET", "ONLY ASKS"} and {a[3] for a in github.asked} == {"MemorAIse"}
    text = hub.html("page", path="crawler", tab="settings&github")[1]; assert "Connected to acme/crawler. Everything is saved." in text and "data-saves" in text        # dashboard.js turns Save off
    # the token is in no page and no answer, for no agent, and an empty one keeps it
    assert connect("acme/crawler") == {} and hub.ui("github", project="crawler")["has_token"]
    for what in ("work", "settings", "settings&github"): assert "github_pat" not in hub.html("page", path="crawler", tab=what)[1]
    assert "github_pat" not in hub.html("page", path="crawler", tab="settings&github")[1] and "github_pat" not in json.dumps(hub.call(hub.a, "get_context"))
    # GitHub fails later: the last issues stay, and the page says why
    github.broken = 401; hub.ui("check-github", project="crawler"); g = hub.ui("github", project="crawler")
    assert "doesn't accept" in g["problem"] and len(g["issues"]) == 3 and "GitHub could not be read" in hub.html("page", path="crawler", tab="work")[1]
    github.broken = 0; github.issues["acme/crawler"].pop(0); hub.ui("check-github", project="crawler"); g = hub.ui("github", project="crawler"); assert g["problem"] == "" and len(g["issues"]) == 2
    # only the admin connects; others see the issues of their own projects
    hub.ui("new-project", project="other"); hub.ui("add-person", name="anna", projects=["crawler"]); password = hub.ui("new-password", id=hub.ui("people")["people"][0]["id"])["password"]
    admin = hub.cookie; hub.sign_in("anna", password)
    assert connect("acme/open")["status"] == 403 and hub.ui("disconnect-github", project="crawler")["status"] == 403 and hub.ui("github", project="other")["status"] == 403 and hub.ui("check-github", project="other")["status"] == 403
    assert "Add login" in hub.html("page", path="crawler", tab="work&not-started")[1] and hub.html("page", path="crawler", tab="settings&github")[0] == 200
    hub.cookie = admin
    # more than one page, a renamed repository, and a public one without a token
    hub.ui("disconnect-github", project="crawler"); assert connect("acme/old") == {}
    w = hub.ui("work", project="crawler"); assert len(w["not_started"]) == 230 and github.asked[-1][2] == "" and "Page 1 of 23" in hub.html("page", path="crawler", tab="work&not-started")[1]
    # a restart keeps it and checks at once; deleting the project deletes it
    hub.stop(); before = len(github.asked); hub.start(); time.sleep(1); assert len(github.asked) >= before + 3; hub.sign_in()
    hub.ui("delete", project="crawler"); con = sqlite3.connect(tmp_path / "t.db"); assert con.execute("SELECT count(*) FROM github").fetchone()[0] == 0; con.close()


def test_choosing_the_repository(hub, github):
    """The token first, then a list from GitHub. A token can be used again for another project, and is never sent to the browser."""
    part = lambda **k: hub.html("repositories", **({"project": "crawler"} | k))
    first = hub.html("page", path="crawler", tab="settings&github")[1]; assert "A new token" in first and "The one saved" not in first
    status, said = part(use="new", token="github_pat_good"); assert status == 200 and "Acme/Crawler" in said and "acme/repo-119" in said and 'name="repo" value="Acme/Crawler"' in said and "github_pat" not in said
    assert "Paste the token first" in part(use="new")[1] and "Paste the token first" in first and "accept this token" in part(use="new", token="wrong")[1]
    asked = len(github.asked); assert 'placeholder="acme/web-crawler"' in part(use="none", token="github_pat_good")[1] and len(github.asked) == asked       # nothing is asked, and no token goes out
    assert hub.ui("connect-github", project="crawler", use="new", token="github_pat_good", repo="Acme/Crawler") == {}
    assert "On GitHub" not in hub.html("page", path="crawler")[1]
    # the next project, with another name, takes the same token
    hub.ui("new-project", project="clients/site"); assert hub.ui("github", project="clients/site")["tokens"] == [{"project": "crawler", "repo": "acme/crawler"}]
    assert "The one saved for crawler" in hub.html("page", path="clients/site", tab="settings&github")[1] and "Acme/Crawler" in part(project="clients/site", use="crawler")[1]
    assert hub.ui("connect-github", project="clients/site", use="crawler", repo="acme/crawler") == {} and hub.ui("github", project="clients/site")["has_token"]
    assert "On GitHub: " in hub.html("page", path="clients/site")[1] and len(hub.ui("github", project="clients/site")["tokens"]) == 1
    assert "no longer there" in hub.ui("connect-github", project="crawler", use="gone", repo="acme/crawler")["error"]
    # without a token, although one is saved; and others than the admin learn of no tokens
    assert hub.ui("connect-github", project="clients/site", use="none", repo="acme/open") == {} and github.asked[-1][2] == "" and not hub.ui("github", project="clients/site")["has_token"]
    hub.ui("add-person", name="anna", projects=["crawler"]); password = hub.ui("new-password", id=hub.ui("people")["people"][0]["id"])["password"]; hub.sign_in("anna", password)
    assert hub.ui("repositories", project="crawler", use="crawler")["status"] == 403 and "tokens" not in hub.ui("github", project="crawler")


def test_issues_and_what_belongs_to_them(hub, github, two):
    laptop, desktop = two
    issues = lambda name, tool="get_context": next((d.get("issues") for d in hub.call(hub.a, "get_context")["decisions"] if d["topic"] == name), 0)
    laptop.hook("start"); laptop.claim("Login", 12)
    # without GitHub the numbers work too, because both clones are of one repository
    assert laptop.call(tool="save", topic="login-method", content="Use passkeys")["status"] == "saved" and issues("login-method") == [12]
    chat = Chat(two[0]); chat.starts(); chat.says("Open question [login-page]: A or B?\nOpen question [theme] #11: Dark?\nOpen question [both] **#11, #14**: C?")
    assert {q["topic"]: q["issues"] for q in hub.call(hub.a, "questions")["open"]} == {"login-page": [12], "theme": [11], "both": [11, 14]}
    assert "theme #11: Dark?" in Chat(two[1], session="z").starts()
    w = hub.ui("work", project="crawler"); assert w["not_started"] == [] and [q["topic"] for q in w["ongoing"][0]["questions"]] == ["login-page"] and w["ongoing"][0]["title"] == "Login"
    assert "connect GitHub in the" in hub.html("page", path="crawler", tab="work")[1] and ">Connect</button>" in hub.html("page", path="crawler", tab="settings&github")[1]

    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); w = hub.ui("work", project="crawler")
    i = w["ongoing"][0]; assert i["title"] == "Add login" and i["assigned"] == ["anna"] and i["claim"]["computer"] == "laptop" and [e["topic"] for e in i["entries"]] == ["login-method"] and "not_open" not in i
    assert {n["issue"]: [q["topic"] for q in n["questions"]] for n in w["not_started"]} == {14: ["both"], 11: ["theme", "both"]} and w["questions_without_issue"] == 0
    built, left, done = (hub.html("page", path="crawler", tab="work" + view)[1] for view in ("", "&not-started", "&finished"))
    assert "https://github.com/acme/crawler/issues/14" in left and "<img" not in left and "&lt;img" in left and "Check GitHub now" not in left and "Last report of" not in left
    assert "issues/14" not in built and "Add login" in built and "Last report of" in built and "Nothing yet." in done and all(name in page for page in (built, left, done) for name in ("Being built (1)", "Not started (2)", "Finished (0)"))

    # another computer has no claim here, a given number wins over the claim, and [] means none
    assert desktop.call(tool="save", topic="a", content="x") and issues("a") is None
    assert laptop.call(tool="save", topic="b", content="x", issues=[14]) and issues("b") == [14] and laptop.call(tool="save", topic="c", content="x", issues=[]) and issues("c") is None
    assert "error" in laptop.call(tool="save", topic="d", content="x", issues=[0]) and laptop.call(tool="save", topic="n", content="x", kind="note") and hub.call(hub.a, "read", topic="n")["entry"].get("issues") is None
    # an answer inherits the question's issues, a new version those of the old one, and a rejected one keeps its own
    q = {q["topic"]: q["id"] for q in hub.call(hub.a, "questions")["open"]}
    assert hub.ui("answer", project="crawler", id=q["theme"], answer="Dark")["status"] == "answered" and issues("theme") == [11]
    old = hub.call(hub.a, "read", topic="theme")["entry"]["id"]; assert hub.call(hub.b, "save", topic="theme", content="Light", replaces=old)["status"] == "saved" and issues("theme") == [11]
    assert laptop.call(tool="save", topic="theme", content="Blue")["status"] == "conflict"; k = hub.ui("open", project="crawler")["conflicts"][0]
    hub.ui("settle", project="crawler", ids=[k["rejected"][0]["id"]], use=k["rejected"][0]["id"], replaces=k["current"]["id"]); assert issues("theme") == [11, 12]
    # people change it, without a new version
    e = hub.call(hub.a, "read", topic="theme")["entry"]; assert hub.ui("set-issues", project="crawler", of="entry", id=e["id"], issues=["14"]) == {} and issues("theme") == [14] and len(hub.call(hub.a, "history", topic="theme")["versions"]) == 3
    text = hub.html("opened", project="crawler", topic="theme")[1]; assert "issues/14" in text and text.count("Belongs to ") == 1 and "Change issues" in text and "Choose issues" not in text
    text = hub.html("opened", project="crawler", topic="a")[1]; assert "Belongs to " not in text and "Choose issues" in text and "Change issues" not in text
    assert hub.ui("set-issues", project="crawler", of="question", id=q["both"], issues=[]) == {} and hub.ui("work", project="crawler")["questions_without_issue"] == 1
    assert hub.ui("set-issues", project="crawler", of="entry", id=old, issues=[14])["status"] == 400 and hub.ui("set-issues", project="crawler", of="x", id=1, issues=[])["status"] == 400
    for what, values in (("opened", {"topic": "theme"}), ("choose-issues", {"of": "entry", "id": e["id"], "topic": "theme", "issues": [14, 99]}), ("page", {"path": "crawler", "tab": "questions"}), ("page", {"path": "crawler", "tab": "settings&github"}), ("disconnect-github", {})):
        status, text = hub.html(what, **({"project": "crawler"} if what != "page" else {}), **values); assert status == 200 and "<img" not in text, (what, text)
    # each has an address, and what it names is shown alone
    shown = lambda word, value: hub.html("addressed", project="crawler", word=word, value=value)
    assert "Change issues" in hub.html("page", path="crawler", tab="entries", entry="theme")[1] and "Answer this question" in shown("question", str(q["both"]))[1]
    number = str(hub.ui("work", project="crawler")["ongoing"][0]["issue"]); assert "<h2>Being built" in shown("work", number)[1] and shown("work", "acme/crawler/" + number) == shown("work", number)
    assert f'data-address="work={number}"' in hub.html("page", path="crawler", tab="work")[1] and 'data-opens="theme"' in hub.html("page", path="crawler", tab="entries")[1]
    for word, value in (("question", "999"), ("question", "x"), ("work", "999"), ("work", ""), ("page", "1")): assert shown(word, value)[0] == 400, word
    # closed on GitHub while somebody still builds it
    github.issues["acme/crawler"] = []; time.sleep(1.1); hub.ui("check-github", project="crawler"); w = hub.ui("work", project="crawler"); assert w["ongoing"][0]["not_open"] and w["not_started"] == []


OPEN_ITEMS = """---
title: x
---
# Open items

Things we still have to settle.

## Open questions

- [ ] **Database**: DuckDB or SQLite?
  We leaned towards DuckDB.
  - one writer only
- [x] Which licence? Apache 2.0
- Q3: Should we crawl behind a login?
- ~~Do we need Redis?~~
1. Backend:
   - Which queue?
   - Which cache?
- Open question [exports] #12: Parquet or CSV?

## Pending decisions
* Pick a hosting provider

## Decisions
### 2. Python version
Python 3.13 as the minimum.

Because of the new typing.

## Work
| # | Item | Owner | Status |
|---|------|-------|--------|
| 1 | Choose a logo | Anna | open |
| 2 | Buy the domain | Marco | Done |

## Done
- Set up CI
```
# not a heading
```
"""


def test_reading_open_items():
    from server import read_items
    def read(text, name=""): return [(i["use"], i["kind"], i["topic"], i["content"]) for i in read_items(text, name)]
    assert read(OPEN_ITEMS) == read(OPEN_ITEMS.replace("\n", "\r\n")) == [
        (False, "question", "open-items", "Things we still have to settle."),
        (True, "question", "database", "Database: DuckDB or SQLite?\nWe leaned towards DuckDB.\n- one writer only"), (False, "question", "licence-apache-2-0", "Which licence? Apache 2.0"),
        (True, "question", "crawl-behind-login", "Should we crawl behind a login?"), (False, "question", "redis", "Do we need Redis?"),
        (True, "question", "backend-queue", "Backend: Which queue?"), (True, "question", "backend-cache", "Backend: Which cache?"), (True, "question", "exports", "Parquet or CSV?"),
        (True, "question", "pick-hosting-provider", "Pick a hosting provider"), (True, "decision", "python-version", "Python 3.13 as the minimum.\n\nBecause of the new typing."),
        (True, "question", "choose-logo", "Item: Choose a logo\nOwner: Anna"), (False, "question", "buy-domain", "Item: Buy the domain\nOwner: Marco"),
        (False, "question", "set-up-ci", "Set up CI\n```\n# not a heading\n```")]
    assert read("ID;Title;Question;Status\n1;Hosting;Where do we host?;open\n2;Logo;Which logo?;closed\n", "items.CSV") == [(True, "question", "hosting", "Where do we host?"), (False, "question", "logo", "Which logo?")]
    assert read("Call the client\n\nShall we move to PostgreSQL?") == [(True, "question", "call-client", "Call the client"), (True, "question", "move-postgresql", "Shall we move to PostgreSQL?")]
    assert read("# Which database?\n\n# Which queue?\nRedis is one option.") == [(True, "question", "database", "Which database?"), (True, "question", "queue", "Which queue?\nRedis is one option.")]
    for odd in ("", "\n\n", "- ", "|", "||", "| a |", "#", "```\n- x", "- [ ]", "****", "- ****:", "\ufeff", "\0", "a:\n - b:\n  - c:\n   - d", ","): [read(odd, n) for n in ("", "x.csv", "x.tsv")]


def test_importing_a_file(hub):
    """What a file holds waits on a page of its own. What the person keeps is saved, and nothing that is current gets replaced."""
    def waiting(**k): return hub.ui("proposals", project="crawler", **k)
    def choose(do, *topics, dropped=False): return hub.ui("choose", project="crawler", do=do, ids=[str(i["id"]) for i in waiting(dropped=dropped)["items"] if not topics or i["topic"] in topics])
    def read(text, file="open-items.md"): return hub.ui("read-file", project="crawler", text=text, file=file)
    hub.call(hub.a, "save", topic="python-version", content="Python 3.12"); found = len(server_items(OPEN_ITEMS))
    r = read(OPEN_ITEMS); assert r == {"waiting": 8, "dropped": found - 8, "known": 0, "more": 0, "finished": False} and hub.ui("questions", project="crawler")["open"] == []
    assert read(OPEN_ITEMS) == {"waiting": 0, "dropped": 0, "known": found, "more": 0, "finished": False}                        # the same file again adds nothing
    assert "Import from a file" not in hub.html("page", path="crawler", tab="questions")[1] and "Or paste the text" in hub.html("page", path="crawler", tab="settings&import")[1]          # after the first import only there
    d = waiting(); assert d["waiting"] == 8 and {i["topic"]: i["there"] for i in d["items"]}["python-version"] == "differs" and {i["source"] for i in d["items"]} == {"open-items.md"}
    page = hub.html("page", path="crawler", tab="choose")[1]; assert parts_of(page) == {"Imported": 7, "Clashes": 1, "Dropped imports": 5} and page.count('name="ids"') == 7 and "Differs from the current entry" in hub.html("page", path="crawler", tab="questions&clash")[1]
    # dropped ones can be brought back
    some = d["items"][0]; window = hub.html("drop-imported", project="crawler", ids=[some["id"]], topic="x")[1]; assert "Drop this item?" in window and "Reasons used before" not in window and "Rewrite" not in window and "required" not in window
    assert "Drop these 2 items?" in hub.html("drop-imported", project="crawler", ids=[1, 2])[1] and "Tick at least one" in str(hub.html("drop-imported", project="crawler", ids=[]))
    assert hub.ui("choose", project="crawler", do="drop", id=some["id"], reason="Not ours ") == {"count": 1} and {i["dropped"] for i in waiting(dropped=True)["items"] if i["id"] == some["id"]} == {"Not ours"} and hub.ui("drop-reasons", project="crawler")["reasons"][0] == "Not ours"
    window = hub.html("dropped_because", project="crawler", before="Not ours", changed="before")[1]; assert ">Not ours</textarea>" in window and "Dropped because: Not ours" in hub.html("page", path="crawler", tab="questions&dropped")[1]
    assert hub.ui("choose", project="crawler", do="back", id=some["id"]) == {"count": 1} and hub.ui("drop-reasons", project="crawler")["reasons"] == []
    assert hub.ui("choose", project="crawler", do="drop", id=some["id"]) == {"count": 1} and waiting()["waiting"] == 7 and some["content"][:20] in str(waiting(dropped=True)["items"])
    assert "Reload" in hub.ui("choose", project="crawler", do="drop", id=some["id"])["error"] and "Bring back" in hub.html("page", path="crawler", tab="choose&dropped")[1] and hub.ui("choose", project="crawler", do="back", id=some["id"]) == {"count": 1}
    assert choose("keep") == {"questions": 7, "entries": 0, "conflicts": 1, "known": 0, "left": 0} and waiting()["waiting"] == 0
    q = hub.ui("questions", project="crawler")["open"]; assert len(q) == 7 and q[0]["author"] == "admin (dashboard)" and hub.call(hub.a, "read", topic="python-version")["entry"]["content"] == "Python 3.12"
    assert len(hub.ui("open", project="crawler")["conflicts"]) == 1 and len(hub.call(hub.b, "questions")["open"]) == 7 and "Import from an agent" in hub.html("page", path="crawler", tab="entries")[1]
    read("- **Database**: which one for tests?\n- **Database**: and for the reports?"); assert [i["topic"] for i in waiting()["items"]] == ["database-2", "database-3"]
    # an edit is checked, and so is everything before it is saved
    def edit(topic, kind, content, n=0): return hub.ui("edit-proposal", project="crawler", id=waiting()["items"][n]["id"], topic=topic, kind=kind, content=content)
    for (topic, kind, content), says in ((("!", "note", "b"), "1 to 100"), (("project-brief", "note", "b"), "the brief"), (("x", "brief", "b"), "unknown kind"), (("x", "question", "b" * 2001), "2,000"), (("x", "note", " "), "must have 1")):
        assert says in edit(topic, kind, content)["error"], topic
    nothing = {"questions": 0, "entries": 0, "conflicts": 0, "known": 0}
    assert edit("Database", "question", "Another?") == {} and "another open question" in hub.ui("choose", project="crawler", do="keep", id=waiting()["items"][0]["id"])["error"] and edit("New", "question", "a?") == edit("new", "question", "b?", 1) == {} and choose("keep") == nothing | {"left": 2}
    assert "Tick at least one" in hub.ui("choose", project="crawler", do="keep", ids=[])["error"] and len(hub.ui("questions", project="crawler")["open"]) == 7
    assert edit("new", "note", "An entry too", 1) == {} and choose("keep") == {"questions": 1, "entries": 1, "conflicts": 0, "known": 0, "left": 0}
    assert "too long" in read("x" * (10**6 + 1))["error"] and "Nothing was found" in read(" ")["error"]
    # pages of 10
    assert read("\n".join(f"- item {n}" for n in range(230)))["more"] == 30; pages = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    assert "Page 1 of 20" in pages("choose") and "Page 3 of 20" in pages("choose&3") and pages("choose&3").count('name="ids"') == 10 and "Page 20 of 20" in pages("choose&99") and "?questions&amp;waiting&amp;4" in pages("choose&3") and "Page 1 of 20" in pages("choose&\u00b2")


def test_where_found():
    import server
    row = lambda o, author="admin (dashboard)", reason="": server.imported({"origin": json.dumps(o), "author": author, "reason": reason})["imported"]["found"]
    fedora = "Work_Laptop (claude-code)"
    assert row({"from": fedora}, fedora + ", chosen by admin", "Asked on 2026-09-03. Found in local memory notes_on_colours.md.") == f"in a file on {fedora}"          # kept before 0.42
    assert row({"from": fedora}, fedora + ", chosen by admin", "The user said so in September") == f"on {fedora}"
    assert row({"from": "open-items.md", "at": "x"}) == row({"from": "admin (dashboard)", "file": "open-items.md"}) == "in open-items.md" and row({"from": fedora, "file": "TODO.md"}) == f"in TODO.md on {fedora}"


def server_items(text):
    import server
    return server.read_items(text, "open-items.md")


def test_proposals_of_agents(hub):
    """An agent sends what it has kept itself. Nobody sees it but the person who chooses, and it never replaces anything."""
    def propose(topic, content, kind="decision", **k): return hub.call(hub.a, "propose", topic=topic, content=content, kind=kind, **k)
    hub.call(hub.b, "save", topic="port", content="7400")
    assert propose("Database", "DuckDB", reason="In CLAUDE.md", area="storage") == {"status": "proposed", "topic": "database"} and propose("database", "DuckDB")["status"] == "known" and propose("port", "7400")["status"] == "known"
    assert propose("port", "7500")["status"] == propose("login", "Behind a login?", "question")["status"] == propose("old", "Finished", "note")["status"] == "proposed"
    for wrong in (dict(topic="project-brief", content="x"), dict(topic="x", content=" "), dict(topic="x", content="x" * 2001, kind="question"), dict(topic="!", content="x"), dict(topic="x", content="x", kind="brief")):
        assert "status" not in propose(**{"kind": "note"} | wrong), wrong
    context = json.dumps(hub.call(hub.b, "get_context")); assert "DuckDB" not in context and "questions" not in context and hub.call(hub.b, "search", query="DuckDB")["results"] == []
    page = hub.html("page", path="crawler", tab="entries")[1]; assert "proposal" not in page and "4 proposals arrived" in hub.html("proposals", project="crawler")[1]
    items = hub.ui("proposals", project="crawler")["items"]; assert [(i["topic"], i["there"]) for i in items] == [("database", ""), ("port", "differs"), ("login", ""), ("old", "")] and "Why: In CLAUDE.md" in hub.html("page", path="crawler", tab="choose")[1]
    propose("cache", "Keep it a day", "note", area="web"); grouped = hub.html("page", path="crawler", tab="choose")[1]; at = [grouped.index(x) for x in ("<h3>storage<", ">database</b>", "<h3>web<", ">cache</b>", "<h3>No area<", ">login</b>")]; assert at == sorted(at) and grouped.count("<h3>") == 3 and ">port</b>" not in grouped and ">port</b>" in hub.html("page", path="crawler", tab="questions&clash")[1]
    assert hub.ui("choose", project="crawler", do="drop", ids=[i["id"] for i in hub.ui("proposals", project="crawler")["items"] if i["topic"] == "cache"]) == {"count": 1}
    window = hub.html("edit-proposal", project="crawler", id=items[1]["id"])[1]; assert 'data-name="port"' in window and "This topic has a current decision" in window and "This topic has" not in hub.html("edit-proposal", project="crawler", id=items[0]["id"])[1]
    part = lambda **v: hub.html("proposed_on", project="crawler", id=items[0]["id"], **v)[1]; assert "7400" in part(topic="port", kind="note") and "Conflicts" in part(topic="port", kind="note") and "answer replaces it" in part(topic="port", kind="question") and "This topic" not in part(topic="new", kind="note")
    ids = [i["id"] for i in items]; assert "one file per crawl" not in hub.html("edit-proposal", project="crawler", id=ids[0])[1]
    for n, (topic, content) in {0: ("database", "DuckDB, one file per crawl"), 2: ("Login pages", "Behind a login?")}.items(): assert hub.ui("edit-proposal", project="crawler", id=ids[n], topic=topic, kind=items[n]["kind"], content=content) == {}
    propose("late", "Came in after the page was opened"); offered = lambda: "Import from an agent" in hub.html("page", path="crawler", tab="entries")[1]; assert offered()
    assert hub.ui("choose", project="crawler", do="drop", ids=[ids[3]]) == {"count": 1} and propose("old", "Finished", "note")["status"] == "known"          # dropped: the agent can't bring it again
    # the area: chosen for one while it is edited, or for all that are ticked, and it goes along when they are kept
    areas = lambda: {i["topic"]: i["area"] for i in hub.ui("proposals", project="crawler")["items"]}; assert areas()["database"] == "storage"
    assert hub.ui("choose", project="crawler", do="area", ids=[ids[0], ids[2]], area="Raw data") == {"count": 2, "area": "raw-data"} and areas()["database"] == areas()["login-pages"] == "raw-data" and areas()["port"] == ""
    assert hub.ui("edit-proposal", project="crawler", id=ids[1], topic="port", kind=items[1]["kind"], content="7500", area="net") == {} and areas()["port"] == "net"
    page = hub.html("page", path="crawler", tab="choose")[1]; assert "Area: raw-data" in page and 'data-name="net"' in page and "or their topic has another" in (page := hub.html("page", path="crawler", tab="questions&clash")[1]) and ">net</" in page
    assert hub.ui("choose", project="crawler", do="keep", ids=ids[:3]) == {"questions": 1, "entries": 1, "conflicts": 1, "known": 0, "left": 0}
    e = hub.call(hub.b, "read", topic="database")["entry"]; assert (e["content"], e["reason"], e["area"]) == ("DuckDB, one file per crawl", "In CLAUDE.md", "raw-data") and e["author"].startswith("laptop") and e["author"].endswith("chosen by admin")
    assert hub.call(hub.b, "read", topic="port")["entry"]["content"] == "7400" and hub.ui("questions", project="crawler")["open"][0]["topic"] == "login-pages" and [i["topic"] for i in hub.ui("proposals", project="crawler")["items"]] == ["late"]
    assert "Reload" in hub.ui("choose", project="crawler", do="keep", id=ids[0])["error"] and hub.ui("proposals", project="crawler")["waiting"] == 1
    assert e["imported"]["found"] == "in a file on laptop" and e["imported"]["at"] and "decided_on" not in e["imported"] and hub.ui("questions", project="crawler")["open"][0]["imported"]["found"] == "on laptop" and "imported" not in hub.call(hub.b, "read", topic="port")["entry"]
    # the day it was decided, only if the notes hold it, and never a wrong one
    for day in ("September", "2026-13-01", "2999-01-01", "2026-9-3"): assert "leave it out" in str(propose("text-size", "Never tiny", decided_on=day)).lower(), day
    assert propose("text-size", "Never tiny", decided_on="2026-09-03")["status"] == "proposed" and "2026-09-03T12" in hub.html("page", path="crawler", tab="questions&waiting")[1]
    assert hub.ui("choose", project="crawler", do="keep", id=hub.ui("proposals", project="crawler")["items"][-1]["id"])["entries"] == 1 and hub.call(hub.b, "read", topic="text-size")["entry"]["imported"]["decided_on"] == "2026-09-03"
    text = hub.html("opened", project="crawler", topic="text-size")[1]; assert "Found on laptop, imported on " in text and "Decided on " in text and "Kept by admin" in text and "Found on laptop" in hub.html("entries", project="crawler", area="")[1]
    port = hub.ui("open", project="crawler")["conflicts"][0]; assert port["rejected"][0]["imported"]["found"] == "on laptop"
    hub.ui("settle", project="crawler", topic="port", ids=[port["rejected"][0]["id"]], use=port["rejected"][0]["id"], replaces=port["current"]["id"]); assert hub.call(hub.b, "read", topic="port")["entry"]["imported"]["found"] == "on laptop"
    hub.call(hub.b, "save", topic="text-size", content="1rem", replaces=hub.call(hub.b, "read", topic="text-size")["entry"]["id"]); assert "imported" not in hub.call(hub.b, "read", topic="text-size")["entry"]          # a new decision is of today
    show = lambda tab: hub.html("page", path="crawler", tab=tab)[1]                                         # by computer, together with the tabs and areas
    total = lambda tab: sum(n for name, n in parts_of(show(tab)).items() if name not in ("Closed", "Dropped imports"))
    for tab, shown in (("questions", 2), ("questions&by=laptop", 2), ("questions&by=desktop", 0), ("questions&by=", 0), ("questions&by=desktop&by=laptop", 2)): assert total(tab) == shown, tab
    for tab in ("questions", "questions&by=laptop"): assert "Projects</a><a" in show(tab) and 'aria-current="page">Questions</span>' in show(tab), tab
    assert "Bring back" in show("questions&open&dropped") and "Keep" in show("questions&waiting") and "questions&amp;by=laptop&amp;dropped&amp;area=" in show("questions&open&dropped&by=laptop")
    assert "Tick a computer" in show("questions&by=") and "Nothing here with what is ticked" in show("questions&by=desktop") and "Closed" not in parts_of(show("questions&by=laptop")) and (gone := hub.ui("proposals", project="crawler")["dropped"]) and parts_of(show("questions&dropped&by=laptop"))["Dropped imports"] == gone and "All computers" in show("questions")
    con = sqlite3.connect(hub.config.parent / "t.db"); t = f"memory_{con.execute("SELECT id FROM memories WHERE path='crawler'").fetchone()[0]}"          # by model, also together with the computer
    assert "All models" not in show("questions"); con.execute(f"UPDATE {t}_proposals SET model='maker/big: 5' WHERE id=(SELECT min(id) FROM {t}_proposals WHERE state='waiting')"); con.commit(); con.close()
    for tab, shown in (("questions", 2), ("questions&model=maker%2Fbig%3A%205", 1), ("questions&model=%3F", 1), ("questions&model=", 0), ("questions&model=%3F&by=laptop", 1), ("questions&model=%3F&by=desktop", 0)): assert total(tab) == shown, tab
    assert "All models" in show("questions") and "Unknown model" in show("questions") and "Tick a model" in show("questions&model=") and "&amp;model=maker%252Fbig%253A%25205" in show("questions&open&dropped&model=maker%2Fbig%3A%205&model=%3F")
    con = sqlite3.connect(hub.config.parent / "t.db"); con.execute(f"INSERT INTO {t}_questions(topic,question,author,agent_version,model,created_at,asked_at,closed_at,closed_by,dropped) VALUES('gone','What?','laptop (qwen)','','small','2026','2026','2026','x','no')"); con.commit(); con.close()
    assert parts_of(show("questions&closed&model=small"))["Closed"] == 1 and "What?" in show("questions&closed&model=small") and parts_of(show("questions&closed&model=%3F"))["Closed"] == 0
    assert show("tree&pairs").count('aria-current="page"') >= 2 and 'aria-current="page"><svg' in show("tree&pairs") and 'aria-current="page"><svg' in show("topics")
    page = hub.html("page", path="crawler", tab="choose", after={"action": "choose", "sent": {"project": "crawler", "do": "keep"}, "answer": {"questions": 1, "entries": 1, "conflicts": 1, "known": 0}})[1]; assert "Saved 1 open question and 1 entry." in page and "choose on Conflicts" in page
    con = sqlite3.connect(hub.config.parent / "t.db"); con.executemany("INSERT INTO memory_1_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at) VALUES(?,'note','x','','','laptop','','','2026')", [(f"t{n}",) for n in range(199)]); con.commit(); con.close()
    assert "wait already" in str(propose("one-more", "Something else"))
    q = hub.ui("questions", project="crawler")["open"][0]; assert q["area"] == "raw-data" and 'value="raw-data"' in hub.html("answer", project="crawler", id=q["id"])[1]
    assert hub.call(hub.a, "answer", id=q["id"], answer="Skip them")["status"] == "answered" and hub.call(hub.b, "read", topic="login-pages")["entry"]["area"] == "raw-data"
    hub.ui("add-person", name="anna", projects=[]); hub.sign_in("anna", hub.ui("new-password", id=1)["password"])
    for action in ("proposals", "read-file", "edit-proposal", "choose", "check-github", "pairs", "pair-issues"): assert hub.ui(action, project="crawler")["status"] == 403


def test_importing_once_per_agent(two, hub):
    """/import-memories: the server says how, and refuses the second time for the same agent on the same computer. The button goes when every connected agent has done it. The Settings always have it."""
    laptop, desktop = two; url = f"http://127.0.0.1:{hub.port}"
    offered = lambda: "Import from an agent" in hub.html("page", path="crawler", tab="entries")[1]
    text = lambda *a, **k: re.sub("<[^>]+>", "", hub.html(*a, **k)[1])
    window = lambda: text("page", path="crawler", tab="settings&import")
    did = lambda: {k["name"]: {i["name"]: bool(i["at"]) for i in k["imports"]} for k in hub.ui("open", project="crawler")["computers"]}
    def tell(a, *agents): return json.load(urllib.request.urlopen(urllib.request.Request(f"{url}/connected/crawler", json.dumps({"add": True, "agents": agents}).encode(), {"Authorization": f"Bearer {a[1]}"})))
    said = tell(hub.a, "claude", "qwen"); tell(hub.b, "vibe")
    assert said["imports"] == [{"agent": "claude", "name": "Claude Code", "at": None}, {"agent": "qwen", "name": "Qwen Code", "at": None}] and "imported_at" not in said
    assert offered() and "laptop: Memories not imported yet from Claude Code, Qwen Code." in window() and "/import-memories" in window()
    start = lambda c, agent, **k: c.call(tool="import_memories", client=agent, **k)
    send = lambda c, agent, **k: c.call(tool="propose", client=agent, **{"kind": "decision"} | k)
    go = start(laptop, "claude-code"); assert go["status"] == "go_on" and "Call propose once for each item" in go["how"] and go["sent_already"] == [] and did()["laptop"] == {"Claude Code": False, "Qwen Code": False}          # one that never got going can start again
    assert send(laptop, "claude-code", topic="db", content="Use DuckDB.")["status"] == "proposed"
    end = start(laptop, "claude-code", finished=True); assert end["message"].startswith("1 proposal from Claude Code on laptop waits for you.") and end["message"].endswith("/#/crawler?questions&waiting"), end
    again = start(laptop, "claude-code"); assert again["status"] == "done_already" and "Claude Code on laptop imported its memories into crawler on 20" in again["message"] and "how" not in again, again
    assert did() == {"desktop": {"Mistral Vibe": False}, "laptop": {"Claude Code": True, "Qwen Code": False}} and offered()
    assert re.search(r"Memories imported from Claude Code on \S+\. Not yet from Qwen Code\.", window()) and "Not yet from Qwen Code." in text("ask-agent", project="crawler")
    def flags():
        pages = [re.sub(r"\s+", " ", text("page", path=a, tab=b)) for a, b in (("crawler", "settings&computers"), ("crawler", "work"), ("", "access"))]
        return [p for p in pages if "Questions: " in p and "Agent Memory: " in p] if len(pages) == 3 else []
    shown = flags(); assert len(shown) == 3 and all("Questions: not yet" in p and "Agent Memory: 1 of 2 agents" in p and re.search(r"Imported from Claude Code on \S+ \. Not yet from Qwen Code\.|Imported from Claude Code on \S+\. Not yet from Qwen Code\.", p) for p in shown), shown

    # the same computer, another agent: not refused, and what the first one sent doesn't come in twice
    go = start(laptop, "qwen-cli-mcp-client-MemorAIse"); assert go["status"] == "go_on" and go["sent_already"] == ["db (decision)"] and "DuckDB" not in str(go), go
    assert send(laptop, "qwen-cli-mcp-client-MemorAIse", topic="database", content="use  duckdb")["status"] == "known" and send(laptop, "qwen-cli-mcp-client-MemorAIse", topic="port", content="7400")["status"] == "proposed"
    assert "1 proposal from Qwen Code on laptop waits" in start(laptop, "qwen-cli-mcp-client-MemorAIse", finished=True)["message"] and start(laptop, "qwen-cli-mcp-client-MemorAIse")["status"] == "done_already"
    first = did(); assert first["laptop"] == {"Claude Code": True, "Qwen Code": True} and offered()
    assert start(desktop, "mistral-vibe")["status"] == "go_on" and start(desktop, "mistral-vibe", finished=True)["message"] == "Nothing new to import from Mistral Vibe on desktop." and not offered()          # nothing to send counts too
    at = tell(hub.a)["imports"]; send(laptop, "claude-code", topic="late", content="One more"); assert tell(hub.a)["imports"] == at and all(i["at"] for i in at)          # the day of the first time stays
    tell(hub.b, "claude"); assert offered() and re.search(r"desktop: Memories imported from Mistral Vibe on \S+\. Not yet from Claude Code\.", window()), window()          # one that is connected later is named in the Settings

    # what it read is counted from what waits. Another time only if the user asks, and with all that was sent before
    send(laptop, "claude-code", topic="queue", content="No queue", reason="From memory/MEMORY.md, because it's small"); send(laptop, "claude-code", topic="lint", content="Use ruff", reason="Said in api/CLAUDE.md"); send(laptop, "claude-code", topic="ci", content="Runs at night", reason="CLAUDE.md.")
    end = start(laptop, "claude-code", finished=True, read=["memory/MEMORY.md", "CLAUDE.md", "api/CLAUDE.md", "AGENTS.md", "CLAUDE.md"])["message"]
    assert end.startswith("5 proposals from Claude Code on laptop wait for you. Read: memory/MEMORY.md (1 waiting), CLAUDE.md (1 waiting), api/CLAUDE.md (1 waiting), AGENTS.md (none waiting). 2 items name none of these files. Nothing is saved until you keep it: http"), end
    go = start(laptop, "claude-code", again=True); assert go["status"] == "go_on" and {"queue (decision)", "db (decision)", "port (decision)"} <= set(go["sent_already"]) and start(laptop, "claude-code")["status"] == "done_already"
    shop = hub.memory("shop"); assert hub.call(shop, "import_memories")["status"] == "go_on"          # another project of the same computer
    # a list too says which agent brought it
    (laptop.repo / "TODO.md").write_text("- [ ] Which port?\n"); laptop.call(tool="import_questions", client="claude-code", file="TODO.md")
    shown = flags(); assert len(shown) == 3 and all("Questions: imported" in p and re.search(r"Last imported from a file by Claude Code on \S+", p) for p in shown), shown


def test_importing_a_list(two, hub, tmp_path):
    """/import-questions and memoraise import: the file goes as it is, only from the project's folder, and waits for a person."""
    laptop, _ = two; repo = laptop.repo
    ask = lambda **a: laptop.call(tool="import_questions", **a)
    assert "None here looks like" in str(ask())
    (repo / "docs").mkdir(exist_ok=True); (repo / "open-items.md").write_text("# Open\n- [ ] Which database do we use?\n- [ ] Who may log in?\n- [x] Name of the project\n")
    (repo / "docs/TODO.txt").write_text("- Città: which port?\n", encoding="utf-8"); (repo / "photodocs.md").write_text("x"); (tmp_path / "todo.md").write_text("- Mine?"); (repo / ".todo.md").write_text("- Hidden?"); (repo / "todo.png").write_text("x"); (repo / "link.md").symlink_to(tmp_path / "todo.md"); (repo / "empty.md").write_text(" ")
    said = str(ask()); assert "docs/TODO.txt, open-items.md. Any other" in said, said
    for file, why in {"../../../todo.md": "not in the project's folder", str(tmp_path / "todo.md"): "not in the project's folder", "link.md": "not in the project's folder", ".todo.md": "hidden", "todo.png": "text file", "MemorAIse.project.toml": "text file", "none.md": "no file", "empty.md": "is empty"}.items():
        assert why in str(ask(file=file)), file
    assert hub.ui("proposals", project="crawler")["items"] == [] and "older than the server" in str(hub.call(hub.a, "import_questions", file="open-items.md"))
    got = ask(file="open-items.md", text="- Made up by the AI?"); assert (got["waiting"], got["dropped"]) == (2, 1) and "Found 2 items in open-items.md. 1 more is ticked off" in got["message"] and got["message"].endswith("/#/crawler?questions&waiting"), got
    items = hub.ui("proposals", project="crawler")["items"]; assert len(items) == 2 and {i["source"] for i in items} == {"open-items.md"} and "Made up" not in str(items) and "questions" not in hub.call(hub.b, "get_context")
    assert "Nothing new in open-items.md. 3 items were there already." in ask(file="open-items.md")["message"]
    console = lambda *a, **k: subprocess.run([sys.executable, HERE / "memories.py", "import", *a], cwd=k.get("cwd", repo), env=laptop.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert "Found 1 item in docs/TODO.txt." in console("TODO.txt", cwd=repo / "docs").stdout and "name the file: memoraise import docs/TODO.txt" in console().stderr
    assert not any(i["at"] for k in hub.ui("open", project="crawler")["computers"] for i in k["imports"])


def test_nothing_comes_in_twice(two, hub):
    """What was imported once never comes in again, from any agent, computer or file, also after it was edited, dropped, answered, replaced or retired. A list that holds nothing new can go."""
    laptop, desktop = two; ui = lambda a, **k: hub.ui(a, project="crawler", **k); waiting = lambda: ui("proposals")["items"]
    send = lambda c, agent, topic, content, kind="question": c.call(tool="propose", client=agent, topic=topic, content=content, kind=kind)["status"]
    TODO = "# Open\n- [ ] Which port do we use?\n- [ ] Who may log in?\n- [ ] Which licence?\n"
    (laptop.repo / "TODO.md").write_text(TODO); ask = lambda c, **k: c.call(tool="import_questions", file="TODO.md", **k)
    first = ask(laptop); assert first["waiting"] == 3 and not first["finished"] and "delete the file" not in first["message"]
    page = lambda: re.sub("<[^>]+>", "", hub.html("page", path="crawler", tab="settings&import")[1]); assert "3 items from it still wait" in page()
    again = ask(laptop); assert (again["waiting"], again["known"], again["finished"]) == (0, 3, False)          # all of it still waits
    port, login, licence = waiting()
    ui("edit-proposal", id=port["id"], topic="port", kind="question", content="Is 7400 a good port?"); ui("choose", do="keep", ids=[port["id"]]); ui("choose", do="drop", ids=[login["id"]])
    ui("edit-proposal", id=licence["id"], topic="licence", kind="decision", content="MIT, for now."); ui("choose", do="keep", ids=[licence["id"]])
    ui("answer", id=ui("questions")["open"][0]["id"], answer="Obey it always")
    # edited while it waits, and kept in the same step: neither the old text nor the new one is offered again, not even while it still waits
    assert send(laptop, "claude-code", "photos", "Photos are shown only when asked", "decision") == "proposed"; item = waiting()[0]
    edited = lambda **k: ui("edit-proposal", id=item["id"], topic=k.pop("topic", "photos"), kind=k.pop("kind", "decision"), content="Photos are always shown", **k)
    assert edited() == {} and [i["content"] for i in waiting()] == ["Photos are always shown"]
    for c, agent in ((laptop, "claude-code"), (laptop, "qwen-code"), (desktop, "mistral-vibe")): assert send(c, agent, "photos", "Photos are shown only when asked", "decision") == send(c, agent, "x", "Photos are always shown", "decision") == "known"
    assert send(laptop, "claude-code", "photos", "Something else on them", "decision") == "topic_taken" and send(laptop, "qwen-code", "photos", "Something else on them", "decision") == "proposed" and [i["there"] for i in waiting()] == ["twice", "twice"] and "Keep both<" in hub.html("page", path="crawler", tab="choose")[1]
    ui("choose", do="drop", ids=[waiting()[1]["id"]]); assert waiting()[0]["there"] == ""
    assert edited(keep=True) == {"questions": 0, "entries": 1, "conflicts": 0, "known": 0, "left": 0} and waiting() == [] and "Reload" in edited(keep=True)["error"]
    assert send(desktop, "qwen-code", "photos", "Photos are shown only when asked", "decision") == "known"
    send(laptop, "claude-code", "robots", "Do we obey robots.txt?"); send(laptop, "claude-code", "robots-2", "And for images?"); a, item = waiting(); ui("choose", do="keep", ids=[a["id"]])
    assert "another open question" in edited(topic="robots", kind="question", keep=True)["error"] and waiting()[0]["content"] == "And for images?"          # it can't be kept, so nothing changed
    ui("choose", do="drop", ids=[item["id"]])
    for c, agent in ((laptop, "claude-code"), (laptop, "qwen-code"), (desktop, "mistral-vibe")):
        for text in ("Which port do we use?", "which PORT do we use", "Is 7400 a good port?", "Who may log in?", "Which licence?"): assert send(c, agent, "other", text) == "known", text
        assert send(c, agent, "l", "MIT for now", "decision") == "known"
    (desktop.repo / "TODO.md").write_text(TODO.replace("# Open", "# Questions")); far = ask(desktop); assert (far["waiting"], far["known"], far["finished"]) == (0, 3, True) and "You can delete the file" in far["message"] and (desktop.repo / "TODO.md").exists()
    assert "Nothing from it waits any more" in page() and waiting() == []
    # something new in the same file, and more than fits at once
    (laptop.repo / "TODO.md").write_text(TODO + "".join(f"- [ ] Is step {n} needed?\n" for n in range(203))); more = ask(laptop); assert (more["waiting"], more["known"], more["more"], more["finished"]) == (200, 3, 3, False) and "once more for the rest" in more["message"]
    rest = ask(laptop); assert (rest["waiting"], rest["more"]) == (3, 0)
    assert ui("choose", do="back", ids=[login["id"]]) == {"count": 1}          # a person can still bring it back
    # other projects have their own, and data from before counts as it is
    shop = hub.memory("shop"); assert hub.call(shop, "propose", topic="p", content="Which port do we use?", kind="question")["status"] == "proposed"
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db"); con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; ALTER TABLE memory_2_questions DROP COLUMN important; ALTER TABLE memory_2_questions DROP COLUMN said; ALTER TABLE memory_2_questions DROP COLUMN unclear; ALTER TABLE memory_2_overlaps DROP COLUMN kept_at; ALTER TABLE memory_2_overlaps DROP COLUMN shared; ALTER TABLE memory_2_overlaps DROP COLUMN score; ALTER TABLE memory_2_questions DROP COLUMN times; ALTER TABLE memory_2_proposals DROP COLUMN important; DROP TABLE arrived; ALTER TABLE github DROP COLUMN blocked; PRAGMA user_version=25"); con.close(); hub.start(); hub.sign_in()
    with sqlite3.connect(hub.config.parent / "t.db") as con: assert con.execute("SELECT count(DISTINCT memory_id) FROM arrived").fetchone() == (2,)
    ui("delete")
    with sqlite3.connect(hub.config.parent / "t.db") as con: assert con.execute("SELECT count(DISTINCT memory_id) FROM arrived").fetchone() == (1,)


def test_what_comes_first(hub, github):
    """The Questions page starts with what a person marked, then what holds up other work, then what clashes with something."""
    ui = lambda action, **k: hub.ui(action, project="crawler", **k)
    page = lambda tab="questions": hub.html("page", path="crawler", tab=tab)[1]
    def order(*tabs):
        """The topics in the order in which they stand, in all parts of the menu from top to bottom"""
        found = []
        for text in map(page, tabs or [f"questions&{key}" for key in re.findall(r'href="[^"]+questions&amp;(\w+)"', re.search(r'<nav class="views".*?</nav>', page(), re.S)[0])]):
            at = {t: text.index(f">{t}</b>") for t in topics if f">{t}</b>" in text}; found += sorted(at, key=at.get)
        return found
    topics = ["plain", "login", "colours", "prices", "apples", "zebra", "pears", "pears-2", "mail-text"]
    save = lambda topic, issues=(), **k: hub.call(hub.a, "save", topic=topic, content=f"Text of {topic}", issues=list(issues), **k)
    save("login", [12]); save("mail", [11], depends_on=["login"]); save("prices", [14]); save("zebra")
    ui("connect-github", repo="acme/crawler", token="github_pat_good"); ui("check-github")
    con = sqlite3.connect(hub.config.parent / "t.db")
    for topic in ("plain", "login", "colours", "prices"): con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES(?,'What?','x','','','2026','2026')", (topic,))
    for topic, area in (("apples", "b"), ("mail-text", "a"), ("zebra", "b"), ("pears", ""), ("pears", "a")): con.execute("INSERT INTO memory_1_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at) VALUES(?,'note',?,'',?,'x','','','2026')", (topic, f"{topic} in {area}", area))
    con.commit(); con.close()
    # by itself: login holds up two, prices one, and the rest stays as it was asked. Then what clashes, and the others by area
    assert order() == ["login", "prices", "plain", "colours", "mail-text", "apples", "zebra", "pears"]
    text = page(); assert "Holds up 2 decisions" in text and "Holds up 1 decision<" in text and parts_of(text) == {"Agents' questions": 4, "Imported": 2, "Clashes": 1, "Duplicates": 2} and text.count('aria-pressed="false"') == 4
    # somebody works on it: that comes before the number
    claimed = hub.call(hub.b, "claim", title="Prices", issue=14)["id"]
    with sqlite3.connect(hub.config.parent / "t.db") as con: con.execute("UPDATE memory_1_claims SET repo='acme/crawler'")            # as connect.py says it
    con.close(); assert order()[:2] == ["prices", "login"] and "Somebody works on #14" in page(); hub.call(hub.b, "release", id=claimed, done=False)
    # an issue that is closed holds up nothing
    issue = next(i for i in github.issues["acme/crawler"] if i["number"] == 14); issue["state"] = "closed"; ui("check-github"); assert order()[:2] == ["login", "plain"] and "Holds up 1 decision<" not in page(); issue["state"] = "open"; ui("check-github")
    # what a person marks is above all else, also when it was imported
    ids = {q["topic"]: q["id"] for q in ui("questions")["open"]}; items = {i["topic"]: i["id"] for i in ui("proposals")["items"]}
    mark = lambda of, important=True, **k: ui("mark-important", of=of, important=important, **k)
    assert mark("question", id=ids["colours"]) == {"changed": [ids["colours"]]} and mark("proposal", ids=[items["apples"], items["mail-text"]])["changed"] == sorted([items["apples"], items["mail-text"]])
    assert order() == ["colours", "mail-text", "apples", "login", "prices", "plain", "zebra", "pears"] and parts_of(page())["Important"] == page().count('aria-pressed="true"') == 3 and "Imported" not in parts_of(page()) and 'name="ids"' not in page()
    assert order("questions&area=b") == ["apples"] and "important" not in str(hub.call(hub.a, "questions")) and "important" not in str(hub.call(hub.a, "get_context"))
    assert mark("proposal", ids=[items["apples"], items["zebra"]])["changed"] == [items["zebra"]] and mark("proposal", False, ids=[items["zebra"]])["changed"] == [items["zebra"]] and order()[0:3] == ["colours", "mail-text", "apples"]
    assert "Tick at least one" in mark("proposal", ids=[])["error"] and "Reload" in mark("question", id=999)["error"]
    # the mark stays when an agent asks again, and goes along when an imported question is kept
    ui("edit-proposal", id=items["apples"], topic="apples", kind="question", content="Apples?", keep=True); assert {q["topic"] for q in ui("questions")["open"] if q["important"]} == {"colours", "apples"}
    ui("drop-question", id=ids["colours"], reason="no"); assert "Reload" in mark("question", id=ids["colours"])["error"]


def test_data_from_before_the_mark(hub, tmp_path):
    """Data version 27, of 0.56.0, only lacks what is important."""
    hub.stop(); con = sqlite3.connect(tmp_path / "t.db"); con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; PRAGMA user_version=27"); con.close(); hub.start(); hub.sign_in()
    assert hub.ui("questions", project="crawler")["open"] == [] and hub.ui("proposals", project="crawler")["items"] == []


def test_same_topic_from_several_agents(two, hub):
    """The same fact in other words can't be recognised. What has the same topic stands together and is settled at once: one is kept, both are, or one text is made of them."""
    laptop, desktop = two; ui = lambda a, **k: hub.ui(a, project="crawler", **k); waiting = lambda **k: ui("proposals", **k)["items"]
    send = lambda c, agent, topic, content, kind="decision", **k: c.call(tool="propose", client=agent, topic=topic, content=content, kind=kind, **k)["status"]
    agents = (laptop, "claude-code"), (laptop, "qwen-code"), (desktop, "mistral-vibe"); page = lambda tab="questions", **k: hub.html("page", path="crawler", tab=tab, **k)[1]
    text = lambda x: " ".join(re.sub("<[^>]+>", " ", x).split()); saved = lambda topic: hub.call(hub.a, "read", topic=topic).get("entry"); done = {"questions": 0, "entries": 0, "conflicts": 0, "known": 0, "left": 0}
    def all_send(topic, *texts, kind="decision"):
        for (c, agent), x in zip(agents, texts): assert send(c, agent, topic, x, kind, reason=f"In {agent}.md") == "proposed"
        return [i["id"] for i in waiting() if i["topic"] == topic]
    port, login = all_send("port", "Port 7400", "We use port 7400", "The server listens on 7400"), all_send("login", "Behind a login?", "Who logs in?", kind="question")
    assert send(laptop, "claude-code", "port", "It is port 7400") == "topic_taken" and send(laptop, "claude-code", "port", "Which port in tests?", "question") == "proposed"          # a question is something else
    send(laptop, "claude-code", "retries", "How many?", "question"); send(laptop, "claude-code", "cache", "Keep it a day"); now = page("questions&twice"); assert "<mark>server</mark> <mark>listens</mark>" in now and "<mark>7400" not in now and now.count("Keep this one") == 5 and "Keep all 3<" in now and "Keep both<" in now and parts_of(now) == {"Imported": 3, "Duplicates": 5}
    # many at once: the clear ones are kept, and the others wait
    many = ui("choose", do="keep", ids=[i["id"] for i in waiting()]); assert many == done | {"questions": 2, "entries": 1, "left": 5} and len(waiting()) == 5
    assert "5 items still wait" in text(page(after={"action": "choose", "sent": {"do": "keep", "ids": [1]}, "answer": many}))
    # one is kept, and the others can be brought back
    assert ui("choose", do="keep", id=port[1], drop=[port[0], port[2], 999])["error"] and saved("port") is None and len(waiting()) == 5
    one = ui("choose", do="keep", id=port[1], drop=[port[0], port[2]]); assert one == done | {"entries": 1} and saved("port")["content"] == "We use port 7400" and saved("port")["author"].startswith("laptop (qwen-code")
    assert [i["dropped"] for i in waiting(dropped=True)] == ["Another text on port was kept"] * 2 and "The other 2 texts are under" in text(page(after={"action": "choose", "sent": {"do": "keep", "id": port[1], "drop": [port[0], port[2]]}, "answer": one}))
    # both, each with its own topic
    window = hub.html("own-topics", project="crawler", ids=login)[1]; assert 'value="login"' in window and 'value="login-2"' in window
    for topics, says in ((["login", "Login"], "its own topic"), (["login"], "its own topic"), (["login", "test-port"], ""), (["login", "!"], "1 to 100")):
        if says: assert says in ui("own-topics", ids=login, topics=topics)["error"]
    assert ui("own-topics", ids=login, topics=["login", "retries"])["error"].startswith("There is already another open question on retries") and [i["topic"] for i in waiting()] == ["login", "login"]
    assert ui("own-topics", ids=login[::-1], topics=["who-logs-in", "login"]) == done | {"questions": 2} and {q["topic"]: q["question"] for q in ui("questions")["open"]} == {"retries": "How many?", "login": "Behind a login?", "who-logs-in": "Who logs in?"}
    # one text of them, by the person
    store = all_send("storage", "DuckDB", "We store in DuckDB, one file per crawl"); window = hub.html("merge-proposals", project="crawler", ids=store)[1]
    assert "DuckDB\nWe store in DuckDB, one file per crawl</textarea>" in window and "Only text 2, on laptop (qwen-code)" in text(window).replace("in a file on", "on") and "In claude-code.md. In qwen-code.md." in window
    part = lambda **k: hub.html("suggested_text", project="crawler", ids=store, waiting=True, **k)[1]; assert ">We store in DuckDB, one file per crawl</textarea>" in part(use=str(store[1]), changed="use")
    merged = ui("edit-proposal", id=store[0], topic="storage", kind="decision", content="DuckDB, one file per crawl", area="data", reason="Both say so", keep=True, drop=store[1:]); assert merged == done | {"entries": 1}
    assert (saved("storage")["content"], saved("storage")["reason"], saved("storage")["area"]) == ("DuckDB, one file per crawl", "Both say so", "data") and waiting() == [] and waiting(dropped=True)[-1]["dropped"] == "Merged into storage"
    assert "Reload" in hub.html("merge-proposals", project="crawler", ids=store)[1] or hub.html("merge-proposals", project="crawler", ids=store)[0] != 200
    for c, agent in agents: assert send(c, agent, "storage", "DuckDB") == send(c, agent, "storage", "DuckDB, one file per crawl") == "known"
    # a group stays whole: over the pages, with a star, and when a filter shows only one of its computers
    for n in range(12): all_send(f"t{n:02}", f"One {n}", f"Two {n}", f"Three {n}")
    assert "Page 1 of 2" in page("questions&twice") and page("questions&twice").count("Keep this one") == 30 and page("questions&twice&2").count("Keep this one") == 6 and page("questions&twice&by=desktop").count("Keep this one") == 30
    star = waiting()[-1]["id"]; ui("mark-important", of="proposal", id=star, important=True); now = page(); assert parts_of(now)["Important"] == 3 and text(now).count("Two 11") == 1 and "Two 11" not in page("questions&twice") + page("questions&twice&2")
    send(laptop, "claude-code", "port", "Port 7500"); send(laptop, "qwen-code", "port", "Port 7600"); assert "what you keep goes to the Conflicts page" in page("questions&twice")
    how = laptop.call(tool="import_memories", client="claude-code", again=True); assert "t01 (decision)" in how["sent_already"] and "in other words" in how["how"]


def test_items_that_say_the_same(tmp_path):
    """Why a topic is there twice. True duplicates go by themselves at the next start. One button settles the others: one text of each stays, with what only the shorter one says."""
    h = Hub(tmp_path, vectors=True)
    h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"'))
    h.start(); h.sign_in(); a = h.memory("crawler"); f = {"laptop": a, "desktop": h.file("crawler", "desktop")}; ui = lambda x, **k: h.ui(x, project="crawler", **k); found = lambda: ui("search-doubles") and ui("doubles")["groups"]
    def send(topic, *texts, reason="In CLAUDE.md", kind="decision", by=(("laptop", "claude-code"), ("desktop", "claude-code"), ("laptop", "qwen-code"))):
        for (c, agent), text in zip(by, texts): assert h.call((*f[c], agent), "propose", topic=topic, content=text, kind=kind, reason=reason)["status"] == "proposed"
    text = lambda tab="questions": " ".join(re.sub("<[^>]+>", " ", h.html("page", path="crawler", tab=tab)[1]).split()); waiting = lambda: {i["content"]: i["id"] for i in ui("proposals")["items"]}
    send("database", "The data is in DuckDB", "All of the crawled data is kept in DuckDB"); send("robots", "We obey the robots file", "The robots file is not obeyed", "Always obey what the robots file says")
    send("speed", "Be fast", "Speed matters", reason="From MEMORY.md"); send("render", "Render once", "Render it a single time", by=(("laptop", "claude-code"), ("laptop", "qwen-code")), reason="")
    now = text(); assert "Same file, CLAUDE.md, read by claude-code on laptop and desktop." in now and "Same file, CLAUDE.md, read by claude-code on laptop and desktop and qwen-code on laptop." in now
    assert "The same agent on different computers: claude-code on laptop and desktop." in now and "Different agents on the same computer: claude-code on laptop and qwen-code on laptop." in now
    assert "4 topics came several times" in now
    # the same text, from before it was recognised
    con, t = sqlite3.connect(tmp_path / "t.db"), "memory_1"; h.call(a, "save", topic="port", content="Port 7400."); h.stop()
    for topic, content in (("speed", "be FAST!"), ("port", "port 7400"), ("port", "Port 7500")): con.execute(f"INSERT INTO {t}_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at) VALUES(?,'decision',?,'','','laptop (qwen-code)','','','2026-12-31T10:00:00+00:00')", (topic, content))
    con.commit(); con.close(); ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeSubjects); threading.Thread(target=ep.serve_forever, daemon=True).start()
    try:
        h.start(); h.sign_in(); left = waiting(); assert "be FAST!" not in left and "port 7400" not in left and {"Port 7500", "Be fast"} <= set(left)
        assert {i["dropped"] for i in ui("proposals", dropped=True)["items"]} == {"Duplicate of the one from laptop (claude-code) on speed", "Duplicate of the current entry on port"}
        # the stand-in finds all on one subject equal, so only the words decide here
        topic = {i["id"]: i["topic"] for i in ui("proposals")["items"]}; by = {topic[g["ids"][0]]: g for g in found()}
        assert by["database"]["text"] == "All of the crawled data is kept in DuckDB" and by["database"]["added"] == [] and by["robots"]["doubts"] and found()[0]["doubts"] and "port" not in by
        page = h.html("page", path="crawler", tab="doubles")[1]; assert page.count('name="ids"') == page.count(" checked") == len(by) and "May contradict" in page and "<mark>" in page and "The text that stays" in page
        key = {t: "-".join(map(str, g["ids"])) for t, g in by.items()}; everything = {f"text-{key[t]}": g["text"] for t, g in by.items()}
        before = ui("proposals")["items"]; done = ui("settle-doubles", ids=list(key.values()), **everything | {f"text-{key['speed']}": "Speed matters most"}); assert done["stay"] == len(by) and len(done["made"]) >= 1
        now = waiting(); assert ui("doubles")["groups"] == [] and "There are no duplicates" in text("doubles") and "All of the crawled data is kept in DuckDB" in now and "Speed matters most" in now and len(ui("proposals")["items"]) == len({i["topic"] for i in before})
        new = next(i for i in ui("proposals")["items"] if i["topic"] == "speed"); assert new["author"].startswith(("laptop", "desktop")) and new["reason"] == "From MEMORY.md" and all(i["content"] in {x["content"] for x in ui("proposals", dropped=True)["items"]} | set(now) for i in before)
        told = h.html("page", path="crawler", tab="questions", after={"action": "settle-doubles", "sent": {}, "answer": done})[1]; assert f"Removed {len(before) - len(now)} duplicates. " in told and "Undo" in told
        assert ui("settle-doubles", undo=done) == {"back": len(done["gone"])} and sorted(i["content"] for i in ui("proposals")["items"]) == sorted(i["content"] for i in before) and "Reload" in ui("settle-doubles", undo=done)["error"]
        assert "Tick at least one" in ui("settle-doubles", ids=[])["error"] and "must have 1 to" in ui("settle-doubles", ids=[key["speed"]], **{f"text-{key['speed']}": "x" * 9000})["error"] and len(ui("proposals")["items"]) == len(before)
        ui("settle-doubles", ids=list(key.values()), **everything)
        # the current entry says it already, so nothing of it stays
        h.call(a, "save", topic="storage", content="The crawled data is kept in one place"); send("storage", "Crawled data is kept in one place"); g, = found(); assert (g["entry"]["topic"], g["text"]) == ("storage", "") and "The current entry says this already" in text("doubles")
        ui("settle-doubles", ids=["-".join(map(str, g["ids"]))]); assert not [i for i in ui("proposals")["items"] if i["topic"] == "storage"] and ui("proposals", dropped=True)["items"][-1]["dropped"] == "The current entry on storage says it already"
    finally: ep.shutdown(); ep.server_close(); h.stop()


def test_the_same_under_other_topics(tmp_path):
    """Items that say the same under different topics are one group with one topic to choose. What is only near, or on another subject, is never ticked."""
    h = Hub(tmp_path, vectors=True); h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"')); ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeSubjects); threading.Thread(target=ep.serve_forever, daemon=True).start()
    try:
        h.start(); h.sign_in(); a, b = h.memory("crawler"), h.file("crawler", "desktop"); ui = lambda x, **k: h.ui(x, project="crawler", **k); found = lambda: ui("search-doubles") and ui("doubles")["groups"]; page = lambda tab: h.html("page", path="crawler", tab=tab)[1]
        send = lambda who, topic, text, kind="decision": h.call(who, "propose", topic=topic, content=text, kind=kind)["status"]
        assert "Look for duplicates" not in page("questions")
        assert {send(a, "robots", "A robots file without a change in 7 days counts as old. A large one means nothing is crawled."), send(b, "robots-txt", "No change in 7 days: the robots file counts as old."), send(b, "storage", "All crawled data is kept in DuckDB."), send(a, "may we", "Does the robots file count when it is old?", "question")} == {"proposed"}
        assert "Look for duplicates" in page("questions") and "came several times" not in page("questions")
        g, = found(); assert g["topics"] == ["robots", "robots-txt"] and g["sure"] and g["added"] == g["doubts"] == [] and len(g["ids"]) == 2
        # the Decision tree says so for what it shows, and leads to this group alone, and back
        key = "-".join(map(str, g["ids"])); said = h.html("same_ones", project="crawler", ids=g["ids"][:1])[1]; assert "<b>robots</b> and <b>robots-txt</b> say nearly the same." in said and f"doubles&amp;{key}" in said, said
        assert "Compare them" not in h.html("same_ones", project="crawler", ids=[10**6])[1]
        alone = page(f"doubles&{key}"); assert alone.count('name="ids"') == alone.count(" checked") == 1 and "Back to the Decision tree" in alone and "Back to the Decision tree" not in page("doubles")
        key = "-".join(map(str, g["ids"])); text = page("doubles"); assert "Different topics" in text and f'name="topic-{key}"' in text and " checked" in text
        # any other topic, also a new one. One that holds something keeps it, and the text waits under Clashes
        was = sorted((i["topic"], i["content"]) for i in ui("proposals")["items"]); done = ui("settle-doubles", ids=[key], **{f"text-{key}": g["text"], f"topic-{key}": "Robots  Rules"}); assert done["differ"] == 0 and ("robots-rules", g["text"]) in [(i["topic"], i["content"]) for i in ui("proposals")["items"]]; ui("settle-doubles", undo=done)
        h.call(a, "save", topic="rules", content="Be polite"); httpx2.post(f"http://127.0.0.1:{h.port}/questions/crawler", json={"topic": "log-in", "question": "Does the crawler log in to shops?"}, headers={"Authorization": f"Bearer {a[1]}"})
        text = page("doubles"); assert all(f'data-name="{x}"' in text for x in ("robots", "robots-txt", "storage", "rules", "log-in")) and "has a current entry" in text and "open question" in text and "Create new" in text
        done = ui("settle-doubles", ids=[key], **{f"text-{key}": g["text"], f"topic-{key}": "rules"}); assert done["differ"] == 1 and h.call(a, "read", topic="rules")["entry"]["content"] == "Be polite" and next(i for i in ui("proposals")["items"] if i["topic"] == "rules")["there"] == "differs"
        told = h.html("page", path="crawler", tab="doubles", after={"action": "settle-doubles", "sent": {}, "answer": done})[1]; assert "1 of them is on a topic that holds something else already" in told and "questions&amp;clash" in told
        ui("settle-doubles", undo=done); assert sorted((i["topic"], i["content"]) for i in ui("proposals")["items"]) == was
        before = [(i["topic"], i["content"]) for i in ui("proposals")["items"]]; done = ui("settle-doubles", ids=[key], **{f"text-{key}": g["text"], f"topic-{key}": "robots-txt"})
        assert [(i["topic"], i["content"]) for i in ui("proposals")["items"] if i["topic"].startswith("robots")] == [("robots-txt", g["text"])] and found() == []
        ui("settle-doubles", undo=done); assert sorted((i["topic"], i["content"]) for i in ui("proposals")["items"]) == sorted(before)
        # a current entry on another topic says it already
        h.call(a, "save", topic="database", content="DuckDB keeps all of the crawled data, one file for each project"); g = next(g for g in found() if g["entry"]); assert g["topics"] == ["storage"] and g["entry"]["topic"] == "database" and "Current entry on database" in page("doubles")
        key = str(g["ids"][0]); ui("settle-doubles", ids=[key], **{f"entry-{key}": "database"}); assert ui("proposals", dropped=True)["items"][0]["dropped"] == "The current entry on database says it already"
        # only near: another number is no duplicate, so it isn't ticked
        send(a, "retries", "A failed robots page is tried 3 times"); send(b, "attempts", "A failed robots page is tried 5 times"); g = next(g for g in found() if "retries" in g["topics"]); assert "attempts" in g["topics"] and g["doubts"] and not g["sure"]
    finally: ep.shutdown(); ep.server_close(); h.stop()


def test_differs_from_the_current_entry(two, hub):
    """An imported item on a topic that has an entry: both texts are there to compare, and the entry is replaced only if the person says so."""
    laptop, desktop = two; ui = lambda a, **k: hub.ui(a, project="crawler", **k); page = lambda **k: hub.html("page", path="crawler", tab="questions", **k)[1]; item = lambda: next(i for i in ui("proposals")["items"] if i["topic"] == "code-style")
    laptop.call(tool="save", topic="code-style", content="Lines have 100 characters", reason="Fits a laptop")
    propose = lambda text: desktop.call(tool="propose", topic="code-style", content=text, kind="decision", reason="In CLAUDE.md")["status"]; assert propose("Lines have 120 characters") == "proposed"
    i, text = item(), page(); assert (i["there"], i["now"]["content"]) == ("differs", "Lines have 100 characters") and "<b>Current entry: </b>Lines have 100 characters" in text and "<mark>120</mark>" in text and "<mark>100</mark>" in text and "Fits a laptop" in text and 'aria-label="Keep code-style"' not in text
    done = ui("choose", do="keep", id=i["id"], replaces=i["now"]["id"]); assert done["entries"] == 1 and not done["conflicts"] and laptop.call(tool="read", topic="code-style")["entry"]["content"] == "Lines have 120 characters"
    assert "Replaced the current entry" in page(after={"action": "choose", "sent": {"do": "keep", "id": i["id"], "replaces": i["now"]["id"]}, "answer": done}) and "Lines have 100 characters" in str(laptop.call(tool="history", topic="code-style"))
    # another one changed the entry in the meantime: nothing is replaced unseen
    assert propose("Lines have 140 characters") == "proposed"; i = item(); seen = i["now"]["id"]; laptop.call(tool="save", topic="code-style", content="Lines have 80 characters", replaces=seen)
    assert ui("choose", do="keep", id=i["id"], replaces=seen)["conflicts"] == 1 and laptop.call(tool="read", topic="code-style")["entry"]["content"] == "Lines have 80 characters"
    # changed first, with and without the tick
    assert propose("Lines have 90 characters") == "proposed"; i = item(); change = lambda **k: ui("edit-proposal", id=i["id"], topic="code-style", kind="decision", content="Lines have 95 characters", keep=True, **k)
    window = hub.html("edit-proposal", project="crawler", id=i["id"], replaces=[str(i["now"]["id"])])[1]; assert 'name="replaces"' in window and " checked" in window and " checked" not in hub.html("edit-proposal", project="crawler", id=i["id"])[1]
    assert change(replaces=[str(i["now"]["id"])])["entries"] == 1 and laptop.call(tool="read", topic="code-style")["entry"]["content"] == "Lines have 95 characters"


def test_one_text_of_several():
    """The long text stays, and gets what only the short one says. The distances are given here: how well real models do is measured outside the tests."""
    import server
    near = lambda a, b: 0.05 if len(set(server.roots(a)) & set(server.roots(b))) * 2 >= len(set(server.roots(a))) else 0.5
    one = lambda *texts: server.one_text(texts, near, server.SAME["embeddinggemma"])
    long = "Invoices show one currency, always: no second column. Old invoices stay visible, and every change is refused. Redirects are followed up to 10 hops."
    assert one("Invoices show one currency.", long) == one(long, "Invoices show one currency.") == (long, [], [])
    assert one(long, "Invoices show one currency. Pictures load at the end;") == (long + "\nPictures load at the end.", ["Pictures load at the end."], [])
    text, added, doubts = one(long, "Redirects are followed up to 5 hops"); assert added == ["Redirects are followed up to 5 hops."] and doubts[0][1].endswith("10 hops.")
    assert one(long, "Pictures load at the end.", "At the end pictures load.")[1] in (["Pictures load at the end."], ["Pictures load at the end.", "At the end pictures load."])
    for a, b in (("Retry 3 times", "Try again 5 times"), ("We store it in DuckDB", "We store it in SQLite"), ("Speed matters more than memory", "Memory matters more than speed"), ("The crawl is breadth first.", "The crawl is depth first."), ("Cookies are not kept", "Cookies are kept")): assert server.clash(a, b, b, 0.05) and server.clash(b, a, a, 0.05), a
    for a, b in (("Retry failed pages 3 times.", "A failed page is tried again three times."), ("Tests don't use the network", "Never use the network in tests"), ("Images are not downloaded.", "Images are never downloaded."), ("After 3 slow answers in a row the crawler waits 10 seconds.", "The crawler waits 10 seconds after 3 slow answers in a row."), ("The robots file of a site is always obeyed", "Always obey the robots file of a site"),
        ("Put the limit in every ticket, and see a ticket without it as worth fixing.", "Put the limit in every ticket; a ticket without it is worth fixing; an order that stops at night is filed by its number, not as random.")): assert not server.clash(a, b, b, 0.05), a


def test_project_files_are_read_once(two, hub):
    """CLAUDE.md is the same on every computer, so the next agent skips it until it changes. Its hash is sent, never the file."""
    laptop, desktop = two; ask = lambda c, agent, **k: c.call(tool="import_memories", client=agent, **k)
    for c in two: (c.repo / "CLAUDE.md").write_bytes(b"Use DuckDB\n" if c is laptop else b"Use DuckDB\r\n")          # Git writes other line ends on Windows
    assert ask(laptop, "claude-code")["skip_files"] == []; ask(laptop, "claude-code", finished=True, read=["CLAUDE.md", "/home/x/.claude/MEMORY.md", "../../secret"])
    assert ask(laptop, "qwen-code")["skip_files"] == ask(desktop, "claude-code")["skip_files"] == ["CLAUDE.md"] and ask(laptop, "claude-code", again=True)["skip_files"] == []
    done = ask(desktop, "claude-code", finished=True, read=["MEMORY.md"])["message"]; assert "Not read again, because it was imported before and is still the same: CLAUDE.md." in done
    (desktop.repo / "CLAUDE.md").write_text("Use SQLite\n"); assert ask(desktop, "qwen-code")["skip_files"] == [] and "Not read again" not in ask(desktop, "qwen-code", finished=True, read=["CLAUDE.md"])["message"]
    assert hub.call((*hub.a, "mistral-vibe"), "import_memories")["skip_files"] == []          # an older connector sends none


def test_older_python():
    """What runs on other computers needs only 3.8, and the server 3.11. Newer Pythons don't notice what older ones can't read."""
    uv = lambda v: shutil.which("uv") and subprocess.run(["uv", "python", "find", "--no-python-downloads", v], capture_output=True, text=True, cwd="/").stdout.strip()
    found = {v: shutil.which(f"python{v}") or uv(v) for v in ("3.8", "3.9", "3.10", "3.11")}
    if not any(found.values()): pytest.skip("no older Python here")
    small = ["connect.py", "memories.py", *(f"agents/{f.name}" for f in (HERE / "agents").glob("*.py"))]
    for v, python in found.items():
        if python: subprocess.run([python, "-c", "import ast, sys\nfor f in sys.argv[1:]: ast.parse(open(f, encoding='utf-8').read(), f)", *small, *(["server.py", "lance_copy.py", "dashboard/parts.py", "dashboard/pages.py"] if v == "3.11" else [])], cwd=HERE, check=True)


def test_scanning_github(hub, github, two):
    """Issues, also closed ones, are suggested for decisions and questions, with what the clones know. Nothing changes until a person says so."""
    laptop, _ = two
    github.issues["acme/crawler"] += [an_issue(9, "Rotate old gzip crawl files"), an_issue(8, "Login for the admin pages"), an_issue(7, "Something else"), an_issue(6, "Rotate crawl files by day") | {"state": "closed"}]
    assert "isn't connected" in hub.ui("check-github", project="crawler")["error"] and "Connect GitHub in the" in hub.html("page", path="crawler", tab="tree")[1]
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good")
    ids = {t: hub.call(hub.a, "save", topic=t, content=c, **k)["id"] for t, c, k in (("rate", "Two requests a second, as in #14.", {}), ("retention", "Rotate the gzip files of a crawl after 90 days", {}), ("theme", "Dark by default", {"issues": [11]}),
           ("throttle", "Wait between two hosts", {}), ("color", "Blue", {}), ("note", "See #14", {"kind": "note"}), ("far", "As in other/repo#7 and https://github.com/acme/crawler/issues/8", {}))}
    assert laptop.call(tool="propose", topic="own", content="From its own memory", kind="note")["status"] == "proposed" and hub.ui("open", project="crawler")["proposals"] == [{"author": "laptop (claude-code)", "n": 1}]      # through the connector
    laptop.hook("start"); laptop.git("switch", "-qc", "14-throttle"); laptop.commit("Wait between hosts"); laptop.hook("stop")
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db"); con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES('admin-login','Which login do the admin pages get?','x','','','2026','2026')"); con.commit(); con.close(); hub.start()
    hub.sign_in(); before = len(github.asked); assert hub.ui("check-github", project="crawler")["waiting"] == 5 and any("state=all" in a[1] for a in github.asked[before:])
    def pairs(view="waiting"):
        found = {}
        for p in hub.ui("pairs", project="crawler")[view]: found.setdefault(p["topic"], {})[p["issue"]] = p
        return found
    d, found, asked = hub.ui("pairs", project="crawler"), pairs(), len(github.asked)
    assert (d["read"], d["clones"], d["compared"]) == (7, ["laptop"], 7) and d["waiting"][0]["sure"] and not d["waiting"][-1]["sure"]
    assert found["rate"][14]["sure"] and set(found["retention"]) == {9} and not found["retention"][9]["sure"] and set(found["retention"][9]["words"]) == {"rotate", "gzip", "crawl"}
    assert found["throttle"][14]["local"] == ["branch 14-throttle on laptop"] and "host" in found["throttle"][14]["words"]               # only its branch says so
    assert set(found["far"]) == {8} and found["far"][8]["sure"] and 8 in found["admin-login"] and not {"theme", "color", "note"} & set(found)
    page = hub.html("page", path="crawler", tab="tree&pairs")[1]; assert "Both are about" in page and page.count("The text names #") == 2 and f"GitHub issues ({len(d['waiting'])})" in hub.html("page", path="crawler", tab="tree")[1]
    assert f"- {len(d['waiting'])} GitHub issues suggested for a decision or question: http" in hub.call(hub.a, "get_context", all_notes=True)["to_do"]
    q = hub.ui("questions", project="crawler")["open"][0]["id"]; pair = lambda do, *ids: hub.ui("pair-issues", project="crawler", do=do, ids=ids)
    assert pair("link", f"entry:{ids['rate']}:14", f"entry:{ids['theme']}:14", f"question:{q}:8", "entry:999:8") == {"count": 3, "changed": 1}
    tree = {e["topic"]: e.get("issues") for e in hub.ui("tree", project="crawler")["decisions"]}; assert tree["rate"] == [14] and tree["theme"] == [11, 14] and hub.ui("questions", project="crawler")["open"][0]["issues"] == [8]
    page = hub.html("page", path="crawler", tab="tree")[1]; assert "Dark by default" in page and "issues/11" in page and "issues/14" not in page and "rate" not in pairs() and set(pairs("linked")["theme"]) == {11, 14} and "Unlink theme and #11" in hub.html("page", path="crawler", tab="tree&pairs")[1]           # 14 is being built on the laptop
    # what is removed is never suggested again, also not for a new version or under another name, unless somebody undoes it or links it by hand
    kept = f"entry:{ids['retention']}:9"; pair("remove", kept, f"entry:{ids['theme']}:11"); assert "retention" not in pairs() and set(pairs("linked")["theme"]) == {14}
    pair("back", kept); assert 9 in pairs()["retention"]; pair("remove", kept)
    old = next(e for e in hub.ui("entries", project="crawler")["entries"] if e["topic"] == "retention"); hub.call(hub.a, "save", topic="retention", content=old["content"] + " As in #9.", kind="decision", replaces=old["id"])
    assert "retention" not in pairs(); new = next(e for e in hub.ui("entries", project="crawler")["entries"] if e["topic"] == "retention")["id"]
    kept = f"entry:{new}:9"; pair("back", kept); assert 9 in pairs()["retention"]; pair("link", kept); assert 9 in pairs("linked")["retention"] and "retention" not in pairs()
    hub.ui("set-issues", project="crawler", of="entry", id=new, issues=[]); assert "retention" not in pairs() and "retention" not in pairs("linked")
    # an issue in the reason is often only an example
    hub.call(hub.a, "save", topic="reasoned", content="Sessions store what they decide", reason="As happened with #7", kind="decision"); assert "reasoned" not in pairs()
    # a new decision is compared without asking GitHub, and one that is replaced is a new one
    hub.call(hub.a, "save", topic="last", content="As in #7", kind="decision"); assert set(pairs()["last"]) == {7} and len(github.asked) == asked and {a[0] for a in github.asked} == {"GET", "ONLY ASKS"}
    for wrong in (["entry:1"], ["brief:1:2"], [5], ["entry:1:99999999"], []): assert "error" in pair("link", *wrong)
    assert "error" in pair("drop", kept)
    github.broken = 500; assert hub.ui("check-github", project="crawler")["problem"] and pairs()


def test_decided_not_built_yet(hub, github):
    """The tree lists the decisions with an open issue that is free, and the window of a decision says what GitHub last said of its issues. A closed issue, or none, is never taken for more than that."""
    page = lambda tab="tree&next": hub.html("page", path="crawler", tab=tab)[1]
    states = lambda: {d["topic"]: [(i["issue"], i["state"]) for i in d["on_github"]] for d in hub.ui("tree", project="crawler")["decisions"]}
    github.issues["acme/crawler"].append(an_issue(9, "Old <b>one</b>") | {"state": "closed"})
    for topic, issues in (("open", [14]), ("closed", [9]), ("both", [9, 12]), ("none", []), ("odd", [13, 999])): hub.call(hub.a, "save", topic=topic, content=f"Text of {topic}", issues=issues)      # 13 is a pull request
    window = lambda topic: hub.html("opened", project="crawler", topic=topic)[1]
    text = page(); assert "Connect GitHub in the" in text and "Text of" not in text and "Build next (0)" in text and set(map(len, states().values())) == {0} and "Belongs to" in window("both")            # not connected
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); hub.ui("check-github", project="crawler")
    assert states() == {"open": [(14, "open")], "closed": [(9, "closed")], "both": [(9, "closed"), (12, "open")], "none": [], "odd": [(13, ""), (999, "")]}
    text = page(); assert "Build next (2)" in text and "Text of open" in text and "Text of both" in text and not any(f"Text of {t}" in text for t in ("closed", "none", "odd"))
    assert "(closed)" in window("closed") and "Old &lt;b&gt;one" in window("closed") and "(open)" in window("both") and "(closed)" in window("both") and window("odd").count("(state unknown)") == 2
    text = page("tree&next"); assert "Text of both" in text and "1 decision without an issue and 1 decision whose issue is closed" in text
    every = github.issues["acme/crawler"]; check = lambda: hub.ui("check-github", project="crawler")
    next(i for i in every if i["number"] == 14)["state"] = "closed"; check(); assert states()["open"] == [(14, "closed")] and "Build next (1)" in page()
    next(i for i in every if i["number"] == 14)["state"] = "open"; check(); assert states()["open"] == [(14, "open")]
    every.append(an_issue(15, "New")); check(); hub.call(hub.a, "save", topic="new", content="x", issues=[15]); assert states()["new"] == [(15, "open")]
    next(i for i in every if i["number"] == 15)["state"] = "closed"; check(); assert states()["new"] == [(15, "closed")]                          # it came after the scan
    every[:] = [i for i in every if i["number"] != 12]; check(); assert states()["both"] == [(9, "closed"), (12, "")]
    github.broken = 500; check(); assert "GitHub could not be read" in page("tree&not-built") and states()["open"] == [(14, "open")]
    github.broken = 0; every[:] = []; check(); assert "no decision has an open issue" in page("tree&next") and "Text of open" not in page()


def test_github_is_followed_by_itself(hub, github, monkeypatch):
    """Nobody asks for a check here: the server reads new titles, labels and states by itself, with few requests, and an open page can tell that something changed."""
    monkeypatch.setenv("MEMORAISE_GITHUB_PAUSE", "0.3"); hub.stop(); hub.start(); hub.sign_in()
    every, at = github.issues["acme/crawler"], iter(range(10, 60)); every.append(an_issue(9, "Old", ["bug"]) | {"state": "closed"})
    def change(n, **what): next(i for i in every if i["number"] == n).update(what, updated_at=f"2027-01-01T00:00:{next(at)}Z")
    def until(yes):
        for _ in range(60):
            if yes(): return
            time.sleep(.1)
        assert False
    stamp = lambda: hub.ui("synced", project="crawler")["stamp"]
    tree = lambda: {i["issue"]: (i["title"], i["state"]) for d in hub.ui("tree", project="crawler")["decisions"] for i in d["on_github"]}
    hub.call(hub.a, "save", topic="t", content="Text", issues=[9, 12, 14, 20]); hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); until(lambda: tree()[9][1] == "closed")
    time.sleep(1); github.asked.clear(); before = stamp(); time.sleep(1); assert stamp() == before and all("state=open" in a[1] or "since=2026-12-" in a[1] or "blocked_by" in a[1] for a in github.asked) and len(github.asked) > 2
    change(14, state="closed"); until(lambda: tree()[14][1] == "closed"); assert stamp() != before
    change(9, title="Renamed"); until(lambda: tree()[9] == ("Renamed", "closed"))                       # a closed one too
    change(9, state="open"); until(lambda: tree()[9][1] == "open")
    every.append(an_issue(20, "New") | {"state": "closed", "updated_at": "2027-01-01T00:00:40Z"}); until(lambda: tree()[20] == ("New", "closed"))       # opened and closed between two checks
    every[:] = [i for i in every if i["number"] != 12]; until(lambda: tree()[12][1] == "")              # deleted there
    assert not hub.ui("work", project="crawler")["on_hold"]; change(11, labels=[{"name": x} for x in ("a", "b", "c", "d", "e", "f", "Status: On-Hold")]); until(lambda: hub.ui("work", project="crawler")["on_hold"])
    assert hub.call(hub.a, "claim", title="Dark", issue=11)["status"] == "on_hold"; change(11, labels=[]); until(lambda: not hub.ui("work", project="crawler")["on_hold"]); assert hub.call(hub.a, "claim", title="Dark", issue=11)["claimed"]


def test_questions_whose_issue_is_closed(hub, github, two, monkeypatch):
    """Questions, and imported ones that nobody kept yet, close by themselves once all their issues are closed on GitHub. A stand-in plays GitHub. Nobody asks for a check."""
    monkeypatch.setenv("MEMORAISE_GITHUB_PAUSE", "0.3"); hub.stop(); hub.start(); hub.sign_in(); chat = Chat(two[0]); chat.starts()
    every, ui = github.issues["acme/crawler"], lambda name, **v: hub.ui(name, project="crawler", **v)
    opened = lambda: {q["topic"]: q for q in ui("questions")["open"]}; closed = lambda: {q["topic"]: q for q in ui("questions")["closed"]}; waiting = lambda: {i["topic"]: i for i in ui("proposals")["items"]}
    def close(n, at="2027-06-01T00:00:00Z", **v): next(i for i in every if i["number"] == n).update(state="closed", closed_at=at, updated_at=at, **v)
    def until(yes):
        for _ in range(60):
            if yes(): return
            time.sleep(.1)
        assert False, (list(opened()), list(closed()), list(waiting()))
    for topic, text in (("one", "Issue #14: who may reset it?"), ("two", "For #14 and #12: which limit?"), ("unknown", "Issue #14, as in #999: which one?"), ("other", "Issue #14, as in acme/api#3: which one?"), ("after", "What comes after #14?"),
                        ("none", "Which color?"), ("star", "Issue #14: keep this?"), ("linked", "Which store?"), ("clash", "Issue #14: which port?")): chat.says(f"Open question [{topic}]: {text}")
    ids = {k: q["id"] for k, q in opened().items()}; ui("set-issues", of="question", id=ids["linked"], issues=[14]); ui("mark-important", of="question", id=ids["star"], important=True)
    hub.call(hub.a, "save", topic="rule", content="Issue #14: limit to 5", issues=[14]); old = hub.call(hub.a, "save", topic="clash", content="7400")
    chat.says("Open question [clash]: Issue #14: which port is right?"); assert hub.call(hub.b, "answer", id=opened()["clash"]["id"], answer="8000")["status"] == "conflict"
    items = [("drops", "question", "Issue #14 has two undecided points: how often?", "Recorded as open questions in #14 and #12."), ("drops", "question", "Failed pages (issue #14): how often do we try again?", "Recorded in issue #14."),
             ("by-reason", "question", "Who pays?", "From issue #14."), ("starred", "question", "Issue #14: who signs?", ""), ("decided", "decision", "Issue #14: at most five a second", "")]
    con = sqlite3.connect(hub.tmp / "MemorAIse.db" if hasattr(hub, "tmp") else next(two[0].home.parent.rglob("*.db")), timeout=9)
    with con: [con.execute("INSERT INTO memory_1_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at,source,important) VALUES(?,?,?,?,'','laptop (claude-code)','','','2026-12-30T10:00:00+00:00','notes.md',?)", (*i, i[0] == "starred")) for i in items]
    # all issues are open: nothing closes
    ui("connect-github", repo="acme/crawler", token="github_pat_good"); time.sleep(1.2); assert set(opened()) == set(ids) and len(ui("proposals")["items"]) == 5
    # every open issue is a small logo that leads to it, beside a question and an imported one
    link = lambda n: f'href="https://github.com/acme/crawler/issues/{n}"'; page = "".join(hub.html("page", path="crawler", tab=f"questions&{x}")[1] for x in ("asked", "waiting", "clash", "twice")); logos = re.findall(r'<a class="to-github"[^>]*issues/(\d+)"', page)
    assert set(logos) == {"14", "12"} and [[x["issue"] for x in i["open_issues"]] for i in ui("proposals")["items"]] == [[12, 14], [14], [14], [14], []] and "Belongs to" not in page and link(999) not in page and 'title="Limit requests (open on GitHub)"' in page
    # one is closed: what belongs to it alone goes, with the reason. What has another open or unknown one, a star or a waiting answer stays, and so do decisions
    close(14); until(lambda: "one" in closed() and "by-reason" in closed())
    assert set(closed()) - {"clash"} == {"one", "linked", "drops", "by-reason"} and set(opened()) == {"two", "unknown", "other", "after", "none", "star", "clash"}
    assert [(i["topic"], i["kind"]) for i in ui("proposals")["items"]] == [("drops", "question"), ("starred", "question"), ("decided", "decision")] and "#12" in waiting()["drops"]["reason"] and hub.call(hub.a, "read", topic="rule")["entry"]["id"] and ui("proposals")["dropped"] == 0
    page = "".join(hub.html("page", path="crawler", tab=f"questions&{x}")[1] for x in ("asked", "waiting", "clash", "twice")); assert set(re.findall(r'<a class="to-github"[^>]*issues/(\d+)"', page)) == {"12"}
    q = closed()["drops"]; assert q["dropped"] == "issue #14 is closed on GitHub" and q["closed_by"] == "MemorAIse!" and q["question"].startswith("Failed pages") and q["issues"] == [14] and q["imported"]
    assert "Closed by MemorAIse!: issue #14 is closed on GitHub" in hub.html("page", path="crawler", tab="questions&closed")[1]; window = hub.html("answer", project="crawler", id=q["id"])[1]; assert "Open again" in window and "gets a star" in window
    heard = chat.hears(); assert "one" in heard and "closed on GitHub" in heard; assert "closed on GitHub" not in json.dumps(ui("drop-reasons"))
    # opened again by a person, it stays: both an agent's and an imported one
    for topic in ("one", "drops"): assert ui("open-again", id=closed()[topic]["id"]) == {}
    time.sleep(1); assert {"one", "drops"} <= set(opened()) and opened()["one"]["important"]
    # the last open issue is closed too, and a question that an agent asks later about a closed one stays, to look at
    close(12, "2027-05-01T00:00:00Z"); until(lambda: "two" in closed() and "drops" not in waiting()); assert closed()["two"]["dropped"] == "issues #12 and #14 are closed on GitHub"
    close(11, "2026-12-01T00:00:00Z"); time.sleep(.8); chat.says("Open question [late]: Issue #11 is done, but which theme is the default?"); time.sleep(1); assert opened()["late"]["passing"] == "issue" and "asked after their issue" in hub.html("page", path="crawler", tab="questions&passing")[1]
    # GitHub fails: nothing changes
    github.broken = 500; before = set(opened()); time.sleep(.8); assert set(opened()) == before


def test_data_from_before_questions_by(hub, tmp_path):
    """Data version 24 only lacks which agent sent a list."""
    hub.stop(); con = sqlite3.connect(tmp_path / "t.db"); con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; ALTER TABLE github DROP COLUMN blocked; ALTER TABLE tokens DROP COLUMN questions_by; PRAGMA user_version=24"); con.close(); hub.start()
    assert sqlite3.connect(tmp_path / "t.db").execute("SELECT DISTINCT questions_by FROM tokens").fetchall() == [("",)] and hub.call(hub.a, "get_context")


def test_data_from_before_failed_agents(hub, tmp_path):
    """Data version 22, of 0.49.0, only lacks the agents that could not be connected."""
    hub.stop(); con = sqlite3.connect(tmp_path / "t.db"); con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; ALTER TABLE github DROP COLUMN blocked; ALTER TABLE tokens DROP COLUMN questions_by; ALTER TABLE tokens DROP COLUMN failed; ALTER TABLE memory_1_proposals DROP COLUMN dropped; PRAGMA user_version=22"); con.close(); hub.start()
    assert sqlite3.connect(tmp_path / "t.db").execute("SELECT DISTINCT failed FROM tokens").fetchall() == [("{}",)] and hub.call(hub.a, "get_context")


def test_data_from_before_holds(hub, tmp_path):
    """Data version 20, of 0.47.3, only lacks their table."""
    hub.stop(); con = sqlite3.connect(tmp_path / "t.db"); con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; ALTER TABLE tokens DROP COLUMN questions_by; ALTER TABLE tokens DROP COLUMN failed; ALTER TABLE memory_1_proposals DROP COLUMN dropped; DROP TABLE holds; ALTER TABLE github DROP COLUMN label; ALTER TABLE github DROP COLUMN label_problem; ALTER TABLE github DROP COLUMN blocked; DROP TABLE depends; PRAGMA user_version=20"); con.close(); hub.start()
    assert hub.call(hub.a, "hold", issue=5, reason="later")["status"] == "on_hold" and hub.call(hub.a, "get_context")["on_hold"][0]["issue"] == 5


def test_on_hold(hub, github, two):
    """Work on hold can't be claimed from any computer, every agent hears of it, and each page shows it with its reason until it is lifted."""
    laptop, desktop = two; page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]; ui = lambda **k: hub.ui("hold", project="crawler", **k)
    # agents, without GitHub, and where one doesn't know the number
    laptop.hook("start"); laptop.git("switch", "-qc", "fix/53-vouchers"); laptop.commit("Print vouchers"); laptop.hook("stop"); laptop.hook("start", session="open"); laptop.hook("start", session="own")
    laptop.call(tool="save", topic="login-work", content="Sign in with a link. #53 (vouchers for members) is on hold and waits for the release. #54 comes first.", issues=[])
    assert "error" in desktop.call(tool="hold", issue=53) and "error" in desktop.call(tool="hold", reason="x")
    assert desktop.call(tool="hold", issue=53, title="Print vouchers", reason="Release first", topic="login-work")["status"] == "on_hold"
    for c, more in ((laptop, {"issue": 53}), (desktop, {"issue": 53, "take_over": True}), (laptop, {"branch": "fix/53-vouchers"})):
        got = c.claim("Vouchers, for members", **more); assert got["status"] == "on_hold" and not got["claimed"] and got["on_hold"][0]["reason"] == "Release first" and "lift=true" in got["message"], got
    assert desktop.claim("print VOUCHERS")["status"] == "on_hold" and desktop.claim("Something else", 54)["claimed"]
    text = Chat(two[1], session="z").starts(); assert "On hold. Don't start these" in text and "- #53 Print vouchers: Release first (see login-work) By desktop (claude-code)" in text and "nobody claimed it" not in text
    context = hub.call(hub.a, "get_context"); assert context["on_hold"][0]["in_git"] and not any(w.get("issue") == 53 for w in context["work"])
    heard = laptop.hook("message", session="open"); assert "just put on hold" in heard and "#53 Print vouchers" in heard and "on hold" not in laptop.hook("message", session="open").lower()
    w = hub.ui("work", project="crawler"); assert [i["issue"] for i in w["on_hold"]] == [53] and [i["issue"] for i in w["ongoing"]] == [54] and w["on_hold"][0]["branches"]
    text = page("work&on-hold"); assert "On hold (1)" in text and "Release first" in text and "Lift the hold" in text and "according to a text" not in text
    got = laptop.call(tool="hold", issue=53, lift=True); assert got["status"] == "lifted" and got["still_say_on_hold"] == ["login-work"]
    assert "No longer on hold: #53" in laptop.hook("message", session="open") and laptop.call(tool="hold", issue=53, lift=True)["status"] == "not_on_hold" and desktop.claim("Vouchers", 53)["status"] == "started_elsewhere"
    # the older text is not offered again, as somebody lifted it later. A newer one is
    offered = lambda: [(s["issue"], s["topic"]) for s in hub.ui("github", project="crawler")["to_confirm"]]; assert offered() == []; time.sleep(1.1)
    for topic, content in (("a", "We build #12 later: it is on hold until March."), ("b", "#14 is not on hold. Another sentence."), ("c", "Issue #9 is on hold")): hub.call(hub.a, "save", topic=topic, content=content)
    hub.call(hub.a, "save", topic="d", content="Postponed, see the plan", issues=[11, 12]); github.issues["acme/crawler"].append(an_issue(9, "Old") | {"state": "closed"})
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); hub.ui("check-github", project="crawler")
    assert sorted(offered()) == [(11, "d"), (12, "a")] and "2 issues are on hold according to a text" in page("tree"); text = page("work&on-hold"); assert "it is on hold until March" in text and "It isn&#39;t on hold" in text and "<img" not in text
    assert "- 2 issues that a text calls on hold, to confirm: http" in hub.call(hub.a, "get_context", all_notes=True)["to_do"]
    assert ui(do="no", issue=11) == {} and ui(do="hold", issue=12, reason="until March", topic="a")["status"] == "on_hold" and offered() == []
    # every page, and only what can be started is "not built yet"
    hub.call(hub.a, "save", topic="login", content="Passkeys", issues=[12]); hub.call(hub.a, "save", topic="limit", content="Two a second", issues=[14])
    text = page("tree"); assert "until March" not in text and "Stuck (2)" in text and "Build next (2)" in text and "Put #14 on hold" in text and "Put #12 on hold" not in text
    assert "Passkeys" in page("tree&stuck") and "Passkeys" in page("tree&on-hold") and "it is on hold until March" in page("tree&stuck") and "Two a second" not in page("tree&stuck") and "Passkeys" not in page("tree&next") and "Two a second" in page("tree&not-built")
    assert "tag hold" in page("entries") and "until March" in hub.html("opened", project="crawler", topic="login")[1] and "Put on hold" in hub.html("opened", project="crawler", topic="limit")[1]
    Chat(two[0]).says("Open question [when] #12: When?"); assert "until March" in page("questions") and "<h2>On hold" in hub.html("addressed", project="crawler", word="work", value="12")[1]
    text = page("settings&github"); assert "Check GitHub now" in text and "Last synced with GitHub at" in text and all("Check GitHub now" not in page(t) and "Scan GitHub" not in page(t) and "Last synced with GitHub at" in page(t) for t in ("tree", "work"))
    for values in ({"issues": [14]}, {"issues": [14, 11], "topic": "x"}, {"title": "No issue"}, {"issue": 12, "lift": True}): assert hub.html("hold", project="crawler", **values)[0] == 200, values
    assert ui(do="lift", issue=12)["status"] == "lifted" and hub.html("hold", project="crawler", issue=12, lift=True)[0] == 400 and "Nothing is stuck" not in page("tree&stuck") and "Passkeys" in page("tree&stuck") and "Lift the hold" not in page("tree&stuck")
    # work without an issue, one that GitHub closes, a label that only GitHub can take off, and others' projects
    assert ui(do="hold", title="Big cleanup", reason="no time")["status"] == "on_hold" and laptop.claim("big  Cleanup")["status"] == "on_hold" and "Big cleanup" in page("work&on-hold") and "Big cleanup" in hub.html("addressed", project="crawler", word="work", value=hub.html("page", path="crawler", tab="work&on-hold")[1].split('data-address="work=hold-')[1].split('"')[0].join(["hold-", ""]))[1] and ui(do="lift", title="Big cleanup")["status"] == "lifted"
    issue = next(i for i in github.issues["acme/crawler"] if i["number"] == 14); issue["labels"] = [{"name": "on hold"}]; ui(do="hold", issue=11, reason="x"); next(i for i in github.issues["acme/crawler"] if i["number"] == 11)["state"] = "closed"; hub.ui("check-github", project="crawler")
    assert [i["issue"] for i in hub.ui("work", project="crawler")["on_hold"]] == [14] and ui(do="lift", issue=14)["status"] == "on_hold" and "didn&#39;t set this label" in hub.html("hold", project="crawler", issue=14, lift=True)[1] and "label" in laptop.claim("x", 14)["message"]
    assert "error" in ui(do="x") and "error" in ui(do="hold", issue=0, reason="x") and "error" in ui(do="hold", issue=3)
    hub.ui("add-person", name="anna", projects=[]); hub.ui("delete", project="crawler"); con = sqlite3.connect(hub.config.parent / "t.db"); assert con.execute("SELECT count(*) FROM holds").fetchone()[0] == 0; con.close()


def test_data_from_before_labels(hub, tmp_path):
    """Data version 21, of 0.47.5, had the holds without what is written to GitHub."""
    hub.call(hub.a, "hold", issue=5, reason="later"); hub.stop(); con = sqlite3.connect(tmp_path / "t.db")
    con.executescript("ALTER TABLE tokens DROP COLUMN news; ALTER TABLE memory_1_questions DROP COLUMN important; ALTER TABLE memory_1_questions DROP COLUMN said; ALTER TABLE memory_1_questions DROP COLUMN unclear; ALTER TABLE memory_1_overlaps DROP COLUMN kept_at; ALTER TABLE memory_1_overlaps DROP COLUMN shared; ALTER TABLE memory_1_overlaps DROP COLUMN score; ALTER TABLE memory_1_questions DROP COLUMN times; ALTER TABLE memory_1_proposals DROP COLUMN important; ALTER TABLE tokens DROP COLUMN questions_by; ALTER TABLE tokens DROP COLUMN failed; ALTER TABLE memory_1_proposals DROP COLUMN dropped; ALTER TABLE holds DROP COLUMN labelled; ALTER TABLE github DROP COLUMN label; ALTER TABLE github DROP COLUMN label_problem; ALTER TABLE github DROP COLUMN blocked; DROP TABLE depends; PRAGMA user_version=21"); con.close(); hub.start()
    assert hub.call(hub.a, "get_context")["on_hold"][0]["issue"] == 5 and hub.call(hub.a, "hold", issue=5, lift=True)["status"] == "lifted"


def test_the_label_on_github(hub, github, two):
    """A token that may write: a hold sets the label on GitHub and lifting takes it off. Nothing else is ever written, and a label of somebody else stays."""
    laptop, desktop = two; ui = lambda **k: hub.ui("hold", project="crawler", **k); page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    connect = lambda **k: hub.ui("connect-github", project="crawler", repo="acme/crawler", **k); check = lambda: hub.ui("check-github", project="crawler"); g = lambda: hub.ui("github", project="crawler")
    labels = lambda n: [x["name"] for x in next(i for i in github.issues["acme/crawler"] if i["number"] == n)["labels"]]; written = lambda: [a[:2] for a in github.asked if a[0] not in ("GET", "ONLY ASKS")]
    text = page("settings&github"); assert "Issues: Read-only" in text and "Issues: Read and write" in text and "&amp;issues=read" in text and "&amp;issues=write" in text and "backups" in text
    # only reading: a hold works, and nothing is written
    assert connect(token="github_pat_good", may="read") == {} and ui(do="hold", issue=12, reason="later") .get("github_label_failed") is None and written() == [] and labels(12) == []
    assert "only reads them" in page("settings&github") and "nothing changes on GitHub" in hub.html("hold", project="crawler", issues=[14])[1]
    # a token that can't write is said at once, and what was connected stays
    assert "can only read" in connect(may="write")["error"] and g()["connected"] and g()["label"] == ""  and "Without a token" in hub.ui("connect-github", project="crawler", repo="acme/open", use="none", may="write")["error"]
    # one that can: what is on hold gets the label too, and the older labels stay
    assert connect(use="new", token="github_pat_write", may="write") == {} and g()["label"] == "on hold" and github.labels == ["bug", "on hold"] and labels(12) == ["on hold"]
    assert "sets the label “on hold”" in page("settings&github") and "gets the label" in hub.html("hold", project="crawler", issues=[14])[1]
    assert desktop.call(tool="hold", issue=14, reason="Release first") == {"status": "on_hold", "id": 2} and labels(14) == ["bug", "on hold"] and "taken off on GitHub too" in hub.html("hold", project="crawler", issue=14, lift=True)[1]
    assert len(g()["issues"]) == 3 and laptop.claim("x", 14)["on_hold"][0]["reason"] == "Release first"
    check(); assert [i["issue"] for i in hub.ui("work", project="crawler")["on_hold"]] == [14, 12]
    assert ui(do="hold", issue=14, reason="Another reason")["status"] == "on_hold" and labels(14) == ["bug", "on hold"]         # the reason changes, the label stays
    assert laptop.call(tool="hold", issue=14, lift=True)["status"] == "lifted" and labels(14) == ["bug"] and laptop.claim("Limit", 14)["claimed"]
    # GitHub fails: the hold counts here, the page says why, and the next check makes up for it
    github.broken = 503; got = laptop.call(tool="hold", issue=11, reason="x"); assert got["status"] == "on_hold" and "503" in got["github_label_failed"] and "could not be changed" in page("settings&github") and labels(11) == []
    github.broken = 0; check(); assert labels(11) == ["on hold"] and g()["label_problem"] == ""
    github.broken = 503; assert ui(do="lift", issue=11)["status"] == "lifted" and 11 not in [i["issue"] for i in hub.ui("work", project="crawler")["on_hold"]]; github.broken = 0
    assert ui(do="hold", issue=11, reason="again")["status"] == "on_hold" and labels(11) == ["on hold"]; ui(do="lift", issue=11); assert labels(11) == []
    # somebody takes our label off: still on hold here, and it isn't set again
    next(i for i in github.issues["acme/crawler"] if i["number"] == 12)["labels"] = []; check(); check(); assert labels(12) == [] and "took the label off on GitHub" in page("work&on-hold") and ui(do="lift", issue=12)["status"] == "lifted"
    # somebody else's label is never taken off, with or without a hold here
    next(i for i in github.issues["acme/crawler"] if i["number"] == 12)["labels"] = [{"name": "On-Hold"}]; check(); before = len(written()); ui(do="hold", issue=12, reason="y"); assert ui(do="lift", issue=12)["status"] == "on_hold" and labels(12) == ["On-Hold"] and len(written()) == before
    # nothing but the label, from the first request to the last
    assert {(m, re.sub(r"\d+", "N", p)) for m, p in written()} == {("POST", "/repos/acme/crawler/labels"), ("POST", "/repos/acme/crawler/issues/N/labels"), ("DELETE", "/repos/acme/crawler/issues/N/labels/on hold")}
    # back to only reading: the labels stay as they are
    ui(do="hold", issue=14, reason="z"); assert connect(may="read") == {} and labels(14) == ["bug", "on hold"]; before = len(written()); ui(do="hold", issue=11, reason="z"); check(); assert len(written()) == before and "github_pat" not in page("settings&github")
    # a permission that was taken away later
    assert connect(may="write") == {} and labels(11) == ["on hold"]; con = sqlite3.connect(hub.config.parent / "t.db"); con.execute("UPDATE github SET token='github_pat_good'"); con.commit(); con.close()
    assert "can only read" in ui(do="lift", issue=11)["github_label_failed"] and "can only read" in page("tree") and labels(11) == ["on hold"]


def test_what_the_token_can_do(hub, github):
    """The GitHub tab ticks what the saved token has. Finding that out writes nothing."""
    connect = lambda **k: hub.ui("connect-github", project="crawler", **({"repo": "acme/crawler"} | k)); check = lambda: hub.ui("check-github", project="crawler"); may = lambda: hub.ui("github", project="crawler")["token_may"]
    tab = lambda: hub.html("page", path="crawler", tab="settings&github")[1]; ticks = lambda: tab().count('class="has"'); token = lambda t: [con := sqlite3.connect(hub.config.parent / "t.db"), con.execute("UPDATE github SET token=?", (t,)), con.commit(), con.close()]
    hub.sign_in(); hub.ui("new-project", project="crawler"); assert ticks() == 0 and "What the token&#39;s permission" in tab()
    assert connect(token="github_pat_good") == {} and may() == "read" and ticks() == 1 and "The token doesn&#39;t have it" in tab() and "issues=write" in tab()
    asked = len(github.asked); hub.ui("disconnect-github", project="crawler"); assert connect(token="github_pat_write") == {} and may() == "write" and ticks() == 2 and "choose below that" in tab() and github.labels == ["bug"]
    # the permission changes, then the token expires, and a new one comes. A moment without GitHub changes nothing
    token("github_pat_good"); assert may() == ""; check(); assert may() == "read"
    github.broken = 500; check(); assert may() == "read" and ticks() == 1; github.broken = 0
    token("wrong"); check(); text = tab(); assert may() == "refused" and ticks() == 0 and "doesn&#39;t work any more" in text and "accept this token" in text and "issues=read" in text
    assert connect(use="new", token="github_pat_write", may="write") == {} and ticks() == 2 and "Nothing is left to do on GitHub" in tab() and "choose below that" not in tab()
    # found again after a start, and nothing to find out without a token
    hub.stop(); hub.start(); hub.sign_in()
    for _ in range(50):
        if may(): break
        time.sleep(.1)
    assert may() == "write" and connect(repo="acme/open", use="none") == {} and ticks() == 1 and "Works without a token" in tab() and "Needs a token" in tab()
    assert {a[0] for a in github.asked} == {"GET", "ONLY ASKS", "POST"} and [a[1] for a in github.asked if a[0] == "POST"] == ["/repos/acme/crawler/labels"] and "github_pat" not in tab()


def test_a_cut_off_list_of_issues():
    import server
    assert server.not_open_now([5, 8, 12], [{"issue": 12}, {"issue": 7}], True) == {8} and server.not_open_now([5, 12], [{"issue": 12}], False) == {5} and server.not_open_now([5], [], True) == set() and server.not_open_now([5], [], False) == {5}


def test_common_words_pair_nothing():
    import server
    issues = json.dumps([{"issue": n, "title": t} for n, t in ((1, "A crawl goes on after another command"), (2, "Cookie lost at login"))]); item = lambda text: json.dumps([{"of": "entry", "id": 1, "topic": "x", "issues": [], "text": text}])
    ask = lambda text: json.loads(server.compare_with_issues("a/b", issues, "[]", "{}", item(text)))
    assert ask("After that, go to another site") == {} and ask("Keep the cookie of a login") == {} and ask("Keep the cookie that a login lost")["entry:1"][0]["words"] == ["cookie", "login", "lost"]


def test_long_lists(hub):
    """1,000 of everything: each list has pages, with the number of items that the browser asks for."""
    hub.sign_in(); hub.call(hub.a, "save", topic="first", content="x", kind="decision"); hub.stop()
    con = sqlite3.connect(hub.config.parent / "t.db"); con.row_factory = sqlite3.Row; row = dict(con.execute("SELECT * FROM memory_1").fetchone()); del row["id"], row["status"]
    for n in range(1000): r = row | {"topic": f"t{n:04}", "content": f"Text {n}", "area": "web" if n % 2 else ""}; con.execute(f"INSERT INTO memory_1({','.join(r)}) VALUES({','.join('?' * len(r))})", list(r.values()))
    con.executemany("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at,closed_at,closed_by,dropped) VALUES(?,'What?','x','','','2026-01-02T10:00:00+00:00','2026-01-02T10:00:00+00:00',?,?,?)", [(f"t{n:04}", *((None, "", "") if n % 2 else ("2026", "x", "no"))) for n in range(1000)])
    con.commit(); con.close(); hub.start(); hub.sign_in()
    page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    for tab, row in (("entries", "data-opens="), ("tree&stuck", ">Answer<"), ("activity", "entries&amp;entry="), ("areas", "name=\"ids\""), ("questions", ">Answer<")):
        text = page(tab); assert text.count(row) == 10 and "Page 1 of " in text and all(f"{n} per page" in text for n in (10, 20, 50, 100)), tab
    assert "Page 50 of 50" in page("questions&999") and "Page 3 of 50" in page("questions&closed&3") and "questions&amp;closed&amp;4" in page("questions&closed&3")
    first, last = page("tree&stuck"), page("tree&stuck&50"); assert 'aria-label="Next page"' in first and "Previous page" not in first and 'aria-label="Previous page"' in last and "Next page" not in last
    assert "Page 50 of 50" in page("tree&stuck&99999") and "Page 1 of 50" in page("tree&stuck&0") and "Page 1 of 50" in page("tree&stuck&9999999") and "Stuck (500)" in page("tree")
    assert "Page 3 of" in hub.html("entries", project="crawler", page="3")[1] and "Page 1 of" in hub.html("entries", project="crawler", page="3", changed="kind")[1] and "Page 51 of 51" in hub.html("area_list", project="crawler", page="99", **{"from": ""})[1]
    found = hub.html("area_list", project="crawler", query="text 77", changed="query")[1]; assert found.count('name="ids"') == 10 and "Page 1 of 2<" in found          # 11 match


def test_scan_starts_by_itself(hub, github):
    hub.sign_in(); hub.call(hub.a, "save", topic="rate", content="As in #14", kind="decision"); github.issues["acme/crawler"].append(an_issue(9, "Old one") | {"state": "closed"})
    def pairs(n):
        for _ in range(60):
            if (d := hub.ui("pairs", project="crawler"))["connected"] and len(d["waiting"]) == n and not d["scanning"]: return True
            time.sleep(0.1)
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); assert pairs(1)
    hub.call(hub.a, "save", topic="old", content="As in #9", kind="decision"); assert pairs(2) and sum("state=all" in a[1] for a in github.asked) == 1
    # one that was connected before 0.36.1 is scanned at the next start
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db"); con.execute("UPDATE github SET scanned_at=NULL, every='[]'"); con.commit(); con.close(); hub.start(); hub.sign_in(); assert pairs(2)


def test_report_access_and_bad_input(hub, two, tmp_path):
    def send(name, body, token):
        try: return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{hub.port}/git/{name}", body, {"X-MemorAIse-Connector": VERSION, "Authorization": f"Bearer {token}"})).status
        except urllib.error.HTTPError as e: return e.code
    assert send("crawler", b"{}", "wrong") == 401 and send("another", b"{}", hub.a[1]) == 403
    good = {"clone": "c", "repo": "r", "here": "x", "folder": "f", "fixed": [], "branches": []}
    assert send("crawler", json.dumps(good).encode(), hub.a[1]) == 200
    for bad in (b"", b"[]", b"{}", json.dumps({**good, "branches": [1]}).encode(), json.dumps({**good, "repo": 3}).encode(), json.dumps({**good, "fixed": [{"issue": 1, "commit": "a", "at": 1e30, "title": ""}]}).encode()):
        assert send("crawler", bad, hub.a[1]) == 400, bad
    # someone else's project, a removed computer and a deleted project
    anna = hub.ui("add-person", name="anna", projects=[]); laptop, desktop = two
    laptop.hook("start"); laptop.git("switch", "-q", "-c", "12-login"); laptop.commit("x"); laptop.hook("stop"); assert 12 in ongoing(hub)
    hub.ui("remove-computer", id=hub.computer("laptop")["id"]); assert ongoing(hub) == {} and desktop.claim("Login", 12)["claimed"]
    hub.sign_in("anna", anna["password"]); assert hub.ui("work", project="crawler")["status"] == 403 and hub.ui("release", project="crawler", id=1, done=True)["status"] == 403
    hub.sign_in(); hub.ui("delete", project="crawler"); con = sqlite3.connect(tmp_path / "t.db")
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'memory_1%'").fetchone(); con.close()


def settle(hub, c, use=None, replaces=None):
    """Chooses one of a topic's rejected versions by its place in the list, or keeps what is current."""
    return hub.ui("settle", project="crawler", ids=[r["id"] for r in c["rejected"]], use=None if use is None else c["rejected"][use]["id"], replaces=replaces or c["current"] and c["current"]["id"])


def test_many_agents_disagree(hub):
    """Every agent's version waits in one card, and one choice settles them all."""
    def waiting(): return hub.ui("open", project="crawler")["conflicts"]
    def decision(): return hub.call(hub.a, "read", topic="db")["entry"]["content"]
    def saves(who, content): return hub.call(who, "save", topic="db", content=content)["status"]
    third = hub.file("crawler", "third")
    saves(hub.a, "DuckDB")
    assert [saves(w, x) for w, x in ((hub.b, "Postgres"), (third, "MySQL"), (hub.a, "Postgres"), (hub.b, "Postgres"))] == ["conflict"] * 4
    hub.call(hub.a, "save", topic="port", content="1"); hub.call(hub.b, "save", topic="port", content="2")
    db, port = waiting(); assert (db["topic"], port["topic"], hub.ui("projects")["projects"][0]["conflicts"]) == ("db", "port", 2)
    assert [r["content"] for r in db["rejected"]] == ["Postgres", "MySQL", "Postgres"]                       # who wanted the same is kept too
    page = hub.html("page", path="crawler", tab="conflicts")[1]
    assert "3 agents tried to save 2 other versions" in page and page.count("Use this version") == 3 and page.count("Keep current") == 2
    assert all(f"<mark>{x}</mark>" in page for x in ("DuckDB", "Postgres", "MySQL", "1", "2"))                # the words that only one of them has
    saves(third, "SQLite")                                                                                  # arrives while the person decides
    assert settle(hub, db, 1)["status"] == "saved" and decision() == "MySQL"
    (left,) = [c for c in waiting() if c["topic"] == "db"]; assert [r["content"] for r in left["rejected"]] == ["SQLite"] and left["current"]["content"] == "MySQL"
    assert "already settled" in settle(hub, db)["error"] and "already settled" in hub.ui("settle", project="crawler", ids=[port["rejected"][0]["id"]], use=left["rejected"][0]["id"], replaces=None)["error"]
    assert "already settled" in hub.ui("settle", project="crawler", ids=[r["rejected"][0]["id"] for r in (left, port)], use=None, replaces=None)["error"] and len(waiting()) == 2
    settle(hub, left); assert decision() == "MySQL" and [c["topic"] for c in waiting()] == ["port"]
    # a version can be edited before it counts. Then it is the person's own
    saves(hub.b, "Oracle"); (k,) = [c for c in waiting() if c["topic"] == "db"]; use = k["rejected"][0]["id"]; sent = dict(project="crawler", ids=[use], use=use, replaces=k["current"]["id"])
    assert ">Oracle</textarea>" in hub.html("settle", topic="db", dropped=0, **sent)[1] and hub.ui("settle", **sent, content="Oracle 23", reason="Free")["status"] == "saved"
    now = hub.call(hub.a, "read", topic="db")["entry"]; assert (now["content"], now["reason"], now["author"]) == ("Oracle 23", "Free", "admin (dashboard)")
    # the topic was retired in the meantime: nothing is current
    hub.call(hub.a, "retire", id=port["current"]["id"], reason="gone")
    (port,) = waiting(); assert port["current"] is None and "Discard" in hub.html("page", path="crawler", tab="conflicts")[1]
    settle(hub, port, 0); assert waiting() == [] and hub.call(hub.a, "read", topic="port")["entry"]["content"] == "2"


def test_decision_tree(hub):
    def save(topic, content, **k): return hub.call(hub.a, "save", topic=topic, content=content, **k)["id"]
    def tree(): return hub.ui("tree", project="crawler")["decisions"]
    assert tree() == [] and "Connect GitHub in the" in hub.html("page", path="crawler", tab="tree")[1]
    one = save("db", "DuckDB", area="storage"); two = save("db", "SQLite", replaces=one); three = save("store", "Postgres", replaces=two)       # on another topic
    save("port", "7400"); save("facts", "a note", kind="note"); gone = save("old", "x"); hub.call(hub.a, "retire", id=gone, reason="no")
    assert [(d["topic"], d.get("area"), [e["id"] for e in d["earlier"]]) for d in tree()] == [("port", None, []), ("store", "storage", [two, one])]
    save("old", "y"); assert [e["retired_reason"] for d in tree() if d["topic"] == "old" for e in d["earlier"]] == ["no"]
    page = lambda tab="tree&next": hub.html("page", path="crawler", tab=tab)[1]; text = page()
    assert "Changed lately" not in text and "Dependencies (0)" in page("tree&changed") and "7400" not in text and "a note" not in text and "Nothing is stuck" in page("tree&stuck")
    text = hub.html("opened", project="crawler", topic="store")[1]; assert "It also replaced" in text and text.count("On the topic db") == 2 and "DuckDB" in text


def test_an_open_decision(hub, tmp_path):
    """It opens in the list. The first tab holds only its text, what it waits for, and one line of buttons. The rest is on the other tabs."""
    save = lambda topic, content, **k: hub.call(hub.a, "save", topic=topic, content=content, **k)["id"]
    def tabs(topic, **k):
        """What each tab shows: {name: text}, and which one is in front"""
        text = hub.html("opened", project="crawler", topic=topic, **k)[1]; names = re.findall(r'data-tab="(\w+)"[^>]*>([^<]+)<', text)
        parts = re.split(r'<div role="tabpanel"', text)[1:]; assert len(parts) == len(names) and sum(" hidden" not in p.split(">")[0] for p in parts) == 1
        return {name: part for (_, name), part in zip(names, parts)}, next(name for (_, name), p in zip(names, parts) if " hidden" not in p.split(">")[0])
    one = save("db", "DuckDB", reason="Fast"); save("db", "SQLite", replaces=one, reason="Small"); save("facts", "a note", kind="note"); save("queue", "Redis", depends_on=["db"])
    shown, front = tabs("db"); assert list(shown) == ["Decision", "Why", "Depends on", "History"] and front == "Decision"
    first = shown["Decision"].split("<form")[0]; assert "SQLite" in first and ">Replace<" in first and first.split('class="puts"')[0].count("<button") == 1 and not any(w in first for w in ("Small", "DuckDB", "Retire", "Close"))
    assert "Small" in shown["Why"] and "laptop" in shown["Why"] and "Choose what it depends on" in shown["Depends on"] and "DuckDB" in shown["History"] and ">Retire<" in shown["History"] and "DuckDB" not in shown["Why"]
    shown, _ = tabs("facts"); assert list(shown) == ["Note", "Who", "History"] and "first version" in shown["History"]
    assert tabs("db", tab="history")[1] == "History" == tabs("db", old=True)[1] and tabs("db", tab="nonsense")[1] == "Decision"
    now = hub.call(hub.a, "read", topic="db")["entry"]["id"]; now = save("db", "Postgres", replaces=now)
    shown, _ = tabs("queue"); first = shown["Decision"].split("<form")[0]; line = first.split('class="line"')[1]
    assert "Check again" in first and line.index("It still holds") < line.index("Replace") and first.count("It still holds") == 1 and "Depends on db." in shown["Depends on"]
    # with several to settle, each has its button beside its text
    con = sqlite3.connect(tmp_path / "t.db"); con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES('queue','Which port?','x','','','2026','2026')"); con.commit(); con.close()
    first = tabs("queue")[0]["Decision"].split("<form")[0]; above, line = first.split('class="line"'); assert "It still holds" in above and "Answer" in above and "It still holds" not in line and "Answer" not in line and "Replace" in line
    # the address opens it on its own page of the list, in its area or in all of them, and one without a current entry stands above the list
    for n in range(12): save(f"a{n:02}", "x")
    page = lambda entry, tab="entries", **k: hub.html("page", path="crawler", tab=tab, entry=entry, **k)[1]
    text = page("queue"); assert "Page 2 of 2" in text and text.count('class="opened"') == 1 and 'aria-expanded="true"' in text and "Page 1 of 2" in page("a00") and 'class="opened"' not in page("")
    save("ui", "Dark", area="front"); assert 'class="opened"' in page("ui", "entries&area=front") and 'class="opened"' in page("queue", "entries&area=front")
    hub.call(hub.a, "retire", id=now, reason="gone"); text = page("db"); assert "no current entry" in text and "Postgres" in text and "gone" in text and text.index("no current entry") < text.index("a00")


def test_area_of_an_open_entry(hub):
    """It is shown and changed in the open entry. The entry keeps its place in the list, also in that of the area it left, and stays the same version."""
    save = lambda topic, area="": hub.call(hub.a, "save", topic=topic, content=f"Text of {topic}", area=area)["id"]
    ids = {t: save(t, a) for t, a in (("colours", ""), ("fonts", ""), ("icons", ""), ("port", "backend"), ("queue", "backend"))}
    summary = lambda text: re.search(r'class="puts".*?<summary>(.*?)</summary>', text)[1]
    opened = hub.html("opened", project="crawler", topic="fonts")[1]; assert summary(opened) == "No area" and "data-new" in opened
    assert summary(hub.html("opened", project="crawler", topic="port")[1]) == "backend" and "Moved to" not in opened and "no area now" not in opened
    def moved(topic, to, was, area="*", **k):
        assert hub.ui("move-entries", project="crawler", ids=[ids[topic]], area=to) == {"moved": 1}
        text = hub.html("entries", project="crawler", entry=topic, was=was, area=area, **k)[1]
        return text, re.findall(r'data-opens="([^"]+)"', text), dict(re.findall(r'<span>([^<]+)</span><span class="count">(\d+)</span>', text))
    text, rows, areas = moved("fonts", "ui", "", area="")
    assert rows == ["colours", "fonts", "icons"] and areas == {"All": "5", "No area": "2", "backend": "2", "ui": "1"} and text.count('class="opened"') == 1 and summary(text) == "ui" and "Moved to ui." in text and "entries&amp;area=ui&amp;entry=fonts" in text
    text, rows, _ = moved("fonts", "backend", ""); assert rows == ["colours", "fonts", "icons", "port", "queue"] and "Moved to backend." in text and "Show it there" not in text          # all areas are in sight
    text, rows, _ = moved("fonts", "", "", area=""); assert rows == ["colours", "fonts", "icons"] and "It has no area now." in text and "Show it there" not in text
    moved("port", "ui", "backend", area="backend"); text, rows, areas = moved("queue", "ui", "backend", area="backend"); assert rows == ["queue"] and areas["backend"] == "0" and areas["ui"] == "2"      # the last one of its area
    text, rows, _ = moved("icons", "ui", "", query="icons"); assert "icons" in rows and summary(text) == "ui"
    assert "fonts" in hub.html("entries", project="crawler", area="")[1] and "data-opens=\"icons\"" not in hub.html("entries", project="crawler", area="")[1]                    # the next time the list is right
    assert [v["id"] for v in hub.ui("history", project="crawler", topic="fonts")["versions"]] == [ids["fonts"]]


def test_cut_texts_open(hub):
    """A text that a list cuts off is there as a whole: on the Areas page, and in Agent activity where no other page leads to it."""
    long = "Keep it short. " * 30 + "The last words."
    now = hub.call(hub.a, "save", topic="style", content=long, reason="It was asked for.")["id"]
    hub.call(hub.a, "save", topic="style", content=long + " Refused.", reason="")
    con = sqlite3.connect(hub.config.parent / "t.db"); con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES('port',?,'laptop (claude)','','','2026-12-30T10:00:00+00:00','2026-12-30T10:00:00+00:00')", (long + " Which port?",)); con.commit(); con.close()
    areas = hub.html("area_list", project="crawler")[1]; assert 'class="in-full"' in areas and "The last words." in areas and "It was asked for." in areas and f'id="tick-{now}"' in areas and f'for="tick-{now}"' in areas
    shown = hub.html("activity", project="crawler")[1]; assert shown.count('class="in-full"') == 2 and "The last words. Refused." in shown and "The last words. Which port?" in shown


def test_what_is_stuck(hub, github):
    """A decision isn't built next while a question about it is open, on its topic or its issue, or while somebody builds it."""
    page = lambda tab="tree&next": hub.html("page", path="crawler", tab=tab)[1]
    lists = lambda: tuple(re.search(name + r" \((\d+)\)", page())[1] for name in ("Build next", "Stuck"))
    for topic, issue in (("limit", 14), ("login", 12), ("dark", 11)): hub.call(hub.a, "save", topic=topic, content=f"Text of {topic}", issues=[issue], area="web")
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); hub.ui("check-github", project="crawler"); assert lists() == ("3", "0")
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db")
    for topic, issues in (("limit", "[]"), ("other", "[12]"), ("alone", "[]")): con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at,issues) VALUES(?,?,'x','','','2026','2026',?)", (topic, f"<b>Ask {topic}?", issues))
    con.commit(); con.close(); hub.start(); hub.sign_in()
    text = page("tree&stuck"); assert lists() == ("1", "2") and "&lt;b&gt;Ask limit?" in text and "Ask other?" in text and "Ask alone?" not in text and text.count('data-window="answer"') == 2
    text = page("tree&next"); assert "Text of dark" in text and "Text of limit" not in text
    first = next(q for q in hub.ui("questions", project="crawler")["open"] if q["topic"] == "other"); assert "error" not in hub.ui("drop-question", project="crawler", id=first["id"], reason="no"); assert lists() == ("2", "1")
    hub.ui("hold", project="crawler", do="hold", issue=11, reason="Later"); assert lists() == ("1", "2") and "Later" in page("tree&stuck")


def test_dependencies(hub, github):
    """A decision waits for those it depends on until their issues are closed, and has to be looked at again when one of them changed."""
    page = lambda tab="tree&next": hub.html("page", path="crawler", tab=tab)[1]
    save = lambda topic, issues=(), **k: hub.call(hub.a, "save", topic=topic, content=k.pop("content", f"Text of {topic}"), issues=list(issues), **k)
    tree = lambda: {e["topic"]: e for e in hub.ui("tree", project="crawler")["decisions"]}
    lists = lambda: {name: sorted(set(re.findall(r'entries&amp;entry=([a-z-]+)"', page(f"tree&{name}").split('class="panel to')[-1]))) if "panel to" in page(f"tree&{name}") else [] for name in ("next",)}["next"]
    seen = lambda topic: next(d for d in hub.call(hub.a, "get_context")["decisions"] if d["topic"] == topic)
    depends = lambda topic, *on: hub.ui("set-depends", project="crawler", topic=topic, on=list(on))
    assert "Nothing says that one of your decisions has to be built" in page("tree&depends") and save("rule")["status"] == "saved"
    save("login", [12]); save("prices", [14], depends_on=["login"]); save("mail", [11], depends_on=["prices", "rule"])
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); check = lambda: hub.ui("check-github", project="crawler"); check()
    assert lists() == ["login"] and seen("mail")["waits_for"] == ["prices"] and seen("mail")["depends_on"] == ["prices", "rule"] and "waits_for" not in seen("login")
    text = page("tree&depends"); assert "Dependencies (2)" in text and [text.index(f"Text of {t}") for t in ("login", "prices", "mail")] == sorted(text.index(f"Text of {t}") for t in ("login", "prices", "mail")) and text.count("Text of mail") == 1
    # what can't be
    for call, says in ((lambda: depends("login", "mail"), "because mail depends on login"), (lambda: depends("login", "login"), "same decision"), (lambda: depends("login", "nothing"), "no current decision on nothing"), (lambda: depends("gone", "login"), "changed in the meantime")): assert says in call()["error"]
    assert "no current decision" in save("late", depends_on=["nothing"])["error"] and "only a decision" in save("late", kind="note", depends_on=["login"])["error"]
    assert "late" not in tree() and [d["topic"] for d in tree()["mail"]["depends"]] == ["prices", "rule"]
    # an agent that claims it is told, and gets it if the user wants it anyway
    claimed = hub.call(hub.a, "claim", title="Prices", issue=14); assert claimed["claimed"] and claimed["waits_for"] == {"prices": ["login"]} and "Tell the user" in claimed["message"]; hub.call(hub.a, "release", id=claimed["id"], done=False)
    # done: it moves on by itself
    issue = lambda n: next(i for i in github.issues["acme/crawler"] if i["number"] == n)
    issue(12)["state"] = "closed"; check(); assert lists() == ["prices"] and "waits_for" not in seen("prices")
    # a rule without an issue counts at once, unless it is still open whether it holds
    issue(14)["state"] = "closed"; check(); assert lists() == ["mail"]
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db"); con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES('rule','Still?','x','','','2026','2026')"); con.commit(); con.close(); hub.start(); hub.sign_in()
    assert lists() == [] and seen("mail")["waits_for"] == ["rule"]; hub.ui("drop-question", project="crawler", id=1, reason="no"); assert lists() == ["mail"]
    # a new version of what it depends on
    old = tree()["rule"]["id"]; new = save("rule", content="<b>Another rule", replaces=old)["id"]
    text = page("tree&stuck"); assert lists() == [] and "Check again" in text and "It says now: &lt;b&gt;Another rule" in text and seen("mail")["check_again"] == ["rule"] and "waits_for" not in seen("mail")
    assert "changed in the meantime" in hub.ui("still-holds", project="crawler", topic="mail", on="rule", seen=old)["error"] and hub.ui("still-holds", project="crawler", topic="mail", on="rule", seen=new) == {} and lists() == ["mail"]
    # a window that saves the list again doesn't say that it was looked at, an agent that names it does
    new = save("rule", content="Third", replaces=new)["id"]; depends("mail", "rule", "login"); assert "check_again" in seen("mail"); save("mail", [11], depends_on=["rule"]); assert "check_again" not in seen("mail") and seen("mail")["depends_on"] == ["rule"]
    # it goes on under another name, on both sides, and ends with one that is retired
    save("law", content="Fourth", replaces=new); assert seen("mail")["depends_on"] == ["law"] and seen("mail")["check_again"] == ["law"]; law = tree()["law"]["id"]
    assert hub.ui("still-holds", project="crawler", topic="mail", on="law", seen=law) == {}; save("post", [11], content="Mail by post", replaces=tree()["mail"]["id"]); assert seen("post")["depends_on"] == ["law"] and "check_again" not in seen("post")
    hub.call(hub.a, "retire", id=law, reason="no"); text = page("tree&stuck"); assert "It depends on law, which no longer applies." in text and hub.ui("still-holds", project="crawler", topic="post", on="law", seen=None) == {} and lists() == ["post"] and not tree()["post"]["depends"]
    # merged into one: what each needed, it needs
    save("one", depends_on=["login"]); save("two", depends_on=["prices"]); ids = [tree()[x]["id"] for x in ("one", "two")]
    hub.ui("merge-topics", project="crawler", ids=ids, topic="both", content="Both"); assert [d["topic"] for d in tree()["both"]["depends"]] == ["login", "prices"]
    # GitHub: blocked by one of another repository, and by one that belongs to a decision
    issue(12)["state"] = issue(14)["state"] = "open"; github.blocked = {11: [("acme/api", 7), ("acme/crawler", 14)]}; check()
    text = page("tree&depends"); assert "Issue 7" in text and "acme/api/issues/7" in text and text.index("Text of prices") < text.index("Mail by post") and lists() == ["login"] and seen("post")["waits_for"] == ["acme/api#7 Issue 7", "acme/crawler#14 Limit requests"]
    github.blocked = {11: [("acme/crawler", 14)]}; issue(12)["state"] = issue(14)["state"] = "closed"; check(); assert lists() == ["post"]
    window = hub.html("choose-depends", project="crawler", topic="post")[1]; assert 'value="login"' in window and 'value="post"' not in window and "what it depends on" in hub.html("opened", project="crawler", topic="post")[1]
    assert "error" not in hub.ui("delete", project="crawler", name="crawler")


def test_conflicts_are_kept_until_settled(hub):
    def waiting(): return hub.ui("open", project="crawler")["conflicts"]
    one = hub.call(hub.a, "save", topic="db", content="DuckDB")
    for _ in range(2): hub.call(hub.b, "save", topic="db", content="Postgres")  # the same rejection twice is one conflict
    (c,) = waiting()
    assert [r["content"] for r in c["rejected"]] == ["Postgres"] and c["current"]["id"] == one["id"]
    hub.call(hub.b, "save", topic="db", content="Postgres", replaces=one["id"])  # settled with the agent
    assert waiting() == []
    hub.call(hub.a, "save", topic="db", content="SQLite")
    (c,) = waiting()
    stale = settle(hub, c, 0, replaces=one["id"])
    assert stale["status"] == "conflict" and len(waiting()) == 1            # the person saw an older version
    settle(hub, c, 0)
    current = hub.call(hub.b, "get_context")["decisions"][0]
    assert current["content"] == "SQLite" and current["author"] == "laptop, chosen by admin" and waiting() == []
    hub.call(hub.b, "save", topic="db", content="MySQL")
    settle(hub, waiting()[0])
    assert waiting() == [] and hub.call(hub.b, "get_context")["decisions"][0]["content"] == "SQLite"


def test_dashboard_reads_and_edits(hub):
    hub.call(hub.a, "save", topic="db", content="DuckDB for storage")
    (e,) = hub.ui("entries", project="crawler", query="storage")["entries"]
    assert hub.ui("save", project="crawler", topic="db", content="x")["status"] == "conflict"
    assert hub.ui("open", project="crawler")["conflicts"] == []              # the person already sees it
    new = hub.ui("save", project="crawler", topic="db", content="SQLite", reason="simpler", replaces=e["id"])
    assert hub.call(hub.a, "get_context")["decisions"][0]["author"] == "admin (dashboard)"
    hub.ui("retire", project="crawler", id=new["id"], reason="done")
    assert hub.ui("entries", project="crawler")["entries"] == []
    assert len(hub.ui("entries", project="crawler", retired=True)["entries"]) == 2
    assert len(hub.ui("history", project="crawler", topic="db")["versions"]) == 2
    assert [a["what"] for a in hub.ui("open", project="crawler")["activity"]].count("retired") == 1


def test_pages(hub):
    """What the server builds: only for those who may see it, and with every text as text."""
    evil = '<img src=x onerror=alert(1)>"\'&'
    e = hub.call(hub.a, "save", topic="database", content=evil, reason=evil, area="storage"); hub.ui("save-brief", project="crawler", content=evil)
    for name in ("clients/acme", "clients/beta", "solo/one"): hub.ui("new-project", project=name)
    hub.ui("add-person", name="anna", projects=["clients/acme"]); computer, person = hub.computer("laptop")["id"], hub.ui("people")["people"][0]["id"]
    tabs = [("page", {"path": "crawler", "tab": t}) for t in ("", "brief", "entries", "tree", "questions", "work", "conflicts", "activity", "areas", "settings", "settings&github", "settings&topics", "settings&models", "settings&computers", "settings&more")]
    top = [("page", {"tab": t}) for t in ("", "access", "people", "backups", "backups&settings", "help", "help&install")]
    windows = [("connect-computer", {}), ("new-project", {}), ("add-computer", {}), ("add-person", {}), ("details", {"project": "crawler", "topic": "project-brief"}),
               ("edit", {"project": "crawler"}), ("retire", {"project": "crawler", "topic": "database", "id": e["id"], "kind": "decision"}),
               ("delete", {"project": "crawler"}), ("choose-projects", {"id": computer}), ("missing-agent", {"id": computer}), ("remove-computer", {"id": computer, "name": "laptop"}), ("remove-access", {"id": computer, "project": "crawler"}),
               ("new-file", {"id": computer, "project": "crawler", "name": "laptop"}), *[(w, {"id": person}) for w in ("change-access", "new-password", "remove-person")],
               ("entries", {"project": "crawler", "query": "img"}), ("existing", {"project": "crawler", "topic": "database"}), ("activity", {"project": "crawler"}), ("agents", {"agents": ["vibe"]}),
               ("page", {"path": "crawler", "tab": "settings&import"}), ("page", {"path": "crawler", "tab": "settings&github"}), ("page", {"path": "crawler", "tab": "questions&open&closed&dropped"}), ("page", {"path": "crawler", "tab": "choose"}), ("page", {"path": "crawler", "tab": "choose&dropped"}), ("ask-agent", {"project": "crawler"}), ("proposals", {"project": "crawler"}), ("pairs_row", {"project": "crawler"}), ("area_list", {"project": "crawler"}), *(("page", {"path": "crawler", "tab": f"pairs{x}"}) for x in ("", "&paired", "&left")), *(("page", {"path": "crawler", "tab": f"topics{x}"}) for x in ("", "&area", "&apart")), ("page", {"path": "crawler", "tab": "suggestion&1-2"})]
    hub.call(hub.a, "propose", topic="evil", content=evil, kind="decision", reason=evil, area="storage")
    assert hub.ui("read-file", project="crawler", text=f"- {evil} first\n- **{evil}**: {evil} again\n- [x] {evil} done", file=evil)["waiting"] == 2; i = hub.ui("proposals", project="crawler")["items"]
    windows += [("edit-proposal", {"project": "crawler", "id": i[0]["id"]}), ("refuse", {"code": hub.connect("ask", name="evil", folder=evil)["code"]}), ("other-computer", {}), ("connect-computer", {"project": evil, "computer": evil, "here": True}),
                ("end-claim", dict(project=evil, id=1, done=False, title=evil, computer=evil)), ("settle", dict(project=evil, topic=evil, ids=[1], use=None, replaces=1, dropped=2)), ("overlap_card", dict(project=evil, g={"ids": [1, 2], "pairs": [{"ids": [1, 2], "shared": [evil, evil]}], "later": {"1": [evil]}, "kept": {"2": [{"topic": evil, "by": evil, "at": ""}]}, "entries": [{"id": i, "topic": evil, "content": evil, "reason": evil, "author": evil, "created_at": "2026-12-28T00:00:00Z", "kind": "decision"} for i in (1, 2)]}))]
    now = {x["topic"]: x["id"] for x in hub.ui("entries", project="crawler")["entries"]}; pair = [now["database"], hub.ui("save", project="crawler", topic="cache", content=evil, reason=evil)["id"]]; pair.sort()
    con = sqlite3.connect(hub.config.parent / "t.db"); con.execute("INSERT INTO memory_1_overlaps(a, b, shared) VALUES(?,?,?)", (*pair, json.dumps([evil, evil]))); con.commit(); con.close()
    hub.call(hub.b, "save", topic="database", content=evil + "2", reason=evil)
    refused = [(k["topic"], r["id"]) for k in hub.ui("open", project="crawler")["conflicts"] for r in k["rejected"] if "<img" in r["content"]]; assert refused
    windows += [("settle", {"project": "crawler", "topic": refused[0][0], "ids": [refused[0][1]], "use": refused[0][1], "replaces": None, "dropped": 0}), ("edit-overlap", {"project": "crawler", "ids": pair, "id": pair[0]}), ("settle-overlaps", {"project": "crawler", "group": pair, "merge": pair}), ("settle-overlaps", {"project": "crawler", "group": pair, "retire": pair[:1]}), ("overlap_card", {"project": "crawler", "ids": pair})]
    for what, values in tabs + top + windows:
        status, text = hub.html(what, **values)
        assert status == 200 and "<img" not in text and 'role="alert"' not in text, (what, values, text)
    assert "&lt;img" in hub.html("opened", project="crawler", topic="database")[1]
    first, brief, entries = (hub.html("page", path="crawler", tab=t)[1] for t in ("", "brief", "entries")); assert "What you do there" in first and "Project brief" in brief and "Project brief" not in first and "Search this project" in entries
    hiding = lambda tab="": hub.html("page", {"hides_start": True}, path="crawler", tab=tab)[1]
    assert ">Quick start</span></a>" in first and ">Quick start</span></a>" not in hiding() and "Search this project" in hiding() and "What you do there" in hiding("start") and 'name="hide_start" checked' in hiding("settings&more") and 'name="hide_start" checked' not in brief
    home = hub.html("page")[1]; assert "<h2>clients</h2>" in home and "<h2>solo</h2>" not in home               # a heading only for names that share their first part
    assert hub.html("nothing")[0] == 404 and hub.html("details")[0] == 400 and hub.html("opened")[0] == 400 and hub.html("edit", project="missing")[0] == 400
    admin, password = hub.cookie, hub.ui("new-password", id=person)["password"]
    hub.sign_in("anna", password)
    assert "clients/acme" in hub.html("page")[1] and "crawler" not in hub.html("page")[1] and "Backups" not in hub.html("page", tab="backups")[1]
    assert "no access" in hub.html("page", path="crawler")[1] and "&lt;img" not in hub.html("page", path="crawler")[1]
    for what, values in windows:
        if what in ("details", "edit", "missing-agent", "entries", "existing", "activity", "add-person", "change-access", "new-password", "remove-person", "choose-projects", "remove-access"): assert hub.html(what, **values)[0] in (400, 403), what
    hub.cookie = ""
    assert "Sign in" in hub.html("page", path="crawler")[1] and "crawler" not in hub.html("page")[1] and hub.html("connect-computer")[0] == 200
    assert {hub.html(what, **values)[0] for what, values in windows if what not in ("connect-computer", "page")} == {401}


def test_help(hub):
    """Every page of the documentation is there, and every link and picture in it leads somewhere."""
    docs = {f.stem: f.read_text(encoding="utf-8") for f in (HERE / "docs").glob("*.md")}; first = hub.ui("help", page="README")
    assert [n for n, _ in first["pages"]][:2] == ["install", "connect-agents"] and {n for n, _ in first["pages"]} | {"README"} == set(docs)
    name = lambda title: re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-"); bare = {n: re.sub(r"(?ms)^ *```.*?^ *```", "", t) for n, t in docs.items()}
    places = {n: [name(t) for t in re.findall(r"^#+ (.+)$", t, re.M)] for n, t in bare.items()}
    for page, text in bare.items():
        d = hub.ui("help", page=page); assert d["text"] == docs[page] and all(key in places[page] for key, _ in d["sections"])
        for target in re.findall(r"\]\(([^)]+)\)", text) + re.findall(r'src="([^"]+)"', text):
            if target.startswith("http"): continue
            if target.startswith("images/"):
                r = urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/help/{target}"); assert r.headers["content-type"].startswith("image/") and (target.endswith(".svg") or d["sizes"][target][0] > 100); continue
            file, _, section = target.partition("#"); there = file.removesuffix(".md") or page
            assert there in docs and (not section or section in places[there]), (page, target)
    assert ">Settings</a>" in hub.html("page", tab="help&settings")[1] and 'data-at="areas"' in hub.html("page", tab="help&dashboard&areas")[1] and "no such page" in hub.html("page", tab="help&../server")[1]
    for bad in ("..%2F..%2Fserver.py", "missing.png"):
        with pytest.raises(urllib.error.HTTPError): urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/help/images/{bad}")
    ours = lambda file: {n for n in re.findall(r"docs/[\w-]+\.md", next(l for l in (HERE / file).read_text(encoding="utf-8").splitlines() if l.startswith(("FILES=", "$Files"))))}
    assert ours("setup.sh") == ours("setup.ps1") == {f"docs/{n}.md" for n in docs}                      # setup brings them all
    hub.cookie = ""; assert hub.ui("help", page="README").get("error") and "Sign in" in hub.html("page", tab="help")[1]


def test_subfolders_are_areas(hub, tmp_path):
    """The checkbox in the Allow window, up to where an agent's new entry goes. The agent is a stand-in, the connector is real."""
    r = hub.connect("ask", name="third", folder="shop")
    code = hub.ui("requests")["requests"][0]["code"]
    off, on = (hub.html("pair", code=code, project="crawler", subfolders=s, changed="subfolders")[1] for s in ([], ["yes"])); assert "Its subfolders are parts" in off and "separate projects" not in off and "separate projects" in on
    hub.ui("allow-computer", code=code, name="third", project="crawler", projects=[], subfolders=["yes"])
    got = hub.connect("wait", secret=r["secret"]); assert got.get("subfolders") is True, got
    root = tmp_path / "shop"; (root / "Front End/src").mkdir(parents=True); script = tmp_path / "connect.py"
    script.write_bytes((HERE / "connect.py").read_bytes()); shutil.copytree(HERE / "agents", tmp_path / "agents")
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    file = root / "MemorAIse.project.toml"; plain = f'url = "http://127.0.0.1:{hub.port}"\nproject = "crawler"\ntoken = "{got["token"]}"\n'
    def save(folder, tool="save", **args):
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}})
        out = subprocess.run([sys.executable, script], cwd=folder, env=env, input=line + "\n", capture_output=True, text=True).stdout
        return json.loads(json.loads(out)["result"]["content"][0]["text"])
    def start(folder): return subprocess.run([sys.executable, script, "start", "claude"], cwd=folder, env=env, input=json.dumps({"cwd": str(folder), "session_id": "s"}), capture_output=True, text=True).stdout
    def area(topic): return next(e for e in hub.ui("entries", project="crawler")["entries"] if e["topic"] == topic).get("area", "")
    file.write_text(plain); save(root / "Front End", topic="off", content="x"); assert area("off") == "" and "Each subfolder" not in start(root / "Front End")
    file.write_text(plain + 'areas = "subfolders"\n')
    save(root / "Front End/src", topic="css", content="Plain CSS"); save(root / "Front End", "append", topic="log", content="x"); assert area("css") == area("log") == "front-end"
    save(root / "Front End", topic="all", content="x", area=""); save(root / "Front End", topic="other", content="x", area="api"); save(root, topic="top", content="x")
    assert (area("all"), area("other"), area("top")) == ("", "api", "")
    one = save(root, topic="moved", content="x"); save(root / "Front End", topic="moved", content="y", replaces=one["id"]); assert area("moved") == ""      # a new version stays where it was
    assert "Each subfolder" in start(root) and "You work in" not in start(root) and "You work in Front End" in start(root / "Front End/src")


def test_project_file(hub, tmp_path):
    """The connector, started the way an agent starts it, in different folders."""
    async def session(folder, tool=None, **args):
        server = StdioServerParameters(command=sys.executable, args=[str(HERE / "connect.py")], cwd=folder)
        async with Client(stdio_client(server)) as c:
            return answer(await c.call_tool(tool, args)) if tool else [t.name for t in (await c.list_tools()).tools]
    def run(*a, **k): return asyncio.run(session(*a, **k))
    def write(folder, access):
        (folder / "MemorAIse.project.toml").write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "{access[0]}"\ntoken = "{access[1]}"\n')
    one, two, none = tmp_path / "one", tmp_path / "two", tmp_path / "none"
    for f in (one / "src", two, none): f.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", one], check=True)
    write(one, hub.a); write(two, hub.memory("other"))
    assert "save" in run(one)
    assert run(one / "src", "save", topic="città", content="Perché no")["status"] == "saved"
    assert run(two, "get_context")["decisions"] == [] and run(none) == []
    (d,) = run(one, "get_context")["decisions"]
    assert d["content"] == "Perché no" and d["author"].startswith("laptop (")
    old = one / "MemorAIse.project.toml"                # 0.5.0 called the project a memory
    old.write_text(old.read_text().replace("project =", "memory ="))
    assert run(one, "get_context")["decisions"] == [d]
    # Claude Code asks for a notification stream; it must be answered at once, not held open
    listen = subprocess.run([sys.executable, HERE / "connect.py"], cwd=one, capture_output=True, text=True, timeout=10,
                            input='{"jsonrpc":"2.0","id":1,"method":"subscriptions/listen","params":{}}\n')
    assert json.loads(listen.stdout)["error"]["code"] == -32601
    # kept out of git, and refused once committed
    def git(*a): return subprocess.run(["git", "-C", one, *a], capture_output=True, text=True).stdout
    assert "MemorAIse" not in git("status", "--porcelain", "--untracked-files=all")
    git("add", "-f", "MemorAIse.project.toml")
    assert "committed to git" in str(run(one, "get_context"))
    write(two, ("other", "wrong")); assert "connect this folder again" in str(run(two, "get_context"))



def test_downloaded_file_gets_its_fixed_name(tmp_path):
    """Setup renames a file that has the project and the computer in its name, and never picks between two."""
    home, repo = tmp_path / "home", tmp_path / "repo"; (home / "bin").mkdir(parents=True); repo.mkdir()
    (home / "bin/vibe").write_text("#!/bin/sh\n"); (home / "bin/vibe").chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:{os.environ['PATH']}"}
    def git(*a): return subprocess.run(["git", "-C", repo, *a], check=True, capture_output=True, text=True).stdout
    def setup(folder=repo):
        r = subprocess.run([sys.executable, HERE / "connect.py", "setup", "vibe"], cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr
    def names(): return sorted(f.name for f in repo.glob("MemorAIse*"))
    text = 'url = "http://127.0.0.1:1"\nproject = "clients/acme"\ntoken = "%s"\n'
    fixed, mine, other = repo / "MemorAIse.project.toml", repo / "MemorAIse.project.clients-acme.città [1].toml", repo / "MemorAIse.project.clients-acme.laptop (1).toml"
    git("init", "-q")
    assert setup()[0] and "here is no MemorAIse.project.toml" in setup()[1]
    mine.write_text(text % "one"); other.write_text(text % "two")
    code, said = setup()                                                    # two downloads: nothing is guessed, and git sees neither
    assert code and mine.name in said and other.name in said and names() == sorted([mine.name, other.name]) and git("status", "--porcelain", "-uall") == ""
    other.unlink()
    code, said = setup()
    assert code == 0 and f"Renamed {mine.name} to MemorAIse.project.toml" in said and names() == [fixed.name] and fixed.read_text() == text % "one"
    assert git("status", "--porcelain", "-uall") == "" and (setup()[0], names()) == (0, [fixed.name])
    other.write_text((text % "two").replace("acme", "shop"))                # a file for another project: nothing is overwritten
    assert setup()[0] and fixed.read_text() == text % "one" and other.exists()
    other.write_text(text % "two"); os.utime(other, (1, 1))                 # an older download: neither
    assert setup()[0] and fixed.read_text() == text % "one" and other.exists()
    os.utime(other)                                                         # a newer file for the same project replaces it
    code, said = setup()
    assert code == 0 and "Replaced MemorAIse.project.toml" in said and names() == [fixed.name] and fixed.read_text() == text % "two"
    other.write_text(text % "two")
    fixed.unlink(); git("add", "-f", other.name)                            # came with the repository: a new name doesn't make it trusted
    code, said = setup()
    assert code and "committed to git" in said and names() == [other.name]
    git("rm", "-q", "--cached", other.name); other.write_text('url = "http://127.0.0.1:1"\n')
    assert "has no project, token" in setup()[1] and names() == [other.name]
    (home / mine.name).write_text(text % "one")                             # the home folder would apply to every project
    assert setup(home)[0] and (home / mine.name).exists()


FOURTH = '''
import connect
NAME, READS_MCP_JSON, FOLDER = "Fourth", True, connect.settings_folder(".fourth")
def add(program, project): connect.edit_text(FOLDER / "hook", lambda text: connect.command("start", "fourth"))
def remove(program, project): connect.edit_text(FOLDER / "hook", lambda text: "")
def say(what, text): return {"hello": text}
'''


def test_changes_at_each_message(hub, tmp_path):
    """An open session hears what others changed, once, and nothing else."""
    repo = tmp_path / "repo"; repo.mkdir(); script = tmp_path / "connect.py"
    script.write_bytes((HERE / "connect.py").read_bytes()); shutil.copytree(HERE / "agents", tmp_path / "agents")
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    def hook(what, session="s1", agent="claude"):
        r = subprocess.run([sys.executable, script, what, agent], cwd=repo, env=env, input=json.dumps({"cwd": str(repo), "session_id": session}), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        out = json.loads(r.stdout or "{}")
        return (out.get("hookSpecificOutput") or out.get("hook_specific_output") or {}).get("additionalContext") or (out.get("hook_specific_output") or {}).get("additional_context", "")
    def own(tool, client="claude-code", **args):                              # through the connector, as an agent does
        lines = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": client, "version": "1"}}},
                 {"id": 2, "method": "tools/call", "params": {"name": tool, "arguments": args}}]
        r = subprocess.run([sys.executable, script], cwd=repo, env=env, input="".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in lines), capture_output=True, text=True)
        reply = json.loads(r.stdout.splitlines()[-1]); assert not reply["result"].get("isError"), reply
        return json.loads(reply["result"]["content"][0]["text"])
    assert hook("message") == ""                                              # not a MemorAIse! project
    (repo / "MemorAIse.project.toml").write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "{hub.a[0]}"\ntoken = "{hub.a[1]}"\n')
    db1 = hub.call(hub.a, "save", topic="database", content="Use DuckDB")
    old = hub.call(hub.a, "save", topic="old", content="Goes away")
    for s in ("s1", "s2"): assert "Use DuckDB" in hook("start", s)
    assert hook("message") == "" and hook("message") == ""

    db2 = hub.call(hub.a, "save", topic="database", content="Use SQLite: è semplice", reason="simple", replaces=db1["id"])
    hub.call(hub.a, "retire", id=old["id"], reason="x"); hub.call(hub.a, "append", topic="log", content="n" * 300)
    text = hook("message")
    assert f"[{db2['id']}] decision database: Use SQLite: è semplice (Why: simple) By " in text and "No longer valid: old" in text
    assert "note log: " + "n" * 120 + "..." in text and "DuckDB" not in text
    assert hook("message") == "" and "SQLite" in hook("message", "s2") and hook("message", "s2") == ""

    # what the agent itself saved in its turn is no news to it, but it is to the other session
    own("save", topic="queue", content="Redis"); own("append", topic="log", content="more"); own("save", topic="storage", content="Files", replaces=db2["id"])
    own("save", client="qwen-code", topic="other-agent", content="From Qwen")
    hook("stop"); text = hook("message")
    assert "other-agent" in text and not any(w in text for w in ("queue", "log", "storage", "database"))
    text = hook("message", "s2")
    assert all(w in text for w in ("queue", "log", "storage", "other-agent", "No longer valid: database"))
    own("retire", id=own("save", topic="brief-idea", content="x")["id"], reason="y"); hook("stop"); assert hook("message") == ""
    hub.sign_in(); hub.ui("save-brief", project="crawler", content="A crawler."); assert "brief project-brief: A crawler." in hook("message", agent="vibe")

    # many changes stay within the limit, and the token is needed here too
    for i in range(12): hub.call(hub.a, "save", topic=f"big-{i:02d}", content="x" * 1500)
    text = hook("message"); assert len(text) < 10000 and "Also changed" in text and "big-00" in text
    for headers, name, code in (({}, hub.a[0], 401), ({"Authorization": f"Bearer {hub.a[1]}"}, "another", 403)):
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{hub.port}/changes/{name}", b'{"seen": {}}', headers))
        assert e.value.code == code

    # a server that is away never stops a message, and a session that started without it gets everything later
    hub.stop(); began = time.time()
    assert hook("message") == "" and "can't be read now" in hook("start", "s3") and hook("message", "s3") == "" and time.time() - began < 6
    hub.start(); (down,) = (tmp_path / "state").glob("*.down"); os.utime(down, (1, 1))
    assert "Current decisions:" in hook("message", "s3") and hook("message", "s3") == "" and hook("message") == ""


def connect_py():
    sys.path.insert(0, str(HERE)); import connect
    return connect


DECIDED = "d598db0efec8a68b"


def test_agents_ask_for_the_update(hub, tmp_path):
    """The agent hears that the connect command has to run again: at each start, and once in an open session. A connect.py that knows nothing of updates passes it on too."""
    files = [HERE / "connect.py", *sorted((HERE / "agents").glob("*.py"))]
    now = hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()[:16]
    assert now == DECIDED, f"connect.py or an agent's file changed. Put the version of this release in VERSION in connect.py. If people have to run the connect command again for it, add a line to NEWS there. If an older one would do harm with this server or no longer work, raise OLDEST in server.py. Then put the new hash in DECIDED: {now}"

    home, repo = tmp_path / "home", tmp_path / "repo"; (home / "bin").mkdir(parents=True); repo.mkdir(); url = f"http://127.0.0.1:{hub.port}"
    (home / "bin/vibe").write_text("#!/bin/sh\n"); (home / "bin/vibe").chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:{os.environ['PATH']}"}
    (repo / "MemorAIse.project.toml").write_text(f'url = "{url}"\nproject = "{hub.a[0]}"\ntoken = "{hub.a[1]}"\n')
    script, command = home / ".local/share/MemorAIse/connect.py", f"curl -fsSL {url}/setup.sh | bash"
    def run(): r = subprocess.run(["bash", "-c", f"{command} -s -- connect {url} vibe"], cwd=repo, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60); assert r.returncode == 0, r.stdout + r.stderr
    def hook(what, session="s1"):
        r = subprocess.run([sys.executable, script, what, "vibe"], cwd=repo, env=env, input=json.dumps({"cwd": str(repo), "session_id": session}), capture_output=True, text=True); assert r.returncode == 0 and not r.stderr, r.stderr
        return (json.loads(r.stdout or "{}").get("hook_specific_output") or {}).get("additional_context", "")
    def before(news):                           # as an earlier version left it, while the server is updated
        with sqlite3.connect(tmp_path / "t.db") as con: con.execute("UPDATE tokens SET news=? WHERE agents IS NOT NULL", (news,))
        con.close()
    asks = lambda text: text.count("has to be updated in this project on this computer") == 1 and f"On Linux and macOS: {command}\n" in text and f"irm {url}/setup.ps1 | iex" in text
    quiet = lambda text: "has to be updated" not in text and "MemorAIse! update" not in text

    assert "update" not in hub.call(hub.a, "get_context")                     # the connect command never ran there
    run(); hub.call(hub.a, "save", topic="database", content="Use SQLite")
    assert quiet(hook("start")) and hook("message") == "" and "update" not in hub.call(hub.a, "get_context")
    hub.sign_in(); hub.ui("save-brief", project="crawler", content="A crawler."); hook("message")
    for news in (0, None):
        before(news); assert asks(hook("message")) and hook("message") == "" and asks(hook("start")) and hook("message") == ""       # once in an open session
        assert asks(hook("start", "s2")) and hook("message", "s2") == "" and asks(hook("start"))                                   # and again in the next ones
        given = hub.call(hub.a, "get_context"); assert asks(given["update"]) and given["brief"].startswith("A crawler.") and ("has to be updated" in given["brief"]) == (news is None)
        assert "has to be updated" not in hub.ui("open", project="crawler")["brief"]["content"] and "update" not in hub.call(hub.b, "get_context")      # nobody else's concern
        run(); assert hook("message") == "" and quiet(hook("start"))


def test_old_connectors_are_refused(tmp_path):
    """A connect.py before OLDEST can't use the server until it is updated. It says so everywhere, loses no question, and still updates itself if it can. The agents are stand-ins."""
    program = tmp_path / "server"; shutil.copytree(HERE, program, ignore=shutil.ignore_patterns(".git", "docs", "__pycache__")); text = (program / "server.py").read_text(); oldest = re.search(r'^OLDEST = "(.+)"', text, re.M)[1]
    mine = connect_py().VERSION; newer = connect_py().newer; versions = re.findall(r"^## \[(\d[^\]]*)\]", (HERE / "CHANGELOG.md").read_text(), re.M); assert mine in versions and oldest in versions and not newer(oldest, mine)
    class Other(Hub):
        def start(self):
            self.proc = subprocess.Popen([sys.executable, program / "server.py", "--config", self.config, "serve"])
            for _ in range(100):
                try: socket.create_connection(("127.0.0.1", self.port), 1).close(); return self
                except OSError: time.sleep(0.1)
            raise RuntimeError("server did not start")
    hub = Other(tmp_path).start(); open_agent = None
    def asks(place, body, headers={}, token=None):
        req = urllib.request.Request(f"{url}/{place}/crawler", json.dumps(body).encode(), {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Authorization": f"Bearer {token or hub.a[1]}"} | headers)
        try: res = urllib.request.urlopen(req)
        except urllib.error.HTTPError as e: res = e
        text = res.read().decode(); return res.status, json.loads(text) if text.startswith("{") else text
    def sql(text): con = sqlite3.connect(tmp_path / "t.db"); con.execute(text); con.commit(); con.close()
    url, listed = f"http://127.0.0.1:{hub.port}", {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    try:
        hub.sign_in(); hub.a = hub.memory("crawler"); hub.call(hub.a, "save", topic="database", content="SQLite")

        # without a version: what the last update told counts. A client without connect.py isn't concerned
        for news, code in (("NULL", 426), ("2", 426), ("3", 200)):
            sql(f"UPDATE tokens SET news={news}"); assert asks("mcp", listed)[0] == code and (asks("git", {"branches": []})[0] == 426) == (code == 426)
        sql("UPDATE tokens SET news=NULL"); assert "decisions" in hub.call(hub.a, "get_context")
        for said, code in ((oldest, 200), (mine, 200), ("0.66.9", 426), ("nonsense", 426)): assert asks("mcp", listed, {"X-MemorAIse-Connector": said})[0] == code, said
        why = asks("mcp", listed)[1]; assert f"curl -fsSL {url}/setup.sh | bash" in why[:200] and f"irm {url}/setup.ps1 | iex" in why[:200] and "0.66.0 or older, needs " + oldest in why
        status, told = asks("changes", {"seen": {"database": 1}}); assert status == 200 and told["version"] and [e["topic"] for e in told["changed"]] == ["MemorAIse! update"] and "SQLite" not in json.dumps(told) and "save it again" in told["changed"][0]["content"]
        assert asks("questions", {"topic": "robots", "question": "Should the crawler read robots.txt again every day?"})[1]["status"] == "open" and asks("connected", {"add": True, "agents": []})[0] == 200
        assert asks("mcp", listed, token="wrong")[0] == 401

        # a later release that no longer accepts this connector: its tools say so, and its hooks update the computer
        home, repo = tmp_path / "home", tmp_path / "home/code/one"; (home / "bin").mkdir(parents=True); repo.mkdir(parents=True); kit = home / ".local/share/MemorAIse"
        (home / "bin/claude").write_text("#!/bin/sh\n"); (home / "bin/claude").chmod(0o755); env = {**{k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}, "HOME": str(home), "PATH": f"{home / 'bin'}:{os.environ['PATH']}"}
        t = Terminal(["bash", "-c", f"curl -fsSL {url}/setup.sh | bash -s -- connect {url} claude"], repo, env); t.until("Its code is"); hub.ui("allow-computer", code=t.until("Open the").split()[0], name="Fedora", project="crawler", projects=[]); assert t.end()[0] == 0
        def hook(what, session="s"):
            r = subprocess.run([sys.executable, kit / "connect.py", what, "claude"], cwd=repo, env=env, input=json.dumps({"cwd": str(repo), "session_id": session}), capture_output=True, text=True); assert r.returncode == 0, r.stderr
            return (json.loads(r.stdout or "{}").get("hookSpecificOutput") or {}).get("additionalContext", "")
        open_agent = subprocess.Popen([sys.executable, kit / "connect.py"], cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        def saves(topic):
            open_agent.stdin.write(json.dumps({"jsonrpc": "2.0", "id": topic, "method": "tools/call", "params": {"name": "save", "arguments": {"topic": topic, "content": "x"}}}) + "\n"); open_agent.stdin.flush(); r = json.loads(open_agent.stdout.readline())["result"]; return not r.get("isError"), r["content"][0]["text"]
        assert "SQLite" in hook("start") and saves("first")[0]
        hub.stop(); change = lambda f, a, b: (program / f).write_text((program / f).read_text().replace(a, b, 1))
        change("server.py", f'\nOLDEST = "{oldest}"', '\nOLDEST = "98.0.0"'); change("connect.py", f'\nVERSION = "{mine}"', '\nVERSION = "98.0.0"'); change("CHANGELOG.md", "\n## [Unreleased]", "\n## [98.0.0] - 2099-01-01"); hub.start()
        done, why = saves("second"); assert not done and why.startswith("Nothing was read or saved") and f"version {mine}, and the server accepts 98.0.0 or newer" in why and f"curl -fsSL {url}/setup.sh | bash` in {repo}" in why and "save it again" in why, why
        known = (kit / "computer.json").read_text(); (kit / "computer.json").write_text("{}")             # as if connected with a downloaded file: it can't, so the user is asked
        said = hook("message"); assert f"curl -fsSL {url}/setup.sh | bash" in said and "98.0.0 or newer is needed" in said and not hook("message"); assert "can't be read now: Nothing was read" in hook("start", "other")
        (kit / "computer.json").write_text(known); assert hook("message") == ""                          # with its key it updates itself, without a word to the user
        for _ in range(200):
            if not (kit / "state/updating").exists(): break
            time.sleep(0.1)
        assert 'VERSION = "98.0.0"' in (kit / "connect.py").read_text()
        said = hook("message"); assert "has just updated itself" in said and "SQLite" in said and "no longer accepts" not in said, said
        done, why = saves("second"); assert not done and "only has to restart this agent" in why, why
        open_agent.kill(); open_agent.wait(); open_agent = subprocess.Popen([sys.executable, kit / "connect.py"], cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); assert saves("second")[0]
    finally:
        if open_agent: open_agent.kill(); open_agent.wait()
        hub.stop()


def test_computers_update_themselves(hub, tmp_path):
    """A hook of an older computer updates every connected folder there, with files that only the server that allowed it can send. After an update of the server, the setup does it. The agents are stand-ins."""
    home = tmp_path / "home"; (home / "bin").mkdir(parents=True); url = f"http://127.0.0.1:{hub.port}"; kit = home / ".local/share/MemorAIse"; hub.sign_in()
    for name in ("claude", "vibe"): (home / "bin" / name).write_text("#!/bin/sh\n"); (home / "bin" / name).chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}, "HOME": str(home), "PATH": f"{home / 'bin'}:{os.environ['PATH']}"}
    folders = {name: home / "code" / name for name in ("one", "two", "off", "gone")}
    for f in folders.values(): f.mkdir(parents=True)
    t = Terminal(["bash", "-c", f"curl -fsSL {url}/setup.sh | bash -s -- connect {url} claude"], folders["one"], env)
    for name in ("two", "off", "gone"): hub.ui("new-project", project=name)
    t.until("Its code is"); hub.ui("allow-computer", code=t.until("Open the").split()[0], name="Fedora", project="crawler", projects=[]); assert t.end()[0] == 0
    def connect(name, *a): r = subprocess.run([sys.executable, kit / "connect.py", *a], cwd=folders[name], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True); assert r.returncode == 0, r.stdout + r.stderr
    for name in ("two", "off", "gone"): _, token = hub.file(name, "Fedora"); (folders[name] / "MemorAIse.project.toml").write_text(f'url = "{url}"\nproject = "{name}"\ntoken = "{token}"\n'); connect(name, "setup", "vibe")
    connect("off", "remove", "vibe"); shutil.rmtree(folders["gone"])
    def hook(what, name="one", agent="claude", session="s"):
        r = subprocess.run([sys.executable, kit / "connect.py", what, agent], cwd=folders[name], env=env, input=json.dumps({"cwd": str(folders[name]), "session_id": session}), capture_output=True, text=True); assert r.returncode == 0 and not r.stderr, r.stderr
        out = json.loads(r.stdout or "{}"); return (out.get("hookSpecificOutput") or {}).get("additionalContext") or (out.get("hook_specific_output") or {}).get("additional_context", "")
    def sql(text): con = sqlite3.connect(tmp_path / "t.db"); rows = con.execute(text).fetchall(); con.commit(); con.close(); return rows
    def older(news=2): (kit / "version").write_text("0.1.0\n"); (kit / "state/updating").unlink(missing_ok=True); sql(f"UPDATE tokens SET news={news} WHERE agents IS NOT NULL"); (kit / "connect.py").write_bytes((HERE / "connect.py").read_bytes() + b"# older\n")
    def there(): return dict(sql("SELECT path, news FROM tokens JOIN memories m ON m.id=memory_id WHERE computer_id=(SELECT id FROM computers WHERE name='Fedora')"))
    def wait():
        for _ in range(200):
            if not (f := kit / "state/updating").exists() or f.read_text(): return
            time.sleep(0.1)
        raise AssertionError("it still updates itself")
    asks, news = lambda text: "has to be updated in this project" in text, len(connect_py().NEWS)

    # an open session starts it and goes on. The next agent on this computer tells the user, once
    hook("start"); assert hook("message") == ""; older(); (home / ".vibe/hooks.toml").write_text("")
    assert hook("message") == "" and not asks(hook("start", "two", "vibe", "v")); wait()
    said = hook("message"); assert "has just updated itself on this computer to version " + VERSION in said and "~/code/one; ~/code/two. Restart Mistral Vibe if open" in said and "off" not in said and "gone" not in said and not asks(said), said
    assert hook("message") == "" and not asks(hook("start", "two", "vibe", "v2")) and (kit / "version").read_text().strip() == VERSION and (kit / "connect.py").read_bytes() == (HERE / "connect.py").read_bytes()
    assert {k: v for k, v in there().items() if k in ("crawler", "two")} == {"crawler": news, "two": news} and there()["off"] == there()["gone"] == 2 and "connect.py start vibe" in (home / ".vibe/hooks.toml").read_text() and not list(folders["off"].glob(".mcp.json"))

    # files without the proof change nothing, and then the user is asked. So is one without a key
    older(); known = json.loads((kit / "computer.json").read_text()); (kit / "computer.json").write_text(json.dumps({u: {**m, "key": "another"} for u, m in known.items()}))
    assert hook("message") == ""; wait(); assert asks(hook("message")) and hook("message") == "" and (kit / "connect.py").read_bytes().endswith(b"# older\n") and "don't come from the server that allowed" in (kit / "state/update-error.txt").read_text() and there()["crawler"] == 2
    older(); (kit / "computer.json").unlink(); assert asks(hook("start", session="new")) and not (kit / "state/updating").exists()
    req = lambda nonce, token: urllib.request.urlopen(urllib.request.Request(f"{url}/files/crawler", json.dumps({"nonce": nonce}).encode(), {"Authorization": f"Bearer {token}"}))
    for nonce, token, code in (("0" * 32, "wrong", 401), ("x", hub.a[1], 400), ("0" * 32, hub.a[1], 400)):          # laptop has a downloaded file, so no key
        with pytest.raises(urllib.error.HTTPError) as e: req(nonce, token)
        assert e.value.code == code

    # the end of an update of the server: this computer's folders, with what failed, and the others
    (kit / "computer.json").write_text(json.dumps(known)); older(); (folders["one"] / ".claude/settings.local.json").write_text("{"); program = tmp_path / "program"; program.mkdir()
    (program / "memoraise").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{HERE}/server.py" --config "{hub.config}" "$@"\n'); (program / "memoraise").chmod(0o755)
    sql("UPDATE tokens SET agents='[\"claude\"]' WHERE computer_id=(SELECT id FROM computers WHERE name='laptop')"); hub.computer("desktop"); sql("UPDATE computers SET key_hash='x' WHERE name='desktop'"); sql(f"UPDATE tokens SET agents='[\"claude\"]', news={news} WHERE computer_id=(SELECT id FROM computers WHERE name='desktop')")
    def end(): r = subprocess.run(["bash", "-c", f'MEMORAISE_LIBRARY=1; . "{HERE}/setup.sh"; set -euo pipefail; FOLDER="{program}"; SETTINGS="{hub.config}"; answers_here && update_connected'], env=env, capture_output=True, text=True); assert r.returncode == 0 and not r.stderr, r; return r.stdout
    said = end(); assert "✗ 1 of 2 connected folders on this computer could not be updated" in said and "✓ ~/code/two   updated" in said and re.search("✗ ~/code/one   Claude Code: .* is not valid JSON", said) and "Fedora" not in said, said
    assert "desktop   updates itself when" in said and "laptop    run the connect command there once more" in said, said
    (folders["one"] / ".claude/settings.local.json").unlink(); older(); assert "✓ 2 connected folders on this computer are up to date\n" in end() and there()["crawler"] == news
    shutil.rmtree(kit); assert "Fedora " in end()                                # no connected folder on the server's own computer


def test_model_and_version(hub, tmp_path):
    """The connector finds out which model saves something from what the agents tell their hooks, or says nothing."""
    repo = tmp_path / "repo"; repo.mkdir(); script = tmp_path / "connect.py"
    script.write_bytes((HERE / "connect.py").read_bytes()); shutil.copytree(HERE / "agents", tmp_path / "agents")
    (repo / "MemorAIse.project.toml").write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "{hub.a[0]}"\ntoken = "{hub.a[1]}"\n')
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "QWEN"))}
    def hook(what, agent, session, env={}, **given):
        r = subprocess.run([sys.executable, script, what, agent], cwd=repo, env=clean | env, input=json.dumps({"cwd": str(repo), "session_id": session, **given}), capture_output=True, text=True)
        assert r.returncode == 0 and not r.stderr, r.stderr
    def saves(name, client, version, env={}, tool="save", **args):
        lines = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": client, "version": version}}},
                 {"id": 2, "method": "tools/call", "params": {"name": tool, "arguments": args or {"topic": name, "content": "x" + name}}}]
        r = subprocess.run([sys.executable, script], cwd=repo, env=clean | env, input="".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in lines), capture_output=True, text=True)
        assert '"isError": false' in r.stdout.splitlines()[-1], r.stdout + r.stderr
        if tool != "save": return
        v = hub.call(hub.a, "history", topic=name)["versions"][0]
        return v["author"], v.get("agent_version"), v.get("model")
    assert saves("t0", "mistral-vibe", "3.2.9") == ("laptop (mistral-vibe)", "3.2.9", None)          # no hook ran yet
    hook("start", "vibe", "v1", model="devstral-2"); hook("message", "vibe", "v1")
    assert saves("t1", "mistral-vibe", "3.2.9") == ("laptop (mistral-vibe)", "3.2.9", "devstral-2")
    hook("stop", "vibe", "v1"); hook("start", "vibe", "v2", model="other"); hook("message", "vibe", "v2")
    assert saves("t2", "mistral-vibe", "3.2.9")[2] == "other"                                          # the one that is working
    hook("message", "vibe", "v1"); assert saves("t3", "mistral-vibe", "3.2.9")[2] is None              # could be either
    # Claude Code and Qwen Code tell the connector their session; both can change models on the way
    for s, m in (("c1", "claude-opus-5-6"), ("c2", "claude-haiku-5-5[1m]")): hook("start", "claude", s, model=m); hook("message", "claude", s)
    assert saves("t4", "claude-code", "2.1", {"CLAUDE_CODE_SESSION_ID": "c1"}) == ("laptop (claude-code)", "2.1", "claude-opus-5-6")
    assert saves("t5", "claude-code", "2.1", {"CLAUDE_CODE_SESSION_ID": "c2"})[2] == "claude-haiku-5-5[1m]"
    hook("stop", "claude", "c1", model="claude-sonnet-5-6"); hook("message", "claude", "c1")
    assert saves("t6", "claude-code", "2.1", {"CLAUDE_CODE_SESSION_ID": "c1"})[2] == "claude-sonnet-5-6"
    qwen = {"QWEN_CODE_SESSION_ID": "q1", "QWEN_CODE_STARTUP_VERSION": "0.33.1"}
    hook("start", "qwen", "q1", model="qwen3-coder"); hook("message", "qwen", "q1", {"QWEN_CODE_MODEL": "qwen4/plus"})
    assert saves("t7", "qwen-cli-mcp-client-MemorAIse", "0.0.1", qwen) == ("laptop (qwen)", "0.33.1", "qwen4/plus")

    # rejected and retired ones too; agents are not bothered with it
    c1 = {"CLAUDE_CODE_SESSION_ID": "c1"}
    saves("t7", "claude-code", "2.1", c1, topic="t7", content="another"); hub.sign_in(); (c,) = hub.ui("open", project="crawler")["conflicts"]
    assert (c["rejected"][0]["model"], c["rejected"][0]["agent_version"], c["current"]["model"]) == ("claude-sonnet-5-6", "2.1", "qwen4/plus")
    settle(hub, c, 0)
    v = hub.ui("history", project="crawler", topic="t7")["versions"][0]; assert v["model"] == "claude-sonnet-5-6" and "chosen by admin" in v["author"]
    saves("t1", "claude-code", "2.1", c1, tool="retire", id=hub.call(hub.a, "read", topic="t1")["entry"]["id"], reason="old")
    rows = {(a["what"], a["topic"]): a["model"] for a in hub.ui("open", project="crawler")["activity"]}
    assert rows["saved", "t1"] == "devstral-2" and rows["retired", "t1"] == "claude-sonnet-5-6" and rows["saved", "t0"] == ""
    assert "model" not in hub.call(hub.a, "get_context")["decisions"][0]


def test_hooks(hub, tmp_path):
    """What the agents run by themselves, with the input and the output format of each."""
    home, repo = tmp_path / "home", tmp_path / "repo"
    (home / "bin").mkdir(parents=True); repo.mkdir()
    script = home / "my scripts" / "connect.py"; script.parent.mkdir()
    script.write_bytes((HERE / "connect.py").read_bytes()); shutil.copytree(HERE / "agents", script.parent / "agents")
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "PATH": f"{home / 'bin'}{os.pathsep}{os.environ['PATH']}"}
    for k in ("CLAUDE_PROJECT_DIR", "CLAUDE_CONFIG_DIR", "VIBE_HOME"): env.pop(k, None)
    def run(*a, **given):
        r = subprocess.run([sys.executable, script, *a], cwd=repo if a[0] in ("setup", "remove") else tmp_path, env=env, input=json.dumps({"cwd": str(repo), **given}), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout) if r.stdout.startswith("{") else r.stdout
    def git(*a, date=None):
        subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True,
                       env={**env, **({"GIT_COMMITTER_DATE": date} if date else {})})
    def saved(**args):                                                       # an agent saves through the connector
        lines = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "save", "arguments": args}})
        time.sleep(0.05); r = subprocess.run([sys.executable, script], cwd=repo, env=env, input=lines + "\n", capture_output=True, text=True)
        assert '"isError": false' in r.stdout, r.stdout + r.stderr; time.sleep(0.05)
    def context(agent="claude", **given): return run("start", agent, **given)["hookSpecificOutput"]["additionalContext"]

    assert run("start", "claude") == "" and run("stop", "claude") == ""      # not a MemorAIse! project
    git("init", "-q"); git("commit", "-q", "--allow-empty", "-m", "Old work (#3)", date="2020-01-01T00:00:00Z")
    (repo / "MemorAIse.project.toml").write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "{hub.a[0]}"\ntoken = "{hub.a[1]}"\n')
    assert "No decisions are saved yet" in context()
    one = hub.call(hub.a, "save", topic="database", content="Use DuckDB: è veloce", reason="no server")
    text = context()
    assert f"[{one['id']}] database: Use DuckDB: è veloce (Why: no server)" in text and "pull request" not in text
    assert "DuckDB" in run("start", "vibe")["hook_specific_output"]["additional_context"] and "DuckDB" in context("qwen")

    # the reminder: only after changes, once, and not when something was saved
    assert run("stop", "claude") == ""
    (repo / "a.py").write_text("1")
    first = run("stop", "claude")
    assert first["decision"] == "block" and "save it now" in first["reason"]
    assert run("stop", "claude", stop_hook_active=True) == "" and run("stop", "claude") == ""
    (repo / "b.py").write_text("1")
    assert run("stop", "vibe") == ""                                         # too soon after the last one
    (asked,) = (script.parent / "state").glob("*.asked")
    os.utime(asked, (1, 1))
    assert run("stop", "vibe")["decision"] == "deny"
    os.utime(asked, (1, 1)); (repo / "c.py").write_text("1"); saved(topic="queue", content="SQLite")
    assert run("stop", "qwen") == "" and run("stop", "qwen") == ""
    (repo / "d.py").write_text("1")
    assert run("stop", "qwen")["decision"] == "block"

    # merged pull requests: new ones only, until somebody summed them up
    later = f"@{int(time.time()) + 5} +0000"
    for title in ("Merge pull request #12 from me/x\n\nAdd queue", "Squashed (#13)", "Mentions #14 only", "Merge branch 'y' into 'main'\n\nSee merge request a/b!15"):
        git("commit", "-q", "--allow-empty", "-m", title, date=later)
    text = context()
    assert all(f"- pr-{n}: commit" in text for n in (12, 13, 15)) and "pr-14" not in text and "pr-3:" not in text
    saved(topic="pr-12", content="Adds a queue", kind="note")
    saved(topic="pr-12", content="Another summary", kind="note")
    assert "- pr-12:" not in context() and "- pr-13:" in context()
    got = hub.call(hub.a, "get_context")
    assert got["pull_requests"] == [12] and got["notes"] == [] and hub.ui("open", project="crawler")["conflicts"] == []

    hub.sign_in(); hub.ui("save-brief", project="crawler", content="A crawler for client sites.")
    text = context()
    assert 0 < text.index("A crawler for client sites.") < text.index("Current decisions:")
    saved(topic="locked", content="Fails with: database is locked. Use one file.", kind="mistake", reason="one writer")
    assert "Known mistakes, do not repeat them:\n- [" in context() and "Use one file. (Cause: one writer)" in context()

    # a big memory stays within what Claude Code accepts, and names what it leaves out
    for i in range(12): hub.call(hub.a, "save", topic=f"big-{i:02d}", content="x" * 1500, area="crawl")
    text = context()
    assert "(area crawl)" in text and "Areas, with their number of entries: crawl 12" in text and "Call get_context with the area" in text
    assert len(text) < 10000 and "read them before you touch their topic: " in text and "big-11" in text
    hub.stop()
    assert "can't be read now" in context() and run("stop", "claude", stop_hook_active=True) == ""
    hub.start()

    # setting them up keeps everybody else's hooks, twice is the same as once, and removing leaves nothing
    for a in ("claude", "qwen", "vibe"):
        (home / "bin" / a).write_text('#!/bin/sh\necho "${0##*/} $*" >> "$HOME/calls"\n'); (home / "bin" / a).chmod(0o755)
    (home / ".claude").mkdir(); (home / ".vibe").mkdir()
    mine = {"model": "è", "hooks": {"Stop": [{"matcher": "", "hooks": [{"type": "command", "command": "say done"}]}]}}
    (home / ".claude/settings.json").write_text(json.dumps(mine))
    (home / ".vibe/config.toml").write_text('[tools.bash]\npermission = "ask"\n')
    (home / ".vibe/hooks.toml").write_text('[[hooks]]\nname = "mine"\ntype = "pre_tool"\ncommand = "true"\n')
    files = [home / f for f in (".claude/settings.json", ".qwen/settings.json", ".vibe/hooks.toml")]
    assert "here is no MemorAIse.project.toml" in subprocess.run([sys.executable, script, "setup", "vibe"], cwd=home, env=env, capture_output=True, text=True).stderr
    refused = lambda *a: subprocess.run([sys.executable, script, *a], cwd=repo, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr
    assert "ame the agents to connect" in refused("setup") and "nknown agent cursor" in refused("setup", "cursor", "vibe")
    run("setup", "vibe")                                                     # only what was chosen
    assert files[2].read_text().count("MemorAIse-") == 4 and json.loads(files[0].read_text()) == mine and not files[1].exists() and not (repo / ".mcp.json").exists()
    (repo / ".mcp.json").write_text('{"mcpServers": {"other": {"command": "è"}}}')
    calls = (home / "calls").read_text().splitlines()
    assert calls[0] == "vibe mcp remove MemorAIse" and calls[1].startswith("vibe mcp add MemorAIse") and len(calls) == 2
    every = ("claude", "qwen", "vibe")
    run("setup", *every)
    servers = json.loads((repo / ".mcp.json").read_text())["mcpServers"]        # Claude Code and Qwen Code read this one, and any older registration goes
    assert servers["other"] == {"command": "è"} and servers["MemorAIse"]["args"] == ["${HOME}/my scripts/connect.py"]
    assert [c for c in (home / "calls").read_text().splitlines()[2:] if " add " in c and "vibe" not in c] == [] and "claude mcp remove --scope user MemorAIse" in (home / "calls").read_text()
    allowed = ["get_context", "read", "search", "history", "save", "append", "claim", "release", "hold", "suggest_order", "questions", "answer", "propose", "import_memories", "import_questions"]    # everything but retire
    vibes = home / ".vibe/config.toml"
    assert json.loads(files[1].read_text())["permissions"]["allow"] == [f"mcp__MemorAIse__{t}" for t in allowed]
    assert tomllib.loads(vibes.read_text())["tools"] == {"bash": {"permission": "ask"}, **{f"MemorAIse_{t}": {"permission": "always"} for t in allowed}}
    approval = repo / ".claude/settings.local.json"                          # for this server only, and not in git
    assert json.loads(approval.read_text()) == {"enabledMcpjsonServers": ["MemorAIse"], "permissions": {"allow": [f"mcp__MemorAIse__{t}" for t in allowed]}} and "qwen mcp approve MemorAIse" in (home / "calls").read_text()
    assert "settings.local" not in subprocess.run(["git", "-C", repo, "status", "--porcelain", "-uall"], capture_output=True, text=True).stdout
    before = [f.read_text() for f in files]; approval.write_text('{"model": "è", "disabledMcpjsonServers": ["MemorAIse", "x"], "permissions": {"deny": ["y"]}}'); run("setup", *every)
    assert json.loads(approval.read_text()) == {"model": "è", "disabledMcpjsonServers": ["x"], "permissions": {"deny": ["y"], "allow": [f"mcp__MemorAIse__{t}" for t in allowed]}, "enabledMcpjsonServers": ["MemorAIse"]}
    assert [f.read_text() for f in files] == before
    claude, qwen, vibe = json.loads(before[0]), json.loads(before[1]), tomllib.loads(before[2])["hooks"]
    assert claude["model"] == "è" and claude["hooks"]["Stop"][0] == mine["hooks"]["Stop"][0] and len(claude["hooks"]["Stop"]) == 2
    assert [h["name"] for h in vibe] == ["mine", "MemorAIse-start", "MemorAIse-message", "MemorAIse-work", "MemorAIse-stop"]
    for c in (claude["hooks"]["SessionStart"][0]["hooks"][0]["command"], qwen["hooks"]["SessionStart"][0]["hooks"][0]["command"], vibe[1]["command"]):
        r = subprocess.run(c, shell=True, env=env, input=json.dumps({"cwd": str(repo)}), capture_output=True, text=True)
        assert "DuckDB" in r.stdout, c
    skills = [home / f / "skills" / n / "SKILL.md" for f in (".claude", ".qwen", ".vibe") for n in ("add-memory", "remove-memory", "list-memories", "import-memories", "import-questions")]
    assert len({f.read_text() for f in skills}) == 5                         # the same five for every agent
    assert all('\ndescription: "MemorAIse! - ' in f.read_text() for f in skills)
    skills[0].write_text("my own")
    run("remove", "qwen")
    assert json.loads(files[1].read_text()) == {} and files[0].read_text() == before[0]
    run("setup", "qwen")
    assert files[1].read_text() == before[1]
    run("remove", *every)
    assert json.loads(approval.read_text())== {"model": "è", "disabledMcpjsonServers": ["x", "MemorAIse"], "permissions": {"deny": ["y"]}} and tomllib.loads(vibes.read_text()) == {"tools": {"bash": {"permission": "ask"}}} and "qwen mcp reject MemorAIse" in (home / "calls").read_text()
    assert json.loads(files[0].read_text()) == mine and json.loads(files[1].read_text()) == {} and len(tomllib.loads(files[2].read_text())["hooks"]) == 1
    assert [f.exists() for f in skills] == [True] + [False] * 14

    # a new agent is one file, which the server passes on; a broken one is left out and doesn't harm the others
    assert json.load(urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/agents"))["vibe"] == (HERE / "agents/vibe.py").read_text()
    hub.sign_in()
    assert hub.ui("me")["agents"]["vibe"] == {"name": "Mistral Vibe", "reads_project": False}
    (script.parent / "agents/broken.py").write_text("NAME = ")
    (script.parent / "agents/fourth.py").write_text(FOURTH)
    (home / "bin/fourth").write_text("#!/bin/sh\n"); (home / "bin/fourth").chmod(0o755)
    r = subprocess.run([sys.executable, script, "setup", "--from", f"http://127.0.0.1:{hub.port}", "fourth"], cwd=repo, env=env, capture_output=True, text=True)
    assert rows(r.stdout) == {"Fourth": "connected"} and "broken.py is left out" in r.stderr and (home / ".fourth/hook").read_text().strip().endswith("connect.py' start fourth")
    (script.parent / "agents/broken.py").unlink()
    assert "Shared memory of the project" in run("start", "fourth")["hello"]
    files[0].write_text("{ // mine\n}")                                       # not plain JSON: left alone, and said so
    r = subprocess.run([sys.executable, script, "setup", *every], cwd=repo, env=env, capture_output=True, text=True)
    assert r.returncode == 1 and "is not valid JSON, so it stays as it is" in r.stdout and files[0].read_text() == "{ // mine\n}"


def test_brief(hub):
    """People write it, every agent reads it first, and no agent can change it."""
    assert "brief" not in hub.call(hub.a, "get_context") and hub.ui("open", project="crawler")["brief"] is None
    save = lambda text, replaces=None: hub.ui("save-brief", project="crawler", content=text, replaces=replaces)
    one = save("A crawler for client sites. Goal: reports by March.")["id"]
    assert save("Something else")["status"] == "conflict" and save("x" * 1501, one)["status"] == 400
    two = save("A crawler for client sites. Reports work.", one)["id"]
    got = hub.call(hub.a, "get_context")
    assert got["brief"].endswith("Reports work.") and got["decisions"] == got["notes"] == [] and hub.call(hub.a, "get_context", area="css")["brief"]
    for tool, a in (("save", {"topic": "Project brief", "content": "mine"}), ("save", {"topic": "Project brief", "content": "mine", "replaces": two}),
                    ("save", {"topic": "other", "content": "mine", "replaces": two}), ("append", {"topic": "project-brief", "content": "mine"}), ("retire", {"id": two, "reason": "x"})):
        assert "changed by people" in str(hub.call(hub.a, tool, **a)), tool
    assert hub.call(hub.a, "search", query="crawler")["results"] == [] and hub.ui("entries", project="crawler")["entries"] == []
    assert hub.ui("open", project="crawler")["conflicts"] == [] and [v["id"] for v in hub.ui("history", project="crawler", topic="project-brief")["versions"]] == [two, one]
    assert save("", two)["status"] == "retired" and "brief" not in hub.call(hub.a, "get_context") and "id" in save("Again")


def test_mistakes(hub):
    save = lambda **a: hub.call(hub.a, "save", **a)
    save(topic="database", content="Use DuckDB"); save(topic="todo", content="Two crawls to compare", kind="note")
    m = save(topic="duckdb-locked", content="Two crawls at once fail: database is locked. Open one file per crawl.", reason="one writer", kind="mistake", area="storage")
    got = hub.call(hub.a, "get_context")
    assert [x["id"] for x in got["mistakes"]] == [m["id"]] and len(got["decisions"]) == len(got["notes"]) == 1
    assert hub.call(hub.a, "get_context", area="css")["mistakes"] == []
    topics = lambda **a: [x["topic"] for x in hub.call(hub.a, "search", query="crawls", **a)["results"]]
    assert topics(kind="mistake") == ["duckdb-locked"] and set(topics()) == {"duckdb-locked", "todo"} and topics(kind="mistake", area="css") == []
    ui = lambda **a: [x["topic"] for x in hub.ui("entries", project="crawler", **a)["entries"]]
    assert ui(kind="mistake") == ["duckdb-locked"] and ui(kind="note", query="crawls") == ["todo"] and len(ui(kind="")) == 3
    p = [x for x in hub.ui("projects")["projects"] if x["project"] == "crawler"][0]
    assert (p["decisions"], p["notes"], p["mistakes"]) == (1, 1, 1)
    hub.ui("save", project="crawler", topic="css", content="Don't", kind="mistake")
    assert hub.call(hub.a, "read", topic="css")["entry"]["kind"] == "mistake"
    assert "is a mistake" in str(hub.call(hub.a, "append", topic="css", content="more"))


def test_open_session_recovers(hub, tmp_path):
    """An agent that is open while its file is refused, missing or the server is off keeps MemorAIse! and gets the tools once it is repaired, without connecting again."""
    import queue, threading
    home, repo = tmp_path / "home", tmp_path / "repo"; home.mkdir(); repo.mkdir(); file = repo / "MemorAIse.project.toml"
    (home / "connect.py").write_bytes((HERE / "connect.py").read_bytes())
    def write(token): file.write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "crawler"\ntoken = "{token}"\n')
    class Agent:
        def __init__(self, name="claude-code"):
            self.proc = subprocess.Popen([sys.executable, home / "connect.py"], cwd=repo, env={**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            self.got, self.n, self.news = queue.Queue(), 0, []; threading.Thread(target=lambda: [self.got.put(json.loads(line)) for line in self.proc.stdout], daemon=True).start()
            self.hello = self.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": name, "version": "1"})
        def ask(self, method, **params):
            self.n += 1; self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}) + "\n"); self.proc.stdin.flush()
            while (m := self.got.get(timeout=20)).get("id") != self.n: self.news.append(m)
            return m
        def tools(self): r = self.ask("tools/list"); return [t["name"] for t in r["result"]["tools"]] if "result" in r else r["error"]["message"]
        def context(self): return self.ask("tools/call", name="get_context", arguments={})["result"]
        def told(self, seconds=45): m = self.news.pop() if self.news else self.got.get(timeout=seconds); assert m["method"] == "notifications/tools/list_changed"
        def end(self): self.proc.stdin.close(); self.proc.wait(10)
    write("wrong"); a, vibe = Agent(), Agent("vibe"); assert "setup.sh | bash" in a.hello["result"]["instructions"] and a.tools() == ["get_context"] and "setup.sh | bash" in vibe.tools()          # an error, so that vibe keeps no short list
    assert a.context()["isError"] and "restart" not in a.context()["content"][0]["text"]
    write(hub.a[1]); a.told(); assert "save" in a.tools() and not a.context().get("isError"); a.end(); vibe.end()
    file.unlink(); a = Agent(); assert a.tools() == []; write(hub.a[1]); a.told(); assert "save" in a.tools(); a.end()
    hub.stop(); a = Agent(); assert "save" in a.tools() and "not reachable" in a.context()["content"][0]["text"]          # the tools it had last
    hub.start(); assert not a.context().get("isError"); a.told(1)                                                         # at the next call already
    write("wrong"); assert a.context()["isError"]; write(hub.a[1]); assert not a.context().get("isError"); a.end()


def test_server_gets_another_address(hub, tmp_path, monkeypatch):
    """The names and addresses here are made up: a stand-in sends those that "work" to the server. Only finding the name in a network isn't tested."""
    import importlib.util
    import connect                                                          # otherwise the copy below stays as this module for the tests after it
    home, repo = tmp_path / "home", tmp_path / "repo"; home.mkdir(); repo.mkdir(); file = repo / "MemorAIse.project.toml"; monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    (home / "connect.py").write_bytes((HERE / "connect.py").read_bytes()); spec = importlib.util.spec_from_file_location("connect_moved", home / "connect.py"); c = importlib.util.module_from_spec(spec); monkeypatch.setitem(sys.modules, "connect_moved", c); spec.loader.exec_module(c)
    name, old, new, works, real = socket.gethostname().split(".")[0].lower() + ".local", "192.0.2.7", "198.51.100.9", set(), socket.getaddrinfo
    far = "100.100.1.7"                                                     # as through Tailscale: another way to the same server
    def look_up(host, *a, **k):
        if a[:1] == (None,) and host in works: return [(socket.AF_INET, 1, 6, "", ({name: old}.get(host, host), 0))]
        if host in works: return real("127.0.0.1", *a, **k)
        if host in (name, old, new, far): raise socket.gaierror("no such place")
        return real(host, *a, **k)
    monkeypatch.setattr(socket, "getaddrinfo", look_up); at = lambda host: f"http://{host}:{hub.port}"
    def write(host, more=""): file.write_text(f'# mine\nurl = "{at(host)}"\nproject = "crawler"\ntoken = "{hub.a[1]}"\nareas = "subfolders"\n{more}')
    def ask(): return c.ask_changes(file, {}, 5)
    def again(): c.marker(file, "looked").unlink(missing_ok=True)
    write(old); works |= {old}; c.keep(at(old), {"key": "k", "tokens": {}}); ask(); s = c.settings(file); assert s["url"] == at(old) and "address" not in s and s["server"]          # the name doesn't work here
    works |= {name}; ask(); assert c.settings(file)["url"] == at(old)                                                                       # not tried at every message
    again(); ask(); s = c.settings(file); assert (s["url"], s["address"], s["areas"]) == (at(name), at(old), "subfolders") and file.read_text().startswith("# mine") and [f.name for f in repo.iterdir()] == [file.name]
    assert list(json.loads(c.KEPT.read_text())) == [at(name)] and c.kept(at(old))["key"] == "k"                                              # its key is found under any address
    works -= {old}; ask(); works -= {name}; works |= {old}; ask()                                                                            # the one that works is used
    works -= {old}
    with pytest.raises(c.Unreachable, match="address changed"): ask()
    works |= {new}; assert c.moved_here(file, at(new)) and c.settings(file)["url"] == at(new); ask()                                         # the connect command with the new address
    write(name, f'address = "{at(old)}"\nserver = "another"\n'); works -= {name}; works |= {old}
    with pytest.raises(c.Unreachable): ask()                                                                                                 # another server has that address now: it gets no token
    assert not c.moved_here(file, at(new)) and c.settings(file)["url"] == at(name)
    works |= {name, old, far}; again(); write(far); ask(); s = c.settings(file); assert s["url"] == at(far) and s["server"] and not s.get("address")     # connected through a VPN: the name works only at home
    c.take_address(file, at(old)); assert c.settings(file)["url"] == at(far)                                                                 # and the command with the address at home doesn't change that
    again(); write(old); ask(); assert c.settings(file)["url"] == at(name); c.take_address(file, at(old)); assert c.settings(file)["url"] == at(name)
    c.take_address(file, at(far)); assert c.settings(file)["url"] == at(far)                                                                 # but the other way round, the one that works everywhere counts
    again(); write("127.0.0.1"); works |= {name}; before = file.read_text(); ask(); assert file.read_text() == before                         # on the server's own computer nothing changes
    id = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/server-id").read())["id"]; hub.stop(); hub.start(); assert c.server_at(at("127.0.0.1")) == id


def test_folder_without_project(tmp_path):
    """No tools and no error. Vibe is the exception: it would remember an empty list for a day, in every folder."""
    def tools(client):
        lines = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": client, "version": "1"}}}, {"id": 2, "method": "tools/list"}]
        r = subprocess.run([sys.executable, HERE / "connect.py"], cwd=tmp_path, env={**os.environ, "HOME": str(tmp_path)}, input="".join(json.dumps({"jsonrpc": "2.0", **l}) + "\n" for l in lines), capture_output=True, text=True)
        return json.loads(r.stdout.splitlines()[1])
    assert tools("claude-code")["result"] == {"tools": []} and "no MemorAIse.project.toml" in tools("mistral-vibe")["error"]["message"]


def parts_of(page):
    """The menu on the left of a page: {name: number}"""
    return {html.unescape(name): int(n) for name, n in re.findall(r'>([^<]+) \((\d+)\)</a>', re.search(r'<nav class="views".*?</nav>', page, re.S)[0])}


def test_the_parts_of_questions(hub):
    """Each part of Questions stands in the menu with its number, and one is shown at a time. What is done moves on to what is left"""
    hub.sign_in(); page = lambda rest="": html.unescape(hub.html("page", path="crawler", tab="questions" + rest)[1]); ui = lambda name, **v: hub.ui(name, project="crawler", **v)
    assert parts_of(page()) == {"Agents' questions": 0} and "No open questions." in page()
    ask = lambda topic, text: httpx2.post(f"http://127.0.0.1:{hub.port}/questions/crawler", json={"topic": topic, "question": text}, headers={"Authorization": f"Bearer {hub.a[1]}"})
    ask("crawl-rate", "How many pages a second may the crawler ask one website for?"); hub.call(hub.a, "save", topic="storage", content="DuckDB")
    for who, topic, text in ((hub.a, "fonts", "One font"), (hub.a, "storage", "SQLite"), (hub.a, "agent-name", "AcmeBot"), (hub.b, "agent-name", "Call it AcmeBot")): hub.call(who, "propose", topic=topic, content=text, kind="decision", area="design" if topic == "fonts" else "")
    assert parts_of(page()) == {"Agents' questions": 1, "Imported": 1, "Clashes": 1, "Duplicates": 1 + 1}
    shows = lambda rest: {x for x in ("crawl-rate", "fonts", "storage", "agent-name") if f">{x}</b>" in page(rest)}
    assert [shows(x) for x in ("", "&asked", "&waiting", "&clash", "&twice")] == [{"crawl-rate"}, {"crawl-rate"}, {"fonts"}, {"storage"}, {"agent-name"}]
    assert 'data-moved="#/crawler?questions&asked"' in page() and "data-moved" not in page("&asked") and 'data-moved="#/crawler?questions&find=x&asked"' in page("&find=x") and "Remove the duplicates" in page("&twice") and "Remove the duplicates" not in page("&waiting")
    found = page("&asked&find=AcmeBot"); assert parts_of(found) == {"Agents' questions": 0, "Imported": 0, "Clashes": 0, "Duplicates": 2} and "Nothing here with “AcmeBot”. Found in " in found and '<a href="#/crawler?questions&find=AcmeBot&twice">Duplicates (2)</a>' in found
    ids = {i["topic"]: i["id"] for i in ui("proposals")["items"]}; ui("mark-important", of="proposal", id=ids["fonts"], important=True); assert [*parts_of(page())][0] == "Important" and shows("") == {"fonts"} and "Imported" not in parts_of(page())
    assert shows("&waiting") == {"storage"} and 'data-moved="#/crawler?questions&clash"' in page("&waiting") and shows("&asked") == {"crawl-rate"}                             # the last imported one is gone: on to the clashes, not to the start
    ui("drop-question", id=ui("questions")["open"][0]["id"], reason="No"); ui("choose", do="drop", ids=[i["id"] for i in ui("proposals")["items"]])
    assert parts_of(page()) == {"Agents' questions": 0, "Closed": 1, "Dropped imports": 4} and shows("&open&closed") == set() and "How many pages" in page("&open&closed") and shows("&dropped") == {"fonts", "storage", "agent-name"}


def test_no_endless_redraw(hub):
    """What makes a page draw itself again must never be on a page that has nothing new. In 0.64.0 a dropdown had it."""
    hub.sign_in(); hub.call(hub.a, "save", topic="css", content="Use plain CSS", area="web")
    script = (HERE / "dashboard/dashboard.js").read_text(); [name] = re.findall(r'"\[(data-[a-z]+)\]": \(\) => \{ if \(!busy\(\)\) redraw\(\)', script)
    for tab in ("entries", "tree", "tree&pairs", "questions", "work", "conflicts", "activity", "areas", "settings", "settings&topics", "settings&topics&area", "settings&github"): assert name not in hub.html("page", path="crawler", tab=tab)[1], tab


def test_finding_a_question(hub):
    """The search on Questions: all words, in the topic and the whole text of questions and imported items, together with the other filters"""
    hub.sign_in(); page = lambda rest="": hub.html("page", path="crawler", tab="questions" + rest)[1]; assert "data-finds" not in page()
    ask = lambda topic, text, **v: httpx2.post(f"http://127.0.0.1:{hub.port}/questions/crawler", json={"topic": topic, "question": text, **v}, headers={"Authorization": f"Bearer {hub.a[1]}"})
    ask("old-robots", "Should the crawler keep old copies of robots.txt for a year?"); hub.ui("drop-question", project="crawler", id=hub.ui("questions", project="crawler")["open"][0]["id"], reason="No space")
    ask("crawl-rate", "How many pages a second may the crawler ask one website for, if robots.txt says nothing?", issues=[12]); ask("exports", "Which format do the exports for clients get?")
    hub.call(hub.a, "propose", topic="robots-cache", content="Read ROBOTS.txt again every day" + " and so on" * 60 + " until midnight", kind="decision", area="fetching")
    hub.call(hub.a, "propose", topic="fonts", content="Use one font", kind="decision", reason="Robots don't see it", area="design")
    for words, open_, closed in (("robots", 3, 1), ("ROBOTS%20midnight", 1, 0), ("second%20robots", 1, 0), ("%2312", 1, 0), ("fetching", 1, 0), ("space", 0, 1), ("nothing-like-it", 0, 0)):
        n = parts_of(page(f"&find={words}")); assert (sum(n.values()) - n["Closed"], n["Closed"]) == (open_, closed), words
    shown = page("&find=robots&closed"); assert "old-robots" in shown and "crawl-rate" not in shown and 'value="robots"' in shown and "Nothing here with “a&amp;b”" in page("&find=a%26b")
    shown = page("&waiting&find=robots&area=design"); assert "fonts" in shown and "robots-cache" not in shown and "&amp;find=robots&amp;waiting&amp;area=fetching" in shown                 # the areas keep what was typed


def test_areas_that_only_wait(hub):
    """A project whose areas are only on imported items and open questions: every dropdown offers them, and the answer window has chosen the question's own"""
    hub.sign_in(); web = lambda what, **v: hub.html(what, project="crawler", **v)[1]; page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    for topic, area in (("robots", "fetching"), ("tables", "storage")): hub.call(hub.a, "propose", topic=topic, content=f"About {topic}", kind="decision", area=area)
    hub.call(hub.a, "propose", topic="exports", content="Which format do exports get?", kind="question", area="reports")
    ids = {i["topic"]: i["id"] for i in hub.ui("proposals", project="crawler")["items"]}; hub.ui("choose", project="crawler", do="keep", ids=[ids["exports"]])
    httpx2.post(f"http://127.0.0.1:{hub.port}/questions/crawler", json={"topic": "robots", "question": "Should the crawler read robots.txt again every day?"}, headers={"Authorization": f"Bearer {hub.a[1]}"})
    for n in range(2):                          # without any entry, and with one
        for shown in (web("edit"), *([page("areas")] if n else []), web("edit-proposal", id=ids["tables"]), *(web("answer", id=q["id"]) for q in hub.ui("questions", project="crawler")["open"])):
            assert all(f'data-name="{a}"' in shown for a in ("fetching", "storage", "reports")), shown[:300]
        opens = {q["topic"]: web("answer", id=q["id"]) for q in hub.ui("questions", project="crawler")["open"]}
        chosen = lambda w: re.search(r'<input type="hidden" name="area" value="([^"]*)"', w)[1]; assert (chosen(opens["exports"]), chosen(opens["robots"])) == ("reports", "fetching")
        hub.call(hub.a, "save", topic="language", content="Write English")
    shown = web("opened", topic="language"); assert all(f'data-name="{a}"' in shown for a in ("fetching", "storage", "reports"))
    assert hub.ui("entries", project="crawler")["areas"] == []                            # the panel counts only what is there


def test_areas(hub):
    def save(who=hub.a, **k): return hub.call(who, "save", **k)
    css = save(topic="css", content="Use plain CSS", area="Front End")
    save(topic="hosting", content="Host on one VPS", area="infrastructure")
    save(topic="language", content="Write English")
    hub.call(hub.a, "append", topic="bugs", content="Menu flickers", area="front-end")
    everything, front = hub.call(hub.a, "get_context"), hub.call(hub.a, "get_context", area="front end")
    assert everything["areas"] == front["areas"] == {"front-end": 2, "infrastructure": 1}
    assert [d["topic"] for d in everything["decisions"]] == ["language", "css", "hosting"]
    assert [d["topic"] for d in front["decisions"]] == ["language", "css"] and front["notes"][0]["area"] == "front-end"
    assert [d["topic"] for d in hub.call(hub.a, "get_context", area="new")["decisions"]] == ["language"]
    found = [r["topic"] for r in hub.call(hub.a, "search", query="use host write", area="infrastructure")["results"]]
    assert sorted(found) == ["hosting", "language"]
    # a new version, an appended note and a settled conflict keep the area; the same content only moves
    new = save(topic="css", content="Use Tailwind", replaces=css["id"])
    hub.call(hub.a, "append", topic="bugs", content="Footer too")
    assert hub.call(hub.a, "get_context")["areas"]["front-end"] == 2
    assert save(topic="css", content="Use Tailwind")["status"] == "unchanged"
    save(hub.b, topic="css", content="Use Sass", area="styles")
    (c,) = hub.ui("open", project="crawler")["conflicts"]
    settle(hub, c, 0, replaces=new["id"])
    css = hub.call(hub.a, "read", topic="css")["entry"]
    assert css["content"] == "Use Sass" and css["area"] == "styles"
    assert save(topic="css", content="Use Sass", area="")["status"] == "moved" and "area" not in hub.call(hub.a, "read", topic="css")["entry"]
    assert hub.call(hub.a, "read", topic="css")["entry"]["id"] == css["id"]
    def ui(**k): return [e["topic"] for e in hub.ui("entries", project="crawler", **k)["entries"]]
    assert ui(area="infrastructure") == ["hosting"] and ui(area="") == ["css", "language"] and len(ui()) == 4
    shown = lambda **v: (text := hub.html("entries", project="crawler", **v)[1], re.findall(r'<b>([^<]+)</b>', text.split('id="entries"')[1]), re.findall(r"<span>([^<]+)</span><span class=\"count\">(\d+)", text))[1:]          # the panel of areas and the list
    rows, areas = shown(); assert len(rows) == 4 and areas[:2] == [("All", "4"), ("No area", "2")] and ("infrastructure", "1") in areas and shown(area="infrastructure") == (["hosting"], areas) and shown(area="gone") == (rows, areas)
    rows, areas = shown(query="host", area="infrastructure"); assert rows == ["hosting"] and areas[0][0] == "All" and shown(query="host", area="front-end", changed="query")[0][0] == "hosting"
    assert ("<details" in hub.html("entries", project="crawler")[1], ' open' in hub.html("entries", project="crawler")[1].split("<summary")[0], ' open' in hub.html("entries", {"shut": True}, project="crawler")[1].split("<summary")[0]) == (True, True, False)
    assert ui(area="infrastructure", query="host") == ["hosting"] and ui(area="", query="host") == []


def test_status(hub, tmp_path):
    """Stored for every entry, set by the database, and nothing is retired without a reason."""
    one = hub.call(hub.a, "save", topic="db", content="DuckDB"); two = hub.call(hub.a, "save", topic="db", content="SQLite", replaces=one["id"])
    for reason in ("", "  "):
        assert "say why" in str(hub.call(hub.a, "retire", id=two["id"], reason=reason))
        assert "say why" in str(hub.ui("retire", project="crawler", id=two["id"], reason=reason))
    assert hub.call(hub.a, "read", topic="db")["entry"]["status"] == "current"
    hub.call(hub.a, "retire", id=two["id"], reason=" Too slow ")
    assert [(v["status"], v["retired_reason"]) for v in hub.call(hub.a, "history", topic="db")["versions"]] == [("retired", "Too slow"), ("replaced", "replaced")]
    con = sqlite3.connect(tmp_path / "t.db")
    assert [r[0] for r in con.execute("SELECT status FROM memory_1 ORDER BY id")] == ["replaced", "retired"]
    with pytest.raises(sqlite3.Error): con.execute("UPDATE memory_1 SET status='current'")
    con.close()


def test_activity_excerpts(hub):
    db = hub.call(hub.a, "save", topic="db", content="Use DuckDB " + "x" * 500)
    for text in ("Menu flickers", "Footer too"): hub.call(hub.a, "append", topic="bugs", content=text)
    hub.call(hub.a, "retire", id=db["id"], reason="Moved")
    got = sorted((a["what"], a["topic"], a["excerpt"][:15], len(a["excerpt"]) <= 200) for a in hub.ui("open", project="crawler")["activity"])
    assert got == [("retired", "db", "Moved", True), ("saved", "bugs", "Footer too", True), ("saved", "bugs", "Menu flickers", True), ("saved", "db", "Use DuckDB xxxx", True)]


def test_agent_activity(hub):
    """Only what agents did, with a bell on what waits for a person. The Quick start counts people too."""
    hub.sign_in(); page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    assert "Waiting for you" not in page("start") and "No agent has written anything yet" in page("activity")
    hub.call(hub.a, "save", topic="db", content="Use DuckDB"); hub.call(hub.b, "save", topic="db", content="Use SQLite")
    hub.ui("save", project="crawler", topic="by-hand", content="Written by a person", reason="", kind="decision", area="web")
    hub.stop(); con = sqlite3.connect(hub.config.parent / "t.db"); who = con.execute("SELECT author FROM memory_1 WHERE topic='db'").fetchone()[0]
    day, earlier = (time.strftime("%Y-%m-%dT10:00:00+00:00", time.gmtime(time.time() - n * 86400)) for n in (2, 60))
    con.execute("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES('port','Which port?',?,'','m1',?,?)", (who, day, day))
    con.executemany("INSERT INTO memory_1_proposals(topic,kind,content,reason,area,author,agent_version,model,created_at,source) VALUES(?,'decision',?,'','',?,'','m1',?,?)",
                    [("k1", "Known one", who, earlier, ""), ("k2", "Known two", who, earlier, ""), ("k3", "From a file", who, earlier, "notes.md")])
    con.commit(); con.close(); hub.start(); hub.sign_in()
    did = lambda: {(a["what"], a["topic"]): a for a in hub.ui("open", project="crawler")["activity"]}
    now = did(); assert {k: a["waits"] for k, a in now.items()} == {("saved", "db"): "", ("refused", "db"): "conflict", ("saved", "by-hand"): "", ("asked", "port"): "question", ("sent", ""): "import"}
    assert now["sent", ""]["n"] == now["sent", ""]["waiting"] == 2
    text = page("activity"); assert "by-hand" not in text and all(x in text for x in ("Which port?", "Choose a version", "Keep or drop", ">Answer<", "3 of these wait for you")) and text.count('class="tag alert bell"') == 3
    part = lambda **given: hub.html("activity", project="crawler", **given)[1]
    only = part(waits="yes"); assert "Use DuckDB" not in only and "Which port?" in only and "Show all" in only
    one = part(day=day[:10], who=who); assert "Which port?" in one and "Use DuckDB" not in one and "Show all days" in one and "Use DuckDB" in part(day="2001-01-01", who=who) and "Use DuckDB" in part(back="999", day="x")
    assert "Nothing matches these filters" in part(kinds=["mistake"]) and "Which port?" not in part(kinds=["decision"])
    first = page("start"); assert all(x in first for x in ("open question<", "imported items to keep or drop", "conflict to settle", "2 by agents, 1 by people", ">web<", ">No area<"))

    # one that a person keeps stays on the day when the agent sent it, and the bell goes away with what it is about
    ids = [i["id"] for i in hub.ui("proposals", project="crawler", dropped=False)["items"] if i["topic"] in ("k1", "k2")]
    assert hub.ui("choose", project="crawler", do="keep", ids=ids)["entries"] == 2 and "error" not in hub.ui("drop-question", project="crawler", id=1, reason="Over")
    now = did(); assert now["sent", ""]["at"] == earlier and (now["sent", ""]["n"], now["sent", ""]["waits"]) == (2, "") and now["asked", "port"]["waits"] == "" and "dashboard" in now["kept", "k1"]["who"]
    text = page("activity"); assert "k1" not in text and "1 of these waits for you" in text


def test_console(hub, tmp_path):
    """The memoraise command and its panel, in a real terminal."""
    folder = tmp_path / "p"; folder.mkdir()
    env = {**os.environ, "HOME": str(tmp_path), "TERM": "xterm"}; env.pop("CLAUDE_PROJECT_DIR", None)
    def run(*a):
        r = subprocess.run([sys.executable, HERE / "memories.py", *a], cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return (r.stdout + r.stderr).strip()
    assert "here is no MemorAIse.project.toml" in run("list")
    (folder / "MemorAIse.project.toml").write_text(f'url = "http://127.0.0.1:{hub.port}"\nproject = "{hub.a[0]}"\ntoken = "{hub.a[1]}"\n')
    assert run("list") == "Nothing is saved yet." and "needs a terminal" in run()
    assert run("add", "Città", "Perché no", "--area", "Front end") == "Saved as 1."
    assert run("add", "db", "Use", "DuckDB", "--decision", "--why", "fast") == "Saved as 2."
    hub.call(hub.a, "save", topic="pr-7", content="Adds \x1b[31m\na queue", kind="note")
    d = hub.call(hub.a, "read", topic="db")["entry"]
    assert (d["content"], d["kind"], d["reason"], d["author"]) == ("Use DuckDB", "decision", "fast", "laptop (console)")
    assert run("list").startswith("Saved: 1 decision, 2 notes.\n") and "TO DO" not in run("list")
    lines = run("list").splitlines()[2:]
    assert [l.split()[:3] for l in lines[1:]] == [["2", "db", "decision"], ["3", "pr-7", "note"], ["1", "città", "note"]] and "\x1b" not in run("list")
    assert "db" in run("list", "duckdb") and "already exists as 2" in run("add", "db", "SQLite")
    assert "say why" in run("remove", "1") and "Removed 1" in run("remove", "1", "--why", "Not true") and "no current memory 1" in run("remove", "1", "--why", "x") and "use list" in run("remove", "db")
    for n in range(2): hub.call(hub.a, "propose", topic=f"p{n}", content=f"Fact {n}", kind="note")
    hub.call(hub.a, "save", topic="db", content="Use SQLite", kind="decision")
    to_do = f"TO DO in the dashboard:\n- 1 conflict to settle: http://127.0.0.1:{hub.port}/#/crawler?conflicts\n- 2 open questions to answer. 2 of them are imported, and not saved until you keep them: http://127.0.0.1:{hub.port}/#/crawler?questions"
    assert run("list").endswith("\n\n" + to_do) and "TO DO" not in run("list", "duckdb")
    assert hub.call(hub.a, "get_context", all_notes=True)["to_do"] == to_do and not {"saved", "to_do"} & set(hub.call(hub.a, "get_context"))

    if os.name == "nt": return
    import pty, fcntl, struct, termios
    child, fd = pty.fork()
    if not child:
        os.chdir(folder); os.execve(sys.executable, [sys.executable, str(HERE / "memories.py")], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
    def screen(text, keys=""):
        """Sends keys, then waits until the text is on the screen."""
        if keys: os.write(fd, keys.encode())
        seen, end = b"", time.time() + 10
        while time.time() < end:
            if select.select([fd], [], [], 0.1)[0]: seen += os.read(fd, 65536)
            if text in seen.decode(errors="replace").split("\x1b[2J")[-1]: time.sleep(0.1); return
        raise AssertionError(f"{text!r} not in {seen.decode(errors='replace')!r}")
    screen("- 1 conflict to settle"); screen("2 of 2 memories", "r")
    screen("Topic, short", "a"); screen("Text:", "queue\r"); screen("Decision, note or mistake?", "SQLite is enough\r"); screen("Area", "d\r"); screen("Why", "storage\r"); screen("Saved as 4", "simple\r")
    screen("1 of 3 memories", "/sqlite"); screen("Enter: open", "\r")
    screen("Ctrl+C cancels", "e"); screen("Cancelled", "\x03")
    screen("Text [SQLite is enough]", "e"); screen("Area", "Use Redis\r"); screen("Why", "\r"); screen("Saved as 5", "\r")
    screen("0 of 3 memories", "r"); screen("3 of 3 memories", "/\x1b"); screen("Up and down scroll", "\x1b[B\x1b[B\r"); screen("3 of 3", "x")
    q = hub.call(hub.a, "history", topic="queue")["versions"]
    assert [(v["content"], v["kind"], v["area"]) for v in q] == [("Use Redis", "decision", "storage"), ("SQLite is enough", "decision", "storage")]
    screen("Remove 5, queue?", "d"); screen("Nothing removed", "\r"); screen("Remove 5, queue?", "d"); screen("Removed 5", "Not needed\r")
    os.write(fd, b"q")
    assert os.waitpid(child, 0)[1] == 0
    assert hub.call(hub.a, "read", topic="queue")["status"] == "not_found"


def test_topics_notes_and_odd_input(hub):
    a = hub.call(hub.a, "save", topic="db engine", content="SQLite for crawl storage")
    b = hub.call(hub.a, "save", topic="storage", content="DuckDB for crawl storage")
    assert b["related"][0]["id"] == a["id"]                                # near-duplicate topic is flagged
    c = hub.call(hub.a, "save", topic="Storage", content="Both", replaces=b["id"])
    assert hub.call(hub.a, "save", topic="storage", content="Both")["status"] == "unchanged"
    assert hub.call(hub.a, "retire", id=a["id"], reason="merged")["status"] == "retired"
    hub.call(hub.a, "save", topic="città", content="Perché no", kind="note")
    ctx = hub.call(hub.a, "get_context")
    assert [d["id"] for d in ctx["decisions"]] == [c["id"]] and ctx["notes"][0]["topic"] == "città"
    assert hub.call(hub.a, "search", query="perche")["results"]            # accents don't matter
    for q in ['"', "a AND (", "*", "", "NEAR/2 - ^x"]:
        assert "results" in hub.call(hub.a, "search", query=q)
    assert "characters" in hub.call(hub.a, "save", topic="big", content="x" * 9000)["error"]


def test_backup_and_restart(hub, tmp_path):
    hub.call(hub.a, "save", topic="t", content="keep me")
    hub.cli("backup", str(tmp_path / "b.db"))
    hub.stop(); hub.configure("b.db"); hub.start()
    assert hub.call(hub.a, "search", query="keep")["results"][0]["content"] == "keep me"


def test_automatic_backup(tmp_path):
    """When a backup is due, what is cleaned up, and what the dashboard says when it fails."""
    import server
    from datetime import datetime as at
    hub = Hub(tmp_path); given = hub.config.read_text(); away = tmp_path / "nas/MemorAIse"
    def settings(text): hub.config.write_text(given + "[backup]\n" + text); server.load_config(hub.config)
    server.load_config(hub.config); assert server.cfg["backup"]["times"] == ["03:00"]          # a file from before
    monday = at(2026, 12, 28, 12, 0)
    assert server.last_due(monday) == at(2026, 12, 28, 3) and server.last_due(at(2026, 12, 28, 2)) == at(2026, 12, 27, 3)
    settings('times = ["23:00", "11:30"]'); assert server.last_due(monday) == at(2026, 12, 28, 11, 30) and server.last_due(at(2026, 12, 28, 9)) == at(2026, 12, 27, 23)
    settings('days = ["Sunday", "wednesday"]'); assert server.last_due(monday) == at(2026, 12, 27, 3)
    settings('days = ["monday"]'); assert server.last_due(at(2026, 12, 28, 2)) == at(2026, 12, 21, 3)
    settings("times = []"); assert server.last_due(monday) is None
    for bad, says in (('times = ["3am"]', "times must"), ('times = ["24:00"]', "times must"), ('days = ["sun"]', "days must"), ("keep_days = 0", "keep_days must"), ("often = 1", "unknown setting: often")):
        hub.config.write_text(given + "[backup]\n" + bad); r = hub.run("backup", "x"); assert says in r.stderr and r.returncode

    settings('days = ["sunday"]\nkeep_days = 2'); server.init(); folder = tmp_path / "backups"
    first = server.automatic_backup(monday); assert first == folder / "auto-20261228-120000.db" and server.automatic_backup(at(2026, 12, 30)) is None
    for name in ("before-update-20200101-000000.db", "before-update-20200102-000000.db", "before-update-mine.db", "auto-mine.db", "mine.db"): (folder / name).write_text("x")
    assert server.automatic_backup(at(2027, 1, 3, 2, 59)) is None and first.exists()            # older than 2 days, but the newest
    second = server.automatic_backup(at(2027, 1, 3, 3, 0)); assert second.exists() and not first.exists()
    assert {f.name for f in folder.iterdir()} == {second.name, "before-update-20200102-000000.db", "before-update-mine.db", "auto-mine.db", "mine.db"}          # the newest of each kind, and what isn't ours
    assert sqlite3.connect(second).execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    settings(f'folder = "{away.as_posix()}"'); hub.start()                                      # a disk that isn't there
    try:
        hub.sign_in(); time.sleep(0.5)
        assert "that disk may be away" in hub.ui("projects")["backup_problem"] and not away.exists()
        hub.stop(); away.mkdir(parents=True); hub.start(); hub.sign_in(); time.sleep(1)         # missed, so made at the start
        assert hub.ui("projects")["backup_problem"] == "" and [f.suffix for f in away.iterdir()] == [".db"]
    finally: hub.stop()


def test_move_data(hub, tmp_path):
    """The database, its backups and the settings move together, and an interruption at any step loses nothing"""
    new = tmp_path / "data here" / "MemorAIse.db"; settings = tmp_path / "config here" / "MemorAIse.toml"; old = tmp_path / "t.db"; notes = settings.with_name(".moving")
    first, given = hub.config, hub.config.read_text() + "# mine\n"; copy = tmp_path / "backups/auto-20260101-030000.db"
    move = lambda to=new: hub.cli("move-data", to, settings)
    hub.memory("keep"); assert "still running" in hub.run("move-data", new, settings).stderr and old.exists() and not new.parent.exists() and not settings.exists()
    hub.stop(); first.write_text(given); shutil.rmtree(copy.parent); copy.parent.mkdir(); hub.cli("backup", copy); (copy.parent / "mine.txt").write_text("x")
    keep = lambda file: bool(sqlite3.connect(file).execute("SELECT 1 FROM memories WHERE path='keep'").fetchone())
    where = lambda: tomllib.loads(hub.config.read_text())

    # Killed at each step in turn. The settings that count always name a database with the data, and the next run ends the move
    for step in ("shutil.copy2", "server.os.replace", "server.remove_moved"):
        shutil.rmtree(new.parent, ignore_errors=True); shutil.rmtree(settings.parent, ignore_errors=True); hub.config = first
        code = f"""import os, shutil, sys; sys.path.insert(0, {str(HERE)!r}); import server
server.load_config({str(first)!r}); {step} = lambda *a, **k: os._exit(9); server.move_data({str(new)!r}, {str(settings)!r})"""
        saved = {f: f.read_bytes() for f in (old, first, copy)}
        assert subprocess.run([sys.executable, "-c", code]).returncode == 9, step
        if settings.exists(): hub.config = settings
        assert settings.exists() == (step == "server.remove_moved") and keep(tmp_path / where()["storage"]["database"]), step
        move(); hub.config = settings
        assert keep(new) and not old.exists() and not first.exists() and not notes.exists() and not list(tmp_path.rglob("*.part")), step
        assert (new.parent / "backups" / copy.name).exists() and [f.name for f in copy.parent.iterdir()] == ["mine.txt"], step
        assert where()["storage"]["database"] == str(new) and where()["backup"]["folder"] == str(new.parent / "backups") and "# mine" in settings.read_text()
        for f, data in saved.items(): f.write_bytes(data)

    # Paths set by hand keep pointing to the same places
    shutil.rmtree(new.parent); settings.unlink(); hub.config = first; (tmp_path / "copies").mkdir()
    first.write_text(given + '[backup]\nfolder = "copies"    # by hand\n[lance]\nfolder = "la"\n'); hub.cli("move-data", old, settings); hub.config = settings
    assert (where()["storage"]["database"], where()["backup"]["folder"], where()["lance"]["folder"]) == (str(old), str(tmp_path / "copies"), str(tmp_path / "la"))
    assert keep(old) and "# by hand" in settings.read_text() and not first.exists()

    new.parent.mkdir(); shutil.copy(old, new); (new.parent / "connect.py").write_text("connector"); before = new.read_bytes()          # both places have one: neither is touched
    assert "already a database" in hub.run("move-data", new, settings).stderr and new.read_bytes() == before and keep(old)
    old.unlink(); move(); assert keep(new)                                                         # installed again: finds the data from before
    hub.start(); hub.sign_in(); assert any(p["project"] == "keep" for p in hub.ui("projects")["projects"]); hub.stop()
    move(old); assert keep(old) and "MemorAIse.db" not in [f.name for f in new.parent.iterdir()] and (new.parent / "connect.py").exists()          # and back
    hub.start()


def test_backups_page(hub, tmp_path):
    """The admin changes the settings in the browser: only those values change in the file, and they apply at once."""
    hub.sign_in(); toml = hub.config; before = toml.read_text(); folder = tmp_path / "nas"
    b = hub.ui("backups"); assert (b["times"], b["days"], b["keep_days"], b["folder"], b["problem"]) == (["03:00"], [], 5, "backups", "") and b["next"]
    new = {"times": ["23:00", "12:30", "23:00"], "days": ["sunday", "monday"], "keep_days": 30, "folder": "copies"}
    b = hub.ui("change-backups", **new); assert (b["times"], b["days"]) == (["12:30", "23:00"], ["monday", "sunday"]) and (tmp_path / "copies").is_dir()
    assert toml.read_text().startswith(before.rstrip()) and tomllib.loads(toml.read_text())["backup"] == {"times": ["12:30", "23:00"], "days": ["monday", "sunday"], "keep_days": 30, "folder": "copies"}
    # comments, line ends and what comes after stay as they are
    text = '[backup]   # mine\r\ntimes = [\r\n  "01:00", # early\r\n]   # when\r\nkeep_days=3 # few\r\n\r\n' + before.strip().replace("\n", "\r\n")
    toml.write_bytes(text.encode()); folder.mkdir(); name = str(folder / 'ne"w\\è'); os.mkdir(name)
    assert "error" not in hub.ui("change-backups", times=["02:00"], days=[], keep_days=5, folder=name)
    after = toml.read_bytes().decode(); assert '# mine\r\n' in after and 'times = ["02:00"]   # when' in after and "keep_days=5 # few" in after and after.endswith(before.strip().replace("\n", "\r\n"))
    assert tomllib.loads(after)["backup"] == {"times": ["02:00"], "days": [], "keep_days": 5, "folder": name}
    good = {"times": ["02:00"], "days": [], "keep_days": 5, "folder": name}
    for bad, says in (({"folder": str(tmp_path / "away")}, "no folder"), ({"folder": " "}, "give a folder"), ({"times": ["9"]}, "times must"), ({"keep_days": 0}, "keep_days must"), ({"keep_days": "x"}, "keep_days must"), ({"folder": str(toml)}, "no folder")):
        assert says in hub.ui("change-backups", **{**good, **bad})["error"] and toml.read_bytes().decode() == after
    toml.write_bytes(after.replace("built_in_model = false", "built_in_model = true").encode())           # changed by hand while it runs
    assert "changed by hand" in hub.ui("change-backups", **good)["error"]; toml.write_bytes(after.encode())
    n = len(hub.ui("backups")["files"]); time.sleep(1.1); b = hub.ui("back-up-now"); assert len(b["files"]) == n + 1 and b["files"][0]["kind"] == "Automatic"
    os.rename(name, name + "x"); assert "no folder" in hub.ui("back-up-now")["error"] and "no folder" in hub.ui("backups")["problem"]
    hub.ui("change-backups", **{**good, "times": [], "folder": "copies"}); assert hub.ui("backups")["next"] is None
    p = hub.ui("add-person", name="anna", projects=["crawler"]); hub.sign_in("anna", p["password"])
    assert all(hub.ui(a)["status"] == 403 for a in ("backups", "change-backups", "back-up-now", "delete-backups"))


def test_delete_backups(hub, tmp_path):
    """The admin deletes backups on their page: only what is in the list, in a process of its own, and nothing else in those folders."""
    hub.sign_in(); deadline = time.time() + 5; folder, copies = tmp_path / "copies", tmp_path / "backups"
    while not hub.ui("backups")["files"] and time.time() < deadline: time.sleep(0.1)
    hub.ui("change-backups", times=["03:00"], days=[], keep_days=5, folder="copies"); time.sleep(0.5)
    odd = "-rf $(touch x) 'a\" b;.db"
    for f in (folder / odd, folder / "by-hand.db", copies / "before-update-20200101-000000.db", tmp_path / "t-before-restore-20200101-000000.db", tmp_path / "outside.db"): hub.cli("backup", f)
    (folder / "photos.db").write_text("not ours"); (folder / "notes.txt").write_text("x"); (copies / "before-update-mine.db").write_text("x")
    if os.name != "nt": (folder / "link.db").symlink_to(tmp_path / "outside.db")
    second = sqlite3.connect(folder / "in-use.db"); second.execute("PRAGMA journal_mode=WAL"); second.execute("CREATE TABLE memories(a)"); second.commit()
    listed = lambda: {f["name"]: f for f in hub.ui("backups")["files"]}
    files = listed(); auto = [n for n in files if n.startswith("auto-")]; assert auto
    assert {n: files[n]["kind"] for n in files if n not in auto} == {odd: "Made by hand", "by-hand.db": "Made by hand", "before-update-20200101-000000.db": "Before an update", "t-before-restore-20200101-000000.db": "Before a restore"}
    assert files["t-before-restore-20200101-000000.db"]["elsewhere"] == str(tmp_path) and files[odd]["elsewhere"] == ""
    everything = lambda: {str(f) for f in tmp_path.rglob("*") if not f.name.startswith("t.db-")}
    before = everything()
    for bad in (["../outside.db"], [str(tmp_path / "outside.db")], ["link.db"], [""], []): assert "gone already" in hub.ui("delete-backups", ids=bad)["error"]
    assert everything() == before
    assert "Tick at least one" in hub.html("delete-backups")[1] and "No other backup" not in hub.html("delete-backups", ids=[files[odd]["id"]])[1] and "No other backup" in hub.html("delete-backups", ids=[f["id"] for f in files.values()])[1]
    gone = [odd, "t-before-restore-20200101-000000.db", *auto]; r = hub.ui("delete-backups", ids=[files[n]["id"] for n in gone])
    assert len(r["ids"]) == len(gone) and before - everything() == {str((tmp_path if "restore" in n else folder if (folder / n) in map(type(folder), before) else copies) / n) for n in gone}
    time.sleep(1); hub.ui("change-backups", times=["03:00"], days=[], keep_days=5, folder="copies"); time.sleep(1); assert not [n for n in listed() if n.startswith("auto-")]          # the deleted one isn't made again at once
    text = hub.html("page", path="", tab="backups", after={"action": "delete-backups", "sent": {}, "answer": r})[1]; assert f"Deleted {len(gone)} backups." in text and "Backups taken (2)" in text
    assert "Keep for how many days" not in text and "Keep for how many days" in hub.html("page", path="", tab="backups&settings")[1]
    for n in range(23): hub.cli("backup", folder / f"n{n}.db") if n == 0 else shutil.copy(folder / "n0.db", folder / f"n{n}.db")
    text = hub.html("page", path="", tab="backups&2")[1]; assert "Page 2 of 3" in text and text.count('name="ids"') == 10 and 'href="#/?backups&amp;3"' in text
    if os.name != "nt" and os.geteuid():                                    # root may delete anywhere
        folder.chmod(0o500); r = hub.ui("delete-backups", ids=[listed()["n1.db"]["id"]]); folder.chmod(0o700); assert "n1.db" in listed()["n1.db"]["problem"]


@pytest.mark.skipif(os.name == "nt", reason="delete-backup.sh is for Linux and macOS")
def test_delete_backup_programs(tmp_path):
    """delete-backup.sh, and what stands in for it on Windows, delete and refuse the same."""
    import server
    for run in (lambda *a: subprocess.run(["/bin/sh", HERE / "delete-backup.sh", *a], capture_output=True, text=True), lambda folder, *n: subprocess.run([sys.executable, HERE / "server.py", "delete-backup", "--", folder, *n], capture_output=True, text=True)):
        folder = tmp_path / "a folder"; shutil.rmtree(folder, ignore_errors=True); (folder / "dir.db").mkdir(parents=True); (tmp_path / "out.db").write_text("x")
        for n in ("-x.db", "a b.db", "*.db", "keep.db", "notes.txt"): (folder / n).write_text("x")
        (folder / "link.db").symlink_to(tmp_path / "out.db")
        r = run(folder, "-x.db", "*.db", "a b.db", "gone.db"); assert (r.returncode, r.stderr) == (0, ""), r.stderr
        r = run(folder, "../out.db", str(tmp_path / "out.db"), "link.db", "dir.db", "notes.txt"); assert r.returncode == 1 and r.stderr.count("not deleted") == 5, r.stderr
        assert {f.name for f in folder.iterdir()} == {"keep.db", "notes.txt", "link.db", "dir.db"} and (tmp_path / "out.db").exists()


def test_delete_old_backups_button(hub, tmp_path):
    """The button takes what is older than the settings say, but never the newest of a kind, nor what was made by hand or before a restore."""
    from datetime import datetime, timedelta
    hub.sign_in(); hub.ui("change-backups", times=[], days=[], keep_days=5, folder="copies"); copies, beside = tmp_path / "copies", tmp_path / "backups"; copies.mkdir(exist_ok=True); beside.mkdir(exist_ok=True)
    for f in [*copies.glob("*.db"), *beside.glob("*.db")]: f.unlink()
    def put(place, kind, days): at = datetime.now() - timedelta(days=days); f = place / f"{kind}-{at:%Y%m%d-%H%M%S}.db"; hub.cli("backup", f); os.utime(f, (at.timestamp(),) * 2); return f
    stay = [put(copies, "auto", 6), put(beside, "before-update", 7), put(tmp_path, "t-before-restore", 40)]; hub.cli("backup", copies / "mine.db"); os.utime(copies / "mine.db", (1e9, 1e9)); stay.append(copies / "mine.db")
    assert "No old backups" in hub.html("delete-old-backups")[1]
    old = [put(copies, "auto", 8), put(copies, "auto", 9), put(beside, "before-update", 10)]
    text = hub.html("delete-old-backups")[1]; assert "Delete 3 old backups?" in text and "Automatic: 2" in text and "Before an update: 1" in text and "frees" in text and "mine.db" not in text
    ids = json.loads(re.search(r'data-with="([^"]*ids[^"]*)"', text)[1].replace("&#34;", '"'))["ids"]; assert len(hub.ui("delete-backups", ids=ids)["ids"]) == 3
    assert all(f.exists() for f in stay) and not any(f.exists() for f in old)


def test_slow_deletion(tmp_path, monkeypatch):
    """A disk that takes long: the answer comes after 2 seconds, and the page says what is still being deleted. The script is a stand-in."""
    import server
    from dashboard import pages
    hub = Hub(tmp_path); server.load_config(hub.config); server.init(); (tmp_path / "backups").mkdir(); server.backup(tmp_path / "backups/mine.db")
    (tmp_path / "delete-backup.sh").write_text('sleep 3.5; echo "$2: the disk is read-only" >&2; exit 1\n'); monkeypatch.setattr(server, "PROGRAM", tmp_path)
    b = server.show_backups({}, None)["files"][0]; start = time.time(); r = server.delete_backups({"ids": [b["id"]]}, None); assert 1.9 < time.time() - start < 3
    def shows(): return str(pages.h.div[pages.backups_taken(pages.Context({"name": "x", "admin": True, "agents": []}, lambda *_, **__: server.show_backups({}, None), {}, ValueError), "", r["ids"])])
    assert "1 backup is still being deleted" in shows() and "data-soon data-soon-with" in shows() and "disabled" in shows()
    with pytest.raises(server.ToolError): server.delete_backups({"ids": [b["id"]]}, None)
    time.sleep(2.5); assert "1 backup could not be deleted" in shows() and "the disk is read-only" in shows() and "data-soon data-soon-with" not in shows()


def test_kill_backup_and_restore(hub, tmp_path):
    """Every save that was answered survives a hard kill, and a restore brings back exactly the backup."""
    saved = []
    def writer():
        try:
            for i in range(1000):
                if hub.call(hub.a, "append", topic=f"log-{i % 5}", content=f"line {i}")["status"] in ("created", "appended"): saved.append(i)
        except BaseException: pass                                         # the kill
    w = threading.Thread(target=writer); w.start()
    while len(saved) < 25: time.sleep(0.01)
    hub.proc.kill(); hub.proc.wait(); w.join()
    hub.start(); hub.sign_in()
    lines = "\n".join(e["content"] for e in hub.ui("entries", project="crawler")["entries"]).split("\n")
    assert {f"line {i}" for i in saved} <= set(lines)
    copy = tmp_path / "copy.db"
    hub.cli("backup", copy)                                                # while running
    assert "already exists" in hub.run("backup", copy).stderr
    hub.call(hub.a, "append", topic="later", content="after the backup")
    hub.ui("new-project", project="extra")
    (tmp_path / "junk.db").write_text("not a database")
    assert "not a usable" in hub.run("restore", tmp_path / "junk.db").stderr and "not a usable" in hub.run("restore", tmp_path / "nope.db").stderr
    assert hub.call(hub.a, "read", topic="later")["status"] == "found"      # a refused restore changes nothing
    previous = hub.cli("restore", copy).split(" in ")[1]                    # also while running
    assert hub.call(hub.a, "read", topic="later")["status"] == "not_found"
    assert [m["project"] for m in hub.ui("projects")["projects"]] == ["crawler"]
    time.sleep(1.1)                                                        # each restore keeps a copy named after the second it ran in
    hub.cli("restore", previous)
    assert hub.call(hub.a, "read", topic="later")["status"] == "found"


def test_vectors_and_outage(tmp_path):
    h, ep = Hub(tmp_path, vectors=True).start(), None                      # embedding server is down
    try:
        h.sign_in()
        p, other = h.memory("p"), h.memory("other")
        assert h.call(p, "save", topic="engine", content="We chose DuckDB")["status"] == "saved"
        assert h.call(p, "search", query="persistence")["results"] == []   # keywords alone miss it
        assert h.ui("entries", project="p", query="persistence")["keywords_only"]
        h.call(p, "append", topic="long", content="Pasta lunch " * 500)      # too long for the model
        http.server.ThreadingHTTPServer.allow_reuse_address = True
        ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeEmbeddings)
        threading.Thread(target=ep.serve_forever, daemon=True).start()
        for _ in range(400):                                               # missing vectors are added without a restart
            if len(h.call(p, "search", query="persistence")["results"]) == 2: break
            time.sleep(0.1)
        h.call(p, "save", topic="food", content="Pasta on Friday")
        h.call(other, "save", topic="elsewhere", content="Storage is DuckDB")
        found = h.call(p, "search", query="persistence")["results"]
        assert found[0]["topic"] == "engine" and {r["topic"] for r in found} == {"engine", "food", "long"}
        assert h.ui("entries", project="p", query="persistence")["entries"][0]["topic"] == "engine"
    finally:
        h.stop()
        if ep: ep.shutdown(); ep.server_close()


def test_possible_overlaps(tmp_path):
    h = Hub(tmp_path, vectors=True)
    h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"'))        # only models that were measured are used
    ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeEmbeddings)
    threading.Thread(target=ep.serve_forever, daemon=True).start()
    try:
        h.start(); h.sign_in(); p = h.memory("p"); h.memory("quiet")
        def save(topic, content, **more): return h.call(p, "save", topic=topic, content=content, **more)["id"]
        def now_(): return h.ui("open", project="p")["overlaps"]
        def cards(*wanted):
            """The topics of each card, once all is compared"""
            for _ in range(100):
                if sorted(sorted(e["topic"] for e in g["entries"]) for g in now_()) == sorted(wanted): break
                time.sleep(0.1)
            time.sleep(0.3)                                                 # and it stays that way
            assert sorted(sorted(e["topic"] for e in g["entries"]) for g in now_()) == sorted(wanted)
            return now_()
        def settle(*group, merge=(), retire=(), **more): return h.ui("settle-overlaps", project="p", group=group, ids=merge, retire=retire, **more)
        db, food = save("database", "Use DuckDB"), save("food", "Pasta on Friday")
        save("disk", "The storage is nearly full", kind="note")             # only decisions are compared
        engine = save("engine", "Storage in Postgres. Backups run at night.")
        g, = cards(["database", "engine"]); assert g["pairs"] == [{"ids": [db, engine], "shared": ["Use DuckDB", "Storage in Postgres."]}] and (g["kept"], g["later"]) == ({}, {})
        assert [(m["project"], m["overlaps"], m["conflicts"]) for m in h.ui("projects")["projects"]] == [("p", 1, 0), ("quiet", 0, 0)]
        page = lambda: h.html("page", path="p", tab="conflicts")[1]
        assert '<span class="near"><mark>Storage</mark> in <mark>Postgres</mark>.</span> Backups' in page() and ">Keep both</button>" in page() and "Edit engine" in page()
        for bad in ({"retire": [db, engine]}, {"merge": [db]}, {"retire": [food]}): assert settle(db, engine, **bad)["status"] == 400
        assert settle(db, food)["status"] == 400 and settle(db, engine)["kept"] == ["database", "engine"]
        h.stop(); h.start(); h.sign_in(); cards()                           # both stay, also after a restart
        edit = lambda id, topic, **more: h.ui("save-overlapping", project="p", topic=topic, replaces=id, exact=True, **more)
        engine = edit(engine, "engine", content="Storage in Postgres. Backups run at noon.", reason="The nights are short")["id"]; assert now_() == []            # the sentence that they shared is the same
        engine = edit(engine, "engine", content="Storage in MariaDB. Backups run at noon.")["id"]                         # that one changed, so it is worth another look, at once
        g, = now_(); assert [k["topic"] for k in g["kept"][str(engine)]] == ["database"] and g["kept"][str(db)][0]["by"] == "admin" and "You kept <b>engine</b> beside <b>database</b> on" in page()
        assert edit(engine, "engine", content="Storage in MariaDB. Backups run at noon.")["status"] == "unchanged" and edit(food + 99, "database", content="x")["status"] == "conflict"
        window = h.html("edit-overlap", project="p", ids=[db, engine], id=engine)[1]; assert ">Storage in MariaDB. Backups" in window and "The other decision: <b>database</b>" in window
        misc = save("misc", "Storage in Oracle"); g, = cards(["database", "engine", "misc"]); assert len(g["pairs"]) == 3 and "Keep all 3" in page() and "<sup>1, 2</sup>" in page()          # all three on one card
        card = lambda **does: h.html("overlap_card", project="p", ids=[db, engine, misc], **does)[1]
        one = card(**{f"do-{db}": "merge"}); assert "Choose Merge for at least two" in one and " disabled" in one
        one = card(**{f"do-{db}": "merge", f"do-{misc}": "merge", f"do-{engine}": "retire"}); assert ">Merge 2, retire 1</button>" in one and "become one decision" in one and "</b> is retired" in one
        assert "Keep at least one" in card(**{f"do-{i}": "retire" for i in (db, engine, misc)})
        window = h.html("settle-overlaps", project="p", group=[db, engine, misc], merge=[], retire=[engine])[1]; assert "You kept <b>engine</b> beside <b>database</b>" in window and "This changes that" in window
        window = h.html("settle-overlaps", project="p", group=[db, engine, misc], merge=[db, misc], retire=[])[1]; assert "Use DuckDB\nStorage in Oracle</textarea>" in window
        done = settle(db, engine, misc, merge=[db, misc], retire=[], topic="database", content="Storage in DuckDB, not Oracle", reason="", area=""); assert (done["topic"], done["kept"], done["merged"]) == ("database", ["engine"], 2)
        assert now_() == [] and h.ui("history", project="p", topic="misc")["versions"][0]["retired_reason"] == "merged"                   # the merged one and the one that stays were on the card, so they aren't asked about again
        other = save("other", "Storage in files"); g, = cards(["database", "engine", "other"]); ids = g["ids"]; assert other in ids
        h.call(p, "save", topic="engine", content="Storage in Redis"); assert h.ui("open", project="p")["conflicts"]
        before = h.ui("history", project="p", topic="other")["versions"][0]["status"]; assert settle(*ids, merge=[i for i in ids if i != other], retire=[other], topic="x", content="y")["status"] == 400 and before == h.ui("history", project="p", topic="other")["versions"][0]["status"] == "current"      # a conflict: nothing happens at all
        settle(*ids, retire=[other]); assert now_() == []
        old = h.ui("history", project="p", topic="other")["versions"][0]; assert (old["status"], old["retired_reason"], old["retired_by"]) == ("retired", "Overlapped with engine and database, which were kept", "admin (dashboard)")
        assert settle(*ids)["status"] == 400
        # a pair that was kept apart before 0.72 has no sentences. Taken back, it is open again without marks, and the page still works
        left = [e["id"] for e in h.ui("entries", project="p")["entries"] if e["topic"] in ("database", "engine")]
        con = sqlite3.connect(tmp_path / "t.db"); con.execute("INSERT OR REPLACE INTO memory_1_overlaps(a, b, kept_by, kept_at) VALUES(?,?,'admin','')", sorted(left)); con.commit(); con.close()
        h.ui("keep-apart", project="p", what="merge", ids=left, back=True); g, = now_(); assert g["pairs"][0]["shared"] == []
        status, page = h.html("page", path="p", tab="conflicts"); assert status == 200 and "Use DuckDB" not in page and 'class="near"' not in page and "underlined sentences" not in page and page.count("Keep") > 1, page[:3000]
    finally:
        h.stop(); ep.shutdown(); ep.server_close()


def test_groups_of_overlaps():
    """A chain of decisions isn't one card with all of them, and each is on one card only. What is left out comes later"""
    import server
    con = sqlite3.connect(":memory:"); con.row_factory = sqlite3.Row
    con.executescript("CREATE TABLE t(id, retired_at);" + server.OVERLAPS.format(t="t"))
    con.executemany("INSERT INTO t VALUES(?,NULL)", [(i,) for i in range(1, 11)])
    con.executemany("INSERT INTO t_overlaps(a, b, score) VALUES(?,?,?)", [(i, i + 1, i) for i in range(1, 10)])
    first, second = sorted(server.overlap_groups(con, "t"), key=lambda g: g["ids"]); assert (first["ids"], second["ids"]) == ([1, 2, 3, 4, 5, 6], [7, 8, 9, 10])
    assert first["later"][6] == [7] and second["later"][7] == [6] and len(first["pairs"]) == 5
    con.execute("UPDATE t SET retired_at='x' WHERE id=5"); assert [g["ids"] for g in server.overlap_groups(con, "t")] == [[6, 7, 8, 9, 10], [1, 2, 3, 4]]


def test_related_topics_need_something_in_common(tmp_path, monkeypatch):
    """Made-up vectors: eight names, and topics that are each near some of them. All have the last axis in common, like a computer's name in every text."""
    import server, sqlite_vec
    names = [f"name{i}" for i in range(8)]
    vector = lambda near, more=1.0: sqlite_vec.serialize_float32([1.0 if i in near else 0.0 for i in range(8)] + [more])
    monkeypatch.setattr(server, "categories_for", lambda model: {n: vector([i], 0.0) for i, n in enumerate(names)})
    con = sqlite3.connect(tmp_path / "t.db"); con.row_factory = sqlite3.Row; con.enable_load_extension(True); sqlite_vec.load(con)
    model, topics = server.WITHOUT_REASON.format("m"), {1: range(4), 2: range(4, 8), 3: range(3)}
    con.executescript("CREATE TABLE t(id, area, kind, retired_at); CREATE TABLE t_vectors(entry_id, model, embedding)")
    for id, near in topics.items():
        con.execute("INSERT INTO t VALUES(?,'','note',NULL)", (id,)); con.execute("INSERT INTO t_vectors VALUES(?,?,?)", (id, model, vector(near)))
    con.execute("CREATE TEMP TABLE pairs AS SELECT a.entry_id AS a, b.entry_id AS b, vec_distance_cosine(a.embedding, b.embedding) AS distance FROM t_vectors a JOIN t_vectors b ON b.entry_id>a.entry_id")
    rows = {i: {"topic": f"topic-{i}", "area": ""} for i in topics}
    groups = lambda: [g for g, _, _ in server.suggest_areas(con, "t", "m", [[1, 2], [1, 3], [1, 2, 3]], rows)]
    assert groups() == [[1, 3]]
    monkeypatch.setattr(server, "categories_for", lambda model: {}); assert len(groups()) == 3                 # the model doesn't answer now, so nothing is left out


def test_reducing_topics(tmp_path):
    """With the stand-in model, which puts storage words on one axis and food on the other."""
    h = Hub(tmp_path, vectors=True)
    h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"'))
    ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeEmbeddings)
    threading.Thread(target=ep.serve_forever, daemon=True).start()
    try:
        h.start(); h.sign_in(); p = h.memory("p")
        def save(topic, content, **more): return h.call(p, "save", topic=topic, content=content, **more)["id"]
        def look(what="merge"):
            for _ in range(100):
                d = h.ui("compare-topics", project="p")
                if d["compared"] == d["topics"]: return [[e["topic"] for e in g["entries"]] for g in d[what]]
                time.sleep(0.1)
            raise AssertionError(d)
        db, engine, disk = save("database", "Use DuckDB", reason="Fast"), save("database-engine", "Storage in DuckDB", reason="Simple", area="store"), save("disk", "Storage needs 2 TB")
        note, pasta, lunch = save("storage-note", "The storage is slow", kind="note"), save("pasta", "Pasta on Friday"), save("lunch", "Lunch at noon")
        assert look() == [["database", "database-engine", "disk"], ["pasta", "lunch"]]                         # one kind at a time
        assert look("area") == [["database", "database-engine", "disk", "storage-note"]]                       # pasta and lunch are in the other list already
        d = h.ui("compare-topics", project="p"); assert (d["merge"][0]["topic"], d["area"][0]["area"]) == ("disk", "store")
        small = h.memory("small")                                                # one area, which has nothing to do with these two
        for topic, content, more in (("disk", "Storage needs 2 TB", {"area": "store"}), ("lunch", "Lunch at noon", {}), ("pasta", "Pasta on Friday", {"kind": "note"})): h.call(small, "save", topic=topic, content=content, **more)
        for _ in range(100):
            if (s := h.ui("compare-topics", project="small"))["compared"] == 3: break
            time.sleep(0.1)
        assert [([e["topic"] for e in g["entries"]], g["area"]) for g in s["area"]] == [(["lunch", "pasta"], "")]
        shown = h.html("page", path="small", tab="topics&area")[1]; names = re.findall(r'data-name="([^"]+)"', shown); assert "No name fits well enough" in shown and names == sorted(names) and "store" in names
        page = lambda tab="topics": h.html("page", path="p", tab=tab)[1]
        names = re.findall(r'data-name="([^"]+)"', page("topics&area")); assert names[0] == "store" and names[1:] == sorted(names[1:]) and len(names) > 5
        assert "6 topics now" in page() and "<b>3</b> if you accept all 2 suggestions" in page() and "Leave all as they are" in page("topics&area") and page("settings&topics") == page() and "6 topics now" in h.html("topic_suggestions", project="p", rest="topics")[1]
        first = [db, engine, disk]; key = "-".join(map(str, first)); edit = page("suggestion&" + key)
        assert "Use DuckDB\nStorage in DuckDB\nStorage needs 2 TB</textarea>" in edit and "was accepted" in page("suggestion&1-999")
        text = lambda **more: h.html("suggested_text", project="p", ids=[str(db), str(engine)], content="mine", **more)[1]
        assert ">mine</textarea>" in text() and ">Use DuckDB\nStorage in DuckDB</textarea>" in text(changed="ids") and ">Storage in DuckDB</textarea>" in text(changed="use", use=str(engine))
        change = lambda ids, **more: h.ui("edit-suggestion", **{"project": "p", "ids": ids, "topic": "store", "content": "DuckDB", "reason": "", "area": ""} | more)
        assert change([db, note])["status"] == 400 and change([db, engine], topic="pasta")["status"] == 400
        change([db, engine], was=first); assert look() == [["database", "database-engine"], ["pasta", "lunch"]] and look("apart") == [] and "Changed by you" in page() and h.call(p, "read", topic="database")["entry"]["id"] == db
        change([db, engine], back=True); assert look()[0] == ["database", "database-engine", "disk"] and "Changed by you" not in page()
        change(first, content="Edited"); h.ui("keep-apart", project="p", what="merge", ids=first); assert look() == [["pasta", "lunch"]]
        h.ui("keep-apart", project="p", what="merge", ids=first, back=True); assert look()[0] == ["database", "database-engine", "disk"] and "Changed by you" not in page()

        apart = lambda *ids, **more: h.ui("keep-apart", project="p", what="merge", ids=ids, **more)
        apart(lunch, pasta); assert look() == [["database", "database-engine", "disk"]] and look("apart") == [["pasta", "lunch"]] and "Suggest again" in page("topics&apart")
        apart(lunch, pasta, back=True); assert len(look()) == 2 and look("apart") == []
        apart(db, disk); assert ["database", "database-engine", "disk"] not in look() and not any({db, disk} <= {*x["ids"]} for g in h.ui("open", project="p")["overlaps"] for x in g["pairs"])
        shown = page("topics&area"); assert "The model suggests grouping these 4 topics under the area" in shown and "Put 4 topics in store" in shown and "This area exists already" in shown
        group = [db, engine, disk, note]                                        # only one of them moves, and the rest is answered with it
        assert h.ui("share-area", project="p", ids=[note], of=group, area="notes") == {"moved": 1, "left": 3} and look("area") == [] and look("apart")[0] == ["database", "database-engine", "disk", "storage-note"] and [e.get("area", "") for e in h.ui("entries", project="p")["entries"] if e["id"] in (db, note)].count("notes") == 1
        h.ui("keep-apart", project="p", what="area", ids=group, back=True); assert len(look("area")) == 1
        assert h.ui("share-area", project="p", ids=[db, note], area=" ")["status"] == 400 and h.ui("share-area", project="p", ids=[db, engine, disk, note], area="store") == {"moved": 3, "left": 0} and look("area") == []

        con = sqlite3.connect(tmp_path / "t.db")
        con.executemany("INSERT INTO memory_1_questions(topic,question,author,agent_version,model,created_at,asked_at) VALUES(?,?,'x','','','2026-01-02T10:00:00+00:00','2026-01-02T10:00:00+00:00')", [("database", "One file?"), ("database-engine", "Which version?")]); con.commit(); con.close()
        merge = lambda ids, **more: h.ui("merge-topics", **{"project": "p", "ids": ids, "topic": "database", "content": "DuckDB, 2 TB", "reason": "Fast", "area": "store"} | more)
        for bad in (merge([db]), merge([db, note]), merge([db, engine], topic="pasta"), merge([db, engine], topic="project-brief"), merge([db, engine], content=" "), merge([db, 999])): assert bad["status"] == 400, bad
        assert h.call(p, "save", topic="disk", content="Storage needs 4 TB")["status"] == "conflict" and "conflict" in merge([db, disk])["error"]
        assert h.call(p, "read", topic="database")["entry"]["id"] == db                                        # nothing changed so far
        now = merge([db, engine]); assert now["merged"] == 2
        assert h.call(p, "read", topic="database")["entry"]["content"] == "DuckDB, 2 TB" and h.call(p, "read", topic="database-engine")["status"] == "not_found"
        old = h.call(p, "history", topic="database-engine")["versions"][0]; assert (old["status"], old["replaced_by"], old["retired_reason"]) == ("replaced", now["id"], "merged")
        tree = next(x for x in h.ui("tree", project="p")["decisions"] if x["id"] == now["id"]); assert [e["id"] for e in tree["earlier"]] == [engine, db]
        assert [a["what"] for a in h.ui("open", project="p")["activity"] if a["id"] == now["id"]] == ["merged"] and "DuckDB, 2 TB" not in page("activity")          # a person did that
        assert sorted(q["topic"] for q in h.ui("questions", project="p")["open"]) == ["database", "database-engine"]      # both had a question, and a topic has one
        assert h.call(p, "save", topic="database-engine", content="Old", replaces=engine)["status"] == "conflict"          # an agent that still knows the old topic
        assert merge([db, engine])["status"] == 400
        h.ui("settle", project="p", ids=[x["id"] for c in h.ui("open", project="p")["conflicts"] if c["topic"] == "disk" for x in c["rejected"]], use=None, replaces=disk)
        accept = lambda *keys: h.ui("accept-suggestions", project="p", ids=list(keys))
        change([now["id"], disk], topic="storage", content="DuckDB, 4 TB"); keys = ["-".join(str(e["id"]) for e in g["entries"]) for g in h.ui("compare-topics", project="p")["merge"]]
        assert len(keys) == 2 and accept("1-2")["status"] == 400
        done = accept(*keys, "1-2"); assert sorted(done["accepted"]) == ["pasta", "storage"] and len(done["problems"]) == 1 and look() == []
        assert h.call(p, "read", topic="storage")["entry"]["content"] == "DuckDB, 4 TB" and h.call(p, "read", topic="pasta")["entry"]["content"] == "Pasta on Friday\nLunch at noon"
    finally:
        h.stop(); ep.shutdown(); ep.server_close()


WRITER = """#!{python}
# A stand-in for llama-server with the text model
import http.server, json, pathlib, sys, time
here = pathlib.Path(__file__).parent; (here / "started").open("a").write("x")
if (here / "broken").exists(): sys.exit(1)
class Writer(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.say({{}})
    def do_POST(self):
        said = json.loads(self.rfile.read(int(self.headers["content-length"])))["messages"]; rules, notes = said[0]["content"], said[-1]["content"]
        while (here / "wait").exists(): time.sleep(0.05)
        self.say({{"choices": [{{"finish_reason": "stop", "message": {{"content": "Hot Meals." if "name the part" in rules else notes.replace(", so a", ". A").replace(", which", ". This").replace(", LOST", "") if "easier to read" in rules else "Italian" if "Name the language" in rules else notes.replace("Italian: ", "").replace("nn", "non").replace("two", "2") if "in a hurry" in rules else ("yes" if "lunch" in notes.lower() else "no") if "yes or no" in rules else "A draft of " + str(notes.count("- "))}}}}]}})
    def say(self, data):
        body = json.dumps(data).encode(); self.send_response(200); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
assert pathlib.Path(sys.argv[sys.argv.index("-m") + 1]).read_bytes().startswith(b"GGUF")
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), Writer).serve_forever()
"""


def test_what_a_rewritten_text_lost():
    """Numbers, issues, files and names must survive. What one side only says is marked, sentence by sentence."""
    import htpy
    from dashboard.pages import closely, left_out, one_reason
    old = "Never use port 5000 on a Mac (#31). Use 5050.\nThe server listens on 127.0.0.1:5050, see conf/dev.toml. Wait one second."
    assert left_out(old, "Never use port 5000 on a Mac. Use 5050. The server listens on 127.0.0.1:5000. Wait 1 second.") == ["#31", "127.0.0.1:5050", "conf/dev.toml"]
    assert left_out(old, old.lower()) == [] and left_out("28 pages", "128 pages") == ["28"] and left_out("Tokens go to SQLite", "Tokens are kept") == ["SQLite"]
    shown = lambda a, b: re.findall("<mark>(.*?)</mark>", str(htpy.p[closely(a, b)]))
    assert shown("Mail never goes to clients. Send it at night.", "Mail goes to clients. Send it at night.") == ["never"] and shown("The page is slow.", "This page was slow.") == [] and str(htpy.p[closely("a <b>", "c")]).count("&lt;") == 1
    assert one_reason(["Too slow. Found in local memory a_b.md.", "Agreed with Anna", "Too slow. Found in local memory c.md, d.md."]) == "Too slow. Agreed with Anna. Found in local memory a_b.md, c.md and d.md."
    assert one_reason(["Law"]) == "Law" and one_reason(["", None]) == "" and one_reason(["Found in v1.2 of the readme."]) == "Found in v1.2 of the readme."


def test_words_that_decide_the_meaning():
    from dashboard.pages import other_meaning as said
    assert not said("Don't use it, only at night.", "Do not use it. Only at night.") and not said("Not here. It is not there.", "It is not here or there.") and "“not” is gone" in str(said("Not here. It is not there.", "It is not here or there.", each=True))
    assert "“only” is gone and “must”, “never” are new" in str(said("Read only the title.", "Never read it, the title must do."))


def test_when_a_clearer_text_is_shown():
    """The texts are from the real model. The wrong ones must not be shown."""
    from server import says_the_same as same
    fonts = "The font files are loaded from our own server and not from Google, because a client in Germany got a letter from a lawyer in 2025, and they are subset to Latin, which saves 180 KB but means that Greek and Cyrillic fall back to the system font."
    assert not same(fonts, "The font files are loaded from our own server, not from Google. They are subset to Latin because a client in Germany got a letter from a lawyer in 2025. This means that Greek and Cyrillic fall back to the system font, even though it saves 180 KB.")
    assert same(fonts, "The font files are loaded from our own server and not from Google, because a client in Germany got a letter from a lawyer in 2025. They are subset to Latin. This saves 180 KB but means that Greek and Cyrillic fall back to the system font.")
    dates = "Dates are shown in the person's own time zone but stored in UTC, and the export writes both, since a client compared an export with the page in summer and thought that two hours of data were missing."
    assert not same(dates, "Dates are shown in the person’s own time zone but stored in UTC since the export writes both. A client compared an export with the page in summer and thought two hours of data were missing.")
    robots = "The bot never reads a folder that robots.txt blocks, unless the site belongs to a client who agreed to it in writing before the crawl started (#12), and it waits a second."
    good = "The bot never reads a folder that robots.txt blocks, unless the site belongs to a client who agreed to it in writing before the crawl started (#12). It waits a second."
    assert not same(robots, good) and not same(robots, robots) and not same(robots, good.replace("never reads", "reads")) and not same(robots, good.replace("#12", "#13"))          # the first is hardly shorter


@pytest.mark.skipif(os.name == "nt", reason="the stand-in is a script")
def test_drafts_by_a_text_model(tmp_path):
    """llama.cpp, the model and the place it is downloaded from are stand-ins. The server runs from a copy, because it keeps the model beside itself."""
    import hashlib
    model, asked, seen = b"GGUF" + bytes(range(256)) * 9000, [], threading.Event()
    class Files(http.server.BaseHTTPRequestHandler):
        """Breaks off the first time, and sends something else the second time"""
        def do_GET(self):
            asked.append(self.headers.get("range")); start = int(asked[-1][6:-1]) if asked[-1] else 0; rest = model[start:]
            self.send_response(206 if start else 200); self.send_header("content-length", str(len(rest))); self.end_headers()
            if len(asked) < 3: self.wfile.write(rest[:1_500_000] if len(asked) == 1 else b"?" * len(rest)); return
            self.wfile.write(rest[:1_200_000]); self.wfile.flush(); seen.wait(20); self.wfile.write(rest[1_200_000:])
        def log_message(self, *a): pass
    files = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Files); ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeEmbeddings)
    for s in (files, ep): threading.Thread(target=s.serve_forever, daemon=True).start()
    program = tmp_path / "program"; shutil.copytree(HERE / "dashboard", program / "dashboard"); shutil.copytree(HERE / "agents", program / "agents")
    for f in HERE.glob("*.*"):
        if f.is_file(): shutil.copy(f, program)
    code = (HERE / "server.py").read_text(encoding="utf-8")
    for old, new in ((r'TEXT_MODEL_URL = ".*"', f'TEXT_MODEL_URL = "http://127.0.0.1:{files.server_port}/m.gguf"'), (r'TEXT_MODEL_SHA = ".*"', f'TEXT_MODEL_SHA = "{hashlib.sha256(model).hexdigest()}"'),
                     (r"STAYS_LOADED = \d+", "STAYS_LOADED = 1"), (r"            time.sleep\(30\)", "            time.sleep(1)")):
        code, n = re.subn(old, new, code); assert n >= 1, old
    (program / "server.py").write_text(code, encoding="utf-8")
    writer = tmp_path / "llama" / "llama-server"; writer.parent.mkdir(); writer.write_text(WRITER.format(python=sys.executable)); writer.chmod(0o755)
    h = Hub(tmp_path, vectors=True)
    h.config.write_text(h.config.read_text().replace('"stand-in"', '"embeddinggemma"') + f'[text_model]\nprogram = "{writer}"\n')
    h.start = lambda: (setattr(h, "proc", subprocess.Popen([sys.executable, program / "server.py", "--config", h.config, "serve"])), [time.sleep(0.1) for _ in range(300) if socket.socket().connect_ex(("127.0.0.1", h.port))])
    def wait(good):
        for _ in range(150):
            if good(): return
            time.sleep(0.1)
        raise AssertionError(h.ui("drafting", project="p"))
    try:
        h.start(); h.sign_in(); p = h.memory("p")
        text = lambda: h.ui("models")["models"][2]; wait(lambda: len(asked) == 3 and text()["state"] == "downloading" and text()["percent"] == 45); assert (program / "models/text/m.size").read_text() == str(len(model))
        shown = h.html("models")[1]; assert "<progress" in shown and "data-soon" in shown and "Ministral 3 3B, which writes drafts" not in h.html("download")[1] and "is being downloaded: 45%" in h.html("download")[1]; seen.set()
        wait(lambda: h.ui("drafting", project="p").get("ready")); assert asked == [None, "bytes=1500000-", None] and (program / "models/text/m.gguf").read_bytes() == model        # goes on, and throws away what isn't the model
        for topic, content, more in (("database", "Use DuckDB", {}), ("database-engine", "Storage in DuckDB", {}), ("pasta", "Pasta on Friday", {}), ("lunch", "Lunch at noon", {}), ("pasta-note", "The pasta is hot", {"kind": "note"})): h.call(p, "save", topic=topic, content=content, **more)
        state = lambda: {m["name"]: m["state"] for m in h.ui("models")["models"]}
        assert state() == {"EmbeddingGemma": "installed", "Built-in model": "off", "Ministral 3 3B": "installed"} and not (program / "models/text/m.size").exists() and "EmbeddingGemma" in h.html("page", path="p", tab="settings&models")[1]
        look = lambda **more: h.ui("compare-topics", project="p", **more)
        wait(lambda: look()["compared"] == 5); (writer.parent / "wait").touch(); started = lambda: (writer.parent / "started").exists() and len((writer.parent / "started").read_text())
        assert look()["text_model"]["left"] == 0 and not started()
        page = h.html("page", path="p", tab="settings&topics")[1]; assert "is writing one clear text of these" in page and ">Accept suggestion<" not in page and "Storage in DuckDB</p>" in page and "By Ministral" not in page        # the page starts it, and waits with the text
        assert h.ui("write-drafts", project="p") == {"to_draft": 3} and look()["text_model"]["left"] == 3
        assert "writing suggestions: 3 to go" in h.html("drafting", project="p")[1] and "data-redraws" not in h.html("drafting", project="p", page_left=3)[1]
        (writer.parent / "wait").unlink(); wait(lambda: h.ui("drafting", project="p")["left"] == 0); d = look()
        data, food = d["merge"]; assert (data["draft"], data["content"], data["all"], data["opposed"]) == ("A draft of 2", "A draft of 2", "Use DuckDB\nStorage in DuckDB", False)
        assert food["opposed"] and not food["draft"] and food["content"] == "Pasta on Friday\nLunch at noon"
        assert [(g["area"], g["by_model"]) for g in d["area"]] == [("hot-meals", True)] and "A new area, named by Ministral 3 3B" in h.html("page", path="p", tab="topics&area")[1]
        page = h.html("page", path="p", tab="topics")[1]; assert "By Ministral 3 3B" in page and "may contradict each other" in page and "<mark>" in page and "Only in the new text: </b>2" in page and "Missing in the new text: </b>DuckDB" in page and "writing one clear text of these" not in page and "Not rewritten, only put together" in page and page.count(">Accept suggestion<") == 1 and page.count(">Accept as it is<") == 1
        assert not re.search(r">0<", h.html("drafting", project="p")[1]) and "data-redraws" in h.html("drafting", project="p", page_left=3)[1]
        assert h.call(p, "read", topic="database")["entry"]["content"] == "Use DuckDB"                       # a draft changes nothing
        with sqlite3.connect(tmp_path / "t.db") as con:                                                     # what an older version wrote is written again
            old = [{k: v for k, v in a.items() if k != "rules"} | ({"content": "Use DuckDB\nStorage in DuckDB"} if a.get("content") else {}) for a in json.loads(con.execute("SELECT apart FROM memories WHERE path='p'").fetchone()[0])]; con.execute("UPDATE memories SET apart=? WHERE path='p'", (json.dumps(old),))
        con.close(); assert "Being rewritten" in h.html("page", path="p", tab="topics")[1]; wait(lambda: not look()["to_draft"]); assert look()["merge"][0]["draft"] == "A draft of 2"
        running = lambda: subprocess.run(["pgrep", "-f", str(writer)], capture_output=True).returncode == 0
        wait(lambda: not running()); assert started() == 1; look(write=True); time.sleep(1); assert started() == 1                                             # stops when it is done, and doesn't write again
        ids = lambda g: "-".join(str(e["id"]) for e in g["entries"])
        assert h.ui("accept-suggestions", project="p", ids=[ids(food) + "~draft"])["status"] == 400            # there was none
        h.ui("accept-suggestions", project="p", ids=[ids(data) + "~draft", ids(food)]); assert {e["content"] for e in h.ui("entries", project="p")["entries"]} == {"A draft of 2", "Pasta on Friday\nLunch at noon", "The pasta is hot"}

        rewrite = lambda text: h.ui("rewrite-reason", project="p", text=text); part = lambda **more: h.html("dropped_because", project="p", **more)[1]; n = started()
        assert "Rewrite clearly" in part() and started() == n and rewrite("nn serve, vedi #14") == {"text": "non serve, vedi #14"} and started() == n + 1                       # starts on a click only
        assert rewrite("  ")["status"] == 400 and "changed a number" in rewrite("needs two people")["error"]
        shown = part(reason="nn serve", rewrite=True); assert ">non serve</textarea>" in shown and "You wrote: <mark>nn</mark> serve" in shown and "Use my words" in shown and "clear sentence already" in part(reason="ok", rewrite=True)
        two = [h.call(p, "save", topic=t, content=c)["id"] for t, c in (("tea", "Green tea"), ("coffee", "No coffee"))]; draft = h.html("suggested_text", project="p", ids=two, content="mine", rewrite=True)[1]
        assert ">A draft of 2</textarea>" in draft and "Suggested by Ministral 3 3B" in draft and "<mark>Green</mark>" in draft and "Write one clear text" not in draft and ">mine</textarea>" in h.html("suggested_text", project="p", ids=two, content="mine")[1]
        assert ">A draft of 2</textarea>" in h.html("suggested_text", project="p", ids=two, content="x", changed="use", use="draft", draft="A draft of 2")[1]; [h.ui("retire", project="p", id=i, reason="x") for i in two]
        assert h.ui("drop-reasons", project="p")["reasons"] == []; wait(lambda: not running())                       # nothing was saved

        # in a window where a text is edited: on a click, in a frame, with what changed marked
        clearer = lambda text: h.ui("rewrite-text", project="p", text=text); frame = lambda **more: h.html("rewritten", project="p", **more)[1]; n = started()
        assert "Rewrite clearly" in frame(content="x") and "Suggested text" not in frame(content="x") and started() == n and clearer("Runs at night, which is quiet.") == {"text": "Runs at night. This is quiet."}
        assert clearer(" ")["status"] == 400 and "answer a question" in clearer("Which one?")["error"] and "leave it as it is" in frame(content="Runs at night.", rewrite=True)
        shown = frame(content="Runs at night, which is quiet.", rewrite=True); assert "suggested-text" in shown and "Use this text" in shown and "Keep my text" in shown and re.search(r"<button[^>]* hidden[^>]*>Back to my text<", shown) and "change the meaning" not in shown and "issue and file name of your text is in it" in shown
        shown = frame(content="Keep #12 only here, LOST.", rewrite=True); assert "Missing in the new text" in shown and "LOST" in shown and "may change the meaning" not in shown
        one_of = h.call(p, "save", topic="tea", content="Green tea")["id"]
        text = h.html("opened", project="p", topic="tea")[1]; assert "Rewrite clearly" in text and text.index('data-edits="rewrite"') < text.index("<form") and "Rewrite clearly" in h.html("edit", project="p")[1]; h.ui("retire", project="p", id=one_of, reason="x")
        for who, text in ((p, "Tea is green"), ((*h.file("p", "desk"), "qwen-code"), "Tea is green and hot")): assert h.call(who, "propose", topic="tea", content=text, kind="decision", reason="r")["status"] == "proposed"
        h.call(p, "propose", topic="milk", content="With milk?", kind="question"); waits = {i["topic"]: i["id"] for i in h.ui("proposals", project="p")["items"]}; twins = [i["id"] for i in h.ui("proposals", project="p")["items"] if i["topic"] == "tea"]
        httpx2.post(f"http://127.0.0.1:{h.port}/questions/p", json={"topic": "cup", "question": "Which cup is used for the tea? (a) Use the blue cup, (b) Use the red cup"}, headers={"Authorization": f"Bearer {p[1]}"}); asked = h.ui("questions", project="p")["open"][0]["id"]
        for window, name in ((h.html("answer", project="p", id=asked)[1], "answer"), (h.html("hold", project="p", title="Tea")[1], "reason")): assert "Rewrite clearly" in window and f'data-field="{name}"' in window and f'id="rewritten-{name}"' in window
        shown = frame(field="answer", answer="Runs at night, which is quiet.", rewrite=True); assert "suggested-text" in shown and 'data-field="answer"' in shown; h.ui("drop-question", project="p", id=asked, reason="x")
        window = h.html("edit-proposal", project="p", id=waits["tea"])[1]; assert "Rewrite clearly" in window and "1 other item has the same topic." in window and "Merge into one" in window
        window = h.html("edit-proposal", project="p", id=waits["milk"])[1]; assert "Rewrite clearly" not in window and "Merge into one" not in window                             # the model would answer it
        assert "data-by-itself" in h.html("merge-proposals", project="p", ids=twins)[1] and "data-by-itself" not in h.html("suggested_text", project="p", ids=twins, waiting=True, changed="use", use="*")[1]; h.ui("choose", project="p", do="drop", ids=[*twins, waits["milk"]]); wait(lambda: not running())

        # single texts: read in the background, shown only if nothing got lost, and never again once refused
        r = h.memory("r"); long = "A crawl that is paused keeps its queue in memory only, so a restart of the server loses it, which happened twice in October when the script restarted it without asking first"
        made = {t: h.call(r, "save", topic=t, content=c, reason="Seen", kind=k, area="crawl")["id"] for t, c, k in (("paused", long + ".", "mistake"), ("other", long + " (#12).", "decision"), ("lost", long + ", LOST.", "decision"), ("short", "Use port 7400.", "decision"))}
        clear = lambda **more: h.ui("clearer-texts", project="r", **more); shows = lambda tab="settings&topics&clear": h.html("page", path="r", tab=tab)[1]
        wait(lambda: h.ui("compare-topics", project="r")["compared"] == 4); assert "Read 0 of 3" not in shows() and "Clearer texts (0)" in shows()            # they may become one, and then they aren't suggested singly
        wait(lambda: clear()["text_model"]["left"] == 0); h.ui("keep-apart", project="r", what="merge", ids=list(made.values()))
        assert clear()["long"] == 3 and " of 3 long texts" in shows()                       # the page starts it
        wait(lambda: clear()["read"] == 3); d = clear(); assert [x["entry"]["topic"] for x in d["suggested"]] == ["other", "paused"] and h.call(r, "read", topic="paused")["entry"]["content"] == long + "."
        assert "Clearer texts (2)" in (shown := shows()) and "Suggested text" in shown and "suggested-text" in shown and shown.count(">Accept suggestion<") == 2
        assert "Edit suggested text" in h.html("edit-clearer", project="r", id=made["paused"])[1] and h.html("edit-clearer", project="r", id=made["lost"])[0] == 400 and clear(without=[made["paused"]])["long"] == 2
        h.ui("keep-apart", project="r", what="clear-no", ids=[made["other"]]); assert [x["entry"]["topic"] for x in clear()["suggested"]] == ["paused"] and clear(write=True)["text_model"]["left"] == 0 and "Text kept by" in shows("settings&topics&apart")
        h.ui("keep-apart", project="r", what="clear-no", ids=[made["other"]], back=True); assert clear()["read"] == 2
        x = next(x for x in clear()["suggested"]); h.ui("save", project="r", topic="paused", content=x["content"], reason="Seen", kind="mistake", area="crawl", replaces=made["paused"]); now = h.call(r, "read", topic="paused")["entry"]
        assert now["content"].count(". ") == 2 and (now["reason"], now["kind"], now["area"]) == ("Seen", "mistake", "crawl") and len(h.ui("history", project="r", topic="paused")["versions"]) == 2; clear(write=True); wait(lambda: clear()["text_model"]["left"] == 0); wait(lambda: not running())

        q = h.memory("q"); [h.call(q, "save", topic=t, content=c) for t, c in (("database", "Use DuckDB"), ("database-engine", "Storage in DuckDB"))]; wait(lambda: h.ui("compare-topics", project="q")["compared"] == 2)
        (writer.parent / "broken").touch(); wait(lambda: not running()); g = h.ui("compare-topics", project="q", write=True)["merge"][0]; wait(lambda: h.ui("drafting", project="q")["problem"]); assert "can't write now" in h.ui("rewrite-reason", project="q", text="nn serve")["error"] and "can&#39;t write now" in (page := h.html("drafting", project="q")[1]) and "Try again" in page
        h.ui("accept-suggestions", project="q", ids=[ids(g)]); assert h.call(q, "read", topic="database")["entry"]["content"] == "Use DuckDB\nStorage in DuckDB"          # works without it
        (writer.parent / "broken").unlink(); h.stop(); h.start(); h.sign_in(); (writer.parent / "wait").touch(); [h.call(q, "save", topic=t, content=c) for t, c in (("pasta", "Pasta on Friday"), ("lunch", "Lunch at noon"))]; wait(lambda: h.ui("compare-topics", project="q")["compared"] == 3)
        g = h.ui("compare-topics", project="q", write=True)["merge"][0]; wait(running); h.stop(); wait(lambda: not running())                                      # goes with the server
    finally:
        h.stop(); subprocess.run(["pkill", "-f", str(writer)])
        for s in (files, ep): s.shutdown(); s.server_close()


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_offers_the_text_model(tmp_path):
    folder = tmp_path / "program"; folder.mkdir(); draft = tmp_path / "draft"; program = '/opt/llama cpp/llama-server'
    old = re.sub(r"(?s)\[text_model\].*?(?=\[lance\])", "", (HERE / "MemorAIse.toml").read_text(encoding="utf-8")); assert "text_model" not in old
    def run(script, settings=old, llama=program): draft.write_text(settings); r = shell(f'FOLDER="$1"; TEXT_GGUF="$1/m"; DRAFT="$2"; find_llama() {{ echo "{llama}"; }}; curl() {{ return 1; }}; {script}', folder, draft); assert r.returncode == 0, r.stderr; return r.stdout + r.stderr, tomllib.loads(draft.read_text()).get("text_model")
    assert run("apply_text; show_text $DRAFT") == ("none\n", None)                                              # nobody asked for it, so the file stays
    said, now = run("TEXT=yes; apply_text; show_text $DRAFT"); assert now == {"program": program} and "is downloaded in the background" in said and "not downloaded yet" in said
    (folder / "m.size").write_text("200"); (folder / "m.part").write_bytes(b"x" * 50); assert "Ministral 3 3B, downloading: 25%" in run("TEXT=yes; apply_text; show_text $DRAFT")[0]
    assert run("TEXT=yes; apply_text", (HERE / "MemorAIse.toml").read_text(encoding="utf-8"))[1] == {"program": program}
    said, now = run("TEXT=yes; apply_text", llama=""); assert now == {"program": ""} and "could not be installed" in said and "there are no drafts" in said
    run("TEXT=yes; apply_text"); assert run("TEXT=no; apply_text; show_text $DRAFT", draft.read_text()) == ("none\n", {"program": ""})
    # the question, at a real terminal
    def ask(answer):
        script = f'MEMORAISE_LIBRARY=1; . "{HERE}/setup.sh"; FOLDER="{folder}"; TEXT_GGUF="{folder}/m"; DRAFT="{draft}"; find_llama() {{ :; }}; edit_text; echo "chose $TEXT"; show_text $DRAFT'
        draft.write_text(old); t = Terminal(["bash", "-c", script], tmp_path, dict(os.environ)); said = t.until("[y/N]"); t.type(answer); return said, t.end()[1]
    said, after = ask(""); assert "2.15 GB" in said and "3 GB, only while it writes" in said and max(map(len, said.splitlines())) <= 80 and "installs llama.cpp" in said and "chose no\nnone" in after
    assert "chose yes\nMinistral 3 3B. This setup gets llama.cpp for it" in ask("y")[1]
    (folder / "memoraise").touch(); (folder / "server.py").write_text("# 0.43"); t = shell(f'FOLDER="{folder}"; DRAFT="{draft}"; ! grep -q "^TEXT_MODEL " "{HERE}/server.py" || echo known'); assert t.stdout == "known\n"


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_offers_the_search_models_and_none(tmp_path):
    """The question at a real terminal, and that an update doesn't ask again. llama.cpp and the embedding server are not there."""
    folder = tmp_path / "program"; folder.mkdir(); draft = tmp_path / "draft"; fresh = (HERE / "MemorAIse.toml").read_text(encoding="utf-8")
    off = fresh.replace("vectors = true", "vectors = false"); assert off != fresh
    before = f'MEMORAISE_LIBRARY=1; . "{HERE}/setup.sh"; FOLDER="{folder}"; GGUF="{folder}/m"; DRAFT="{draft}"; find_llama() {{ :; }}; embeds() {{ return 1; }}; '
    search = lambda: tomllib.loads(draft.read_text(encoding="utf-8"))["search"]
    def ask(settings, answer, expected):
        draft.write_text(settings, encoding="utf-8"); t = Terminal(["bash", "-c", before + 'edit_search; echo "chose $SEARCH"; show_search $DRAFT'], tmp_path, dict(os.environ))
        said = t.until(f"Number [{expected}]:"); t.type(answer); return said, t.end()[1], search()
    said, after, now = ask(fresh, "4", 1); assert "It's optional." in said and "135 MB" in said and "612 MB" in said and "which this installs" in said and max(map(len, said.splitlines())) <= 82
    assert "chose none\noff, so search is by words only" in after and not now["vectors"] and now["embedding_url"] == ""
    _, after, now = ask(off, "", 4); assert "chose none" in after and not now["vectors"]                  # what was chosen before is the answer of Enter
    _, after, now = ask(off.replace("built_in_model = true", "built_in_model = false"), "1", 4); assert "chose built-in\nthe built-in model" in after and now["vectors"] and now["built_in_model"]
    _, after, now = ask(off, "2", 4); assert "chose llama.cpp" in after and now["vectors"]
    # an update: up to 0.32 this address was there without anybody choosing it, so it is asked once, but not if search by meaning is off
    for settings, asked in ((fresh, False), (off, False), (fresh.replace('embedding_url = ""', 'embedding_url = "http://127.0.0.1:8081/v1/embeddings"'), True), (off.replace('embedding_url = ""', 'embedding_url = "http://127.0.0.1:8081/v1/embeddings"'), False)):
        draft.write_text(settings, encoding="utf-8"); t = Terminal(["bash", "-c", before + 'edit_search() { echo asked; }; ask_search ""; echo done'], tmp_path, dict(os.environ)); assert ("asked" in t.end()[1]) == asked
    draft.write_text(fresh, encoding="utf-8"); r = shell(f'DRAFT="{draft}"; SEARCH=none; ask_search yes'); assert r.returncode == 0 and not search()["vectors"]


def test_without_any_search_model_nothing_waits_for_one(hub):
    """vectors = false, as setup writes it for none: no page says that a model is on its way"""
    for topic, text in (("rate-limits", "Two requests a second per host."), ("queue", "Keep the URL queue in SQLite.")): hub.ui("save", project="crawler", topic=topic, kind="decision", content=text, reason="")
    assert hub.ui("projects")["search"] == "off" and "New project" in hub.html("page", path="")[1] and "embedding model" not in hub.html("page", path="")[1] and "keeps trying" not in hub.html("page", path="")[1]
    page = lambda path: hub.html("page", path="crawler", tab=path)[1]
    assert "no model compares the topics" in page("settings&topics") and "in the background" not in page("settings&topics") and "No two topics" not in page("settings&topics")
    assert "Search goes by words only" in page("settings&models") and "Matching words only" in hub.html("entries", project="crawler", query="queue")[1]


def test_settings_lead_to_memoraise_on_github(hub):
    """Its own repository, apart from the one that the project is connected to. Only the version goes into the form."""
    page = hub.html("page", {"version": "1.2.3"}, path="crawler", tab="settings&about")[1]
    for x in ("", "/discussions", "/issues/new?template=bug.yml&amp;version=1.2.3"): assert f'href="https://github.com/andreamoro/MemorAIse{x}"' in page, page
    assert page.count('rel="noreferrer"') == 3 and "crawler" not in "".join(re.findall(r'href="https://[^"]*"', page))


def test_moving_entries_between_areas(hub):
    ids = [hub.call(hub.a, "save", topic=t, content=t, area=a)["id"] for t, a in (("one", "web"), ("two", ""), ("three", "web"))]
    old = hub.call(hub.a, "save", topic="old", content="x", area="web")["id"]
    hub.call(hub.a, "retire", id=old, reason="gone")
    hub.ui("save-brief", project="crawler", content="What it is")
    brief = hub.ui("open", project="crawler")["brief"]["id"]
    def areas(): return {e["topic"]: e.get("area", "") for e in hub.ui("entries", project="crawler")["entries"]}
    assert hub.ui("move-entries", project="crawler", ids=[ids[0], ids[1], old, brief], area="Data Store") == {"moved": 2}      # current entries only
    assert areas() == {"one": "data-store", "two": "data-store", "three": "web"}
    assert hub.ui("move-entries", project="crawler", ids=ids, area="") == {"moved": 3} and set(areas().values()) == {""}
    assert hub.ui("move-entries", project="crawler", ids=ids, area="") == {"moved": 0}                  # what is there already doesn't count as moved
    page = hub.html("page", path="crawler", tab="areas")[1]
    assert page.count(">No area<") == 2 + len(ids) and "Whole project" not in page and '<summary>Choose an area</summary>' in page and 'name="area" value="*"' in page      # one name for it, and no place is chosen beforehand
    told = lambda n, area="", sent=ids: hub.html("page", path="crawler", tab="areas", after={"action": "move-entries", "answer": {"moved": n}, "sent": {"ids": sent, "area": area}})[1]
    assert "Moved 3 entries to web." in told(3, "web") and "Moved 1 entry to web. 2 others stayed where they were." in told(1, "web") and "1 entry has no area now." in told(1, sent=ids[:1]) and "Nothing moved. They are there already." in told(0)
    assert "at least one letter" in hub.ui("move-entries", project="crawler", ids=ids, area="*")["error"]                            # nothing was chosen
    one = hub.ui("history", project="crawler", topic="one")["versions"]
    assert [v["id"] for v in one] == [ids[0]]                               # still the same version
    hub.ui("append", project="crawler", topic="log", content="first", area="web")
    hub.ui("append", project="crawler", topic="log", content="second")
    assert hub.call(hub.a, "read", topic="log")["entry"]["content"] == "first\nsecond" and areas()["log"] == "web"


@pytest.mark.skipif(not shutil.which("uv"), reason="needs uv, which installs LanceDB")
def test_comparing_with_lance(tmp_path):
    h = Hub(tmp_path, vectors=True)
    settings = h.config.read_text()
    ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeEmbeddings)
    threading.Thread(target=ep.serve_forever, daemon=True).start()
    def compare(q, tries=1800, **more):
        for _ in range(tries):                                              # LanceDB is installed first, if it isn't there
            r = h.ui("compare", project="p", query=q, **more)
            if "sqlite" in r and r["sqlite"]["stored"] == r["lance"]["stored"]: break
            time.sleep(0.1)
        assert "sqlite" in r, r
        shown = h.html("entries", project="p", query=q, lance="yes")[1]; assert "<h2>SQLite</h2>" in shown and "<h2>Lance</h2>" in shown
        return [[e["topic"] for e in r[k]["entries"]] for k in ("sqlite", "lance")]
    def copies(): return sorted(p.name for p in (tmp_path / "lance").iterdir())
    def until(done):
        for _ in range(100):
            if done(): return
            time.sleep(0.1)
        assert done()
    try:
        h.start(); h.sign_in(); p, q = h.memory("p"), h.memory("q")
        db = h.call(p, "save", topic="store", content="We keep results in DuckDB", area="data")["id"]     # before Lance is on
        assert h.ui("compare", project="p", query="x")["status"] == 400 and not (tmp_path / "lance").exists()
        h.stop(); h.config.write_text(settings + '[lance]\nenabled = true\nfolder = "lance"\n'); h.start(); h.sign_in()
        assert compare("persistence") == [["store"], ["store"]]
        h.call(p, "save", topic="menu", content="Pasta on Friday, café closed", kind="note")
        ep.shutdown(); ep.server_close()                                    # an entry without a vector, found by its words
        new = h.call(p, "save", topic="store", content="We keep results in SQLite, not in DuckDB", replaces=db, area="data")["id"]
        assert compare("cafe") == [["menu"], ["menu"]] and compare("SQLite") == [["store"], ["store"]]
        assert compare("duckdb", retired=True) == [["store"] * 2] * 2 and compare("duckdb", area="web") == [[], []] and compare("duckdb", kind="note") == [[], []]
        h.ui("move-entries", project="p", ids=[new], area="web")
        until(lambda: compare("duckdb", area="web") == [["store"], ["store"]])
        assert len(copies()) == 2
        h.ui("delete", project="q"); until(lambda: len(copies()) == 1)
        subprocess.run(["pkill", "-f", f"lance_copy.py {tmp_path}"])        # Lance fails: only the comparison notices
        until(lambda: h.ui("compare", project="p", query="x").get("status") == 400)
        assert h.call(p, "save", topic="later", content="saved without Lance")["status"] == "saved"
        assert h.call(p, "search", query="later")["results"][0]["topic"] == "later"
        h.stop(); h.start(); h.sign_in()
        assert compare("later") == [["later"], ["later"]]                   # and it catches up
    finally:
        h.stop(); ep.shutdown(); ep.server_close()


def test_computer_cards():
    """Each computer of a project with the agents that saved something from it."""
    import server
    from dashboard import pages
    with sqlite3.connect(":memory:") as con:
        con.row_factory = sqlite3.Row
        con.executescript("""CREATE TABLE memory_1(author); CREATE TABLE memory_1_questions(author); CREATE TABLE memory_1_conflicts(author);
            CREATE TABLE computers(id, name); CREATE TABLE tokens(id, memory_id, computer_id, token_hash, last_used, agents, imported DEFAULT '{}', questions_at, questions_by DEFAULT '', failed DEFAULT '{}'); CREATE TABLE earlier_tokens(token_hash, token_id, valid, refused_at);
            INSERT INTO memory_1 VALUES('laptop (qwen)'), ('laptop (claude-code)'), ('Anna (dashboard)'), ('laptop (console)'), ('gone (vibe)');
            INSERT INTO memory_1_questions VALUES('laptop (qwen)'); INSERT INTO memory_1_conflicts VALUES('desktop (vibe)');
            INSERT INTO computers VALUES(1,'laptop'), (2,'desktop'), (3,'other'); INSERT INTO tokens(id, memory_id, computer_id, token_hash, last_used, agents, imported) VALUES(1,1,1,'x','2026-12-30T08:00:00Z','["claude", "vibe"]','{"claude": "2026-12-29T08:00:00Z"}'), (2,1,2,NULL,NULL,NULL,'{}'), (3,2,3,'y',NULL,NULL,'{}');""")
        found = server.project_computers(con, "memory_1")
    assert found == [{"name": "desktop", "has_file": False, "last_used": None, "disconnected": False, "imports": [{"agent": "vibe", "name": "Mistral Vibe", "at": None}], "questions_at": None, "questions_by": "", "questions_at": None, "questions_by": "", "failed": [], "refused_at": None, "agents": ["vibe"]}, {"name": "laptop", "has_file": True, "last_used": "2026-12-30T08:00:00Z", "disconnected": False, "imports": [{"agent": "claude", "name": "Claude Code", "at": "2026-12-29T08:00:00Z"}, {"agent": "vibe", "name": "Mistral Vibe", "at": None}], "questions_at": None, "questions_by": "", "questions_at": None, "questions_by": "", "failed": [], "refused_at": None, "agents": ["claude-code", "qwen", "vibe"]}]
    said = str(pages.computer_cards(found, lambda k: "seen" if k["last_used"] else "not seen"))
    assert said.count("<li") == 2 and said.count('<span class="tag"') == 4 and said.count('class="flag"') == 2 and "No computer uses" in str(pages.computer_cards([], None))


def test_download_of_the_search_model(tmp_path, monkeypatch):
    """The Projects page says how far the model is that setup downloads in the background, and why it stopped."""
    import server
    from dashboard import pages
    monkeypatch.setattr(server, "PROGRAM", tmp_path)
    monkeypatch.setitem(server.cfg, "search", {**server.cfg.get("search", {}), "embedding_url": "http://127.0.0.1:9/v1/embeddings"})
    monkeypatch.setitem(server.server_state, "up", False)
    say = lambda: str(pages.download(None, {"download": server.model_download()}))
    (tmp_path / "models").mkdir()
    model = tmp_path / "models" / "gemma.gguf"
    assert server.model_download() is None
    model.with_name("gemma.gguf.size").write_text("")
    assert "0 MB so far" in say() and "data-soon" in say()
    model.with_name("gemma.gguf.size").write_text("1000\n")
    model.with_name("gemma.gguf.part").write_bytes(b"x" * 420)
    assert "42%" in say() and "stopped" not in say()
    model.with_name("gemma.gguf.problem").write_text("curl: (6) Could not resolve host\n")
    os.utime(model.with_name("gemma.gguf.part"), (1, 1))
    assert "stopped at 42%" in say() and "curl: (6) Could not resolve host." in say()
    for name in ("size", "problem", "part"):
        model.with_name("gemma.gguf." + name).unlink()
    model.write_bytes(b"GGUF")
    assert "is starting" in say()
    monkeypatch.setitem(server.server_state, "up", True)
    assert server.model_download() is None


def test_dashboard_open_as_localhost():
    """The connect command is for other computers, so it never says localhost, unless they can't reach the server."""
    from dashboard import pages
    see = lambda origin, network: "".join(map(str, pages.connect_computer(pages.Context(None, None, {"origin": origin, "network": network}, ()))))
    assert "http://192.0.2.7:7400/setup.sh" in see("http://localhost:7400", "192.0.2.7") and "localhost" not in see("http://localhost:7400", "192.0.2.7")
    assert "reach this server" in see("http://localhost:7400", "") and "http://localhost:7400/setup.sh" in see("http://localhost:7400", "")
    assert "http://hub.lan:7400/setup.sh" in see("http://hub.lan:7400", "") and "reach this server" not in see("http://hub.lan:7400", "")


def test_dashboard_senses_the_connect_command(hub, tmp_path):
    """With a project file in the folder already, the command alone is enough: no page may still call the computer missing. vibe is a stand-in, and no agent is opened."""
    home, repo = tmp_path / "home", tmp_path / "shop-bot"; (home / "bin").mkdir(parents=True); repo.mkdir(); hub.ui("new-project", project="shop-bot")
    (home / "bin/vibe").write_text("#!/bin/sh\n"); (home / "bin/vibe").chmod(0o755)
    env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "HOME": str(home), "PATH": f"{home / 'bin'}:{os.environ['PATH']}"}
    _, token = hub.file("shop-bot", "Work_Laptop"); url = f"http://127.0.0.1:{hub.port}"; ident = hub.computer("Work_Laptop")["id"]; [hub.ui("remove-computer", id=k["id"]) for k in hub.ui("computers")["computers"] if k["id"] != ident]
    def write(token): (repo / "MemorAIse.project.toml").write_text(f'url = "{url}"\nproject = "shop-bot"\ntoken = "{token}"\n')
    def seen():
        pages = {"brief": ("page", dict(path="shop-bot")), "settings": ("page", dict(path="shop-bot", tab="settings&computers")), "work": ("page", dict(path="shop-bot", tab="work")), "access": ("page", dict(tab="access")),
                 "part": ("computers", dict(project="shop-bot")), "test": ("tested", dict(id=str(ident), project="shop-bot"))}
        got = {k: hub.html(what, **values) for k, (what, values) in pages.items()}
        assert all(status == 200 for status, _ in got.values()), got
        return {k: re.sub(r"<[^>]+>", "", text) for k, (_, text) in got.items()}, {k: bool(re.search(r"data-soon[ >]", text)) for k, (_, text) in got.items()}
    def connect(): return subprocess.run(["bash", "-c", f"curl -fsSL {url}/setup.sh | bash -s -- connect {url} vibe"], cwd=repo, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    missing = ("Its file was created", "Nothing has arrived", "Not connected yet")
    text, soon = seen()
    assert all(any(m in t for m in missing) for t in text.values()), text
    assert all(soon[k] for k in ("brief", "settings", "work", "access", "part"))         # these pages keep asking
    # a file that the server doesn't accept: asks to be allowed, says nothing of a connection before that, and names the computer as the server does
    write("wrong"); t = Terminal(["bash", "-c", f"curl -fsSL {url}/setup.sh | bash -s -- connect {url} vibe"], repo, env); assert "connected" not in t.until("Its code is")
    hub.ui("refuse-computer", code=t.until("Open the").split()[0]); status, said = t.end(); assert status and "refused" in said and "?access=" not in said and 'token = "wrong"' in (repo / "MemorAIse.project.toml").read_text()
    agent = subprocess.run([sys.executable, HERE / "connect.py"], cwd=repo, env=env, input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}), capture_output=True, text=True).stdout
    assert f"curl -fsSL {url}/setup.sh | bash` in {repo}" in agent, agent
    assert any(m in seen()[0]["test"] for m in missing)
    write(token); r = connect(); assert r.returncode == 0 and "onnected to shop-bot, as Work_Laptop" in r.stdout, r.stdout + r.stderr
    text, soon = seen()
    assert not any(m in t for m in missing for t in text.values()) and not any(soon[k] for k in ("brief", "settings", "part")), (text, soon)
    assert all("onnected" in t for t in text.values()) and "vibe" in text["settings"], text
    r = subprocess.run([sys.executable, home / ".local/share/MemorAIse/connect.py", "remove", "vibe"], cwd=repo, env=env, capture_output=True, text=True); assert r.returncode == 0, r.stderr
    assert all("Disconnected" in seen()[0][k] for k in ("brief", "settings", "work", "access", "part"))


def shell(script, *args):
    """Runs setup.sh's functions, without starting its questions."""
    return subprocess.run(["bash", "-c", f'MEMORAISE_LIBRARY=1; . "{HERE}/setup.sh"; {script}', "-", *map(str, args)], capture_output=True, text=True, timeout=60)


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_every_start_has_the_same_header(tmp_path):
    version = re.search(r"^## \[(\d[^\]]*)", (HERE / "CHANGELOG.md").read_text(), re.M)[1]; program = tmp_path / "MemorAIse"; program.mkdir()
    def said(): return shell(f'FOLDER="{program}" SETTINGS="{program}/MemorAIse.toml" SOURCE="{HERE}"; program_header').stdout
    assert said() == f"\nMemorAIse! ver {version}\nNot installed on this computer yet\n\n"
    for name, text in (("memoraise", ""), ("MemorAIse.toml", ""), ("CHANGELOG.md", "## [0.9.0]\n")): (program / name).write_text(text)
    assert said() == f"\nMemorAIse! ver 0.9.0\nInstalled in {program}\n\n"
    for name in ("setup.sh", "setup.ps1", "update.sh"): assert (HERE / name).read_text(encoding="utf-8").count("MemorAIse! ver ") == (name != "update.sh"), name          # one place


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_checks_an_embedding_server(tmp_path):
    """Setup saves an address only if embeddings come from it, with the model name that it wants."""
    class Answers(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.say(200, {"data": [{"id": "chat-model"}, {"id": "some-embedder"}]})
        def do_POST(self):
            asked = json.loads(self.rfile.read(int(self.headers["content-length"])))
            self.say(200, {"data": [{"embedding": [0.5, -0.5]}]}) if asked["model"] == "some-embedder" else self.say(400, {"error": "no such model"})
        def say(self, status, data):
            body = json.dumps(data).encode(); self.send_response(status); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    draft = tmp_path / "draft"; draft.write_bytes((HERE / "MemorAIse.toml").read_bytes())
    assert tomllib.loads(draft.read_text())["search"]["embedding_url"] == ""             # nobody chose one
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answers) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        r = shell('DRAFT="$1"; use_server "$2"', draft, f"127.0.0.1:{s.server_port}"); assert r.returncode == 0, r.stderr
        search = tomllib.loads(draft.read_text())["search"]
        assert (search["embedding_url"], search["embedding_model"]) == (f"http://127.0.0.1:{s.server_port}/v1/embeddings", "some-embedder")
        s.shutdown()
    before = draft.read_bytes()
    assert shell('DRAFT="$1"; use_server "$2"', draft, f"http://127.0.0.1:{s.server_port}").returncode and draft.read_bytes() == before


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_shows_every_address(hub):
    """The name and the network are made up: curl finds the name only if the test says so."""
    port = hub.port
    def said(host, found="", id=""):
        hub.config.write_text(re.sub('host = ".*"', f'host = "{host}"', hub.config.read_text()))
        stand_ins = f"""hostname() {{ echo Office-PC.lan; }}; uname() {{ echo Linux; }}; addresses() {{ echo 192.0.2.7; echo 198.51.100.9; }}; firewall_now() {{ echo closed; }}
            curl() {{ case "$*" in *office-pc.local*) [ -z "{found}" ] || printf '%s {found}' "${{ID:-$(command curl -s http://127.0.0.1:{port}/server-id)}}" ;; *) command curl -s http://127.0.0.1:{port}/server-id ;; esac; }}"""
        r = shell(f'SETTINGS="$1"; ID=\'{id}\'; {stand_ins}; show_addresses', hub.config); assert r.returncode == 0 and not r.stderr, r.stderr
        return r.stdout
    text = said("0.0.0.0", "192.0.2.7"); order = [text.index(f"http://{a}:{port}") for a in ("localhost", "office-pc.local", "192.0.2.7", "198.51.100.9")]
    assert order == sorted(order) and "firewall is closed" in text
    for found, id in (("", ""), ("127.0.1.1", ""), ("192.0.2.7", '{"id":"another"}')):             # no such name, only this computer knows it, another server has it
        text = said("0.0.0.0", found, id); assert ".local" not in text and f"On other computers    http://192.0.2.7:{port}" in text
    text = said("127.0.0.1", "192.0.2.7"); assert f"http://localhost:{port}" in text and "not possible" in text and "--lan" in text and "192.0.2.7" not in text and ".local" not in text
    text = said("192.0.2.7"); assert f"On every computer     http://192.0.2.7:{port}" in text and "localhost" not in text and "firewall" not in text


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_versions(hub, tmp_path):
    newer = lambda a, b: shell('older "$1" "$2"', a, b).returncode == 0
    assert newer("0.9.0", "0.10.0") and newer("0.37.2", "0.37.10") and not newer("0.37.2", "0.37.2") and not newer("1.0", "0.9.9") and not newer("", "") and newer("0.37", "0.37.1")
    home = tmp_path / "home"; program = home / "MemorAIse"; program.mkdir(parents=True); (program / "memoraise").write_text(""); (program / "MemorAIse.toml").write_bytes((HERE / "MemorAIse.toml").read_bytes())
    ours = re.search(r"^## \[(\d[^]]*)\]", (HERE / "CHANGELOG.md").read_text(), re.M)[1]; env = {**os.environ, "HOME": str(home)}; [env.pop(k, None) for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME")]
    def start(installed): (program / "CHANGELOG.md").write_text(f"## [{installed}] - 2026-01-01\n"); return Terminal(["bash", str(HERE / "setup.sh")], tmp_path, env)
    for installed, words in (("0.1.0", f"brings the newer version {ours}"), (ours, f"Version {ours} is installed already, so there is nothing to update."), ("99.0.0", "older than the installed 99.0.0")):
        number = f"Number [{2 if installed == ours else 1}]"; t = start(installed); text = t.until(number); assert "  0  Exit" in text and f"MemorAIse! ver {installed}\nInstalled in {program}\n\nSettings:\n" in text and words in text, text; t.type("x"); t.until(number); t.type("0"); status, said = t.end(); assert status == 0 and "Nothing was changed." in said
    t = start(ours); t.until("Number [2]"); t.type(""); assert "  0  Return to the previous menu" in t.until("one to change: "); t.type("1"); t.until("Who should reach"); t.type("0")          # one step back each time, and only the first menu ends it
    t.until("one to change: "); t.type("2"); t.until("first free one"); t.type("7411"); t.until("one to change: "); t.type("0"); t.until("Drop them?"); t.type("y"); t.until("Number [2]"); t.type("0"); status, said = t.end(); assert status == 0 and "Nothing was changed." in said          # Enter goes to the settings
    t = start("99.0.0"); t.until("Number [1]"); t.type("1"); t.until("[y/N]"); t.type(""); status, said = t.end()                             # Enter keeps the newer one
    assert status and "Version 99.0.0 stays" in said and (program / "CHANGELOG.md").read_text().startswith("## [99.0.0]") and not (program / "server.py").exists()
    # the router's name, from the domain it gives
    (tmp_path / "resolv").write_text("nameserver 192.0.2.1\nsearch home tail1.ts.net other.lan\n"); hub.config.write_text(hub.config.read_text().replace("127.0.0.1", "0.0.0.0", 1))
    r = shell(f"""FOLDER="{program}"; SETTINGS="{hub.config}"; RESOLV="{tmp_path / 'resolv'}"; hostname() {{ echo Fedora; }}; uname() {{ echo Linux; }}; addresses() {{ echo 192.0.2.7; }}; tailscale_here() {{ :; }}; firewall_in_use() {{ :; }}
        curl() {{ case "$*" in *fedora.home*) printf '%s 192.0.2.7' "$(command curl -s http://127.0.0.1:{hub.port}/server-id)" ;; *localhost*) command curl -s http://127.0.0.1:{hub.port}/server-id ;; esac; }}; show_addresses""")
    assert "Version 99.0.0" in r.stdout and f"On other computers    http://fedora.home:{hub.port}" in r.stdout and f"or by IP address    http://192.0.2.7:{hub.port}" in r.stdout and "other.lan" not in r.stdout and "ts.net" not in r.stdout, r.stdout + r.stderr


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_deletes_old_backups(tmp_path):
    from datetime import datetime, timedelta
    hub = Hub(tmp_path); folder = tmp_path / "backups"; folder.mkdir(); now = datetime.now()
    name = lambda kind, days: f"{kind}-{now - timedelta(days=days):%Y%m%d-%H%M%S}.db"
    given = [name(k, d) for k in ("before-update", "auto") for d in (4, 6, 9)] + ["t-before-restore-20200101-000000.db", "mine.db", "before-update-mine.db"]
    for n in given: (folder / n).write_text("x")
    program = tmp_path / "memoraise"; program.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{HERE}/server.py" --config "{hub.config}" "$@"\n'); program.chmod(0o755)
    r = shell('FOLDER="$1"; delete_old_backups', tmp_path); assert r.returncode == 0 and r.stdout == "Deleted 4 backups older than 5 days\n", r.stdout + r.stderr
    assert {f.name for f in folder.iterdir()} == {n for n in given if n not in [name(k, d) for k in ("before-update", "auto") for d in (6, 9)]}
    r = shell('FOLDER="$1"; delete_old_backups', tmp_path); assert (r.returncode, r.stdout) == (0, "")
    (folder / name("auto", 4)).unlink(); (folder / name("auto", 9)).write_text("x"); assert shell('FOLDER="$1"; delete_old_backups', tmp_path).stdout == "" and (folder / name("auto", 9)).exists()          # old, but the only one


@pytest.mark.skipif(os.name == "nt", reason="setup.sh is for Linux and macOS")
def test_setup_with_tailscale(hub, tmp_path):
    """Tailscale and firewalld are stand-ins that answer like the real ones."""
    port, folder, calls = hub.port, tmp_path / "program", tmp_path / "calls"; folder.mkdir(); (tmp_path / "bin").mkdir(); hub.config.write_text(hub.config.read_text().replace("127.0.0.1", "0.0.0.0", 1))
    def command(name, text): f = tmp_path / "bin" / name; f.write_text("#!/bin/sh\n" + text); f.chmod(0o755)
    def tailscale(state="Running", names=True): command("tailscale", "cat <<'E'\n" + json.dumps({"BackendState": state, "Self": {"DNSName": "fedora.tail1.ts.net.", "TailscaleIPs": ["fd7a::1", "100.100.1.7"]}, "CurrentTailnet": {"MagicDNSEnabled": names}}) + "\nE\n")
    def firewalld(ports): command("firewall-cmd", f'echo "$*" >> {calls}; [ "$1" != --list-ports ] || echo "{ports}"\n')
    def run(script):
        stand_ins = f"""PATH="{tmp_path / 'bin'}:$PATH"; FOLDER="{folder}"; SETTINGS="{hub.config}"; hostname() {{ echo x; }}; uname() {{ echo Linux; }}; addresses() {{ echo 192.0.2.7; }}; local_network() {{ echo 192.0.2.0/24; }}
            as_root() {{ "$@"; }}; firewall_in_use() {{ echo firewalld; }}; curl() {{ case "$*" in *x.local*) ;; *ts.net*) printf '%s 100.100.1.7' "$(command curl -s http://127.0.0.1:{port}/server-id)" ;; *) command curl -s http://127.0.0.1:{port}/server-id ;; esac; }}"""
        r = shell(f"set -euo pipefail; {stand_ins}; {script}"); assert r.returncode == 0 and not r.stderr, (r.stdout, r.stderr); return r.stdout
    firewalld("22/tcp 1025-65535/udp"); (folder / "firewall-rule").write_text(f"firewalld|{port}|192.0.2.0/24\n")
    assert "Tailscale" not in run("show_addresses") and run("networks") == "192.0.2.0/24\n"                                               # nobody needs Tailscale
    tailscale("Stopped"); assert "100.100" not in run("show_addresses")
    tailscale(); text = run("show_addresses"); assert f"On any network        http://fedora.tail1.ts.net:{port}" in text and f"http://100.100.1.7:{port}" in text and "may still block Tailscale" in text and "is closed" not in text, text
    tailscale(names=False); text = run("show_addresses"); assert "ts.net" not in text and f"On any network        http://100.100.1.7:{port}" in text
    # the rule is for both, and goes for both
    calls.write_text(""); run(f'firewall_rule add firewalld {port} "$(networks)"'); assert [n in calls.read_text() for n in ("192.0.2.0/24", "100.64.0.0/10")] == [True, True] and calls.read_text().count("--add-rich-rule") == 4
    (folder / "firewall-rule").write_text(f"firewalld|{port}|192.0.2.0/24 100.64.0.0/10\n"); assert "block" not in run("show_addresses") and run(f"firewall_now {port}") == "open\n"
    calls.write_text(""); run("close_firewall"); assert calls.read_text().count("--remove-rich-rule") == 4 and not (folder / "firewall-rule").exists()
    assert "firewall is closed" in run("show_addresses")
    firewalld("1025-65535/udp 1025-65535/tcp"); assert "firewall" not in run("show_addresses")                                             # Fedora Workstation lets everybody in
    assert run(f'DRAFT="{hub.config}"; prepare_service yes yes ""; echo "[$KIND]"').endswith("[]\n")


def test_embedding_server_notice():
    """Built from made-up answers, because the built-in model may be missing where this runs."""
    from dashboard import pages
    d = {"projects": [], "computers": [], "requests": 0, "backup_problem": "", "search": "built-in", "server_expected": True, "embedding_url": "http://127.0.0.1:8081/v1/embeddings"}
    def home(admin, **k): return str(pages.h.div[pages.home(pages.Context({"name": "x", "admin": admin, "agents": []}, lambda *_, **__: d | k, {}, ValueError), {})])
    said = home(True); assert 'class="warn"' in said and d["embedding_url"] in said and "run the setup" in said
    assert "isn&#39;t answering" in home(False) and "8081" not in home(False)
    assert "embedding server" not in home(True, search="server").lower() and "embedding server" not in home(True, server_expected=False).lower()


@pytest.mark.skipif(not (HERE / "models" / "multilingual-e5-small").exists(), reason="run  server.py get-model  first")
def test_built_in_model_takes_over(tmp_path):
    (tmp_path / "models").symlink_to(HERE / "models")
    h, ep = Hub(tmp_path, vectors=True, built_in=True).start(), None       # no embedding server
    try:
        h.sign_in(); p = h.memory("p")
        for topic, content in (("speed", "Two requests a second per host"), ("food", "Pasta on Friday"), ("storage", "We keep results in DuckDB")):
            h.call(p, "save", topic=topic, content=content)
        assert h.ui("projects")["search"] == "built-in"
        def first(q): return h.call(p, "search", query=q)["results"][0]["topic"]
        assert first("how fast may the crawler go") == "speed" and first("in quale database salviamo i dati") == "storage"
        http.server.ThreadingHTTPServer.allow_reuse_address = True
        ep = http.server.ThreadingHTTPServer(("127.0.0.1", EMBED_PORT), FakeEmbeddings)
        threading.Thread(target=ep.serve_forever, daemon=True).start()
        for _ in range(700):                                               # the server comes back: it takes over again
            if h.ui("projects")["search"] == "server" and h.ui("entries", project="p", query="lunch")["entries"][:1]: break
            time.sleep(0.1)
        assert h.ui("entries", project="p", query="lunch")["entries"][0]["topic"] == "food"
        ep.shutdown(); ep.server_close(); ep = None                        # and gone: no gap, no mixing
        assert first("how fast may the crawler go") == "speed" and h.ui("projects")["search"] == "built-in"
    finally:
        h.stop()
        if ep: ep.shutdown(); ep.server_close()


def test_fixed_port_or_range(tmp_path):
    h = Hub(tmp_path)
    text = h.config.read_text()
    with socket.create_server(("127.0.0.1", PORT)):                         # something else has the first port
        r = h.run("serve")
        assert r.returncode and f"port {PORT} is already in use" in r.stderr
        h.config.write_text(text.replace(f"port = {PORT}", f'port = "{PORT}-{PORT + 3}"'))
        h.port = PORT + 1
        h.start()
        try: h.sign_in(); assert h.call(h.memory("p"), "save", topic="t", content="x")["status"] == "saved"
        finally: h.stop()
        h.config.write_text(text.replace(f"port = {PORT}", f'port = "{PORT}-{PORT}"'))
        assert "already in use" in h.run("serve").stderr
    for bad in ('"7410-7400"', '"74OO"', "0", "70000", '""'):
        h.config.write_text(text.replace(f"port = {PORT}", f"port = {bad}"))
        assert "port must be one port" in h.run("admin-password").stderr


def test_bad_settings_are_named(tmp_path):
    h = Hub(tmp_path)
    h.config.write_text(h.config.read_text().replace(f"port = {PORT}", f'prot = {PORT}').replace("vectors = false", 'vectors = "no"'))
    r = h.run("admin-password")
    assert r.returncode and "unknown setting: prot" in r.stderr and "port must be set" in r.stderr and "vectors must be set" in r.stderr
    h.config.unlink()
    assert "not found" in h.run("admin-password").stderr


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", *sys.argv[1:]]))


def test_missing_agent(hub):
    """The window names what is connected, and its command has the chosen agents, for the computer that it is about."""
    path, token = hub.a; id = hub.computer("laptop")["id"]
    req = urllib.request.Request(f"http://127.0.0.1:{hub.port}/connected/{path}", json.dumps({"add": True, "agents": ["claude"]}).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    assert json.load(urllib.request.urlopen(req))["agents"] == ["claude"]
    assert "Missing an agent?" in hub.html("page", tab="access")[1]
    text = hub.html("missing-agent", id=id)[1]; assert "Connected now: Claude Code in crawler." in text and "laptop" in text
    here, far = (hub.html("agents", agents=["qwen", "vibe"], **more)[1] for more in ({}, {"far": "yes"}))
    for shown in (here, far): assert re.search(r"connect http://\S+ qwen vibe", shown), shown


def test_tree_of_a_new_project(hub, github):
    """Right after an import nearly nothing counts yet. The tree then says what waits, shows it as not kept, and suggests what depends on what."""
    page = lambda tab="tree": hub.html("page", path="crawler", tab=tab)[1]
    ui = lambda action, **k: hub.ui(action, project="crawler", **k)
    tree = lambda: ui("tree", suggest=True)
    pairs = lambda: [(s["topic"], s["on"]) for s in tree()["suggested"]]
    for tab in ("tree", "tree&depends"):
        text = page(tab); assert all(x in text for x in ("Build next (0)", "Stuck (0)", "Dependencies (0)")) and "Nothing says that one of your decisions has to be built" in page("tree&depends") and "imported item" not in text.split("What the labels mean")[0]
    propose = lambda topic, content, kind="decision", **k: hub.call(hub.a, "propose", topic=topic, content=content, kind=kind, **k)
    propose("login", "Sign in with a cookie. This is #12."); propose("price-pages", "Read prices each hour, #14. Only after #12."); propose("weekly-mail", "Mail what changed in the price pages.")
    propose("storage", "Use SQLite"); propose("reports", "This no longer needs the storage. It doesn't depend on #14."); propose("archive", "Fill the archive, #11. Needs the new login."); propose("open", "Which one?", "question"); propose("fact", "A <b>note", "note")
    ui("connect-github", repo="acme/crawler", token="github_pat_good"); ui("check-github")
    text = page("tree&next")
    assert "the decision tree requires the <a" in text and "imported items" not in text and "Not kept yet (3)" in text and "Build next (0)" in text and "Dependencies (2)" in text
    # each of them can be read whole there and settled, also in the tab Dependencies, because it has no page before it is kept
    login = next(i["id"] for i in ui("proposals")["items"] if i["topic"] == "login"); part = text.split("Not kept yet (3)")[1]
    assert part.count("Show more") == part.count("Keep</button>") == part.count("Edit</button>") == part.count("Drop</button>") == 3 and 'id="same_ones"' in part and "Found on " in part and page("tree&depends").count("Show more") == page("tree&depends").count(" data-more") == 3, part[:3000]
    ui("choose", do="drop", ids=[login]); now_ = page("tree&next"); assert "Not kept yet (2)" in now_ and "a cookie" not in now_
    assert "Undo" in hub.html("page", path="crawler", tab="tree&next", after={"action": "choose", "sent": {"do": "drop", "ids": [login]}, "answer": {"count": 1}})[1]; ui("choose", do="back", ids=[login])
    assert "nearly the same" not in hub.html("same_ones", project="crawler", ids=[login])[1]
    assert pairs() == [("price-pages", "login"), ("archive", "login")]                                          # naming the price pages isn't enough, and nothing waits for storage, which has no issue
    text = page("tree&depends"); assert "2 suggestions" in text and "Accept all 2" in text and "keeps the 3 imported decisions in them" in text and "The text of price-pages says that it needs #12 first." in text and "If you accept, price-pages waits until login is done." in text
    assert text.count(">Step 1<") == 2 and text.count(">Step 2<") == 2 and "What the labels mean" in text and "weekly-mail" not in text and "suggest_order" in text              # Step 1 once in the tree and once in what the labels mean
    assert "price-pages" not in json.dumps(hub.call(hub.a, "get_context"))                                      # agents don't get what nobody kept
    # left out, and back
    ui("suggested-depends", do="leave", pairs=[["archive", "login"]]); assert len(pairs()) == 1; ui("suggested-depends", do="back", pairs=[["archive", "login"]]); assert len(pairs()) == 2
    assert "changed in the meantime" in ui("suggested-depends", do="connect", pairs=[["login", "archive"]])["error"] and len(ui("tree")["decisions"]) == 0
    # one click keeps both, with the issue that each names, and connects them
    stamp = ui("synced")["stamp"]; assert ui("suggested-depends", do="connect", pairs=[["price-pages", "login"]]) == {"count": 1, "kept": 2} and ui("synced")["stamp"] != stamp
    now_ = {e["topic"]: e for e in ui("tree")["decisions"]}
    assert {k: (e["issues"], [d["topic"] for d in e["depends"]]) for k, e in now_.items()} == {"login": ([12], []), "price-pages": ([14], ["login"])} and "Build next (1)" in page() and "Stuck (1)" in page()
    assert ui("suggested-depends", do="connect", pairs=[list(p) for p in pairs()])["kept"] == 1 and pairs() == []
    # chosen by hand, beside those it has already
    hub.call(hub.a, "save", topic="cookies", content="Keep cookies", kind="decision")
    assert "What depends on what?" in hub.html("choose-depends", project="crawler")[1]; ui("set-depends", topic="price-pages", on=["cookies"], add=True)
    assert sorted(d["topic"] for e in ui("tree")["decisions"] if e["topic"] == "price-pages" for d in e["depends"]) == ["cookies", "login"] and "at least one" in ui("set-depends", topic="cookies", on=[], add=True)["error"]
    # what the issues on GitHub say
    next(i for i in github.issues["acme/crawler"] if i["number"] == 11)["body"] = "Blocked by #12 and #14.\n<script>#99"; ui("check-github")
    text = page("tree&depends"); assert pairs() == [("archive", "price-pages")] and "On GitHub, #11 says that it needs #14 first." in text and ">Step 3<" in text


def test_order_from_an_agent(hub, github):
    """An agent says which issues come first. It is only suggested, for the decisions that the issues belong to."""
    ui = lambda action, **k: hub.ui(action, project="crawler", **k); order = lambda *x: hub.call(hub.a, "suggest_order", order=[{"issue": a, "needs": b, "why": why} for a, b, why in x])
    pairs = lambda: [(s["topic"], s["on"], s["why"]) for s in ui("tree", suggest=True)["suggested"]]
    for topic, n in (("login", 12), ("limit", 14)): hub.call(hub.a, "save", topic=topic, content=f"About {topic}", kind="decision", issues=[n])
    assert "isn't connected to GitHub" in str(order((14, 12, "x")))
    ui("connect-github", repo="acme/crawler", token="github_pat_good"); ui("check-github"); assert pairs() == []
    said = order((14, 12, "It counts the\n requests <b>per login"), (11, 12, "Dark"), (14, 99, "Gone"), (12, 12, "Itself"))
    assert said["kept"] == 2 and said["not_open"] == [99] and said["without_a_decision"] == [11] and "accepts" in said["message"], said
    [(topic, on, why)] = pairs(); assert (topic, on) == ("limit", "login") and why.endswith("says that #14 needs #12 first: It counts the requests <b>per login") and "<b>per" not in hub.html("page", path="crawler", tab="tree&depends")[1]
    assert ui("tree")["decisions"][0]["depends"] == ui("tree")["decisions"][1]["depends"] == []                # nothing counts yet
    assert "300 characters" in str(order((14, 12, ""))) and len(pairs()) == 1
    order((12, 14, "The other way")); assert [p[:2] for p in pairs()] == [("login", "limit")]                  # replaces what it said before
    ui("suggested-depends", do="connect", pairs=[["login", "limit"]]); assert pairs() == []; order((14, 12, "A circle")); assert pairs() == []


def test_pairs_in_the_tree(hub, github):
    """The pairs are a tab of the tree. Each decision is there once, everyday words pair nothing, and a closed issue has to be named."""
    text = ("Invoices show one currency, always: no second column, no column for each country; any question on a second currency is already settled. An invoice keeps the number of its order (as it was given), never a new one. "
            "The monthly statement is sent as a PDF, never as a link. The total of an invoice is rounded, never its lines.")
    github.issues["acme/crawler"] = [an_issue(316, "Orders: the basket a visitor left, opened with another #coupon, stays empty"), an_issue(294, "The shop counts a visit each time a newsletter opens it, through the preview") | {"state": "closed"},
        an_issue(300, "Invoice: total and lines are rounded"), an_issue(301, "Send the monthly statement as a PDF"), an_issue(302, "Invoice total: rounded lines") | {"state": "closed"}, *(an_issue(n, f"Issue about thing {n}") for n in range(40, 100))]
    hub.ui("connect-github", project="crawler", repo="acme/crawler", token="github_pat_good"); hub.call(hub.a, "save", topic="browsers", content=text); hub.ui("check-github", project="crawler")
    assert {p["issue"] for p in hub.ui("pairs", project="crawler")["waiting"]} == {300, 301}
    page = lambda tab: hub.html("page", path="crawler", tab=tab)[1]
    now_ = page("tree&pairs"); assert now_.count("<b>browsers</b>") == 1 and "Link to #300" in now_ and "Drop GitHub suggestion" in now_ and "issues/300" in now_ and "issues/301" in now_ and all(x in now_ for x in ("Build next (0)", "Dependencies (0)", "GitHub issues (2)"))
    # who comes from the bar, or had the old page open, sees the tree, with what isn't connected yet
    for tab in ("tree", "pairs", "pairs&2"): assert 'data-moved="#/crawler?tree&amp;depends"' in page(tab) and "data-moved" not in page("tree&depends")
    hub.ui("pair-issues", project="crawler", do="link", id="entry:1:300"); assert 'data-moved="#/crawler?tree&amp;next"' in page("tree") and "Build next (1)" in page("tree")


def test_page_open_during_an_update(hub):
    """A page of an older version loads itself again, and one of this version doesn't."""
    version = re.search(r'data-version="([\d.]+)"', urllib.request.urlopen(f"http://127.0.0.1:{hub.port}/").read().decode())[1]
    ask = lambda **browser: hub.html("page", browser, path="", tab="")[1]
    assert 'http-equiv="refresh"' in ask(version=None) and 'http-equiv="refresh"' in ask(version="0.51.0") and "refresh" not in ask(version=version)
    assert f"<footer>MemorAIse! {version}</footer>" in ask(version=version)        # at the bottom of every page, but not before signing in
    cookie, hub.cookie = hub.cookie, ""; status, out = hub.html("page", path="", tab=""); hub.cookie = cookie; assert "Sign in" in out and "<footer>" not in out, (status, out[:500])
