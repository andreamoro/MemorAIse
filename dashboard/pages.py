"""The dashboard's pages, windows and parts, built with htpy from the parts in parts.py.

Each function gets c, which holds who is signed in (c.me), what the browser said about itself (c.browser), and c.get(), which
runs one of the server's actions for this person. So a page can show only what the person may see. server.py calls render().
"""
import collections
import json
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import htpy as h

from connect import FIRST, options, too_short
from dashboard.parts import *
from dashboard.parts import ICONS

BRIEF, BRIEF_LIMIT = "project-brief", 1500           # as in server.py


class Context:
    def __init__(self, me, get, browser, problems):
        """problems: the kind of error whose text the person sees, which get() raises too. me: {name, admin, agents}, or None before signing in. browser: {origin, zone, here, agents, shown, size, hides_start, network}"""
        self.me, self.get, self.browser, self.problems = me, get, browser, problems
        self.size = browser["size"] if browser.get("size") in SIZES else SIZES[0]
        self.hides_start = bool(browser.get("hides_start"))
        self.origin, self.here = str(browser.get("origin", "")), str(browser.get("here") or "")
        try:
            self.zone = ZoneInfo(browser["zone"])
        except (KeyError, ValueError, TypeError, OSError):
            self.zone = timezone.utc

    def day(self, moment):
        """The date by the browser's clock"""
        return datetime.fromisoformat(moment).astimezone(self.zone).date()

    def today(self):
        return datetime.now(self.zone).date()

    def only_here(self):
        """The dashboard was opened under a name that works on the server's own computer alone."""
        return self.host() in ("localhost", "127.0.0.1", "[::1]")

    def network(self):
        """This server's address for other computers, or "" if they can't reach it"""
        there = self.browser.get("network")
        return self.origin if not self.only_here() else self.origin.replace(self.host(), there, 1) if there else ""

    def host(self):
        return re.sub(r"^\w+://|:\d+$", "", self.origin)


def slug(text):
    return re.sub(r"[\W_]+", "-", text.lower()).strip("-")


# ---------------------------------------------------------------- the empty page, and signing in

def shell(version=""):
    """All that the address / gives. dashboard.js then fetches the page that is asked for."""
    logo = ICONS["brain"][1]
    favicon = ("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='16' fill='%23ffd23f'/>"
               f"<path transform='translate(12 12) scale(.078125)' fill='%23141a3a' d='{logo}'/></svg>")
    return h.html(lang="en", data_version=version)[          # dashboard.js sends it along, so that page() can tell a page that was open during an update
       
        h.head[h.meta(charset="utf-8"), h.meta(name="viewport", content="width=device-width, initial-scale=1"), h.title["MemorAIse!"], h.link(rel="icon", href=favicon),
               h.link(rel="stylesheet", href="/dashboard/style.css"), h.script(src="/dashboard/editor.js", defer=True), h.script(src="/dashboard/dashboard.js", defer=True)],
        h.body[h.header[h.div(".wide")[h.a(".logo", href="#/", aria_label="MemorAIse!")[icon("brain"), h.span["Memor", h.b["AI"], "se!"]], h.div("#who")]],
               h.main("#app"), h.dialog("#box")]]


def sign_in():
    return h.div(".welcome")[
        h.div(".panel")[h.h1["Sign in"],
            form([field("Username", "name", autocomplete="username", autofocus=True, autocapitalize="none"),
                  field("Password", "password", type="password", autocomplete="current-password")], "Sign in", runs("login")),
            soft("Lost your password? The admin can give you a new one. The admin gets a new one on the server, with: ~/MemorAIse/memoraise admin-password")],
        h.section(".connect")[h.h2["New computer?"], h.p["Connect it to this server with one command. You don't need to sign in on it."],
            path(("Run the command", "In the project's folder on that computer."), ("Check the code", "The command shows a short code, and so does this dashboard."),
                 ("Allow it", "On any device where you are signed in. The command then finishes by itself.")),
            button([icon("computer"), "Connect this computer"], opens("connect-computer"))]]


def who(c, page):
    """The links at the top right"""
    def link(name, glyph, label):
        return h.a({"href": "#/?" + name, "title": label}, current(page == name))[icon(glyph), h.span(".label")[label]]
    return h.div("#who")[c.me and [
        link("access", "key", "Access"), c.me["admin"] and [link("people", "users", "People"), link("backups", "database", "Backups")],
        link("help", "circle-question", "Help"),
        h.span(".name")[c.me["name"]], h.button({"title": "Sign out"}, runs("logout"))[icon("right-from-bracket"), h.span(".label")["Sign out"]]]]


UNREACHABLE = "Other computers can't reach this server. To let them, run the setup on the server and choose the local network."


def connect_command(origin, agents=()):
    """Without agents it asks. The script knows the address of the server it comes from."""
    if not agents:
        return {"sh": f"curl -fsSL {origin}/setup.sh | bash", "ps1": f"irm {origin}/setup.ps1 | iex"}
    return {"sh": f"curl -fsSL {origin}/setup.sh | bash -s -- connect {origin} {' '.join(agents)}",
            "ps1": f"& ([scriptblock]::Create((irm {origin}/setup.ps1))) -Connect {origin} -Agent {','.join(agents)}"}


def connect_computer(c, project="", computer="", here=False):
    """Works without signing in, so it shows nothing but this server's address and what the button gave it."""
    return window("Connect this project" if project else "New computer",
        not here and not c.network() and warn(UNREACHABLE),
        path(("Open a terminal", f"On {computer or 'that computer'}, in the project's folder."),
             ("Run this command there", ["The first time, it asks which agents to connect. After that it only updates them. It needs Python 3.8 or newer.", system_choice(), command(connect_command(here and c.origin or c.network() or c.origin))]),
             ("Allow it", "If the command shows a code, sign in here on any device and open Access. Allow the computer with the same code. The command then finishes by itself.")),
        c.me and not project and h.p(".soft")["Without the command, you can ", button("add it by hand", opens("add-computer"), ".link"), " and download its project files."], name=project)


# ---------------------------------------------------------------- all projects

def home(c, after):
    d = c.get("projects")
    projects, asking, admin = d["projects"], d["requests"], c.me["admin"]
    most, now = max([1, *(n for p in projects for n in p["weeks"])]), datetime.now(timezone.utc)

    def band(title, text, action):
        return h.section(".connect.band")[icon("computer"), h.div[h.h2[title], h.p[text]], action]

    def group(p):
        """The first part of its name, if another project has the same: clients for clients/acme"""
        first, slash, _ = p["project"].partition("/")
        return first if slash and sum(q["project"].startswith(first + "/") for q in projects) > 1 else ""

    def cards():
        groups = {"": []}                                    # those without a group come first
        for p in projects:
            groups.setdefault(group(p), []).append(p)
        return [[name and h.h2[name], h.ul(".cards")[map(card, found)]] for name, found in groups.items() if found]

    def card(p):
        tags = [(p["conflicts"], "conflict", True), (p["questions"], "open question", False), (p["overlaps"], "possible overlap", False)]
        return h.li[h.a(".card", href=project_link(p["project"]))[h.h2[icon("folder-open"), h.span[p["project"]]],
            any(n for n, _, _ in tags) and h.div(".row.tags")[(tag(count(n, what), alert) for n, what, alert in tags if n)],
            h.div(".facts")[(h.div[h.b[p[key]], what if p[key] == 1 else key] for key, what in (("decisions", "decision"), ("notes", "note"), ("mistakes", "mistake")))],
            week_chart(p["weeks"], most, lambda i: (now - timedelta(days=(11 - i) * 7 + 6)).isoformat()), soft("Last change ", when(p["changed"])) if p["changed"] else soft("Nothing saved yet")]]

    # Someone who waits comes first. Otherwise the way to connect is below the projects.
    return [
        d["backup_problem"] and warn(f"The automatic backup failed: {d['backup_problem']}. MemorAIse! tries again every 10 minutes. ", h.a(href="#/?backups&settings")["Open the backup settings"]),
        d["search"] == "words" and warn("Search matches words only for now, because no embedding model is available. MemorAIse! keeps trying, and saving works as usual."),
        download(c, d),
        d["search"] == "built-in" and d["server_expected"] and not d.get("download") and warn(h.b["The embedding server isn't answering. "], "Search still works by meaning, with the built-in model.",
            admin and [f" MemorAIse! tried {d['embedding_url']}. Start it there, or run the setup on this server's computer and choose another model for search by meaning."]),
        [band(f"{k['name']} can't use {p['project']}", "The project file in its folder is an old one. One command there repairs it.", button("Show how", goes("#/?access"))) for k in c.get("computers")["computers"] for p in k["projects"] if p["refused_at"]],
        asking > 0 and band(f"{count(asking, 'computer wants', 'computers want')} to connect", "Compare the code it shows, then allow it.", button("Open Access", goes("#/?access"))),
        h.div(".row.between")[h.h1["Projects"], admin and add_button("New project", opens("new-project"))],
        projects and soft("Each project has its own memory: the decisions and notes its agents share. No other project can read it. The bars show changes per week over the last 12 weeks, newest on the right."),
        cards() if projects else nothing("No projects yet. Each project gets its own memory: the decisions and notes its agents share. Create your first project to start." if admin
                                                                    else "You have no projects yet. Ask the admin to give you access to one."),
        not asking and band("Connect a computer to this server", "One command in the project's folder. No file to download.", button("New computer", opens("connect-computer"))),
        admin and h.section(".panel.upcoming")[h.div(".row")[h.h2[icon("robot"), "AI agents"], tag("Upcoming")],
            soft("Connect local and online AI agents from this page. This doesn't work yet. Until then, connect your agents on each computer with the command you get after downloading a project file.")]]


def download(c, projects=None, **_):
    """How far the model for search by meaning is. While it is shown, dashboard.js asks again every few seconds."""
    d = projects or c.get("projects")
    d, text = d.get("download"), d.get("text_model")
    text = text and not text["ready"] and (warn(h.b[f"{text['name']}, which writes one text of several topics, isn't there yet. "], text["problem"], ".") if text["problem"]
        else h.p(role="status")[h.b[f"{text['name']} is being downloaded{'' if text['percent'] is None else ': ' + str(text['percent']) + '%'}."], " It writes one clear text for topics that you merge, on the Topics tab in a project's Settings."])
    if not d:
        return h.div("#download", data_soon=bool(text))[text or None]
    far = "The EmbeddingGemma model is starting." if d["percent"] == 100 else f"The EmbeddingGemma model is being downloaded: {d['megabytes']} MB so far." if d["percent"] is None else f"The EmbeddingGemma model is being downloaded: {d['percent']}%."
    return h.div("#download", data_soon=True)[
        warn(h.b[f"The download of the EmbeddingGemma model stopped{'' if d['percent'] is None else ' at ' + str(d['percent']) + '%'}. "], f"{d['problem']}. It is tried again by itself, and goes on from there.") if d["problem"]
        else h.p(role="status")[h.b[far], " Search uses the built-in model until then, and switches by itself."], text or None]


STATES = {"installed": "Installed", "downloading": "Downloading", "starting": "Starting", "cut off": "Download stopped", "stopped": "Not answering", "missing": "Not installed", "off": "Switched off"}


def models(c, **_):
    """Each local model and whether it is there. While one is on its way, dashboard.js asks again every few seconds."""
    found = c.get("models")["models"]
    def row(m):
        far = "" if m["percent"] is None else f"{m['percent']}%"
        stopped = m["state"] in ("cut off", "stopped")
        return h.li[h.div[h.div(".row.between")[h.b[m["name"]], tag(" ".join(filter(None, (STATES[m["state"]], far))), stopped)], h.div(".soft")[m["use"]],
            far and h.progress(max="100", value=str(m["percent"]), aria_label=f"Download of {m['name']}"), m["about"] and h.div(".soft")[m["about"]]]]
    return h.div("#models", data_soon=any(m["state"] in ("downloading", "starting", "cut off", "stopped") for m in found))[items(map(row, found))]


def new_project(c):
    return ask("New project", "Create project", runs("new-project") | goes("#/?access"),
        field("Project name", "project", "A project for a client can be named clients/acme. The slash is only part of the name: it keeps names that start the same together in the list.", maxlength=100, placeholder="clients/acme"))


# ---------------------------------------------------------------- one project

def project_page(c, project, tab, after):
    p = c.get("open", project=project)
    name, first = p["project"], "entries" if c.hides_start else "start"
    tab, _, c.rest = re.sub(r"^choose\b", "questions&waiting", re.sub(r"^topics\b", "settings&topics", re.sub(r"^pairs&", "tree&pairs&", re.sub(r"^pairs(?:&\d+)?$", "tree", tab)))).partition("&")          # "choose", "topics" and "pairs" were pages of their own once, and who had the last one open should see the tree. The rest, what follows & is for the page itself, such as its page number
    tab = tab if tab in TABS else "settings" if tab == "brief" else first          # the brief had its own page once
    above = {"suggestion": "settings", "doubles": "questions"}.get(tab, tab)                    # the item of the bar that leads to this page
    waiting = {"conflicts": len(p["conflicts"]) + len(p["overlaps"]), "questions": p["questions"] + sum(a["n"] for a in p["proposals"])}
    return [
        crumbs((name, project_link(name)), *([(TABS[above][0], project_link(name, above + ("&topics" if above == "settings" else "")))] if above != tab else []), (TABS[tab][0], None)), h.h1[name],
        other_name(name, p["github"]) and soft("On GitHub: ", h.a(href=f"https://github.com/{p['github']}", target="_blank", rel="noreferrer")[p["github"]]),
        sideways(h.nav(aria_label="Project")[(h.a(".tipped", {"href": project_link(name, key)}, current(key == above))[tipped(glyph, title, bool(waiting.get(key)) and f"({waiting[key]})")]
                                              for key, (title, _, glyph) in TABS.items() if glyph and not (key == "start" and c.hides_start))], "pages", ".bar"),
        TABS[tab][1](c, p, after)]


def start_tab(c, p, after):
    """What the pages about decisions are for, to begin with. Who knows it hides it."""
    project = p["project"]
    rows = [("questions", "What agents asked and nobody answered yet", "Answer or drop them"),
            ("tree", "What to do about your decisions: what can be built next, what is stuck, and what needs what", "Pick what an agent builds next, and settle what is stuck"),
            ("entries", "Everything that counts now: decisions, notes and mistakes", "Search, replace or retire")]
    return [not p["activity"] and h.section(".panel")[h.h2["Connect a computer first"], computers(c, project), soft("When a computer is connected, open an agent in the project's folder there. What it saves appears here."),
            button([icon("computer"), "New computer"], opens("connect-computer"))],
        p["activity"] and summary(c, p),
        h.section(".panel.start")[
            h.h2["Open questions and decisions"], h.p["Open questions are what is still undecided. Agent Memory holds what has been decided, and the decision tree says what to do about it."],
            h.table[h.thead[h.tr[(h.th(scope="col")[name] for name in ("Page", "What it shows", "What you do there"))]],
                h.tbody[(h.tr[h.th(scope="row")[h.a(href=project_link(project, tab))[icon(TABS[tab][2]), TABS[tab][0]]], h.td[shows], h.td[does]] for tab, shows, does in rows)]],
            h.h3["For example"],
            h.ol[h.li["An agent asks \u201cDo we store the results in PostgreSQL?\u201d It is in ", h.b["Questions"], "."],
                 h.li["You answer yes. The question closes, and your answer becomes a decision in ", h.b["Agent Memory"], ". If its issue is open and free, the ", h.b["Decision tree"], " lists it under Build next."],
                 h.li["Later you decide on DuckDB. It takes the place of PostgreSQL, which stays in its history."]],
            soft("Agent Memory keeps every version. Open an entry to see them.")],
        hide_start(c, project_link(project, "start")), soft("You can bring it back in the project's Settings, under More.")]


def summary(c, p):
    """The whole project at a glance: what waits for a person, what changed, and what is decided"""
    project, today = p["project"], c.today()
    waiting = [(n, one, many, tab) for n, one, many, tab in (
        (p["questions"], "open question", "open questions", "questions"), (sum(a["n"] for a in p["proposals"]), "imported item to keep or drop", "imported items to keep or drop", "questions&waiting"),
        (len(p["conflicts"]), "conflict to settle", "conflicts to settle", "conflicts"), (len(p["overlaps"]), "possible overlap to check", "possible overlaps to check", "conflicts")) if n]
    days = [[today - timedelta(days=n), 0, 0] for n in range(29, -1, -1)]
    for a in p["activity"]:
        ago = (today - c.day(a["at"])).days
        if 0 <= ago < 30:
            days[29 - ago][1 + by_person(a["who"])] += 1
    areas = [(a["area"] or "No area", a["n"]) for a in p["decided"]]
    if len(areas) > 7:                                      # the largest, and the rest in one bar
        areas = [*areas[:6], (f"{len(areas) - 6} other areas", sum(n for _, n in areas[6:]))]
    return [h.section(".panel")[h.h2["Waiting for you"],
                h.ul(".waiting")[(h.li[h.a(href=project_link(project, tab))[h.b[n], h.span[one if n == 1 else many]]] for n, one, many, tab in waiting)] if waiting else h.p["Nothing. Every question is answered and every conflict settled."]],
            h.div(".graphs")[
                h.section(".panel")[h.h2["Activity in the last 30 days"], day_chart(days), h.a(href=project_link(project, "activity"))["See what agents wrote"]],
                h.section(".panel")[h.h2["Current decisions by area"], bars(areas) if areas else h.p["No decisions yet."], h.a(href=project_link(project, "entries"))["Open Agent Memory"]]]]


def hide_start(c, stay=None):
    """stay: the address of the page that this stands on, which would otherwise be gone at once"""
    return check("Hide Quick start from the navigation bar", name="hide_start", checked=c.hides_start, data_stay=stay)


def purpose(short, more):
    """What a page is for, at its top"""
    return h.p[h.b[short], " ", h.span(".soft")[more]]


TOOLS = [("bold", "Bold"), ("italic", "Italic"), ("heading", "Heading"), ("list-ul", "Bulleted list"), ("list-ol", "Numbered list"), ("link", "Link")]


def edit_brief(p, after):
    """The field to write in is made to work by editor.js. Its value is Markdown."""
    brief, project = p["brief"], p["project"]
    return [h.p["What the project is, its goal, and where it stands. Every agent reads it first and can't change it. Leave out what is already a decision."],
        h.form(".panel", runs("save-brief", {"conflict": "Someone changed the brief in the meantime. Copy your text, and open this page again."}, project=project, replaces=brief and brief["id"]) | {"data-keeps": True, "data-saves": True})[
        h.div(".rich")[
            h.div(".tools", role="toolbar", aria_label="Formatting")[(h.button(type="button", title=title, aria_label=title, data_tool=glyph)[icon(glyph)] for glyph, title in TOOLS)],
            h.div(".row.address", hidden=True)[h.input(type="url", placeholder="https://", aria_label="Address of the link"), h.button(type="button")["Add link"]],
            h.div(".md", contenteditable="true", role="textbox", aria_multiline="true", aria_label="Project brief")],
        h.textarea(name="content", hidden=True)[brief["content"] if brief else ""], h.span(".soft", data_limit=str(BRIEF_LIMIT)),
        foot(h.button(".main")["Save brief"], brief and button("History", opens("details", project=project, topic=BRIEF)), brief and all_saved())]]


def entries_tab(c, p, after):
    project = p["project"]
    panel, rows = entries(c, project, area=next((w[5:] for w in c.rest.split("&") if w.startswith("area=")), None), entry=c.entry, tab=c.front)
    return [
        purpose("Everything that counts now: decisions, notes and mistakes.", "Search here, or open an entry to replace it, retire it or change its area. A mistake says what went wrong and the right fix. A topic has one current entry, and replacing it keeps the old one in its history. An area groups the entries about one part of the project."),
        h.div("#beside.beside", {"data-part": "entries", "data-with": json.dumps({"project": project})})[panel, h.div[
            h.div(".row.panel")[
                search_field("Search this project", name="query"),
                choice([("", "All kinds"), *((k, name + "s") for k, name in KINDS.items())], "", name="kind", aria_label="Kind"),
                check("Include old ones", name="retired"), p["lance"] and check("Compare with Lance", name="lance"),
                h.div(".row")[add_button("Add entry", opens("edit", project=project)), may_import(p) and button([icon("robot"), "Import from an agent"], opens("ask-agent", project=project))]],
            rows]]]


ALL = "*"           # instead of an area. No area can have this name


def entries(c, project, query="", kind="", area=ALL, retired=(), lance=(), page="1", changed="", entry="", tab="", was=None, **_):
    """The areas on the left and the list: one area, or all, or all that a search finds. Another search or filter starts at its first page.
    entry: the topic that the address names. It is open, on the page of the list where it stands.
    was: the area from which that entry was just moved. It keeps its place in the list until the list is drawn again, so that it doesn't vanish under the mouse."""
    query, wanted = query.strip(), {"project": project, "kind": kind, "area": None, "retired": bool(retired)}
    panel = h.div("#area_panel")
    at, keep = 1 if changed else page_number(page), h.input(type="hidden", name="area", value=ALL if area is None else area)
    if query and lance:
        content = both_searches(project, c.get("compare", query=query, **wanted))
    else:
        found = c.get("entries", query=query, **wanted)
        rows = found["entries"]
        areas = area_counts(rows, "No area")
        named = min((e for e in rows if e["topic"] == entry), key=lambda e: e["status"] != "current", default=None)
        place = lambda e: was if e is named and was is not None else e.get("area", "")
        if named and was is not None:
            areas = sorted(areas + [(was, was or "No area", 0)] * (area == was and was not in {a for a, _, _ in areas}))
            rows = rows if query else sorted(rows, key=lambda e: (place(e), e["topic"]))
        if entry and (not named or area not in (None, place(named))):
            area = None
        area = None if changed == "query" or area not in {a for a, _, _ in areas} else area                      # another search looks in all areas again
        panel = area_panel(c, [(None, "All", len(rows)), *areas], area, lambda a: {"data-set": json.dumps({"area": ALL if a is None else a, "page": "1"}), "data-at": project_link(project, "entries" + ("" if a is None else f"&area={quote(a)}"))},
            least=1 if (query or kind) and len(found["areas"]) > 1 else 3) or panel
        content = [query and soft("Matching words only, because no model compares texts by meaning." if found["keywords_only"] else "Best matches first, by words and by meaning. The last ones may be only loosely related.")]
        if entry and not named:                 # it was retired, so it isn't in the list
            content.append(items([h.li(".now")[h.div(".kind")[icon("thumbtack"), h.b[entry]], opened(c, project, entry)]]))
        if not rows:
            content.append(nothing("Nothing matches. Try other words or another kind, or include old ones." if query or kind else "Nothing saved yet. Agents save decisions here as you make them, or you can add one yourself."))
        else:
            rows, keep = [e for e in rows if area is None or place(e) == area], h.input(type="hidden", name="area", value=ALL if area is None else area)
            at = rows.index(named) // c.size + 1 if named else at
            content += [h.input(type="hidden", name="page", value=str(at)), paged(rows, at, c.size, lambda some: items(entry_row(project, e, area is None or place(e) != e.get("area", ""), opened(c, project, entry, tab, came=was, within=area) if e is named else None) for e in some), turns)]
    return [panel, h.div("#entries", aria_live="polite")[keep, content]]


def by_area(entries):
    groups = {}
    for e in entries:
        groups.setdefault(e.get("area", ""), []).append(e)
    return groups


def turns(n):
    """Leads to another page of a list that stands below a search or filters"""
    return {"data-set": json.dumps({"page": str(n)})}


def both_searches(project, r):
    """The same search in both databases, side by side. Only while testing Lance."""
    ids = {name: [e["id"] for e in r[name]["entries"]] for name in ("sqlite", "lance")}

    def side(title, own, other):
        def place(i, e):
            at = ids[other].index(e["id"]) if e["id"] in ids[other] else -1
            return h.li[topic_button(project, e["topic"]), at != i and small(" only here" if at < 0 else f" {at + 1} in the other")]
        found = r[own]["entries"]
        return h.div[h.h2[title], soft(f"{r[own]['ms']:.1f} ms, {r[own]['stored']} entries stored with old ones"), h.ol(".ranked")[(place(i, e) for i, e in enumerate(found))], not found and h.p["Nothing matches."]]
    return h.div(".panel")[h.p["Both give the same entries in the same order." if ids["sqlite"] == ids["lance"] else "The results differ."],
        h.div(".two")[side("SQLite", "sqlite", "lance"), side("Lance", "lance", "sqlite")],
        soft("The 10 best of each. The times are for the search itself, without turning the question into a vector, which both share.")]


def ended(v):
    how = "Replaced" if v.get("replaced_by") else "Retired"
    return [*signed(v), f". {how} by {v['retired_by']}, ", when(v["retired_at"]), how == "Retired" and v.get("retired_reason") and f": {v['retired_reason']}"]


def details(c, project, topic=BRIEF):
    """The brief with its earlier versions, in a window. Every other entry opens in the list: see opened()"""
    versions = c.get("history", project=project, topic=BRIEF)["versions"]
    now, old = next((v for v in versions if v["status"] == "current"), None), [v for v in versions if v["status"] != "current"]
    return window("Project brief", written("p", markdown(now["content"]), None, ["Written by ", *signed(now)]) if now else h.p["There is no brief now."],
        h.div(".row")[button("Edit", goes(project_link(project, "settings")))],
        old and h.details(".earlier", open=not now)[h.summary[f"Earlier versions ({len(old)})"], (version(markdown(v["content"]), v.get("reason"), ended(v)) for v in old)])


def opened(c, project, topic, tab="", old=False, came=None, within=None, **_):
    """What unfolds below an entry in the list: a few tabs, and the first holds only what matters most: what the entry says, and what it waits for.
    tab: the one that is in front. old: it was opened from a version that no longer counts, so its history comes first.
    came: the area from which it was just moved. within: the only area that the list shows"""
    versions = c.get("history", project=project, topic=topic)["versions"]
    now = next((v for v in versions if v["status"] == "current"), None)
    g = c.get("github", project=project)
    every = where_decisions_stand(c, project, g)["every"] if now and now["kind"] == "decision" else []
    known = next((e for e in every if e["topic"] == topic), {})
    was = [version(v["content"], v.get("reason"), ended(v)) for v in versions if v is not now]
    also = [version(v["content"], v.get("reason"), ended(v), above=f"On the topic {v['topic']}") for v in known.get("earlier", ()) if v["topic"] != topic]
    history = [was, also and [h.h3["It also replaced"], also]]
    if not now:
        return h.div(".opened")[h.p["This topic has no current entry."], h.div(".row")[button("Add a current entry", opens("edit", project=project, topic=topic))], history]
    decides, issues, needs = now["kind"] == "decision", now.get("issues"), [x["topic"] for x in known.get("depends", ())]
    stuck = known and any(known[k] for k in ("waits", "blocks", "again", "questions"))
    links = [issues and h.p["Belongs to ", named_issues(g, issues, known.get("on_github")), "."], needs and h.p[f"Depends on {', '.join(needs)}."]]
    asks = []                       # the buttons that settle what it waits for. A single one goes on the line with Replace, and several stay each beside its text
    held = holds_on(g, issues, topic)
    waits = [stuck and what_it_waits_for(project, every, known, asks), [why_held(project, x, x["issue"] and issues != [x["issue"]], topic, asks) for x in held]]
    if len(asks) > 1:
        asks = []
        waits = [stuck and what_it_waits_for(project, every, known, None), [why_held(project, x, x["issue"] and issues != [x["issue"]], topic) for x in held]]
    area = now.get("area", "")
    moved = came is not None and h.p(".soft", role="status")[f"Moved to {area}." if area else "It has no area now.", within not in (None, area) and [" ", h.a(href=project_link(project, f"entries&area={quote(area)}&entry={quote(topic)}"))["Show it there"]]]
    areas = sorted({*all_areas(c, project), area, came or ""} - {""})
    puts = h.span(".puts", data_puts=json.dumps({"project": project, "topic": topic, "id": now["id"], "area": area, "was": area if came is None else came}))[h.span(".soft")["Area"], name_list("area", "an area", areas, area, "No area")]
    free, line = can_hold(g, issues), lambda *buttons: h.div(".line")[buttons]
    change = [g["connected"] and small_button("link", "Issues", chooses_issues(project, "entry", now["id"], topic, issues or []), what="Change issues" if issues else "Choose issues"),
        decides and small_button("sitemap", "Depends on", opens("choose-depends", project=project, topic=topic), what="Change what it depends on" if known.get("depends") else "Choose what it depends on"),
        free and small_button("circle-pause", "Hold", opens("hold", project=project, issues=free, topic=topic), what="Put on hold")]
    tabs = [("text", KINDS[now["kind"]], [
            h.div(".says-now")[(stuck or held) and h.div(".stuck")[waits], h.p(".text")[now["content"]], line(asks, small_button("pen", "Replace", {"data-edits": True}), c.get("drafting", project=project).get("ready") and small_button("wand-magic-sparkles", "Rewrite", {"data-edits": "rewrite"}, what="Suggest a clearer text"), puts), moved],
            h.form(runs("save", {"conflict": "This entry was changed in the meantime. Copy your text, and open the entry again."}, project=project, topic=topic, kind=now["kind"], replaces=now["id"]) | {"data-keeps": True, "data-saves": True, "hidden": True})[
                with_rewrite(c, project, text_field("New text", "content", now["content"])), why(), h.div(".row.foot.line")[h.button(".main.low")[icon("check"), "Save"], h.button(".low", {"data-edits": True}, type="button")["Cancel"]]]]),
        ("why", "Why" if now.get("reason") else "Who", [now.get("reason") and h.p(".text")[now["reason"]], h.p(".soft")[KINDS[now["kind"]], now.get("area") and f" for {now['area']}", ". " if now.get("imported") else " by ", *signed(now)]]),
        ("issues", "Issues" if g["connected"] or issues else "Depends on", any((*links, *change)) and [links if any(links) else soft("No issue, and it depends on nothing." if g["connected"] else "It depends on nothing."), line(change)]),
        ("history", "History", [history if was or also else soft("This is the first version."), line(small_button("box-archive", "Retire", opens("retire", project=project, topic=topic, id=now["id"], kind=now["kind"]), ".danger"))])]
    tabs = [t for t in tabs if t[2]]
    front = tab if tab in [key for key, _, _ in tabs] else "history" if old else "text"
    return h.div(".opened")[
        h.div(".tabs", role="tablist", aria_label=topic)[(h.button({"data-tab": key, "aria-selected": "true" if key == front else "false", "tabindex": "0" if key == front else "-1"}, type="button", role="tab")[name] for key, name, _ in tabs)],
        (h.div(role="tabpanel", aria_label=name, data_panel=key, hidden=key != front)[content] for key, name, content in tabs)]


def edit(c, project, topic=""):
    """Adds an entry. If the topic has one already, existing() makes it a new version of that."""
    d, kind = c.get("entries", project=project), "decision"
    hints = {"decision": "What was decided. Agents follow it.", "note": "Facts to look up. They can grow.", "mistake": "What went wrong, how it shows, and what to do instead."}
    fixed = {"project": project} | ({"topic": topic} if topic else {})
    return ask("Add entry", "Add entry",
        runs("save", {"conflict": "This entry was changed in the meantime. Close this and open it again."}, **fixed, replaces=None) | {"data-part": "existing", "data-on": "topic kind how"},
        not topic and titled("Topic", topic_list(c, project, "topic", ""), small("Short and stable. Each topic has one current entry.")),
        h.div("#existing", aria_live="polite"),
        h.div(".pair.fields")[
            h.label["Kind", choice(KINDS.items(), kind, name="kind", data_shows=True), (h.span(".soft", data_for=k, hidden=k != kind)[text] for k, text in hints.items())],
            titled("Area", name_list("area", "an area", d["all_areas"], "", "No area"), small("The part of the project it is about."))],
        with_rewrite(c, project, text_field("Content", "content")), why(), name=topic or None)


def existing(c, project, topic="", kind="decision", how="add", changed="", **_):
    """Shows what is there already when an existing topic is chosen, and says on the button what will happen to it."""
    now = next((e for e in c.get("entries", project=project)["entries"] if e["topic"] == topic), None)
    if not now:
        return h.div("#existing", {"data-submit": "Add entry", "data-action": "save", "data-with": json.dumps({"replaces": None})}, aria_live="polite")
    if changed == "topic":
        kind = now["kind"]
    both, adds = now["kind"] == kind == "note", now["kind"] == kind == "note" and how == "add"
    return h.div("#existing", {"data-submit": "Add to note" if adds else "Replace entry", "data-action": "append" if adds else "save", "data-with": json.dumps({"replaces": now["id"]}),
                               "data-fields": changed == "topic" and json.dumps({"kind": kind, "area": now.get("area", "")})}, aria_live="polite")[
        version(now["content"], now.get("reason"), signed(now),
                above=f"This topic has a current {KINDS[now['kind']].lower()}. " + ("Your text is added at the end." if adds else "Yours replaces it, and it stays in the history."),
                below=both and choice([("add", "Add to the end of this note"), ("replace", "Replace this note")], how, name="how", aria_label="What to do with this note"))]


def retire(c, project, topic, id, kind):
    return ask(f"Retire this {KINDS[kind].lower()}?", "Retire entry", runs("retire", project=project, id=id), why("Stays in the history.", required=True), name=topic, danger=True,
        text="Agents stop seeing it, and nothing takes its place. To change what it says, use Replace instead.")


def asked_often(q):
    return q.get("times") and tag(f"Asked {len(q['times']) + 1} times")


def questions_tab(c, p, after):
    """What agents asked and nobody answered yet. An answer becomes the current decision on the topic."""
    project, d, g = p["project"], c.get("questions", project=p["project"]), c.get("github", project=p["project"])
    holding = what_waits(c, project, g) if d["open"] else {}

    def asked(q):
        now, (working, stopped) = q.get("current"), holding.get(q["id"], ([], []))
        return h.section(".panel")[h.div(".marked")[h.div(".row")[h.b[q["topic"]], asked_often(q), working and tag(f"Somebody works on {', '.join(f'#{n}' for n in working)}", alert=True),
                stopped and tag(f"Holds up {count(len(stopped), 'decision')}", alert=True), q.get("conflict") and h.a(href=project_link(project, "conflicts"))["Answers differ: choose one"], to_github(g, q)], star(project, "question", q)],
            h.p(".text")[q["question"]], soft(signed(q)) if q.get("imported") else soft(made_by(q), ", ", when(q["asked_at"]), q["created_at"] != q["asked_at"] and [". First asked ", when(q["created_at"])]), q["no_context"] and about_what(project, q), around_it(q), belongs_to(g, q["issues"], q), held_ones(project, g, q["issues"]),
            q["area"] and soft("Area: ", q["area"]), now and version(now["content"], above=["Asked again in other words after the answer of ", when(q["answered_at"]), ". Current decision on this topic"] if q.get("answered_at") else "Current decision on this topic"),
            q["earlier"] and h.details[h.summary[f"Asked before in other words ({len(q['earlier'])})"], (version(e["question"], by=[e["author"], ", ", when(e["at"])], below=asked_often(e)) for e in q["earlier"])],
            h.div(".row")[button("Answer", opens("answer", project=project, id=q["id"]), ".main"), now and now["kind"] == "decision" and not q.get("conflict") and button("The current decision answers it", runs("answer", project=project, id=q["id"], answer=now["content"])),
                g["connected"] and issues_button(project, "question", q["id"], q["topic"], q["issues"]), hold_button(project, g, q["issues"]), button("Drop", opens("drop-question", project=project, id=q["id"], topic=q["topic"]), ".danger")]]

    def closed(q):
        return line(h.div[button(q["topic"], opens("answer", project=project, id=q["id"]), ".link")], when(q["closed_at"]), h.div(".soft.text")[q["question"]], h.div(".text")[outcome(project, q)])
    words = c.rest.split("&")
    if after.get("action") == "answer" and (saved := after["answer"]).get("topic"):
        after = after | {"told": h.p(role="status")["Saved as the decision on ", button(saved["topic"], to_entry(project, saved["topic"]), ".link"), " in Agent Memory. The agents hear it from there."]}
    waiting, gone = (c.get("proposals", project=project, dropped=x)["items"] for x in (False, True))
    all_there = d["open"] + d["closed"] + waiting + gone
    of = {"by": lambda i: "*" if by_person(i["author"]) else re.split(r" \(|, chosen by ", i["author"])[0],                 # what the two filters look at. * is a person
          "model": lambda i: "*" if by_person(i["author"]) else i["model"] or "?"}
    last = lambda name: (name in ("*", "?"), name)
    names = {"by": sorted({k["name"] for k in connected(p)} | {of["by"](i) for i in all_there}, key=last), "model": sorted({of["model"](i) for i in all_there}, key=last)}
    given = {key: [unquote(w[len(key) + 1:]) for w in words if w.startswith(key + "=")] for key in of}                    # what is ticked. Without any, all of them; "by=" alone, none
    find = next((unquote(w[5:]).strip() for w in words if w.startswith("find=")), "")                                    # every word of it has to be there, as a part of a word too
    only = "".join(f"&{key}={quote(quote(name, safe=''))}" for key in of for name in given[key]) + (find and f"&find={quote(quote(find, safe=''))}")
    says = lambda i: " ".join([i["topic"], i.get("question") or i["content"], i.get("reason") or "", i.get("dropped") or "", i.get("area") or "", *(f"#{n}" for n in i.get("issues") or ())]).lower()
    ticked = lambda rows: [i for i in rows if all(not given[key] or of[key](i) in given[key] for key in of) and all(w in says(i) for w in find.lower().split())]
    asks = d["open"]
    in_order = lambda rows: sorted(rows, key=lambda i: (not i["area"], i["area"]))                                    # by area, those without one last
    urgent = lambda q: (*(-len(x) for x in holding.get(q["id"], ((), ()))), not q.get("conflict"))                                         # what somebody works on, what holds up the most, and what has two answers
    clashes = lambda i: i["there"] in ("differs", "asked", "answered")
    same = {}                                                                                                          # what has the same topic stands together, also what the filters leave out, because it is settled together
    for i in waiting:
        i["twice"] and same.setdefault((i["topic"], i["kind"] == "question"), []).append(i)
    marked = {id(i) for some in same.values() if any(i["important"] for i in some) for i in some}                       # one star takes all of them along
    starred = lambda i: i["important"] or id(i) in marked
    first = [i for i in sorted(asks, key=urgent) + in_order(waiting) if starred(i)]                                # what a person marked, above all else
    asks_, waiting_ = ([i for i in rows if not starred(i)] for rows in (sorted(asks, key=urgent), waiting))
    once = [i for i in waiting_ if not i["twice"]]
    parts = {"first": ("Important", first), "asked": ("Agents' questions", [i for i in asks_ if not i.get("passing")]), "waiting": ("Imported", in_order(i for i in once if not clashes(i))),
             "clash": ("Clashes", sorted(filter(clashes, once), key=lambda i: i["topic"])), "twice": ("Duplicates", sorted((i for i in waiting_ if i["twice"]), key=lambda i: (not clashes(i), i["topic"] if clashes(i) else "", not i["area"], i["area"]))),
             "passing": ("Probably over", [i for i in asks_ if i.get("passing")]), "closed": ("Closed", d["closed"]), "dropped": ("Dropped imports", in_order(gone))}
    there = [key for key, (_, rows) in parts.items() if rows or key == "asked" and not (asks or waiting)]               # the menu. It goes by what there is without the filters, so that it stays as it is while somebody types
    named, kept = [w for w in words if w in parts], {"waiting", "clash", "twice"}
    part = next((key for key in named[::-1] if key in there), None) or next((key for key in there if kept & {key} and kept & {*named}), there[0])               # if the last imported item of one part is done, on to those of the next
    found = {key: ticked(parts[key][1]) for key in there}
    everything = found[part]
    area, areas = area_in(c.rest, everything), area_counts(everything, "No area")
    some = [i for i in everything if area is None or i.get("area", "") == area]
    groups, rows = {}, []
    for i in some:                                                                                                     # a group is one line of the list, at the first of its items
        key = i.get("twice") and (i["topic"], i["kind"] == "question")
        if not key:
            rows.append(i)
        elif key not in groups:
            groups[key] = {"group": same[key]}
            rows.append(groups[key])
    some = rows

    def passing_ones(rows):
        def row(q):
            return h.li[h.input(type="checkbox", name="ids", value=str(q["id"]), checked=q["passing"] == "step", aria_label=f"Tick {q['topic']}"),
                h.details[h.summary[h.b[q["topic"]], " ", tag("Its issue is closed" if q["passing"] == "issue" else "A step of the work"), [(" ", a) for a in to_github(g, q)], h.span(".excerpt.soft")[q["question"][:200]]], h.p(".text")[q["question"]], soft(made_by(q), ", ", when(q["asked_at"])), belongs_to(g, q["issues"], q)],
                h.div(".acts")[star(project, "question", q), icon_button("check", f"Answer {q['topic']}", {"data-alone": True} | opens("answer", project=project, id=q["id"]))]]
        return [soft("These are about one step of the work, such as whether to fix something before a release, or were asked after their issue was closed. Tick what is over, and drop it. The rest stays."),
            chosen_from(h.ul(".list.proposed", data_ticks=True)[map(row, rows)], button([icon("trash-can"), "Drop"], opens("drop-passing", project=project), ".danger"))]

    def imported_ones(rows, dropped):
        row, bar = proposal_rows(c, project, gone if dropped else waiting, dropped)
        return chosen_from([[area is None and h.h3[name or "No area"], h.ul(".list.proposed", data_ticks=True)[(row(i) for i in group)]] for name, group in by_area(rows).items()], bar)

    def clashing_ones(rows):
        row, bar = proposal_rows(c, project, waiting, False)
        return [soft("They differ from a current entry, or their topic has another open question or was answered already."), chosen_from(h.ul(".list.proposed", data_ticks=True)[(row(i, area is None) for i in rows)], bar)]

    def important_ones(rows):
        row, _ = proposal_rows(c, project, waiting, False)
        some = [i for i in rows if "question" not in i and "group" not in i]
        return [map(asked, (i for i in rows if "question" in i)), same_topic([i for i in rows if "group" in i]), some and h.ul(".list.proposed")[(row(i, area is None, ticks=False) for i in some)]]

    def same_topic(rows):
        return [one_of(project, i["group"], g) for i in rows]

    draws = {"first": important_ones, "asked": lambda rows: map(asked, rows), "waiting": lambda rows: imported_ones(rows, False), "clash": clashing_ones, "twice": same_topic, "passing": passing_ones, "closed": lambda rows: items(map(closed, rows)), "dropped": lambda rows: imported_ones(rows, True)}
    here = lambda key: project_link(project, f"questions{only}&{key}")
    others = [key for key in there if key != part and found[key]]
    empty = ("No open questions." if not parts[part][1] else "Tick a computer to see what came from it." if given["by"] == [""] else "Tick a model to see what came from it." if given["model"] == [""] else
             [f"Nothing here with “{find}”." if find else "Nothing here with what is ticked.", others and [" Found in ", [[at > 0 and ", ", h.a(href=here(key))[f"{parts[key][0]} ({len(found[key])})"]] for at, key in enumerate(others)], "."]])
    list_ = c.get("doubles", project=project) if len(waiting) > 1 else {"made_at": None, "groups": []}
    compares = goes(project_link(project, "doubles")) if list_["made_at"] and list_["groups"] else searches(project)
    filters = [*(pick([(name, special.get(name, name)) for name in names[key]], given[key] or names[key], key, f"No {what} ticked", every=f"All {what}s", glyph=glyph, aria_label=f"{what.capitalize()}s", data_filter=key)
            for key, what, glyph, special in (("by", "computer", "computer", {"*": "Added in the dashboard"}), ("model", "model", "robot", {"*": "Added by a person", "?": "Unknown model"})) if len(names[key]) > 1),
        *([] if p["imported"] else [button([icon("file-import"), "Import from a file"], goes(project_link(project, "settings&import")))])]
    menu = views(project, "questions" + only, part, ((key, parts[key][0], len(found[key])) for key in there), named=True, data_moved=None if part in named else here(part))
    return [purpose("What is still undecided: what agents asked, and what was imported and waits for you.", "Your answer becomes a decision. An imported item becomes an entry or a question when you keep it, and agents don't see it before."),
        sided(h.div(".left")[menu, area_panel(c, [(None, "All", len(everything)), *areas], area, lambda a: {"href": here(part) + ("" if a is None else f"&area={a}")})],
            (len(all_there) > 1 or find) and h.div(".row.panel")[search_field("Find in the questions and imported items", name="find", value=find, data_finds=True)],
            filters and h.div(".row.filters")[filters],
            chosen(project, after),
            part == "twice" and h.div(".row.panel")[h.b[f"{count(len(same), 'topic')} came several times, often in other words, and others may say the same under another topic."], button("Remove the duplicates", compares, ".main")],
            part in ("waiting", "clash") and "twice" not in there and len(waiting) > 1 and h.p[button("Look for duplicates", compares, ".link"), " also among those with different topics."],
            paged_here(c, project, "questions" if part in named else f"questions&{part}", some, draws[part]) if some else nothing(empty))]


def what_waits(c, project, g):
    """{question: (the issues it belongs to that somebody works on, the topics of the decisions that can't be built before it is answered)}, for those that hold up something. Nothing here is guessed: it is what the Decision tree shows under Stuck"""
    every, found = where_decisions_stand(c, project, g)["every"], {}
    after = {}
    for e in every:
        for x in e["waits"]:
            after.setdefault(x, []).append(e["topic"])
    busy = {i["issue"] for i in c.get("work", project=project)["ongoing"] if i["issue"] and i["repo"] == g["repo"]}
    for q in c.get("questions", project=project)["open"]:
        own = [e for e in every if any(x["id"] == q["id"] for x in e["questions"])]
        issues, stopped = {*q["issues"], *(n for e in own for n in e.get("issues", ()))}, []
        look = [e["topic"] for e in own if not (e["on_github"] and all(i["state"] == "closed" for i in e["on_github"]))]          # one whose issues are all closed waits for nothing
        while look:
            if (topic := look.pop()) not in stopped:
                stopped.append(topic)
                look += after.get(topic, ())
        if issues & busy or stopped:
            found[q["id"]] = (sorted(issues & busy), stopped)
    return found


def star(project, of, i):
    """Marks what is important, or takes the mark off"""
    return icon_button("star", f"{i['topic']} is important: take the mark off" if i["important"] else f"Mark {i['topic']} as important", {"aria-pressed": "true" if i["important"] else "false"} | runs("mark-important", project=project, of=of, id=i["id"], important=not i["important"]), ".star")


def area_counts(rows, none):
    """(area, its name, how many) of what is in rows, what has no area first"""
    return [(a, a or none, len(some)) for a, some in sorted(by_area(rows).items())]


def area_in(rest, rows):
    """The area that the address names, or None if it names none that has something"""
    given = next((w[5:] for w in rest.split("&") if w.startswith("area=")), None)
    return given if given in {r.get("area", "") for r in rows} else None


def area_panel(c, areas, now, leads, least=3):
    """The areas, in a panel on the left that can be closed, which the browser remembers. areas: (area, or None for all, its name, how many). leads(area) gives the attributes that lead there. least: how many it takes to show the panel, because All and one more would be the same twice"""
    def one(a, name, n):
        does = leads(a)
        return (h.a(does, current(a == now)) if "href" in does else h.button(does, current(a == now), type="button"))[h.span[name], h.span(".count")[str(n)]]
    here = "All areas" if now is None else next((name for a, name, _ in areas if a == now), "")
    return len(areas) >= least and h.details("#area_panel.areas", data_top="beside", open=not c.browser.get("shut"))[
        h.summary(title="Show or hide the areas")[icon("layer-group"), h.span(".title")["Areas"], h.span(".here")[here], icon("chevron-left")],
        h.nav(aria_label="Areas")[(one(*x) for x in areas)]]


def sideways(row, of, style=""):
    """A row of tabs that scrolls sideways when it doesn't fit, with arrows at its ends"""
    return h.div(".scrolls" + style)[icon_button("chevron-left", f"Earlier {of}", {"data-scroll": "-1"}), row, icon_button("chevron-right", f"More {of}", {"data-scroll": "1"})]


def outcome(project, q):
    """How a question was closed. The answer itself is an entry, so it stands only there."""
    if q.get("dropped"):
        return f"{'Closed' if q['closed_by'] == 'MemorAIse!' else 'Dropped'} by {q['closed_by']}: {q['dropped']}"
    answer = q.get("answer")
    return [f"Answered by {q['closed_by']}. ", answer and button("See the entry", to_entry(project, q["topic"]), ".link"), answer and answer["status"] != "current" and small(" The answer was changed since.")]


# ---------------------------------------------------------------- bringing in what was kept elsewhere

FOUND_KINDS = {"question": "Question"} | KINDS
THERE = {"saved": "This is there already.", "asked": "This topic has another open question. Give this one its own topic.", "answered": "You answered a question on this topic already. If the decision below answers this one too, drop it.", "differs": "If you keep several at once, those that differ go to the Conflicts page, and the current entries stay."}


def import_file(c, project):
    """In the Settings, because it is mostly needed once. Questions leads here until something was imported."""
    return [h.p["Brings in a list you kept yourself, such as open-items.md or TODO.md. Its items wait on the Questions page, and what you keep becomes a question, or an entry in Agent Memory. Markdown, plain text and CSV work."],
        h.form(".panel", runs("read-file", project=project) | goes(project_link(project, "questions&waiting")))[
            h.label["File", h.input(type="file", data_reads=True, accept=".md,.markdown,.txt,.csv,.tsv,.org,.rst,text/*")], h.input(type="hidden", name="file"),
            h.label["Or paste the text", h.textarea(name="text", required=True, rows="6")], foot(h.button(".main")["Read it"])],
        (files := c.get("imported-files", project=project)["files"]) and [h.p["Imported before. A file can come again at any time, and what was imported once never comes in twice."], items(
            line(f["file"], ["Imported ", when(f["at"], "day")], soft(f"{count(f['waiting'], 'item')} from it still {'waits' if f['waiting'] == 1 else 'wait'} on the Questions page." if f["waiting"] else
                "Nothing from it waits any more. Import it once more: if nothing new comes, you can delete the file, so that no agent goes on reading old items there. MemorAIse! never deletes it.")) for f in files)]]


def connected(p):
    return [k for k in p["computers"] if k["last_used"] and not k["disconnected"]]


def may_import(p):
    """Each agent sends what it knows once from each computer. The button goes when all have done it, and the Settings keep it."""
    return not connected(p) or any(not k["imports"] or any(not i["at"] for i in k["imports"]) for k in connected(p))


def memories_of(k):
    """Which agents of a computer sent what they knew already, and which didn't"""
    done, left = [i for i in k["imports"] if i["at"]], ", ".join(i["name"] for i in k["imports"] if not i["at"])
    return [done and ["Memories imported from ", *([n > 0 and ", ", i["name"], " on ", when(i["at"], "day")] for n, i in enumerate(done)), "."], left and f"{' Not' if done else 'Memories not imported'} yet from {left}."]


def ask_agent(c, project):
    return window("Import from an agent", from_agent(c, c.get("open", project=project)), foot(button("Close", CLOSES)), name=project)


def from_agent(c, p):
    """The server can't reach into an agent, so the person gives the agent a command, and what it sends appears here."""
    return [h.p["Brings in what an agent remembers of this project: decisions, notes, mistakes and open questions, from its own memory and its instruction files. They wait on the Questions page, and what you keep becomes an entry in Agent Memory, or a question."],
        path(("Open the agent in the project's folder", [h.p["Each agent does this once on each computer, because each has a memory of its own."],
                connected(p) and h.ul[(h.li[k["name"], ": ", memories_of(k) if k["imports"] else "No agent has done it yet."] for k in connected(p))]]),
            ("Give it this command", [to_copy("/import-memories"), soft("If the agent doesn't know it, run the connect command in that folder once more.")]),
            ("Choose what to keep", proposals(c, p["project"])))]


def proposals(c, project, **_):
    """Looks again every few seconds while the window is open, also for the page behind it"""
    p = c.get("open", project=project)
    n = sum(a["n"] for a in p["proposals"])
    return [h.div("#proposals", aria_live="polite", data_soon=True, data_soon_with=json.dumps({"project": project}))[
        h.p[f"{count(n, 'proposal')} arrived. ", button("Choose", goes(project_link(project, "questions&waiting")), ".main")] if n else soft("Nothing has arrived yet. What the agent sends appears here, and on the Questions page.")]]


def all_areas(c, project):
    """What every dropdown offers to put something in: also the areas that only open questions, imported items or conflicts have so far"""
    return c.get("entries", project=project)["all_areas"]


def topic_list(c, project, name, value, first=()):
    """What every dropdown offers to put something under: all topics of the project, also those that only open questions or imported items have so far, and a new one. Those in first stand above the others.
    Beside each stands what it holds already, as what comes there is compared with that."""
    asked = {q["topic"]: "open question" for q in c.get("questions", project=project)["open"]}
    there = dict.fromkeys((i["topic"] for i in c.get("proposals", project=project)["items"])) | asked | {e["topic"]: "has a current entry" for e in c.get("entries", project=project)["entries"]}
    return name_list(name, "a topic", dict.fromkeys([*first, *sorted(there)]), value, notes={k: v for k, v in there.items() if v})


REPLACED = "Replaced the current entry. The version before is in its history."


def edits_here(project, i, **more):
    """A button that opens an imported item for editing in its own place in the list"""
    return {"data-inline": "edit-proposal", "data-with": json.dumps({"project": project, "id": i["id"]} | more)}


def beside_current(project, i):
    """An imported item beside the current entry on its topic, with the words marked that only one of them has, and what settles it at once"""
    e = i["now"]
    return [h.div(".two.versus")[
        h.div[h.div(".row")[h.b["Current entry"], tag(KINDS.get(e["kind"], e["kind"]))], written("p", h.p(".text")[compared(e["content"], [i["content"]])], e.get("reason"), signed(e)),
            h.div(".row")[button("Keep the current entry", {"data-alone": True} | runs("choose", project=project, do="drop", id=i["id"], reason=f"The current entry on {i['topic']} stays"))]],
        h.div[h.div(".row")[h.b["Imported"], tag(FOUND_KINDS[i["kind"]])], written("p", h.p(".text")[compared(i["content"], [e["content"]])], i["reason"], found_in(i["found"], when(i["created_at"], "day"))),
            h.div(".row")[button("Replace it with this one", {"data-alone": True} | runs("choose", project=project, do="keep", id=i["id"], replaces=e["id"])), button("Edit it first", {"data-alone": True} | edits_here(project, i, replaces=[str(e["id"])]), ".link")]]],
        soft("Marked: words that the other one doesn't have. The one that is replaced stays in the history. ", button("Open the current entry", {"data-alone": True} | to_entry(project, i["topic"]), ".link"))]


def proposal_rows(c, project, found, dropped):
    """What draws an imported item in one short line, and the buttons for all that are ticked"""
    does = lambda do, **which: runs("choose", project=project, do=do, **which)

    def row(i, show_area=False, ticks=True):
        note = {"differs": "Differs from the current entry", "asked": "Topic has another question", "answered": "Topic was answered", "saved": "There already"}.get(i["there"])
        return h.li[ticks and h.input(type="checkbox", name="ids", value=str(i["id"]), aria_label=f"Tick {i['topic']}"),
            h.details[h.summary[h.b[i["topic"]], " ", tag(FOUND_KINDS[i["kind"]]), note and [" ", tag(note, i["there"] != "saved")], show_area and i["area"] and [" ", small(i["area"])], i.get("open_issues") and [(" ", a) for a in to_github(c.get("github", project=project), i)], h.span(".excerpt.soft")[" ".join(i["content"].split())[:200]], i.get("now") and h.span(".excerpt.soft")[h.b["Current entry: "], " ".join(i["now"]["content"].split())[:200]], i.get("answer") and h.span(".excerpt.soft")[h.b["Current decision: "], " ".join(i["answer"]["content"].split())[:200]]],
                beside_current(project, i) if i.get("now") else h.p(".text")[i["content"]], i["reason"] and not i.get("now") and soft("Why: ", i["reason"]), i["dropped"] and soft("Dropped because: ", i["dropped"]),
                soft(f"Area: {i['area'] or 'none'}. ", not i.get("now") and [found_in(i["found"], when(i["created_at"])), "."], i["decided_on"] and [" ", dated(i["kind"], i["decided_on"]), "."]), i["there"] and soft(THERE[i["there"]]), i.get("answer") and version(i["answer"]["content"], above="Current decision on this topic")],
            h.div(".acts")[icon_button("rotate-left", f"Bring back {i['topic']}", does("back", id=i["id"])) if dropped else [
                star(project, "proposal", i), not i.get("now") and icon_button("check", f"Keep {i['topic']}", does("keep", id=i["id"])), icon_button("pen", f"Edit {i['topic']}", edits_here(project, i)),
                icon_button("trash-can", f"Drop {i['topic']}", {"data-alone": True} | opens("drop-imported", project=project, ids=[i["id"]], topic=i["topic"]), ".danger")]]]

    return row, button([icon("rotate-left"), "Bring back"], does("back")) if dropped else [
        button([icon("check"), "Keep"], does("keep"), ".main"), button([icon("trash-can"), "Drop"], opens("drop-imported", project=project), ".danger"),
        button([icon("star"), "Important"], runs("mark-important", project=project, of="proposal", important=True)),
        h.div(".row.moving")[h.span["Move to"], name_list("area", "an area", all_areas(c, project), ALL, "No area"), button("Move", does("area"))]]


def chosen(project, after):
    """What was just done with imported items"""
    a, sent = after.get("answer"), after.get("sent")
    if after.get("told"):
        return after["told"]
    if after.get("action") == "read-file":
        return h.p(role="status")[f"Found {count(a['waiting'], 'item')}.", a["dropped"] > 0 and f" {count(a['dropped'], 'more', 'more')} {'is' if a['dropped'] == 1 else 'are'} ticked off or not clearly open: see ", a["dropped"] > 0 and [h.a(href=project_link(project, "questions&dropped"))["Dropped imports"], "."],
            a["known"] > 0 and f" {count(a['known'], 'item')} {'was' if a['known'] == 1 else 'were'} there already.", a["more"] > 0 and f" {a['more']} didn't fit. Import the file once more for the rest.", a["finished"] and " Everything in it is here, and nothing from it waits for you any more. You can delete the file, so that no agent goes on reading old items there."]
    if after.get("action") == "mark-important":                       # one click on a star is undone by another
        return "ids" in sent and h.p(role="status")[f"Marked {count(len(sent['ids']), 'item')} as important. ", a["changed"] and button("Undo", runs("mark-important", project=project, of=sent["of"], ids=a["changed"], important=False), ".link")]
    if after.get("action") == "settle-doubles" and a.get("kept"):
        k = a["kept"]
        return h.p(role="status")[h.b[a["topic"]], " is an open question now. " if k["questions"] else " has this text as its current entry now. " if k["entries"] else [" changed in the meantime: ", h.a(href=project_link(project, "conflicts"))["choose on Conflicts"], ". "] if k["conflicts"] else " was there already. ",
            "The other text is" if len(a["gone"]) == 1 else f"The other {len(a['gone'])} texts are", " under ", h.a(href=project_link(project, "questions&dropped"))["Dropped imports"], "."]
    if after.get("action") == "settle-doubles":
        return h.p(role="status")[f"Undone. {count(a['back'], 'item')} {'is' if a['back'] == 1 else 'are'} back as before." if "back" in a else [f"Removed {count(len(a['gone']) - len(a['made']), 'duplicate')}. ", a["stay"] > 0 and f"{count(a['stay'], 'topic')} {'has' if a['stay'] == 1 else 'have'} one text now, and {'waits' if a['stay'] == 1 else 'wait'} for you to keep or drop. ", a.get("differ", 0) > 0 and [f"{a['differ']} of them {'is' if a['differ'] == 1 else 'are'} on a topic that holds something else already: see ", h.a(href=project_link(project, "questions&clash"))["Clashes"], ". "], button("Undo", runs("settle-doubles", project=project, undo=a), ".link")]]
    if after.get("action") == "own-topics":
        return brought_in(project, a)
    if after.get("action") == "edit-proposal" and sent.get("replaces") and a.get("entries"):
        return h.p(role="status")[REPLACED]
    if after.get("action") == "edit-proposal":
        return brought_in(project, a, sent.get("drop")) if sent["keep"] else h.p(role="status")["Saved. It waits in the list until you keep it."]
    if after.get("action") != "choose":
        return None
    if sent["do"] == "keep" and sent.get("replaces") and a["entries"]:
        return h.p(role="status")[REPLACED]
    if sent["do"] == "keep":
        return brought_in(project, a, sent.get("drop"))
    if sent["do"] == "area":
        return h.p(role="status")[were_moved(a["count"], len(sent["ids"]), a["area"], "item")]
    ids = [sent["id"]] if sent.get("id") else sent["ids"]
    return h.p(role="status")[f"{'Dropped' if sent['do'] == 'drop' else 'Brought back'} {a['count']}. ", sent["do"] == "drop" and button("Undo", runs("choose", project=project, do="back", ids=ids), ".link")]


def why_twice(group):
    """Where the texts on one topic came from, which says why there are several"""
    files, whos, by = {i["in_file"].lower() for i in group}, {i["author"] for i in group}, {}
    if any(by_person(i["author"]) for i in group):
        return "They came from: " + ", ".join(dict.fromkeys(i["in_file"] or i["author"] for i in group)) + "."
    for i in group:
        by.setdefault(i["agent"] or "an agent", {})[i["computer"]] = True
    who = " and ".join(f"{agent} on {' and '.join(on)}" for agent, on in by.items())
    if len(files) == 1 and files != {""}:
        return f"Same file, {group[0]['in_file']}, read {'more than once ' if len(whos) == 1 else ''}by {who}."
    return f"Sent more than once by {who}." if len(whos) == 1 else f"Different agents on the same computer: {who}." if len({i["computer"] for i in group}) == 1 else f"The same agent on different computers: {who}." if len(by) == 1 else f"Different agents on different computers: {who}."


def searches(project):
    """Looks for duplicates, which only happens when somebody asks for it, and shows the list"""
    return runs("search-doubles", project=project) | goes(project_link(project, "doubles")) | {"data-waits": "Comparing the texts. The first time, this can take up to a minute."}


def same_ones(c, project, ids=(), **_):
    """Which of these imported items say the same as another one or as a current entry, as far as the last search for duplicates found it, each group with the way to settle it"""
    topics, d = {i["id"]: i["topic"] for i in c.get("proposals", project=project)["items"]}, c.get("doubles", project=project)

    def one(g):
        names = [h.b[x] for x in dict.fromkeys(topics[n] for n in g["ids"])]
        several = [(n > 0 and (" and " if n == len(names) - 1 else ", "), x) for n, x in enumerate(names)]
        says = [several, " ", "says" if len(names) == 1 else "say", " what the current entry on ", h.b[g["entry"]["topic"]], " says already."] if g["entry"] else [several, " came several times."] if len(names) == 1 else [several, " say nearly the same." if g["sure"] else " are about the same thing."]
        return h.div(".row.panel.same")[h.span[says], button("Compare them", goes(project_link(project, f"doubles&{'-'.join(map(str, g['ids']))}")))]
    return h.div("#same_ones", aria_live="polite")[map(one, (g for g in d["groups"] if not g["changed"] and {*g["ids"]} & {*ids})), not d["made_at"] and len(topics) > 1 and h.p[button("Look for duplicates", searches(project), ".link"), " among the imported items."]]


def doubles_tab(c, p, after):
    """The items that say the same, under one topic or several, with the one text that takes their place. The list is what the last search found, and nothing in it changes until somebody settles a group or searches again."""
    project, d = p["project"], c.get("doubles", project=p["project"])
    waiting = {i["id"]: i for i in c.get("proposals", project=project)["items"]}
    groups, key_of = d["groups"], lambda g: "-".join(map(str, g["ids"]))
    only = [g for g in groups if key_of(g) in c.rest.split("&")]                   # from the Decision tree, which asks about one group
    groups = only or groups
    told = chosen(project, after)
    made = h.div(".row.panel.between")[h.span[h.b["List made "], when(d["made_at"]), ". ", "It stays as it is until you look again. " if groups else "", d["since"] > 0 and f"{count(d['since'], 'imported item')} came or changed since then and {'is' if d['since'] == 1 else 'are'} not compared yet."],
        button([icon("magnifying-glass"), "Look again"], searches(project) | {"data-leaves": True})] if d["made_at"] else h.div(".row.panel.between")[h.span["Nobody has looked for duplicates in this project yet."], len(waiting) > 1 and button("Look for duplicates", searches(project), ".main")]
    if not groups:
        return [told, made, d["made_at"] and nothing(["There are no duplicates. " if d["compared"] else "No texts are equal, and no search model compared them by meaning. ", h.a(href=project_link(project, "questions&waiting"))["Back to Questions"], "."])]

    def marked(text, some):
        """The text, with these sentences of it marked"""
        found = [x for x in some if x in text]
        return [h.mark[x] if x in found else x for x in re.split("(" + "|".join(map(re.escape, sorted(found, key=len, reverse=True))) + ")", text)] if found else text

    fates = [h.span(".tag.stay")["Stays"], h.span(".tag.goes")["Will be removed"]]           # style.css shows the one that fits

    def one(g):
        items, key, entry = [waiting[n] for n in g["ids"]], key_of(g), g["entry"]
        several = len(g["topics"]) > 1 or entry and entry["topic"] != g["topics"][0]
        if g["changed"]:
            return h.section(".panel")[h.div(".row")[h.b[", ".join(g["topics"])], tag("Changed since", alert=True)], h.p(".note")["One of these was changed, kept or dropped after the search, or the current entry was. So what was suggested may no longer fit, and it can't be settled here. Look again to compare them as they are now."],
                h.div(".two.versus")[(h.div[several and h.div[h.b[i["topic"]]], h.p(".text")[i["content"]]] for i in items)]]
        ids, asks, all_ = [i["id"] for i in items], items[0]["kind"] == "question", "both" if len(items) == 2 else f"all {len(items)}"
        own = [x.rstrip(".") for x in g["added"]] + [x[:1].lower() + x[1:].rstrip(".") for x in g["added"]] + [x for pair in g["doubts"] for x in pair]
        longest = max(items, key=lambda i: len(i["content"]))
        says = ("The current entry says this already." if entry else "These may contradict each other in what is marked. Leave only what counts in the text below." if g["doubts"]
            else "The text that stays. What is marked was only in the shorter one, so it was added." if g["added"] else "The text that stays")
        return h.section(".panel")[h.div(".row")[check(h.b[", ".join(g["topics"])], name="ids", value=key, checked=g["sure"] or bool(only)), several and tag("Different topics"), tag("May contradict", alert=True) if g["doubts"] else None], len(items) > 1 and soft(why_twice(items)),
            entry and several and h.input(type="hidden", name=f"entry-{key}", value=entry["topic"]),
            h.div(".two.versus", data_stays=None if entry else f"text-{key}")[entry and h.div(".on")[h.div(".row.tight")[h.b["Current entry", several and [" on ", entry["topic"]]], fates], h.p(".text")[entry["content"]]],
                (h.div({"class": {"on": not entry and i is longest}})[h.div(".row.tight")[several and h.b[i["topic"]], fates], h.p(".text")[marked(i["content"], own if i is not longest or g["doubts"] else [])], soft(found_in(i["found"], when(i["created_at"], "day"))),
                    not entry and button("Use only this one", {"data-set": json.dumps({f"text-{key}": i["content"]} | {f"topic-{key}": i["topic"]})}, ".link")] for i in items)],
            not entry and h.div(".fields")[titled("Topic for the text that stays", topic_list(c, project, f"topic-{key}", g["topics"][0], g["topics"]))],
            h.p(".note")[says] if entry else with_rewrite(c, project, h.label[says, h.textarea(name=f"text-{key}", rows=str(min(12, 2 + g["text"].count("\n") + len(g["text"]) // 90)), maxlength=8000)[g["text"]]], f"text-{key}"),
            h.div(".line", role="group", aria_label=f"What happens to {', '.join(g['topics'])}")[actions(g, ids, key, entry, asks, all_)]]

    def actions(g, ids, key, entry, asks, all_):
        """What can be done with one group. What was written in the others stays."""
        then = goes(project_link(project, "tree&next")) if only else {}
        does = lambda glyph, word, run, style="", what=None: h.button(".low" + style, run, type="button", title=what)[icon(glyph), word]
        settle = lambda **v: runs("settle-doubles", project=project, only=key, **v) | then
        apart = does("right-left", f"Keep {all_}" if not entry else "Keep both", {"data-alone": True} | opens("own-topics", project=project, ids=ids, beside=entry and entry["topic"]), what="Each under its own topic")
        if not entry:
            return [does("check", "Keep this question" if asks else "Keep this text", settle(keep=True) | {"data-taken": "replace-with-double"}, ".main", what="It becomes an open question, and the others are removed" if asks else "It becomes the current entry on its topic, and the others are removed"),
                does("download", "Save for later", settle(), what="It waits under Imported, and the others are removed"), apart]
        return [does("check", "Keep the current entry", settle(), ".main", what="The imported text is removed"),
            len(ids) == 1 and does("rotate-left", "Replace it with the imported text", {"data-alone": True} | runs("edit-proposal", project=project, id=ids[0], topic=entry["topic"], kind=waiting[ids[0]]["kind"], content=waiting[ids[0]]["content"], keep=True, replaces=[entry["id"]]) | then, what="The version now stays in the history"),
            does("pen", "Edit the current entry", {"data-alone": True} | opens("edit-beside", project=project, topic=entry["topic"], ids=ids)), apart]
    doubts, unsure, changed = (sum(x) for x in zip(*((bool(g["doubts"]) and g["sure"], not g["sure"], g["changed"]) for g in groups)))
    several = len(groups) > c.size
    here = project_link(project, "&".join(["doubles", *(w for w in c.rest.split("&") if w and not only)]))

    def page(some):
        """One page of the list. The button settles only what is ticked on it, and says so if there are more pages."""
        return h.div({"data-values": True, "data-choices": True, "data-drafts": project})[h.div(".row.panel.stays.foot")[check("Select all on this page" if several else "Select all", data_all=True), h.span(".soft", data_count=True), button([icon("trash-can"), "Remove selected duplicates"], runs("settle-doubles", project=project) | goes(project_link(project, "tree&next") if only else here), ".danger"), only and h.a(href=project_link(project, "tree&next"))["Back to the Decision tree"], told],
            h.div(data_ticks=True)[map(one, some)]]
    return [not only and made, not d["compared"] and warn("No search model compared them, so only equal texts were recognised, and all others were put together. See ", h.a(href=project_link(project, "settings&models"))["Local models"], "."),
        h.p[h.b[f"{count(len(groups), 'group')} of imported items that say the same, or that a current entry says already. "], "One text of each stays, and you can change it below. The others go to Dropped imports, where you can bring them back. Settle each with its own buttons, or several at once: tick them and choose Remove selected duplicates.",
            several and " That settles only what is ticked on the page that you see.", doubts > 0 and f" {count(doubts, 'group')} may contain a contradiction, and {'comes' if doubts == 1 else 'come'} first.",
            unsure > 0 and not only and f" {'The last one is' if unsure == 1 else f'The last {unsure} are'} not ticked, because the texts are only about the same thing.", changed > 0 and f" {count(changed, 'group')} changed after the search."],
        page(groups) if only else paged_here(c, project, "doubles", groups, page)]


def one_of(project, group, g):
    """Imported items with the same topic, beside each other, and what settles them at once"""
    topic, ids, both = group[0]["topic"], [i["id"] for i in group], "both" if len(group) == 2 else f"all {len(group)}"
    there = next((i["there"] for i in group if i["there"] in ("differs", "asked")), None)
    e = next((i["now"] for i in group if i.get("now")), None)
    texts = [x["content"] for x in [*group, *([e] if e else [])]]
    text = lambda x: h.p(".text")[only_here(x["content"], [t for t in texts if t != x["content"]])]
    return h.section(".panel")[h.div(".row")[h.b[topic], (tag(k) for k in dict.fromkeys(FOUND_KINDS[i["kind"]] for i in group))], soft(why_twice(group), len(set(texts)) > 1 and " Marked: words that no other text here has."), there and soft({
            "differs": "This topic has a current entry that says something else. It stays, and what you keep goes to the Conflicts page, where you choose.", "asked": "This topic has another open question. Edit one and give it its own topic, or drop them."}[there]),
        h.div(".two.versus")[e and h.div[h.b["Current entry"], written("p", text(e), e.get("reason"), signed(e))],
            (h.div[written("p", text(i), i["reason"], [found_in(i["found"], when(i["created_at"])), i["decided_on"] and [". ", dated(i["kind"], i["decided_on"])]]),
            h.div(".row")[button("Keep this one", runs("choose", project=project, do="keep", id=i["id"], drop=[n for n in ids if n != i["id"]])), icon_button("pen", f"Edit {topic}", edits_here(project, i)), star(project, "proposal", i), to_github(g, i)]] for i in group)],
        h.div(".row")[button(f"Keep {both}", opens("own-topics", project=project, ids=ids)), button("Merge into one", opens("merge-proposals", project=project, ids=ids)), button(f"Drop {both}", opens("drop-imported", project=project, ids=ids, topic=topic), ".danger")]]


def waiting_ones(c, project, ids):
    found = [i for i in c.get("proposals", project=project)["items"] if i["id"] in ids]
    if len(found) < len(ids):
        raise c.problems("Somebody chose from these in the meantime. Reload the page.")
    return found


def own_topics(c, project, ids, beside=None, **_):
    """beside: the topic of the current entry that stays as it is"""
    some, names = waiting_ones(c, project, ids), [beside]
    for i in some:
        names.append(next(x for n in range(1, 99) if (x := i["topic"] if n == 1 else f"{i['topic']}-{n}") not in names))
    return ask("Keep them under their own topics" if len(some) > 1 else "Keep it under its own topic", "Keep", runs("own-topics", project=project),
        [[h.input(type="hidden", name="ids", value=str(i["id"]), data_list=True), field("Topic", "topics", value=names[n + 1], maxlength=100, data_list=True), h.p(".text")[i["content"]]] for n, i in enumerate(some)],
        text="A topic holds one entry, so give each a name that says what it is about.")


def edit_beside(c, project, topic, ids):
    """The current entry, to change it with what an imported text says. What is saved takes its place, and the imported one is settled with that."""
    some, now = waiting_ones(c, project, ids), next((e for e in c.get("entries", project=project)["entries"] if e["topic"] == topic), None)
    if not now:
        raise c.problems("The current entry was retired in the meantime. Reload the page.")
    return ask("Edit the current entry", "Save changes", runs("edit-proposal", project=project, id=ids[0], drop=ids[1:], topic=topic, kind=now["kind"], area=now.get("area", ""), keep=True, replaces=[now["id"]]),
        with_rewrite(c, project, text_field("Text", "content", now["content"])), reason_field(now.get("reason", "")), [version(i["content"], i["reason"], above="The imported text:") for i in some],
        name=topic, text="Your text becomes the current entry, and the old one stays in the history. The imported text is removed.")


def replace_with_double(c, project, only, **d):
    """Somebody wants to keep one text of a group of duplicates, but its topic has a current entry that says something else"""
    topic = d.get(f"topic-{only}") or d["topic"]
    now = next((e for e in c.get("entries", project=project)["entries"] if e["topic"] == topic), None)
    if not now:
        raise c.problems("The current entry was retired in the meantime. Try again.")
    text = d[f"text-{only}"]
    return ask("Replace the current entry?", "Replace it", runs("settle-doubles", project=project, only=only, keep=True, replaces=[now["id"]], **{f"text-{only}": text, f"topic-{only}": topic}),
        h.div(".two.versus")[h.div[h.b["Current entry"], written("p", h.p(".text")[compared(now["content"], [text])], now.get("reason"), signed(now))], h.div(".on")[h.b["Your text"], h.p(".text")[compared(text, [now["content"]])]]],
        name=topic, text="This topic has a current entry already, and a topic holds only one. It stays in the history. To keep both, cancel and choose another topic.")


def merge_proposals(c, project, ids):
    some = waiting_ones(c, project, ids)
    areas = [i["area"] for i in some if i["area"]]
    asks = some[0]["kind"] == "question"
    return ask("Merge into one", "Save and keep", runs("edit-proposal", project=project, id=some[0]["id"], keep=True, drop=[i["id"] for i in some[1:]], waiting=True, **({"kind": "question"} if asks else {})) | {"data-part": "suggested_text", "data-on": "use"},
        [h.input(type="hidden", name="ids", value=str(i["id"]), data_list=True) for i in some],
        h.div(".pair.fields")[titled("Topic", topic_list(c, project, "topic", some[0]["topic"], [some[0]["topic"]])), titled("Area", name_list("area", "an area", all_areas(c, project), areas[0] if areas else "", "No area"))],
        not asks and h.label["Kind", choice(KINDS.items(), some[0]["kind"], name="kind")],
        suggested_text(c, project, ids, waiting=True, now=True, content="\n".join(i["content"] for i in some), reason=one_reason([i["reason"] for i in some])),
        text="Your text is kept, and the others go to Dropped imports.")


def with_rewrite(c, project, field, name="content"):
    """A field called name, and below it a button for a clearer one from the text model, if that is installed"""
    return h.div({"data-part": "rewritten", "data-on": "-", "data-with": json.dumps({"project": project, "field": name})})[field, rewritten(c, project, name)]


def rewritten(c, project, field="content", rewrite=False, **values):
    """The suggested text in a frame. It only goes into the field above if the person takes it."""
    model = c.get("drafting", project=project)
    if not model.get("ready"):
        return h.div(f"#rewritten-{field}.rewritten")
    mine = values.get(field, "").strip()
    new = rewrite and c.get("rewrite-text", project=project, text=mine)
    same = new and " ".join(new["text"].split()) == " ".join(mine.replace("\u2019", "'").split())
    fill = lambda text: {"data-fill": text, "data-field": field}
    return h.div(f"#rewritten-{field}.rewritten", aria_live="polite")[h.div(".row")[button([icon("wand-magic-sparkles"), "Rewrite clearly"], {"data-field": field, "data-rewrite": f"{model['name']} is writing. If it has to start first, this takes a little longer."}), new and not same and button("Back to my text", fill(mine) | {"hidden": True}, ".link"), h.span(".soft", role="status")[same and f"{model['name']} would leave it as it is."]],
        new and not same and [h.div(".suggested-text")[h.div(".soft")[h.b["Suggested text"], " ", tag("By " + model["name"])], h.p(".text")[closely(new["text"], mine, None)],
            other_meaning(mine, new["text"], each=True),
            kept_facts(mine, new["text"], "text"), h.div(".row")[button("Use this text", fill(new["text"])), button("Keep my text", {"data-dismiss": True})]],
            version(h.p(".text")[closely(mine, new["text"], None)], above="Your text, with what is missing or changed marked")]]


def edit_proposal(c, project, id, replaces=()):
    """An imported item as a form, in its place in the list"""
    items = c.get("proposals", project=project)["items"]
    i = next((i for i in items if i["id"] == id), None)
    if not i:
        raise c.problems("Somebody chose from these in the meantime. Reload the page.")
    return h.div(".opened")[h.form(runs("edit-proposal", project=project, id=id, keep=True) | {"data-part": "proposed_on", "data-on": "topic kind", "data-keeps": True}, aria_label=f"Edit {i['topic']}")[
        h.div(".pair.fields")[
            titled("Topic", topic_list(c, project, "topic", i["topic"])),
            titled("Area", name_list("area", "an area", all_areas(c, project), i["area"], "No area"))],
        h.label["Kind", choice(FOUND_KINDS.items(), i["kind"], name="kind")],
        proposed_on(c, project, i["topic"], i["kind"], replaces),
        i["kind"] == "question" and text_field("Text", "content", i["content"]) or with_rewrite(c, project, text_field("Text", "content", i["content"])),
        (twins := [x["id"] for x in items if x["topic"] == i["topic"]])[1:] and h.div(".row")[small(f"{count(len(twins) - 1, 'other item')} {'has' if len(twins) == 2 else 'have'} the same topic."), button("Merge into one", opens("merge-proposals", project=project, ids=twins), ".link")],
        h.div(".row.foot.line")[h.button(".main.low")[icon("check"), "Save and keep"], h.button(".low", {"data-with": json.dumps({"keep": False})}, title="It stays in the list")["Save for later"], h.button(".low", {"data-shuts": True}, type="button")["Cancel"]]]]


def proposed_on(c, project, topic="", kind="", replaces=(), **_):
    """What the chosen topic holds already. Keeping a proposal replaces it only with a tick."""
    now = next((e for e in c.get("entries", project=project)["entries"] if e["topic"] == topic), None)
    return h.div("#proposed_on", aria_live="polite")[now and version(now["content"], now.get("reason"), signed(now), above=f"This topic has a current {KINDS[now['kind']].lower()}. " + (
        "The question is asked beside it, and the answer replaces it." if kind == "question" else "Without the tick below it stays when you keep this one, and if the two differ, you choose on the Conflicts page.")),
        now and kind != "question" and check("Replace it with this one", name="replaces", value=str(now["id"]), checked=str(now["id"]) in replaces)]


def brought_in(project, d, dropped=()):
    """What was just kept, and what stays because of it: those that still need a choice, and those that were dropped for it"""
    saved = [count(d[k], one, many) for k, one, many in (("questions", "open question", None), ("entries", "entry", "entries")) if d[k]]
    return h.p(role="status")[f"Saved {' and '.join(saved)}." if saved else "Nothing new was saved.", d["known"] > 0 and f" {count(d['known'], 'item')} {'was' if d['known'] == 1 else 'were'} there already.",
        d["conflicts"] > 0 and [f" {d['conflicts']} {'differs' if d['conflicts'] == 1 else 'differ'} from a current entry: ", h.a(href=project_link(project, "conflicts"))["choose on Conflicts"], "."],
        d.get("left", 0) > 0 and f" {count(d['left'], 'item')} still {'waits' if d['left'] == 1 else 'wait'}, because {'its topic is' if d['left'] == 1 else 'their topics are'} taken by another one: choose below.",
        dropped and [f" {'The other text is' if len(dropped) == 1 else f'The other {len(dropped)} texts are'} under ", h.a(href=project_link(project, "questions&dropped"))["Dropped imports"], "."]]


def about_what(project, q):
    """For a question that points at something only its session knew, such as "that list": a way to get it back with its context"""
    return h.div(".held")[h.p["This question doesn't say what it is about. ", "An agent was asked to look it up. Until it has, the question stays as it is." if q["unclear"] else "An agent can look it up in the code and the issues, and ask it again."],
        not q["unclear"] and h.div(".row")[button([icon("reply"), "Ask an agent to explain it"], runs("explain-question", project=project, id=q["id"]))], not q["unclear"] and soft("The next agent that starts in this project or gets a message does it with its answer.")]


def around_it(q):
    return q.get("said") and h.details[h.summary["What the agent wrote with it"], h.p(".text")[q["said"]]]


def answer(c, project, id):
    d = c.get("questions", project=project)
    q = next((q for q in d["open"] + d["closed"] if str(q["id"]) == str(id)), None)
    if not q:
        raise c.problems("This question doesn't exist.")
    if q.get("closed_at"):
        return window("Closed question", h.p(".text")[q["question"]], h.p[outcome(project, q)], soft("Closed ", when(q["closed_at"]), ". ", signed(q) if q.get("imported") else ["Asked by ", q["author"], ", ", when(q["created_at"])], "."), q.get("dropped") and h.div(".row")[button("Open again", runs("open-again", project=project, id=q["id"]))], q.get("dropped", "").endswith("closed on GitHub") and small("It gets a star then, so that it stays open although its issue is closed."), name=q["topic"])
    now = q.get("current")
    question, choices, after = options(q["question"])
    question = question[:1].upper() + question[1:] if choices else question
    area = q["area"] or next((i["area"] for i in [*c.get("proposals", project=project)["items"], *c.get("entries", project=project, retired=True)["entries"][::-1]] if i["topic"] == q["topic"] and i.get("area")), "") if not now else ""
    lost, short = q["no_context"], any(too_short(text) for _, text, _ in choices)
    model = short and not lost and c.get("drafting", project=project)
    def chosen(mark, text):
        fill = {"data-fill": text if text[-1:] in ".!" else text + ".", "data-field": "answer"}
        return fill | {"data-draft": f"{model['name']} is writing the decision. If it has to start first, this takes a little longer.", "data-with": json.dumps({"project": project, "id": q["id"], "option": mark})} if model and model.get("ready") and too_short(text) else fill
    return ask("Answer this question", "Save the decision", runs("answer", {
            "conflict": "Somebody answered or changed this in the meantime. Yours is not lost: both are on the Conflicts page, where you choose one.",
            "closed": "Somebody closed this question in the meantime, so nothing was saved. Close this window and reload the page."}, project=project, id=q["id"], replaces=now and now["id"]),
        not now and titled("Area", name_list("area", "an area", all_areas(c, project), area, "No area"), small("Where the decision goes.")),
        with_rewrite(c, project, text_field("Decision", "answer", about=["Exactly this text is saved in Agent Memory, as the decision on ", h.b[q["topic"]], ". Agents at work usually hear it within a minute, the others at your next message."]), "answer"), name=q["topic"],
        text=[lost and about_what(project, q), h.p(".text")[question], choices and [h.ul[(h.li[f"({mark}) {text}", best and [" ", tag("Recommended")]] for mark, text, best in choices)] if lost else h.div(".options")[(button([f"({mark}) {text}", best and [" ", tag("Recommended")]], chosen(mark, text)) for mark, text, best in choices)],
                                                    after and soft(after), not lost and soft("Choose one to fill in the decision below. " + ("Then add what it is about, because agents never see the question." if short and not (model and model.get("ready")) else "You can still change it."), h.span(data_drafting=True, role="status"))],
              lost and soft("If you know what it was about, write the decision in your own words."), around_it(q), now and version(now["content"], above="This topic has a current decision. Your answer replaces it, and it stays in the history.")])


def drop_question(c, project, id, topic):
    return ask("Drop this question?", "Drop question", runs("drop-question", project=project, id=id) | WITH_REASON, dropped_because(c, project, needed=True), name=topic, danger=True,
        text="For a question that no longer matters. Agents stop seeing it.")


def drop_passing(c, project, ids=(), **_):
    if not ids:
        raise c.problems("Tick at least one first.")
    n = "this question" if len(ids) == 1 else f"these {len(ids)} questions"
    return ask(f"Drop {n}?", "Drop" if len(ids) == 1 else f"Drop {len(ids)} questions", runs("drop-passing", project=project, ids=ids), danger=True, text="Agents stop seeing them, and no decision is saved. They stay under Closed, where you can open each one again.")


def drop_imported(c, project, ids=(), topic=None, reason="", **_):
    if not ids:
        raise c.problems("Tick at least one first.")
    return ask(f"Drop {'this item' if len(ids) == 1 else f'these {len(ids)} items'}?", "Drop" if len(ids) == 1 else f"Drop {len(ids)} items", runs("choose", project=project, do="drop", ids=ids) | WITH_REASON, dropped_because(c, project, reason=reason), name=topic, danger=True,
        text="You can bring back what you drop: it stays under Dropped imports.")


WITH_REASON = {"data-part": "dropped_because", "data-on": "before"}


def dropped_because(c, project, needed=False, before="", reason="", changed="", rewrite=False, **_):
    """Why something is dropped: a reason used before or a new one, which the text model can turn into a clear sentence. Nothing is saved here."""
    d, mine = c.get("drop-reasons", project=project), reason
    if changed == "before" and before:
        reason = before
    if rewrite:
        reason = c.get("rewrite-reason", project=project, text=reason)["text"]
    model = d["text_model"] if d["text_model"] and d["text_model"]["ready"] else None
    return h.div("#dropped_because")[
        h.input(type="hidden", name="needed", value="true" if needed else "false", data_json=True),
        d["reasons"] and h.label["Reasons used before", choice([("", "Choose one, or write a new one below"), *((r, r if len(r) <= 90 else r[:89] + "…") for r in d["reasons"])], before if reason == before else "", name="before")],
        h.label["Why" if needed else "Why, if you want to say it", h.textarea(name="reason", required=needed, maxlength=1000, rows=3)[reason], small("Stays with the question." if needed else "Stays with what you drop.")],
        model and h.div(".row")[button([icon("wand-magic-sparkles"), "Rewrite clearly"], {"data-field": "reason", "data-rewrite": f"{model['name']} is writing. If it has to start first, this takes a little longer."}), h.span(".soft", role="status")[
            rewrite and (f"Rewritten by {model['name']}. Check that it says what you mean." if reason != mine else "It is a clear sentence already.")]],
        rewrite and reason != mine and h.div(".row")[small("You wrote: ", compared(mine, [reason])), button("Use my words", {"data-set": json.dumps({"reason": mine})}, ".link")]]


# ---------------------------------------------------------------- issues on GitHub, and who is building what

def issue_number(repo, on_github, n):
    return h.a(href=f"https://github.com/{repo}/issues/{n}", target="_blank", rel="noreferrer")[f"#{n}"] if on_github else h.b[f"#{n}"]


def named_issues(g, issues, states=None):
    """Each with its title if it is open on GitHub. states: what the decision tree knows of them, to say it too"""
    titles, states = {i["issue"]: i["title"] for i in g["issues"]}, {i["issue"]: i for i in states or ()}
    return [(n > 0 and ", ", issue_number(g["repo"], g["on_github"], i), (title := titles.get(i) or i in states and states[i]["title"]) and f" {title}", i in states and f" ({states[i]['state'] or 'state unknown'})") for n, i in enumerate(issues)]


def to_github(g, q):
    """The open issues of a question or an imported one, each as a small logo that leads to it"""
    return [h.a(".to-github", href=f"https://github.com/{g['repo']}/issues/{i['issue']}", target="_blank", rel="noreferrer", title=f"{i['title']} (open on GitHub)", aria_label=f"Issue #{i['issue']} on GitHub: {i['title']}")[icon("github"), f"#{i['issue']}"] for i in q.get("open_issues", ())]


def belongs_to(g, issues, q=None):
    """q: a question whose open issues are linked beside its name already"""
    issues = [n for n in issues if n not in {i["issue"] for i in (q or {}).get("open_issues", ())}]
    return issues and h.p(".soft")["Belongs to ", named_issues(g, issues), "."]


def held(g, issue):
    return next((x for x in g["holds"] if issue and x["issue"] == issue), None)


def why_held(project, x, several=False, topic="", apart=None):
    """A hold: why, since when, and the way to lift it. Beside an item that names the issue already, unless there are several. apart: a list that the button goes into instead"""
    lift = opens("hold", project=project, lift=True, issue=x["issue"], title=x["title"])
    return h.div(".held")[h.div(".row")[hold_tag(f"#{x['issue']} is on hold" if several else "On hold"), button("Lift the hold", lift, ".link") if apart is None else apart.append(small_button("circle-play", "Lift the hold", lift, ".main"))],
        x["reason"] and h.p(".text")[x["reason"]], soft([f"By {x['author']}, ", when(x["created_at"]), ". "] if x["created_at"] else None, (x["label"] or x["ours"]) and f"It has the label “{x['label'] or x['ours']}” on GitHub. ", x["gone"] and "Somebody took the label off on GitHub. It is still on hold here. ", x["topic"] and x["topic"] != topic and ["See ", topic_button(project, x["topic"]), "."])]


def holds_on(g, issues, topic=""):
    """The holds on these issues, and those that name this topic as the reason"""
    return [x for x in g["holds"] if x["issue"] and x["issue"] in (issues or ()) or topic and x["topic"] == topic]


def held_ones(project, g, issues, topic=""):
    return [why_held(project, x, x["issue"] and list(issues or ()) != [x["issue"]], topic) for x in holds_on(g, issues, topic)]


def can_hold(g, issues):
    """Those that aren't on hold yet and that GitHub didn't close"""
    return [n for n in issues or () if not held(g, n) and (not g["connected"] or g["more"] or any(i["issue"] == n for i in g["issues"]))]


def hold_button(project, g, issues, topic=""):
    return (free := can_hold(g, issues)) and button([icon("circle-pause"), "Put on hold"], opens("hold", project=project, issues=free, topic=topic))


def hold(c, project, issues=(), issue=None, title="", topic="", lift=False):
    """Puts one of these issues on hold, or work without an issue, or lifts a hold."""
    g = c.get("github", project=project)
    titles = {i["issue"]: i["title"] for i in g["issues"]}
    if lift:
        x = next((x for x in g["holds"] if x["issue"] == issue and (issue or x["title"] == title)), None)
        if not x:
            raise c.problems("This isn't on hold any more.")
        name = " ".join(filter(None, [issue and f"#{issue}", x["title"]]))
        if x["label"]:
            return window("Lift the hold?", h.p[f"GitHub says that it is on hold: the issue has the label “{x['label']}”. MemorAIse! didn't set this label, so take it off there. It counts here at the next sync, within 5 minutes."],
                h.p[h.a(href=f"https://github.com/{g['repo']}/issues/{issue}", target="_blank", rel="noreferrer")[f"Open #{issue} on GitHub"]], foot(button("Close", CLOSES)), name=name)
        texts = x["still_says"]
        return ask("Lift the hold?", "Lift the hold", runs("hold", project=project, do="lift", issue=issue, title=title), name=name,
            text=[h.p["Agents may start on it again.", x["ours"] and f" The label “{x['ours']}” is taken off on GitHub too."], texts and warn(f"{'This entry still says' if len(texts) == 1 else 'These entries still say'} that it is on hold, and agents read that. Replace {'it' if len(texts) == 1 else 'them'} afterwards: ", ", ".join(texts), ".")])
    which = len(issues) > 1 and h.label["Issue", choice([(str(n), f"#{n} {titles.get(n, '')}".strip()) for n in issues], name="issue")]
    one = {"issue": issues[0]} if len(issues) == 1 else {}
    return ask("Put on hold?", "Put on hold", runs("hold", project=project, do="hold", title=title, topic=topic, **one), which,
        with_rewrite(c, project, h.label["Why", h.textarea(name="reason", required=True, maxlength=1000, rows=3), hint("Agents read this too.")], "reason"), name=f"#{issues[0]} {titles.get(issues[0], '')}".strip() if one else title or None,
        text="No agent on any computer can start on it until you lift the hold. The branches stay as they are, and " + (f"the issue gets the label “{g['label']}” on GitHub." if g["label"] and issues else "nothing changes on GitHub."))


def sync_line(c, project, d=None):
    """When GitHub was last read. While the page is open, it looks for changes itself and draws the page again when there are some."""
    d = d or c.get("synced", project=project)
    return h.div("#synced", data_synced=d["stamp"], data_with=json.dumps({"project": project}))[d["connected"] and (
        warn("GitHub could not be read, so an issue may have changed since ", when(d["checked_at"]), f". {d['problem']} It is tried again every 5 minutes.", c.me["admin"] and [" ", h.a(href=project_link(project, "settings&github"))["Change the connection in the Settings"]], role="alert") if d["problem"] else
        [d["label_problem"] and warn("The label on GitHub could not be changed. The holds count here anyway. ", d["label_problem"], role="alert"), soft("Last synced with GitHub at ", when(d["checked_at"]), ".")])]


def trouble(g):
    """Then the line stands at the top of the page, otherwise at its end"""
    return bool(g.get("problem") or g.get("label_problem"))


def synced(c, project):
    return sync_line(c, project)


def says_so(project, g):
    """The way to the texts that call something on hold which isn't"""
    n = len(g["to_confirm"])
    return n > 0 and h.p(".warn")[f"{count(n, 'issue')} {'is' if n == 1 else 'are'} on hold according to a text, but agents can still start on {'it' if n == 1 else 'them'}. ", h.a(href=project_link(project, "work&on-hold"))["Check it" if n == 1 else "Check them"]]


def issues_button(project, of, id, topic, issues):
    return button("Change issues" if issues else "Choose issues", chooses_issues(project, of, id, topic, issues))


def chooses_issues(project, of, id, topic, issues):
    return opens("choose-issues", project=project, of=of, id=id, topic=topic, issues=issues)


def choose_issues(c, project, of, id, topic, issues=()):
    g = c.get("github", project=project)
    known = {i["issue"]: f"#{i['issue']} {i['title']}" for i in g["issues"]}
    options = [*((n, f"#{n}, not open any more") for n in issues if n not in known), *known.items()]
    return ask("Change issues" if issues else "Choose issues", "Save", runs("set-issues", project=project, of=of, id=id, issues=[]), name=topic,
        text=f"The open issues of {g['repo']} that this {'question' if of == 'question' else 'entry'} belongs to. The Work page shows it below them.",
        *([pick(options, issues, "issues", "No issue", find="Find an issue")] if options else [soft("There are no open issues.")]))


def choose_depends(c, project, topic=None):
    """Without a topic it asks for the decision too, and adds to what that one needs already."""
    every = sorted(c.get("tree", project=project)["decisions"], key=lambda e: e["topic"])
    if topic is None:
        options = [(e["topic"], e["topic"]) for e in every]
        return window("What depends on what?",
            h.p["The first decision waits until those that it needs are done."], form([
                h.label["This decision", choice(options, name="topic")], titled("needs these first", pick(options, [], "on", "Choose decisions", find="Find a decision"))], "Connect", runs("set-depends", project=project, on=[], add=True), button("Cancel", CLOSES)))
    now = next((e for e in every if e["topic"] == topic), None)
    if not now:
        raise c.problems("This decision was changed in the meantime. Close this and open it again.")
    options = [(e["topic"], e["topic"]) for e in every if e is not now]
    return ask("What does it depend on?", "Save", runs("set-depends", project=project, topic=topic, on=[]), name=topic, text="Choose the decisions that must be done first. Until then this one isn't in Build next, and agents hear what it waits for.",
        *([pick(options, [x["topic"] for x in now["depends"] if not x.get("gone")], "on", "Nothing", find="Find a decision")] if options else [soft("There is no other decision yet.")]))


def connect_github(c, project, g):
    """The token and the repository in one form, which begins with what is chosen now. GitHub's list comes by itself, as it can take a moment."""
    new = lambda may, about: h.a(href=f"https://github.com/settings/personal-access-tokens/new?name=MemorAIse&description={about}&issues={may}" + (f"&target_name={g['repo'].split('/')[0]}" if g["on_github"] else ""), target="_blank", rel="noreferrer")["Create this token on GitHub"]
    options = [*((t["project"], "The one saved for this project" if t["project"] == project else f"The one saved for {t['project']}") for t in g.get("tokens", ())), ("new", "A new token"), ("none", "None, the repository is public")]
    use = "none" if g["connected"] and not g["has_token"] else options[0][0]
    may = ("read" if not g["has_token"] else g["token_may"] or "unknown") if g["connected"] else ""
    def permission(title, has, note, *text):
        """What the saved token has is ticked and folded, so that only what is missing stays open"""
        return h.li(".has")[h.details[h.summary[icon("check"), h.b[title], small(note)], text]] if has else h.li[h.b[title], note and small(note), text]
    return h.form(".panel", runs("connect-github", project=project) | {"data-part": "repositories", "data-on": "use token", "data-load": "Asking GitHub...", **({"data-saves": True} if g["connected"] else {})})[h.div(".asked")[
        may == "refused" and warn("The saved token doesn't work any more. Create a new one with a link below, then choose “A new token”.", role="alert"),
        titled("What the saved token can do" if g["has_token"] and may != "refused" else "What the token's permission on GitHub gives you", h.ul(".gives")[
            permission("Issues: Read-only", may in ("read", "write", "unknown"), "The token has it." if g["has_token"] and may != "refused" else "Works without a token, as the repository is public." if may == "read" else None, h.p["See the issues and their labels here. An issue with the label “on hold” on GitHub is on hold here too."], new("read", "Reads+issues+only")),
            permission("Issues: Read and write", may == "write", {"write": "The token has it. Nothing is left to do on GitHub." + ("" if g["label"] else " To use it, choose below that MemorAIse! may set the label."), "read": "The token doesn't have it." if g["has_token"] else "Needs a token.", "unknown": "Not known yet whether the token has it. MemorAIse! asks GitHub again at the next check."}.get(may), h.p["The same, and a hold that you or an agent set here puts the label “on hold” on the issue on GitHub. Lifting it takes the label off."],
                 small("GitHub has no permission for labels alone, so this token could change issues in general. MemorAIse! changes only this one label. The token is kept like the other one: on this server and in its backups. "), new("write", "Reads+issues+and+sets+the+label+on+hold"), may in ("read", "unknown") and g["has_token"] and h.p["Or give it to the token that you have, in ", h.a(href="https://github.com/settings/personal-access-tokens", target="_blank", rel="noreferrer")["your tokens on GitHub"], ", and choose “Check GitHub now” above."])]),
        h.label["What MemorAIse! may do", choice([("read", "Only read the issues"), ("write", "Read the issues, and set the label “on hold”")], "write" if g["label"] else "read", name="may")],
        h.label["Token", choice(options, use, name="use", data_shows=True)],
        h.div(data_for="new", hidden=use != "new")[
            h.div[h.p["The link at each permission above opens a fine-grained personal access token on GitHub. Check there:"],
                  h.ul[h.li[h.b["Resource owner: "], "you, or the organization that has the repository"],
                       h.li[h.b["Repository access: "], "only the repositories to connect"],
                       h.li[h.b["Permissions: "], "Issues, as you chose above. It is filled in already, and GitHub adds Metadata, Read-only, by itself"]]],
            field("New token", "token", "It stays on this server and in its backups. Agents never get it.", type="password", required=False, maxlength=300, autocomplete="new-password")],
        repositories(c, project, use) if use in ("new", "none") else h.div("#repositories.asked", data_now=True, data_with=json.dumps({"project": project, "use": use}))["Asking GitHub..."]],
        foot(h.button(".main")["Save" if g["connected"] else "Connect"], g["connected"] and button("Disconnect", opens("disconnect-github", project=project), ".danger"), g["connected"] and all_saved("" if may == "refused" else f"Connected to {g['repo']}. Everything is saved."))]


def repositories(c, project, use="", token="", **_):
    """What GitHub lists for the token. The name of the project here doesn't have to be the same."""
    g = c.get("github", project=project)
    likely = g["repo"] if g["on_github"] else ""
    about = f"It doesn't have to be named {project}, as the project is here."
    if use == "none":
        return h.div("#repositories.asked")[field("Repository", "repo", about, placeholder="acme/web-crawler", maxlength=200, value=likely)]
    if use == "new" and not token.strip():
        return h.div("#repositories.asked")[titled("Repository on GitHub", soft("Paste the token first. Then GitHub's list appears here.")), h.input(type="hidden", name="repo", value="")]
    d = c.get("repositories", project=project, use=use, token=token)
    found = d["repositories"]
    same = [r for r in found if (r.lower() == likely if likely else slug(r.split("/")[-1]) == slug(project.split("/")[-1]))]
    return h.div("#repositories.asked")[titled("Repository on GitHub", name_list("repo", "a repository", found, same[0] if len(same) == 1 else likely, plain=True, new="Another one"), small(about),
        small("GitHub lists no repository for this token. Type its name, as owner/name." if not found else ("GitHub has more than these. " if d["more"] else "") + "Not in the list? Then it wasn't chosen for this token, or its organization still has to approve the token. If the token may read it, you can also type it, as owner/name."))]


def other_name(project, repo):
    """Whether a project is named differently on GitHub"""
    return bool(repo) and slug(repo.split("/")[-1]) != slug(project.split("/")[-1])


def disconnect_github(c, project):
    return ask("Disconnect GitHub?", "Disconnect", runs("disconnect-github", project=project), name=c.get("github", project=project)["repo"], danger=True,
        text="Deletes the token and the list of issues here. Questions and entries keep their issue numbers. Nothing changes on GitHub, so labels that MemorAIse! set stay there.")


def work_tab(c, p, after):
    """Every issue once: who is building it, and the questions and entries that belong to it. Work without an issue is there too. One list at a time, as each can hold hundreds."""
    project, d = p["project"], c.get("work", project=p["project"])
    view, g = next((v for v in ("not-started", "on-hold", "finished") if v in c.rest.split("&")), "being-built"), d["connection"]
    ongoing, not_started, finished = work_rows(project, d)
    state = c.get("synced", project=project)

    def rows(found, draw, empty):
        return paged_here(c, project, "work", found, lambda some: items(map(draw, some))) if found else nothing(empty)

    def being_built():
        return [soft("Agents claim work before they start, and each computer reports its branches when a session starts and after every turn, also those it hasn't pushed. A claim expires after "
                     f"{count(d['claim_days'], 'day')} without activity. Then others may take the work. Release frees it at once."),
            rows(d["ongoing"], ongoing, "Nothing, as far as the computers reported."),
            h.h2["Last report of each computer"], computer_cards(d["computers"], lambda k: ["Reported ", when(k["reported_at"])] if k["reported_at"] else "Connected, no branches reported yet" if k["last_used"] and not k["disconnected"] else state_of(k)), unused_soon(c),
            not all(k["reported_at"] or k["last_used"] for k in d["computers"]) and soft("If agents work on a computer that hasn't reported yet, run the connect command there again.")]

    def left():
        if not g["connected"]:
            return nothing("The open issues are listed here once GitHub is connected.")
        open_ = d["questions_without_issue"]
        return [soft("Open issues that nobody works on and that aren't on hold, those with an open question first.",
                g["more"] and " Only the newest 1,000 issues and pull requests are read.",
                open_ > 0 and [f" {count(open_, 'open question')} {'belongs' if open_ == 1 else 'belong'} to no issue: ", h.a(href=project_link(project, "questions"))["see Questions"], "."]),
            rows(d["not_started"], not_started, "Every open issue is being worked on." if any(i.get("updated_at") for i in d["ongoing"]) else "There are no open issues.")]

    def on_hold():
        return [g["to_confirm"] and h.section[h.h2["On hold according to a text"], soft("These texts say that an issue is on hold, but nothing stops an agent from starting on it. Say what is right. The texts stay as they are."),
                paged_here(c, project, "work", g["to_confirm"], lambda some: items(map(confirm, some)), "t"), h.h2["On hold"]],
            soft("Agents hear of these when they start, and can't claim them until you lift the hold. An issue with a label such as “on hold” on GitHub is here too."),
            rows(d["on_hold"], lambda i: (ongoing if "claim" in i else not_started)(i), "Nothing is on hold.")]

    def confirm(s):
        does = lambda do, **more: runs("hold", project=project, do=do, issue=s["issue"], **more)
        return h.li[h.div[h.div(".row")[h.span[issue_number(g["repo"], g["on_github"], s["issue"]), s["title"] and f" {s['title']}"]], h.p(".text")["“", s["says"], "”"],
            soft(f"{'Open question' if s['of'] == 'question' else KINDS[s['kind']]}: ", topic_button(project, s["topic"]) if s["of"] == "entry" else s["topic"]),
            h.div(".row")[button([icon("circle-pause"), "Put on hold"], does("hold", reason=s["says"], topic=s["topic"] if s["of"] == "entry" else ""), ".main"), button("It isn't on hold", does("no"))]]]

    menu = views(project, "work", view, (("being-built", "Being built", len(d["ongoing"])), ("not-started", "Not started", f"{len(d['not_started'])}{'+' if g['connected'] and g['more'] else ''}"), ("on-hold", "On hold", len(d["on_hold"])), ("finished", "Finished", len(d["finished"]))))
    return sided(menu, not g["connected"] and soft("To see the GitHub issues here too, ", ["connect GitHub in the ", h.a(href=project_link(project, "settings&github"))["Settings"]] if c.me["admin"] else "ask the admin to connect GitHub", "."),
        trouble(state) and sync_line(c, project), view != "on-hold" and says_so(project, g),
        being_built() if view == "being-built" else left() if view == "not-started" else on_hold() if view == "on-hold" else [soft("Claims that ended, and issues that a merged commit fixed. The newest are first."), rows(d["finished"], finished, "Nothing yet.")],
        not trouble(state) and sync_line(c, project))


def work_rows(project, d, alone=False):
    """What draws an item that is being built, one that isn't started and one that is finished. alone: in a window of its own"""
    several, g = len({i["repo"] for i in d["ongoing"] + d["finished"]} - {""}) > 1, d["connection"]

    def title(i):
        name = h.b[i["title"]] if alone else button(i["title"], opens("work-item", project=project, key=work_key(g, i)), ".link")
        return h.div(".row")[h.div[i["issue"] and [issue_number(i["repo"], i["repo"] in d["github"], i["issue"]), " "], name], several and i["repo"] and tag(i["repo"]), map(tag, i.get("labels", ())), i.get("twice") and tag("On more than one computer", alert=True), i.get("not_open") and tag("Not an open issue on GitHub"),
            "claim" in i and (tag("Not claimed") if not i["claim"] else i["claim"]["expired"] and tag("Claim expired"))]

    def claim(k):
        return h.p[f"Claimed by {k['computer']} ({k['agent']}){', branch ' + k['branch'] if k['branch'] else ''}, ", when(k["created_at"]), ". ",
            small(k["folder"] and f"In {k['folder']}. ", "Last active ", when(k["active_at"]), ".")]

    def branch(b):
        return h.li[h.b[b["computer"]], f", branch {b['name']}", h.div(".soft")[
            [f"{count(b['ahead'], 'commit')}, {'pushed' if b['pushed'] else 'not pushed'}. Last one ", when(b["at"]), f": {b['title']}."] if b["ahead"] else "No commits yet.",
            b["changed"] > 0 and f" {count(b['changed'], 'file')} changed and not committed.", b["folder"] and f" Open in {b['folder']}."]]

    def pause(i):
        return not i.get("on_hold") and not i.get("not_open") and i.get("repo", g["repo"]) in ("", g["repo"]) and icon_button("circle-pause", "Put on hold", opens("hold", project=project, issues=[i["issue"]] if i["issue"] else [], title="" if i["issue"] else i["title"]))

    def linked(i):
        """Why it is on hold, and what belongs to the issue"""
        questions, entries = i.get("questions"), i.get("entries")
        return [i.get("on_hold") and why_held(project, i["on_hold"]), i.get("assigned") and h.p(".soft")[f"Assigned on GitHub to {', '.join(i['assigned'])}."], (questions or entries) and h.ul(".linked")[
            (h.li[icon("circle-question"), h.div[h.b["Open question: "], button(q["topic"], opens("answer", project=project, id=q["id"]), ".link"), q.get("conflict") and [" ", h.a(href=project_link(project, "conflicts"))["Answers differ: choose one"]], h.div(".clip.soft")[q["question"]]]] for q in questions or ()),
            (h.li[icon(KIND_ICONS.get(e["kind"], "thumbtack")), h.div[h.b[f"{KINDS[e['kind']]}: "], topic_button(project, e["topic"]), h.div(".clip.soft")[e["content"]]]] for e in entries or ())]]

    def ongoing(i):
        end = lambda done: opens("end-claim", project=project, id=i["claim"]["id"], done=done, title=i["title"], computer=i["claim"]["computer"])
        return h.li[h.div[h.div(".row.between")[title(i), h.div(".row")[i["claim"] and [button("Done", end(True)), button("Release", end(False))], pause(i)]],
            i["claim"] and claim(i["claim"]), i["branches"] and h.ul(".files")[map(branch, i["branches"])], linked(i)]]

    def not_started(i):
        return h.li[h.div[h.div(".row.between.tight")[title({"repo": g["repo"], **i}), stop] if (stop := pause(i)) else title({"repo": g["repo"], **i}), linked(i)]]

    def finished(i):
        how = {"done": "Done", "dropped": "Given up", "expired": "Claim expired", "taken over": "Taken over"}
        return line(title(i), when(i["at"]), h.div(".soft")[f"Fixed by the merged commit {i['by']}" if i["how"] == "fixed" else
            f"{how[i['how']]}, claimed by {i['computer']} ({i['agent']}). {'Then taken' if i['how'] == 'expired' else 'Ended'} by {i['by']}"])
    return ongoing, not_started, finished


def work_key(g, i):
    """What names an item in an address: its issue, or its claim, branch or hold where there is no issue"""
    if i["issue"]:
        return str(i["issue"]) if i.get("repo", g["repo"]) == g["repo"] else f"{i['repo']}/{i['issue']}"
    return f"claim-{(i.get('claim') or i)['id']}" if i.get("claim") or i.get("id") else f"branch-{i['branches'][0]['name']}" if i.get("branches") else f"hold-{i['on_hold']['id']}"


def work_item(c, project, key):
    """One item alone. Its address stays the same while it goes from not started to finished."""
    d = c.get("work", project=project)
    lists = d["ongoing"], [{**i, "repo": d["connection"]["repo"]} for i in d["not_started"]], d["finished"]
    ongoing, not_started, finished = work_rows(project, d, alone=True)
    for name, draw, found in (("Being built", ongoing, lists[0]), ("Not started", not_started, lists[1]), ("On hold", lambda i: (ongoing if "claim" in i else not_started)(i), d["on_hold"]), ("Finished", finished, lists[2])):
        for i in found:
            if key in (work_key(d["connection"], i), i["issue"] and f"{i['repo']}/{i['issue']}"):
                return window(name, items([draw(i)]))
    raise c.problems("This work isn't listed any more. An issue that is closed on GitHub, or a branch that is gone, no longer appears.")


def addressed(c, project, word, value):
    """The window that an address names, as opens() wrote it there"""
    if word not in ADDRESSES:
        raise c.problems("Nothing has this address.")
    name, key = ADDRESSES[word]
    return WINDOWS[name](c, project=project, **{key: value})


def end_claim(c, project, id, done, title, computer):
    return ask("Is this work done?" if done else "Release this work?", "Mark as done" if done else "Release it", runs("release", project=project, id=id, done=done), name=title, danger=not done,
        text=f"It ends the claim of {computer}" + (", and lists the work as finished." if done else ", and other computers can take the work.") + " You can't undo this here. Git and GitHub don't change.")


def settle_conflict(c, project, topic, ids, use, replaces, dropped):
    """use: the id of the version to save, or nothing to keep what is current. dropped: how many versions are lost"""
    lost = dropped and f"{'The version' if dropped == 1 else f'The {dropped} versions'} you didn't choose {'is' if dropped == 1 else 'are'} dropped for good."
    now = "The current decision goes into the history." if use and replaces else ""
    it = use and next((r for k in c.get("open", project=project)["conflicts"] for r in k["rejected"] if r["id"] == use), None)
    if use and not it:
        raise c.problems("This conflict is already settled. Reload the page.")
    return ask("Use this version?" if use else "Keep the current decision?" if replaces else "Discard?", "Use this version" if use else "Keep current" if replaces else "Discard",
        runs("settle", {"conflict": "The current entry changed while you were deciding. Close this and reload the page to see it."}, project=project, ids=ids, use=use, replaces=replaces),
        it and [with_rewrite(c, project, text_field("Text", "content", it["content"], "You can change it first.")), reason_field(it["reason"])], name=topic, danger=bool(dropped),
        text=" ".join(filter(None, ["It becomes the current decision." if use else "", now, lost])))


def reason_field(value):
    return h.label["Why", h.textarea(name="reason", maxlength=8000)[value]]


def current_ones(c, project, ids):
    found = [e for e in c.get("entries", project=project)["entries"] if e["id"] in ids]
    if len(found) < len(ids):
        raise c.problems("One of these decisions changed in the meantime. Reload the page.")
    return found


def edit_overlap(c, project, ids, id):
    now, *others = sorted(current_ones(c, project, ids), key=lambda e: e["id"] != id)
    return ask("Edit this decision", "Save changes", runs("save-overlapping", {"conflict": "This decision was changed in the meantime. Close this and reload the page."}, project=project, topic=now["topic"], kind=now["kind"], replaces=now["id"], exact=True),
        with_rewrite(c, project, text_field("Text", "content", now["content"])), reason_field(now.get("reason", "")), [version(e["content"], e.get("reason"), above=["The other decision: " if len(others) == 1 else "Beside it: ", h.b[e["topic"]]]) for e in others],
        name=now["topic"], text="Your text becomes the current decision. The old one stays in the history.")


CHOICES = {"keep": "Keep", "merge": "Merge", "retire": "Retire"}


def group_now(c, project, ids):
    """A card of possible overlaps, as it is now"""
    g = next((g for g in c.get("open", project=project)["overlaps"] if g["ids"] == sorted(ids)), None)
    if not g:
        raise c.problems("One of these decisions changed in the meantime. Reload the page.")
    return g


def named(names):
    """a, b and c"""
    return [["" if not i else " and " if i == len(names) - 1 else ", ", h.b[name]] for i, name in enumerate(names)]


def kept_earlier(c, g, e):
    """What somebody decided about it before, next to other decisions"""
    at = {}
    for k in g["kept"].get(str(e["id"]), ()):
        at.setdefault((k["by"], k["at"]), []).append(k["topic"])
    return [["You" if by == c.me["name"] else by, " kept ", h.b[e["topic"]], " beside ", named(names), moment and [" on ", when(moment, "day")], ". "] for (by, moment), names in at.items()]


def what_follows(keep, merge, retire):
    """What is current after this, in one line"""
    is_ = lambda names, one, many: one if len(names) == 1 else many
    return h.p[merge and [named(merge), " become one decision. "], keep and [named(keep), is_(keep, " stays", " stay"), " current. "], retire and [named(retire), is_(retire, " is", " are"), " retired."]]


def overlap_card(c, project, ids=(), g=None, changed="", **chosen):
    """Decisions that are paired through one another. A person says for each what happens to it, and one button does it all. chosen: {"do-7": "merge"}, for the entry 7"""
    g = g or group_now(c, project, ids)
    does = {e["id"]: chosen.get(f"do-{e['id']}", "keep") for e in g["entries"]}
    of = {k: [e for e in g["entries"] if does[e["id"]] == k] for k in CHOICES}
    topics = {k: [e["topic"] for e in of[k]] for k in CHOICES}
    some, several = len(of["merge"]), len(g["pairs"]) > 1
    wrong = some == 1 and "Choose Merge for at least two decisions." or not some and not of["keep"] and "Keep at least one, or merge them."
    says = (["Keep both" if len(g["ids"]) == 2 else f"Keep all {len(g['ids'])}"] if len(of["keep"]) == len(g["ids"]) else [f"{word} {len(of[k])}" for k, word in CHOICES.items() if of[k]])
    says = ", ".join([says[0], *map(str.lower, says[1:])])
    settle = runs("settle-overlaps", project=project, group=g["ids"]) if len(of["keep"]) == len(g["ids"]) else opens("settle-overlaps", project=project, group=g["ids"], merge=[e["id"] for e in of["merge"]], retire=[e["id"] for e in of["retire"]])

    def text(e):
        """With the sentences underlined that are nearest to one of another decision, and the words marked in them that the other one doesn't have"""
        near, other, found = {}, {}, [e["content"]]
        for n, p in enumerate(g["pairs"], 1):
            if e["id"] in p["ids"] and p["shared"]:              # a pair that was kept before 0.72 and taken back has none
                at = p["ids"].index(e["id"])
                near.setdefault(p["shared"][at], []).append(str(n)); other.setdefault(p["shared"][at], []).append(p["shared"][1 - at])
        for x, numbers in near.items():
            at = next((i for i, piece in enumerate(found) if isinstance(piece, str) and x in piece), None)
            if x and at is not None:
                before, _, after = found[at].partition(x)
                found[at:at + 1] = [before, h.span(".near")[only_here(x, other[x]), several and h.sup[", ".join(numbers)]], after]
        return h.p(".text")[found]

    def one(e):
        key, later = f"do-{e['id']}", g["later"].get(str(e["id"]))
        return h.div[h.div(".row.tight")[h.b[e["topic"]], icon_button("pen", f"Edit {e['topic']}", opens("edit-overlap", project=project, ids=g["ids"], id=e["id"]))],
            h.input(type="hidden", name=key, value=does[e["id"]]),
            h.div(".choose", role="group", aria_label=f"What happens to {e['topic']}")[(h.button({"data-set": json.dumps({key: k}), "aria-pressed": str(does[e["id"]] == k).lower()}, type="button")[word] for k, word in CHOICES.items())],
            (earlier := kept_earlier(c, g, e)) and soft(earlier), written("p", text(e), e.get("reason"), signed(e)),
            later and soft("It may overlap with ", named(later), " too. That comes here once this is settled.")]
    return h.section(f"#overlaps-{g['ids'][0]}.panel", {"data-part": "overlap_card", "data-with": json.dumps({"project": project, "ids": g["ids"]})})[
        h.div(".two.overlaps")[map(one, g["entries"])],
        h.div(".row.line", aria_live="polite")[h.button(".main", settle, type="button", disabled=bool(wrong))[says], h.p(".soft")[wrong] if wrong else what_follows(topics["keep"], topics["merge"], topics["retire"])]]


def settle_overlaps(c, project, group, merge=(), retire=()):
    g = group_now(c, project, group)
    two, out = ([e for e in g["entries"] if e["id"] in ids] for ids in (merge, retire))
    keep = [e["topic"] for e in g["entries"] if e not in two and e not in out]
    earlier = [x for e in two + out for x in kept_earlier(c, g, e)]
    about = [earlier and h.p(".bad")[earlier, "This changes that."], what_follows(keep, [e["topic"] for e in two], [e["topic"] for e in out]), soft("The old texts stay in the history.", out and " Agents no longer get what is retired.")]
    does = runs("settle-overlaps", project=project, group=g["ids"], retire=[e["id"] for e in out])
    if not two:
        return ask("Retire this decision?" if len(out) == 1 else f"Retire {len(out)} decisions?", "Retire", does, text=about, danger=True)
    names, areas = [e["topic"] for e in two], [e["area"] for e in two if e.get("area")]
    return ask("Merge into one decision", "Merge and retire" if out else "Merge", does | {"data-part": "suggested_text", "data-on": "use"},
        [h.input(type="hidden", name="ids", value=str(e["id"]), data_list=True) for e in two],
        h.div(".pair.fields")[titled("Topic", name_list("topic", "a topic", names, names[0])), titled("Area", name_list("area", "an area", all_areas(c, project), areas[0] if areas else "", "No area"))],
        suggested_text(c, project, merge, now=True, content="\n".join(dict.fromkeys(e["content"] for e in two)), reason=one_reason([e.get("reason") for e in two])), text=about)


def conflicts_tab(c, p, after):
    project = p["project"]
    sent = after.get("sent") or {}
    done = after.get("answer") or {}
    def settled():
        waiting = len(p["overlaps"])
        return [done["topic"] and f"Merged {done['merged']} decisions into {done['topic']}. ", done["kept"] and [named(done["kept"]), " stays" if len(done["kept"]) == 1 else " stay", " current. "],
                done["retired"] and [named(done["retired"]), " is" if len(done["retired"]) == 1 else " are", " retired. "], f"{count(waiting, 'card')} left." if waiting else "No possible overlaps are left."]
    told = {"save-overlapping": lambda: "Nothing was changed." if done["status"] == "unchanged" else [f"Saved the new text of {sent['topic']}. ", "It is compared again: what you see below is how it stands now."], "settle-overlaps": settled}.get(after.get("action"))
    told = told and h.p(role="status")[told()]

    def side(title, v, others, by=None, does=None):
        return h.div[h.div(".soft")[title], written("p", h.p(".text")[only_here(v["content"], others)], v.get("reason"), by or signed(v)) if v else h.p["None"], does]

    def conflict(k):
        """All that agents wanted to put in the place of one decision. The same text from several agents is one version, with all their names."""
        now, refused, same = k["current"], k["rejected"], {}
        for r in refused:
            same.setdefault((r["kind"], r["content"]), []).append(r)
        settle = lambda use: opens("settle", project=project, topic=k["topic"], ids=[r["id"] for r in refused], use=use, replaces=now and now["id"], dropped=len(same) - bool(use))
        agents, texts = len({r["author"] for r in refused}), list(dict.fromkeys(r["content"] for r in refused))
        return h.section(".panel")[h.b[k["topic"]],
            len(refused) > 1 and soft(f"{count(agents, 'agent')} tried to save {count(len(same), 'other version')}. Choose what counts. That settles all of them, and the versions you don't choose are dropped."),
            h.div(".two.versus")[side("Current", now, texts, does=button("Keep current", settle(None)) if now else button("Discard all" if len(same) > 1 else "Discard", settle(None), ".danger")),
                (side("Not saved", rs[0], [now["content"]] if now else [x for x in texts if x != rs[0]["content"]], [[i > 0 and h.br, signed(r)] for i, r in enumerate(rs)], button("Use this version", settle(rs[0]["id"]))) for rs in same.values())]]

    if not p["conflicts"] and not p["overlaps"]:
        return [told, nothing("No conflicts. When an agent tries to change a decision it hasn't seen the latest version of, all versions appear here. So do decisions that may be about the same thing.")]
    return [told, p["conflicts"] and [soft("Marked: in a version that wasn't saved, the words that the current decision doesn't have. In the current decision, those that no version has."), paged_here(c, project, "conflicts", p["conflicts"], lambda rows: map(conflict, rows))], p["overlaps"] and [h.h2["Possible overlaps"],
        soft("The decisions on a card are all current, and they may be about the same thing.", any(x["shared"] for g in p["overlaps"] for x in g["pairs"]) and [" The underlined sentences are why they are here", any(len(g["pairs"]) > 1 for g in p["overlaps"]) and ", and the same number means that they belong together", ". In them, words that the other one doesn't have are marked."], " MemorAIse! compares only how similar they are, so some are fine as they are. Choose for each what happens to it. Nothing changes until you press the button below."),
        paged_here(c, project, "conflicts", p["overlaps"], lambda rows: [overlap_card(c, project, g=g) for g in rows], "o")]]


FILTERS = {"kinds": lambda a: a["kind"], "computers": lambda a: computer_of(a["who"]), "agents": lambda a: agent_of(a["who"]), "models": lambda a: "" if a["what"] == "claimed" else a["model"] or "unknown"}
WRITTEN = {"decision": "Decisions", "note": "Notes", "mistake": "Mistakes", "question": "Questions", "work": "Work", "import": "Sent from its memory"}
WEEKS = 4                                                   # how many the days of the agents show at once


def by_agents(p):
    """What agents did. What people do in the dashboard or with the memoraise command is not theirs."""
    return [a for a in p["activity"] if not by_person(a["who"])]


def activity_tab(c, p, after):
    written = by_agents(p)
    told = purpose("What your agents did and wrote, on every computer.", ["What people change is not here. The ", h.a(href=project_link(p["project"], "start"))["Quick start"], " sums up the whole project."])
    if not written:
        return [told, nothing("No agent has written anything yet.")]
    given = {name: sorted({of(a) for a in written} - {""}) for name, of in FILTERS.items()}
    given["kinds"] = [kind for kind in WRITTEN if kind in given["kinds"]]
    return [told, h.div({"data-part": "activity", "data-with": json.dumps({"project": p["project"]})})[
        h.div(".row")[(pick([(v, WRITTEN[v] if name == "kinds" else v) for v in values], (), name, f"All {name}", None if name == "kinds" else f"{{n}} of {len(values)} {name}")
                       for name, values in given.items() if len(values) > 1)],
        activity(c, p["project"], found=written)]]


def activity(c, project, day="", who="", back="0", found=None, page="1", waits="", changed="", **only):
    """The days of each agent and the list below the filters. day and who: only what this agent did that day. waits: only what waits for a person. back: how many times four weeks before now"""
    found = [a for a in found or by_agents(c.get("open", project=project)) if all(not only.get(name) or of(a) in only[name] for name, of in FILTERS.items())]
    name_of, today = lambda a: a["who"].split(", chosen by ")[0], c.today()
    days = {}
    for a in found:
        a["day"] = c.day(a["at"]).isoformat()
        days.setdefault(name_of(a), {}).setdefault(a["day"], []).append(a)
    monday = today - timedelta(days=today.weekday() + (WEEKS - 1) * 7)
    oldest = (monday - c.day(found[-1]["at"])).days if found else 0
    most = max(0, -(-oldest // (WEEKS * 7)))                  # how far back something is
    at, back = 1 if changed else page_number(page), min(most, int(back) if re.fullmatch(r"\d{1,4}", back) else 0)
    start = monday - timedelta(days=back * WEEKS * 7)
    if day not in days.get(who, {}):
        day = who = ""
    shown = days[who][day] if day else found
    waiting = [a for a in shown if a["waits"]]
    waits = waits if waiting else ""
    shown = waiting if waits else shown
    dates = [start + timedelta(days=n) for n in range(WEEKS * 7)]
    rows = [(one, [(d, len(of.get(d.isoformat(), ()))) for d in dates if d <= today]) for one, of in sorted(days.items())]
    rows = [(one, squares) for one, squares in rows if any(n for _, n in squares)]
    turn = lambda n, glyph, name: h.button(".icon-only", {"data-set": json.dumps({"back": str(n), "day": "", "who": "", "page": "1"}), "aria-label": name, "title": name}, type="button", disabled=not 0 <= n <= most)[icon(glyph)]
    did = {"saved": "saved by", "replaced": "replaced with a new version by", "merged": "made from several topics by", "retired": "retired by", "asked": "asked by", "refused": "another version, not saved, from"}

    def change(a):
        by = a["who"].replace(")", f", {a['model']})", 1) if a["model"] else a["who"]
        if a["what"] == "sent":
            text = [h.b[count(a["n"], "item")], f" from its own memory sent by {by}", 0 < a["waiting"] < a["n"] and f", {a['waiting']} not looked at yet"]
        elif a["what"] == "claimed":
            text = [h.a(href=project_link(project, "work"))[" ".join(filter(None, (a["topic"], a["excerpt"])))], f" taken on by {by}"]
        else:
            text = [h.b[a["topic"]] if a["what"] in ("asked", "refused") else topic_button(project, a["topic"]), f" {did[a['what']]} {by}"]
        return line(h.div[text, a["waits"] and [" ", waits_for_you(project, a)]], when(a["at"]), a["whole"] and in_full(a["whole"], soft_text=True) or a["excerpt"] and a["what"] != "claimed" and h.div(".soft.excerpt")[a["excerpt"]])
    return h.div("#activity")[(h.input(type="hidden", name=name, value=value) for name, value in (("day", day), ("who", who), ("back", str(back)), ("waits", waits), ("page", str(at)))),
        h.section(".panel")[h.div(".row.between.turns")[h.h2["Who was active, day by day"], most > 0 and h.div(".row.tight")[turn(back + 1, "chevron-left", "Four weeks earlier"), turn(back - 1, "chevron-right", "Four weeks later")]],
            agent_days(dates, rows, day, who) if rows else h.p["No agent did anything in these four weeks."]],
        h.div(".row.between")[h.h2[[f"{who}, ", when(day, "day")] if day else "Latest from your agents"], day and button("Show all days", {"data-set": json.dumps({"day": "", "who": "", "page": "1"})}), not shown and h.p["Nothing matches these filters."]],
        waiting and h.div(".row")[h.span(".soft")[icon("bell"), f" {count(len(waiting), 'of these waits', 'of these wait')} for you. The bell leads there."], button("Show all" if waits else "Show only these", {"data-set": json.dumps({"waits": "" if waits else "yes", "page": "1"})}, ".link")],
        shown and paged(shown, at, c.size, lambda rows: items(map(change, rows)), turns)]


def waits_for_you(project, a):
    """Beside what an agent did, if a person still has to do something about it: says what, and leads there"""
    word = {"question": "Answer", "conflict": "Choose a version", "overlap": "Check the overlap", "import": "Keep or drop"}[a["waits"]]
    about, text = {"title": f"Waits for you: {word.lower()}"}, [icon("bell"), word]
    if a["waits"] == "question":
        return h.button(".tag.alert.bell", about, opens("answer", project=project, id=a["id"]), type="button")[text]
    return h.a(".tag.alert.bell", about, href=project_link(project, "questions&waiting" if a["waits"] == "import" else "conflicts"))[text]


def pairs_row(c, project, **_):
    """While the first scan is running, it looks again every few seconds."""
    d = c.get("pairs", project=project)
    return h.div("#pairs_row", data_soon=d["scanning"], data_soon_with=json.dumps({"project": project}))[
        said("GitHub is being scanned.") if d["scanning"] else said(["GitHub was scanned. ", h.a(href=project_link(project, "tree&pairs"))["See which issues may belong to your decisions"]])]


def pairs_list(c, project, d, after):
    """Which issues the decisions and open questions belong to: the suggestions first, then what is linked. Each choice counts at once."""
    does = lambda do, **which: runs("pair-issues", project=project, do=do, **which)
    several = len(d["waiting"]) > 5                    # few are quicker one by one, without ticks

    def issue(i, linked):
        why = [f"The text names #{i['issue']}. " if i["sure"] else i["words"] and f"Both are about {', '.join(i['words'])}. ", i["local"] and f"In git: {', '.join(i['local'])}."]
        what = f"{i['topic']} and #{i['issue']}"
        return h.li[several and not linked and h.input(type="checkbox", name="ids", value=i["id"], aria_label=f"Tick {what}"),
            h.div(".about")[issue_number(d["repo"], True, i["issue"]), f" {i['title']} ", tag("closed" if i["closed"] else "open"), any(why) and h.div(".soft")[why],
                h.div(".row")[button([icon("link-slash"), "Unlink"], does("remove", id=i["id"], linked=True) | {"aria-label": f"Unlink {what}"}) if linked else
                    [button([icon("link"), f"Link to #{i['issue']}"], does("link", id=i["id"]) | {"aria-label": f"Link to #{i['issue']}: {i['topic']}"}, "" if several else ".main"),
                     button([icon("trash-can"), "Drop GitHub suggestion"], does("remove", id=i["id"]) | {"aria-label": f"Drop GitHub suggestion #{i['issue']} for {i['topic']}"}, ".danger")]]]]

    def one(group, linked):
        i = group[0]
        return h.li[h.details[h.summary[h.b[i["topic"]], " ", tag("open question" if i["of"] == "question" else "decision"), h.span(".excerpt.soft")[" ".join(i["content"].split())[:300]]], h.p(".text")[i["content"]]],
            h.ul(".proposed")[(issue(x, linked) for x in group)]]

    def told():
        a, sent = after.get("answer"), after.get("sent")
        if after.get("action") != "pair-issues":
            return None
        ids = [sent["id"]] if sent.get("id") else sent["ids"]
        return h.p(role="status")["Unlinked" if sent.get("linked") else {"link": "Linked", "remove": "Dropped", "back": "Changed back"}[sent["do"]], f" {a['count']}. ", sent["do"] == "remove" and "MemorAIse! won't suggest it again. " if a["count"] == 1 else "MemorAIse! won't suggest them again. " if sent["do"] == "remove" else "",
            a["changed"] > 0 and f"{a['changed']} changed in the meantime. ", sent["do"] != "back" and button("Undo", does("link" if sent.get("linked") else "back", ids=ids), ".link")]

    def rows(found, linked, key):
        groups = {}
        for i in found:
            groups.setdefault(i["id"].rpartition(":")[0], []).append(i)
        return paged_here(c, project, "tree", list(groups.values()), lambda some: h.ul(".list.pairs", data_ticks=not linked and several)[(one(g, linked) for g in some)], key)
    about = [f"Compared {count(d['compared'], 'decision or open question', 'decisions and open questions')} with {count(d['read'], 'issue')} of {d['repo']}. ", d["more"] and "Only the newest 1,000 issues and pull requests are read. ",
        f"Branches and fixes come from the clones on {', '.join(d['clones'])}." if d["clones"] else "No computer has reported a clone of this repository yet, so only GitHub was compared.",
        d["other_clones"] and f" On {', '.join(d['other_clones'])} this project's folder belongs to another repository."]
    return [told(), h.h2[f"Suggestions ({len(d['waiting'])})"],
        nothing("GitHub is being scanned. Open this page again in a moment." if d["scanning"] else "There are none. New decisions and questions are compared by themselves.") if not d["waiting"] else
        chosen_from(rows(d["waiting"], False, ""), (button([icon("link"), "Link"], does("link"), ".main"), button([icon("trash-can"), "Drop GitHub suggestions"], does("remove"), ".danger"))) if several else rows(d["waiting"], False, ""),
        d["linked"] and [h.h2[f"Linked ({len(d['linked'])})"], rows(d["linked"], True, "l")],
        d["scanned_at"] and h.details(".loose")[h.summary["What was compared"], h.p[about]]]


def views(project, tab, now, names, named=False, **more):
    """The menu of the lists or parts that a page shows one at a time, each with its number or None. The first needs no name in the address, unless named."""
    return h.nav(".views", aria_label="Show", **more)[(h.a(".sub" if "&" in key else "", {"href": project_link(project, tab + (f"&{key}" if at or named else ""))}, current(key == now))[h.span[name], n is not None and h.span(".count")[str(n)]] for at, (key, name, n) in enumerate(names))]


def sided(menu, *content):
    """A page with a menu on its left. On a phone the menu is above the content."""
    return h.div(".sided")[menu, h.div[content]]


def chosen_from(content, buttons):
    """A list with ticks, and above it what can be done with all that are ticked"""
    return h.div({"data-values": True, "data-choices": True})[h.div(".row.panel")[check("Select this page", data_all=True), h.span(".soft", data_count=True), buttons], content]


def paged_here(c, project, tab, found, draw, key=""):
    """A long list on a project's page. Its page number stands in the address, after a letter where the page has several lists."""
    words = [w for w in c.rest.split("&") if w]
    mine = [m[1] for w in words if (m := re.fullmatch(key + r"(\d{1,5})", w, re.A))]
    others = [w for w in words if not re.fullmatch(key + r"\d+", w, re.A)]
    return paged(found, page_number(mine[0]) if mine else 1, c.size, draw, lambda n: {"href": project_link(project, "&".join([tab, *others, *([f"{key}{n}"] if n > 1 else [])]))}, f"list{key}")


def where_decisions_stand(c, project, g, suggest=False):
    """What can be done about the current decisions. next: an open issue that nobody works on. stuck: a question to answer, on hold, or something else has to be done or looked at first."""
    tree = c.get("tree", project=project, suggest=suggest)
    every, asked, work = tree["decisions"], c.get("questions", project=project)["open"], c.get("work", project=project)
    busy = {i["issue"] for i in work["ongoing"] if i["issue"] and i["repo"] == g["repo"]}
    for e in every:
        e["questions"] = [q for q in asked if q["topic"] == e["topic"] or set(q["issues"]) & set(e.get("issues", ()))]
        e["holds"] = holds_on(g, e.get("issues"), e["topic"])
        e["blocks"] = [b for b in e["blocked"] if not b["done"]]                                                   # the issues that GitHub says come first
        e["waits"], e["again"] = [d["topic"] for d in e["depends"] if not d["done"]], [d for d in e["depends"] if d.get("changed")]
        e["free"] = [i for i in e["on_github"] if i["state"] == "open" and i["issue"] not in busy and not held(g, i["issue"]) and not any(b["of"] == i["issue"] for b in e["blocks"])]
        e["busy"] = any(i["issue"] in busy for i in e["on_github"])
    for e in tree.get("waiting", ()):                # imported and not kept, so it can't be built, wait or change yet
        e |= {"unkept": e["id"], "depends": [], "blocked": [], "questions": [], "holds": [], "blocks": [], "waits": [], "again": [], "busy": False, "free": [i for i in e["on_github"] if i["state"] == "open"]}
    newest = sorted(every, key=lambda e: (e["created_at"], e["id"]), reverse=True)
    ready = [e for e in newest if e["free"] and not (e["questions"] or e["waits"] or e["again"]) and not any(x["topic"] == e["topic"] for x in e["holds"])]
    return {"every": every, "waiting": tree.get("waiting", []), "kinds": tree.get("kinds", {}), "suggested": tree.get("suggested", []), "next": ready, "stuck": [e for e in newest if e["questions"] or e["waits"] or e["again"] or (e["holds"] or e["blocks"]) and e not in ready]}


def issue_of(every, g, b):
    """The decisions that an issue which blocks another one belongs to"""
    return [e for e in every if b["repo"] == g["repo"] and b["issue"] in e.get("issues", ())]


def dependency_tree(every, g, suggested=()):
    """The decisions that need another one or are needed, and {topic: those right below it}. root: nothing here comes before it"""
    named, below, needing = {e["topic"]: e for e in every}, {}, set()
    for e in every:
        first = [*(named[x["topic"]] for x in e["depends"] if not x.get("gone")), *(x for b in e["blocked"] for x in issue_of(every, g, b)), *(named[s["on"]] for s in suggested if s["topic"] == e["topic"])]
        for x in {x["topic"]: x for x in first if x is not e}.values():
            below.setdefault(x["topic"], []).append(e)
            needing.add(e["topic"])
    nodes, reached = [e for e in every if e["topic"] in below or e["topic"] in needing or e["depends"] or e["blocked"]], set()
    def reach(e):
        if e["topic"] not in reached:
            reached.add(e["topic"])
            for x in below.get(e["topic"], ()):
                reach(x)
    for first in (True, False):                     # GitHub and the decisions together can make a circle, which has no beginning
        for e in nodes:
            if e["topic"] not in needing if first else e["topic"] not in reached:
                e["root"] = True
                reach(e)
            else:
                e.setdefault("root", False)
    return nodes, below


def in_full(text, *more, soft_text=False):
    """A text in two lines, which a click opens in its place, with what else there is to say about it. The page leaves out "Show more" if nothing would come (READY in dashboard.js)."""
    more = [x for x in more if x]
    return h.details(".in-full", data_more=bool(more))[h.summary[h.span(".clip.soft" if soft_text else ".clip")[text], h.span(".whole")["Show more"], h.span(".less")["Show less"]], more]


def what_it_waits_for(project, every, e, apart=None):
    """What has to be done, looked at or answered before this decision can be built, each with its button. apart: a list that the buttons go into instead"""
    def settles(glyph, word, does):
        return button(word, does, ".link") if apart is None else apart.append(small_button(glyph, word, does, ".main"))
    named = {x["topic"]: x for x in every}
    first = [*(topic_button(project, x) for x in e["waits"]), *([issue_number(b["repo"], True, b["issue"]), f" {b['title']}"] for b in e["blocks"])]
    return [first and h.div(".row.waits")[tag("Waits for", alert=True), h.span[((n > 0 and ", ", x) for n, x in enumerate(first))]],
        [h.div(".waits")[tag("Check again", alert=True), in_full(f"It depends on {x['topic']}, which " + ("no longer applies." if x.get("gone") else f"changed. It says now: {named[x['topic']]['content']}"), soft_text=True),
            settles("check", "It still holds", runs("still-holds", project=project, topic=e["topic"], on=x["topic"], seen=None if x.get("gone") else named[x["topic"]]["id"]))] for x in e["again"]],
        [h.div(".waits")[h.div[tag("Open question", alert=True), q["topic"] != e["topic"] and small(" ", q["topic"])], in_full(q["question"], soft_text=True),
            h.a(href=project_link(project, "conflicts"))["Answers differ: choose one"] if q.get("conflict") else settles("reply", "Answer", opens("answer", project=project, id=q["id"]))] for q in e["questions"]]]


def tree_tab(c, p, after):
    """What somebody can do about the decisions, one list at a time. Every decision is in Agent Memory."""
    project, g, words = p["project"], c.get("github", project=p["project"]), c.rest.split("&")
    view = next((v for v, names in (("next", ("next", "not-built")), ("stuck", ("stuck", "on-hold")), ("depends", ("depends",)), ("pairs", ("pairs",))) if set(names) & set(words)), "")          # the second names are those of before 0.55.0
    d = where_decisions_stand(c, project, g, suggest=True)
    settings, asked = h.a(href=project_link(project, "settings&github"))["Settings"], c.get("questions", project=project)["open"]

    def about(e, *below):
        return h.li[h.div(".row")[topic_button(project, e["topic"]), e.get("area") and small(e["area"])], in_full(e["content"]), below]

    def ready(e):
        return about(e, (h.div(".row.on-github")[h.span[issue_number(g["repo"], True, i["issue"]), f" {i['title']}"], icon_button("circle-pause", f"Put #{i['issue']} on hold", opens("hold", project=project, issues=[i["issue"]], topic=e["topic"]))] for i in e["free"]))

    def stuck(e):
        return about(e, what_it_waits_for(project, d["every"], e), held_ones(project, g, e.get("issues"), e["topic"]))

    no_issue, closed = sum(not e.get("issues") for e in d["every"]), sum(bool(e["on_github"]) and all(i["state"] == "closed" for i in e["on_github"]) for e in d["every"])
    unknown = [f"{count(no_issue, 'decision')} without an issue" if no_issue else "", f"{count(closed, 'decision')} whose issue is closed" if closed else ""]
    connect = ["Connect GitHub in the ", settings, ", and you see here what can be built next."] if c.me["admin"] else "The admin can connect GitHub. Then you see here what can be built next."
    lists = {"next": ("Build next", "Decided, the issue is open, and nobody works on it. Tell an agent which one to start.", ready, "Nothing can be started: no decision has an open issue that is free." if g["connected"] else connect),
             "stuck": ("Stuck", "Waits for your answer or for another decision, or is on hold.", stuck, "Nothing is stuck."),
             "depends": ("Dependencies", "Build them in the order of the steps. What is further in needs the one above it, and moves to Build next by itself when the issues of that one are closed.", None,
                         "Nothing says that one of your decisions has to be built before another one." + ("" if g["connected"] else " For suggestions, connect GitHub.")),
             "pairs": ("GitHub issues", "Link a decision to the GitHub issue that it belongs to. Build next and Dependencies then follow that issue.", None, "")}
    why = {(s["topic"], s["on"]): s["why"] for s in d["suggested"]}
    nodes, below = dependency_tree(d["every"] + d["waiting"], g, d["suggested"])
    d["depends"] = [e for e in nodes if e["depends"] or e["blocked"] or any(e["topic"] == topic for topic, _ in why)]
    given, view = view, view or ("next" if not d["depends"] and (d["next"] or any(e["free"] for e in d["waiting"])) else "depends")            # what is there to see first. dashboard.js puts it in the address, so that the page stays on it
    pairs = c.get("pairs", project=project)
    d["pairs"] = pairs["waiting"]
    menu = views(project, "tree", view, ((key, name, len(d[key])) for key, (name, *_) in lists.items()), named=True, data_moved=None if given else project_link(project, f"tree&{view}"))
    top = [h.p(".says")[lists[view][1]], (d["kinds"] or asked) and h.p(".warn")["In order to work properly, the decision tree requires the ", h.a(href=project_link(project, "questions"))["open questions"], " to be validated"], trouble(g) and sync_line(c, project), view in ("next", "stuck") and says_so(project, g), pairs["scanning"] and view != "pairs" and pairs_row(c, project), not g["connected"] and view not in ("next", "pairs") and soft(connect)]
    end = not trouble(g) and sync_line(c, project)
    if view == "pairs":
        return sided(menu, top, pairs_list(c, project, pairs, after) if pairs["connected"] else nothing(connect), end)
    draw, empty = lists[view][2:]

    def label(e):
        return [(e["waits"] or e["blocks"]) and e not in d["next"] and tag("Waits", alert=True), e["again"] and tag("Check again", alert=True), e["questions"] and tag("Open question", alert=True), e["holds"] and hold_tag(),
            e in d["next"] and h.span(".tag.open")["Build next"], e["busy"] and tag("Being built"), e["on_github"] and all(i["state"] == "closed" for i in e["on_github"]) and tag("Issue closed"), e.get("unkept") and tag("Not kept yet")]

    def name(e):
        return h.b[e["topic"]] if e.get("unkept") else topic_button(project, e["topic"])

    def suggestion(e, above):
        """That e needs the one above it, which nobody has said yet, and what comes of it"""
        if above and (e["topic"], above["topic"]) in why:
            pair, new = [[e["topic"], above["topic"]]], [x["topic"] for x in (above, e) if x.get("unkept")]
            return h.div(".suggested")[h.p[tag("Suggested"), " ", why[e["topic"], above["topic"]]], h.p(".soft")[f"If you accept, {e['topic']} waits until {above['topic']} is done.", new and f" This also keeps {' and '.join(new)}, which {'was' if len(new) == 1 else 'were'} imported."],
                h.div(".row")[button([icon("check"), "Accept"], runs("suggested-depends", project=project, do="connect", pairs=pair)), button("Drop suggestion", runs("suggested-depends", project=project, do="leave", pairs=pair), ".link")]]

    def every_suggestion():
        """What was done just now, and one button for all of them"""
        a, sent = after.get("answer"), after.get("sent") or {}
        done = after.get("action") == "suggested-depends" and h.p(role="status")[{"connect": "Accepted", "leave": "Dropped", "back": "Suggested again"}[sent["do"]], f" {a['count']}", a.get("kept") and f", and kept {count(a['kept'], 'imported decision')}", ". ",
            sent["do"] == "leave" and button("Undo", runs("suggested-depends", project=project, do="back", pairs=sent["pairs"]), ".link")]
        involved = {x for pair in why for x in pair}
        new = sum(e["topic"] in involved for e in d["waiting"])
        return [done, why and h.div(".panel.unkept")[h.p[h.b[f"{count(len(why), 'suggestion')} on what has to be built first"], ". What you accept leaves only those in Build next that can really be started, and an agent that takes a later one is told what is missing."],
            len(why) > 1 and h.div[button(f"Accept all {len(why)}", runs("suggested-depends", project=project, do="connect", pairs=[list(pair) for pair in why]), ".main"), new > 0 and h.div(".soft")[f"This also keeps {'the' if new > 1 else 'the one'} {count(new, 'imported decision') if new > 1 else 'imported decision'} in them."]]]]

    def ask_for_order():
        """The way to suggestions that need more than reading texts"""
        return h.details(".loose", open=not nodes)[h.summary["Let an agent suggest what has to be built first"], h.p["It knows the code. Open an agent in the project's folder and give it this. What it finds appears here, and nothing counts before you accept it."],
            to_copy("Use the MemorAIse tool suggest_order: read the open GitHub issues of this project and the code, and say which issue can't be built or tested before another one is done. Leave out what is only about the same thing.", ".wraps")]

    imports = {i["id"]: i for i in c.get("proposals", project=project)["items"]} if d["waiting"] else {}

    def unkept(e):
        """The text of an imported decision, with why and where it is from. It has no page of its own before somebody keeps it."""
        i = imports.get(e["unkept"])
        return in_full(e["content"], *(i and [i["reason"] and soft("Why: ", i["reason"]), soft(found_in(i["found"], when(i["created_at"])), ".", i["decided_on"] and [" ", dated(i["kind"], i["decided_on"]), "."])] or []))

    def to_keep():
        """The imported decisions that could be built next if they were kept"""
        found = [e for e in d["waiting"] if e["free"]]
        return found and [h.h2[f"Not kept yet ({len(found)})"], soft("Imported decisions that name an open issue. Keep one, and it counts."), h.div("#same_ones", data_soon="now", data_soon_with=json.dumps({"project": project, "ids": [e["unkept"] for e in found]})),
            paged_here(c, project, "tree", found, lambda rows: h.ul(".panel.todo")[(h.li[h.div(".row")[h.b[e["topic"]], e["area"] and small(e["area"])], unkept(e),
                (h.div(".on-github")[issue_number(g["repo"], True, i["issue"]), f" {i['title']}"] for i in e["free"]),
                h.div(".row.settles")[button([icon("check"), "Keep"], runs("choose", project=project, do="keep", id=e["unkept"])), e["unkept"] in imports and button([icon("pen"), "Edit"], edits_here(project, imports[e["unkept"]])), button([icon("trash-can"), "Drop"], opens("drop-imported", project=project, ids=[e["unkept"]], topic=e["topic"]), ".danger")]] for e in rows)], "w")]

    steps = {}
    def step(e, seen=()):
        """How many have to be built before it, one after the other, and itself. 0 if its issues are closed"""
        if e["topic"] not in steps:
            before = [step(x, (*seen, e["topic"])) for x in nodes if e in below.get(x["topic"], ()) and x["topic"] not in seen]
            steps[e["topic"]] = 0 if e["on_github"] and all(i["state"] == "closed" for i in e["on_github"]) else 1 + max(before, default=0)
        return steps[e["topic"]]

    def branches(roots, drawn, above=None):
        """drawn: those that stand on this page already, as one can need several"""
        for e in roots:
            again, _ = e["topic"] in drawn, drawn.add(e["topic"])
            others = [b for b in e["blocks"] if not issue_of(d["every"], g, b)]
            yield h.li[h.div(".row")[step(e) > 0 and h.span(".step")[f"Step {step(e)}"], name(e), label(e)], suggestion(e, above), small("Its own branches are drawn above.") if again and below.get(e["topic"]) else None if again else unkept(e) if e.get("unkept") else in_full(e["content"]),
                not again and others and h.div(".soft")["Waits for ", ((n > 0 and ", ", issue_number(b["repo"], True, b["issue"]), f" {b['title']}") for n, b in enumerate(others)), "."],
                not again and below.get(e["topic"]) and h.ul[list(branches(below[e["topic"]], drawn, e))]]

    def legend():
        return h.details(".loose")[h.summary["What the labels mean"], h.dl[([h.dt[chip], h.dd[says]] for chip, says in (
            (h.span(".step")["Step 1"], "The order to build in. Step 1 comes first, and those with the same number can be built side by side."),
            (h.span(".tag.open")["Build next"], "It can be started now: its issue is open, and nothing is in the way."),
            (tag("Waits", alert=True), "Something that it needs isn't done yet."),
            (tag("Check again", alert=True), "A decision that it needs has changed. See under Stuck if it still holds."),
            (tag("Open question", alert=True), "An agent asked something about it, and waits for your answer."),
            (hold_tag(), "You or an agent stopped the work on it for now."),
            (tag("Being built"), "An agent works on its issue, or has a branch for it."),
            (tag("Issue closed"), "All its issues on GitHub are closed, so nothing waits for it any more."),
            (tag("Not kept yet"), "It was imported, and you haven't chosen yet. It doesn't count, and agents don't see it."),
            (tag("Suggested"), "Something says that it needs the one above it. It doesn't count before you accept it.")))]]
    return sided(menu, top,
        view == "next" and g["connected"] and any(unknown) and soft("Not here: ", " and ".join(filter(None, unknown)), ". MemorAIse! can't tell whether they were built."),
        view == "depends" and every_suggestion(), chosen(project, after),
        nothing(empty) if not d[view] else paged_here(c, project, "tree", [e for e in nodes if e["root"]], lambda rows: h.section(".panel.tree")[h.ul[list(branches(rows, set()))]]) if view == "depends" else paged_here(c, project, "tree", d[view], lambda rows: h.ul(".panel.todo")[map(draw, rows)]), view == "next" and to_keep(),
        view == "depends" and (h.div(".row")[button("Choose what depends on what", opens("choose-depends", project=project), ".main" if not d["depends"] else "")] if len(d["every"]) > 1 else soft("You can also choose it yourself, once you have kept at least two decisions.")),
        view == "depends" and [g["connected"] and ask_for_order(), legend()], end)


def were_moved(n, ticked, area, *one):
    """What a move did. What was in that area already didn't move, so it isn't counted as moved."""
    done = f"Moved {count(n, *one)} to {area}." if area else f"{count(n, *one)} {'has' if n == 1 else 'have'} no area now."
    if n == ticked:
        return done
    return f"{done} {count(ticked - n, 'other')} stayed where {'it was' if ticked - n == 1 else 'they were'}." if n else f"Nothing moved. {'It is' if ticked == 1 else 'They are'} there already."


def areas_tab(c, p, after):
    """Moves one or more entries to another area."""
    d = c.get("entries", project=p["project"])
    if not d["entries"]:
        return nothing("Nothing saved yet. When there are entries, you can move them between areas here.")
    moved = after.get("action") == "move-entries" and were_moved(after["answer"]["moved"], len(after["sent"]["ids"]), after["sent"]["area"], "entry", "entries")
    return h.div({"data-part": "area_list", "data-on": "query from", "data-with": json.dumps({"project": p["project"]}), "data-values": True, "data-choices": True})[
        soft("An area is a folder for several topics, such as frontend. Tick the entries that belong elsewhere, and choose where they go. What they say and their history stay the same. An entry with no area applies to the whole project."),
        h.div(".row.panel")[search_field("Find an entry", name="query"), choice([(ALL, "All areas"), ("", "No area"), *((a, a) for a in d["areas"])], ALL, name="from", aria_label="Show")],
        h.div(".row.panel.moving")[check("Select this page", data_all=True), h.span(".soft", data_count=True), h.span["Move to"], name_list("area", "an area", d["all_areas"], ALL, "No area"),
            button("Move", runs("move-entries", project=p["project"]), ".main"), said(moved)],
        area_list(c, p["project"])]


def area_list(c, project, query="", page="1", changed="", **filters):
    """The entries to move. Nothing moves that is not in sight, so another page starts without ticks."""
    text, area, at = query.strip().lower(), filters.get("from", "*"), 1 if changed else page_number(page)
    found = [e for e in c.get("entries", project=project, area=None if area == "*" else area)["entries"] if text in f"{e['topic']} {e.get('area') or 'no area'} {e['content']}".lower()]
    row = lambda e: h.li[h.input(f"#tick-{e['id']}", type="checkbox", name="ids", value=str(e["id"])),
        h.div[h.div(".row")[h.label(for_=f"tick-{e['id']}")[e["topic"]], tag(e.get("area") or "No area")], in_full(e["content"], e.get("reason") and soft("Why: ", e["reason"]), soft_text=True)]]
    return h.div("#area_list", aria_live="polite")[h.input(type="hidden", name="page", value=str(at)), paged(found, at, c.size, lambda rows: h.ul(".list.ticked", data_ticks=True)[map(row, rows)], turns) if found else h.div(data_ticks=True)[h.p(".soft")["Nothing matches."]]]


def state_of(k):
    """Whether a computer is connected to a project. The connect command reports to the server when it ends, so this doesn't wait for an agent."""
    if k.get("refused_at"):
        return h.span(".bad")["An agent was refused ", when(k["refused_at"]), ", because the project file in its folder is an old one. Run the connect command there again."]
    if k.get("failed"):
        return h.span(".bad")[(f"{f['name']} could not be connected: {f['why']}. " for f in k["failed"]), "Run the connect command there again."]
    return "Not connected yet" if not k.get("has_file") else ["Disconnected with the command, last used ", when(k["last_used"])] if k["last_used"] and k.get("disconnected") else ["Connected, last used ", when(k["last_used"]), not k.get("started", True) and ". Next, open an agent in the project's folder"] if k["last_used"] else "Its file was created. Next, run the connect command in the project's folder there."


def computers(c, project, **_):
    """While something is still to come from one of them, dashboard.js asks again, so a new connection shows by itself."""
    found = c.get("open", project=project)["computers"]
    return h.div("#computers", data_soon=not all(k["last_used"] and not k["failed"] for k in found) or not found, data_soon_with=json.dumps({"project": project}))[computer_cards(found, state_of)]


def key_of(g):
    return "-".join(str(e["id"]) for e in g["entries"])


def compared(text, others):
    """The text, with the words marked that the other one doesn't have. So a draft that lost or added something shows it."""
    words = lambda x: re.findall(r"\w+(?:[.,:/@-]\w+)*", x.replace("\u2019", "'"))
    known = {w.lower() for x in others for w in words(x)}
    return [h.mark[x] if n % 2 and x.lower() not in known else x for n, x in enumerate(re.split(r"(\w+(?:[.,:/@-]\w+)*)", text.replace("\u2019", "'")))]


# Little words that a rewritten sentence may change without another meaning. "Not", "only" or "because" aren't among them
LITTLE = set("a an the is are was were be been it its this that these those they them there their he his she her of to in on at by for from with and or as so do does did has have had will can also which who "
             "il lo la i gli le un una uno di da del della dei delle in nel nella su sul al alla ai alle per con e o ed che si è sono ha hanno el los las en y se un der die das und ist".split())
SPOKEN = dict(zip("0 1 2 3 4 5 6 7 8 9 10".split(), "zero one two three four five six seven eight nine ten".split()))
FACT = re.compile(r"[~%]?[\w#./@%:-]*(?:[\d_/#@]|\w\.\w|[a-z][A-Z]|[A-Z]{2})[\w./#@%:-]*")


def left_out(text, other):
    """What has to stay as it is, and is in the text but not in the other one: numbers, dates, issues, files, addresses, and names such as SQLite"""
    has = lambda f: re.search(r"(?<!\w)" + re.escape(f) + r"(?!\w)", other, re.I) or f in SPOKEN and re.search(rf"\b{SPOKEN[f]}\b", other, re.I)
    return [f for f in dict.fromkeys(f.strip("./:,-") for f in FACT.findall(text)) if f and not has(f)]


def one_reason(reasons):
    """The reasons of several entries as one: each sentence once, and last, in one sentence, the files in which they were found"""
    files, rest = {}, []
    for s in (s for r in dict.fromkeys(filter(None, reasons)) for s in re.split(r"(?<=[.!?])\s+", r.strip())):
        if m := re.fullmatch(r"(Found in (?:[\w'-]+ )*)((?:[\w./~-]+\.\w+(?:, and |, | and )?)+?)\.?", s):
            files.setdefault(m[1], []).extend(re.split(r", and |, | and ", m[2]))
        elif s not in rest:
            rest.append(s)
    listed = lambda names: " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))
    return " ".join([s if s[-1:] in ".!?" else s + "." for s in rest] + [f"{of}{listed(list(dict.fromkeys(names)))}." for of, names in files.items()]) if len(rest) + len(files) > 1 else " ".join(dict.fromkeys(filter(None, reasons)))


def closely(text, other, near_by=2):
    """The text, with the words marked that the nearest sentences of the other one don't have. A number that moved to another sentence shows too, which compared() doesn't see. near_by: how many sentences to look at, None for all, as when one long sentence became several."""
    word = r"\w+(?:[.,:/@_'-]\w+)*"
    same = lambda w: w if re.search(r"\d|\W", w) else w[:5]
    of = lambda x: [same(w.lower()) for w in re.findall(word, x)]
    parts = lambda x: re.split(r"(?<=[.!?])(\s+)|(\n+)", x.replace("\u2019", "'"))
    there = [set(of(s)) for s in parts(other) if s and s.strip()]
    def marked(s):
        mine = {w for w in of(s) if w not in LITTLE}
        near = set().union(*sorted(there, key=lambda t: -len(t & mine))[:near_by])
        return [h.mark[x] if n % 2 and x.lower() not in LITTLE and same(x.lower()) not in near and not (SPOKEN.get(x) in near or x.lower() in SPOKEN.values() and any(SPOKEN.get(w) == x.lower() for w in near)) else x for n, x in enumerate(re.split(f"({word})", s))]
    return [marked(s) if s.strip() else s for s in parts(text) if s]


def only_here(text, others):
    """The text, with the words marked that none of the texts beside it has"""
    return closely(text, "\n".join(others), None) if others else text


# Words that decide what a sentence means. A clearer text has each as often as the old one
FIRM = set("not no never none only unless without because since until except always must may can cannot nothing nobody before after also if non mai solo perché senza se prima dopo anche sempre deve può sin nunca porque si ne pas jamais seulement sans nicht nie nur ohne weil wenn".split())


def firm_words(text):
    return collections.Counter("not" if w.endswith("n't") else w for w in re.findall(r"[\w'-]+", text.lower().replace("\u2019", "'")) if w in FIRM or w.endswith("n't"))


def other_meaning(old, new, each=False):
    """A warning if words such as "not" or "only" are gone or new. each: also if one is there less or more often"""
    a, b = firm_words(old), firm_words(new)
    lost, more = [sorted(x) for x in ((a - b, b - a) if each else (set(a) - set(b), set(b) - set(a)))]
    said = lambda words, what: words and f"{', '.join(f'“{w}”' for w in words)} {'is' if len(words) == 1 else 'are'} {what}"
    return (lost or more) and warn(h.b["This may change the meaning: "], " and ".join(filter(None, [said(lost, "gone"), said(more, "new")])), ".")


def kept_facts(old, new, of="texts"):
    """Whether the draft still has what must not get lost, in words"""
    lost, more = left_out(old, new), left_out(new, old)
    if not lost and not more:
        return soft(f"Every number, date, issue and file name of {'your text' if of == 'text' else 'the old texts'} is in it.")
    return warn(lost and [h.b["Missing in the new text: "], ", ".join(lost), ". "], more and [h.b["Only in the new text: "], ", ".join(more), ". "], "You can correct it before you save." if of == "text" else "You can correct it before you accept.")


def drafting(c, project, page_left=None, clear=None, **_):
    """What the text model is doing. While it works, dashboard.js asks again, and draws the page anew when something is ready, unless the person is in the middle of something there."""
    m = c.get("drafting", project=project)
    had = page_left if page_left is not None else m.get("left", 0) if m.get("ready") else "all"
    name = m.get("name", "")
    soon = {"data-soon": True, "data-soon-with": json.dumps({"project": project, "page_left": had, "clear": clear})}
    if not m:
        return h.div("#drafting")
    if m["problem"]:
        return h.div("#drafting", soon)[warn(h.b[f"{m['name']} can't write now. "], m["problem"], "."), m["ready"] and h.div(".row")[button("Try again", runs("write-drafts", project=project) if clear is None else runs("clearer-texts", project=project, write=True, without=clear))]]
    if not m["ready"]:
        return h.div("#drafting", soon)[h.p(role="status")[f"{m['name']}, which writes one clear text for each suggestion, is being downloaded", m["percent"] is not None and f": {m['percent']}%", ". Until then this page works without it."]]
    if had == "all":
        return h.div("#drafting")[h.p(role="status")[f"{name} is ready to write. ", button("Go on", {"data-again": True}, ".main")]]
    fresh = m["left"] != had and button("Show what is ready", {"data-again": True, "data-redraws": True})
    if m["left"]:
        return h.div("#drafting", soon)[h.p(role="status")[f"{m['name']} is reading the topics and writing suggestions: {m['left']} to go. ", fresh]]
    return h.div("#drafting", soon if had else {})[bool(had) and h.p(role="status")["The suggestions are ready. " if clear is None else "Done for now. ", fresh]]


TOPIC_AND_AREA = "A topic is one subject with one current entry, such as a decision. An area is a folder for several topics."


def topics_tab(c, p, after):
    a, sent = after.get("answer"), after.get("sent")
    told = {"accept-suggestions": lambda: [f"Accepted {count(len(a['accepted']), 'suggestion')}: {', '.join(a['accepted'])}.", [f" Not applied: {x}." for x in a["problems"]]], "merge-topics": lambda: f"Accepted 1 suggestion: {a['topic']}.",
            "edit-suggestion": lambda: "Your changes to the suggestion are undone." if sent.get("back") else "Your changes are kept with the suggestion. It counts only when you accept it.",
            "save": lambda: f"The new text of {sent['topic']} is saved.",
            "share-area": lambda: [f"{count(len(sent['ids']), 'topic')} put in {sent['area']}.", a["left"] > 0 and f" {count(a['left'], 'topic')} of that group stayed as before, and can be found under Left as they are."]}.get(after.get("action"))
    many = p["topics"] > 500                                                # comparing all with all then takes seconds
    return [told and h.p(role="status")[told()],
        h.div("#topic_suggestions", data_now=True, data_with=json.dumps({"project": p["project"], "rest": c.rest}))[h.p(role="status")[f"Comparing {p['topics']} topics..."]] if many else topic_suggestions(c, p["project"], c.rest)]


def topic_suggestions(c, project, rest="", **_):
    """A dry run: which topics could be one, what each would then say, and which could share an area. The embedding model finds them. Nothing counts before a person accepts it."""
    c.rest, d = rest, c.get("compare-topics", project=project)
    if d["to_draft"] and d["text_model"]["ready"] and not d["text_model"]["left"] and not d["text_model"]["problem"]:
        c.get("write-drafts", project=project)                  # by itself: texts one below the other help nobody
    view = next((v for v in ("area", "clear", "apart") if v in c.rest.split("&")), "merge")
    if view == "clear":
        return clearer(c, project, sorted({e["id"] for g in d["merge"] for e in g["entries"]}))
    mark = lambda what, g, back=False: {"data-alone": True} | runs("keep-apart", project=project, what=what, ids=[e["id"] for e in g["entries"]], back=back)

    def topic(e, ticks):
        what = h.details[h.summary[h.b[e["topic"]], " ", tag(KINDS[e["kind"]]), e.get("area") and [" ", tag(e["area"])], h.span(".excerpt.soft")[" ".join(e["content"].split())[:200]]],
            h.p(".text")[e["content"]], e.get("reason") and soft("Why: ", e["reason"]), soft(signed(e), ".")]
        return h.li[ticks and h.input(type="checkbox", name="ids", value=str(e["id"]), checked=True, aria_label=f"Include {e['topic']}"), what]

    def suggestion(g):
        names, drafted = ", ".join(e["topic"] for e in g["entries"]), bool(g["draft"]) and not g.get("edited")
        key, old, new = key_of(g) + "~draft" * drafted, g["all"], g["content"]
        text = lambda x, other: h.p(".text")[closely(x, other) if drafted else x]
        edit, apart = button([icon("pen"), "Edit"], goes(project_link(project, "suggestion&" + key_of(g)))), button("Keep apart", mark("merge", g))
        return h.section(".panel.group")[h.b[f"These {len(g['entries'])} topics seem to be about the same thing:"], h.div(".two.becomes")[
                h.div[h.div(".soft")[f"Now: {len(g['entries'])} topics"], ([h.b[e["topic"]], e.get("area") and [" ", tag(e["area"])], text(e["content"], new)] for e in g["entries"])],
                h.div(".suggested-text" if drafted or g.get("edited") else "")[h.div(".soft")[h.b["Suggested text"] if drafted or g.get("edited") else "If you accept: 1 topic", g.get("edited") and [" ", tag("Changed by you")], [" ", tag("By " + model["name"]) if drafted else tag("Being rewritten") if g["writing"] else tag("Not rewritten, only put together") if not g.get("edited") else None]], h.b[g["topic"]], g["area"] and [" ", tag(g["area"])],
                    h.p(".soft", role="status")[f"{model['name']} is writing one clear text of these. It appears here by itself."] if g["writing"] else [text(new, old), drafted and kept_facts(old, new)], g["reason"] and soft("Why: ", g["reason"])]],
            g["opposed"] and not g.get("edited") and warn("These may contradict each other, so there is no draft. Choose Edit and leave only what counts."),
            h.div(".row")[edit, apart] if g["writing"] else h.div(".row")[check("Select", name="ids", value=key, aria_label=f"Select {names}"), button("Accept suggestion" if drafted or g.get("edited") else "Accept as it is", {"data-alone": True} | runs("accept-suggestions", project=project, ids=[key]), ".main" if drafted or g.get("edited") else ""), edit, apart]]

    def area_choice(g):
        """The suggested area is chosen already and stands first. Then, from A to Z, the other names that fit, the areas there are, and those suggested for other groups."""
        names = sorted({*g["areas"], *areas, *(o["area"] for o in d["area"])} - {"", g["area"]})
        others = sum(o["area"] == g["area"] for o in d["area"]) - 1
        about = "No name fits well enough, so choose one." if not g["area"] else [("This area exists already" if g["area"] in areas else f"A new area, named by {model['name']}" if g["by_model"] else "A new area"), others > 0 and f", also suggested for {count(others, 'other group')}", "."]
        return [h.div(".row.into")[h.b[f"The model suggests grouping these {len(g['entries'])} topics under the area" if g["area"] else f"The model suggests grouping these {len(g['entries'])} topics. Choose an area for them:"],
                    h.div(role="group", aria_label="Area")[name_list("area", "an area", [*filter(None, [g["area"]]), *names], g["area"], notes={n: "new" for n in [g["area"], *names] if n not in areas})]],
                soft(about, " Tick the topics that belong there, or choose another area. A topic without a tick stays as it is.")]

    def group(g):
        n = len(g["entries"])
        if view == "area":
            return h.section(".panel.group", {"data-values": True, "data-moves": True})[area_choice(g), h.ul(".list.proposed")[(topic(e, True) for e in g["entries"])],
                h.div(".row")[button(f"Put {n} topics in {g['area'] or 'an area'}", runs("share-area", project=project, of=[e["id"] for e in g["entries"]]), ".main"), button("Leave all as they are", mark("area", g))]]
        return h.section(".panel.group")[h.ul(".list.proposed")[(topic(e, False) for e in g["entries"])],
            h.div(".row")[button([icon("rotate-left"), "Suggest again"], mark(g["what"], g, True)), small("Text kept" if g["what"] == "clear-no" else "Kept as separate topics" if g["what"] == "merge" else "Not grouped in one area", f" by {g['by']}, ", when(g["at"], "day"))]]
    areas, model = view == "area" and all_areas(c, project), d["text_model"]
    fewer = sum(len(g["entries"]) - 1 for g in d["merge"])
    waits = d["compared"] < d["topics"] and not d["off"]
    empty = {"merge": "No two topics say nearly the same." if not waits else "Nothing found yet.", "apart": "Nothing was left as it is.",
             "area": "No other topics seem to belong together." if d["related"] else "This needs EmbeddingGemma. The built-in model can't tell well enough which topics are related. Run the setup again to install it."}[view]
    if d["off"] and view != "apart":
        empty = "Nothing is suggested, because no model compares the topics by meaning. To change that, run the setup on the server."
    about = {"merge": "These are only suggestions: each counts when you accept it. The new entry then replaces the others, which stay in the history. " + (model["name"] + " reads the old texts and writes one clear text. It can make mistakes, so compare the two sides: what only one of them says is marked." if model and model["ready"] else "It has all their texts, one below the other, so choose Edit and leave only what counts." + ("" if model else f" The optional text model writes one clear text instead. To install it, run the setup again and say yes to it.")),
             "area": "The topics in each group seem to belong to one part of the project. Each stays a topic of its own, so their number stays the same. Only the area changes.",
             "apart": "What you kept as it is. If one of these entries changes, it is compared again."}[view]
    shown = d[view] and paged_here(c, project, "settings", d[view], lambda rows: h.div(data_ticks=True)[map(suggestion, rows)] if view == "merge" else map(group, rows))
    return h.div("#topic_suggestions")[h.p(".counted")[h.b[f"{count(d['topics'], 'topic')} now"], view == "merge" and fewer > 0 and [", ", h.b[str(d["topics"] - fewer)], " if you accept ", f"all {len(d['merge'])} suggestions" if len(d["merge"]) > 1 else "the suggestion"], "."], soft(TOPIC_AND_AREA),
        waits and h.p(role="status")[f"The local AI has read {d['compared']} of {d['topics']} topics. It reads the rest in the background, so open this page again in a moment. If the number stays, see whether search by meaning is on: the Projects page says so."],
        h.h2[f"{TOPIC_LISTS[view]} ({len(d[view])})"], soft(about), view != "apart" and [drafting(c, project)],
        nothing(empty) if not shown else chosen_from(shown, button("Accept suggestions", runs("accept-suggestions", project=project), ".main")) if view == "merge" and len(d["merge"]) > 1 else shown]


def clearer(c, project, without):
    """Topics that stand alone, with a text that the text model made clearer. It reads a few at a time, as long as somebody has the page open and hasn't enough to look at."""
    d = c.get("clearer-texts", project=project, without=without)
    if (m := d["text_model"]) and m["ready"] and not m["left"] and not m["problem"] and not d["full"] and d["read"] < d["long"]:
        d = c.get("clearer-texts", project=project, without=without, write=True)
    def one(x):
        e = x["entry"]
        whole = {"project": project, "topic": e["topic"], "reason": e.get("reason", ""), "kind": e["kind"], "area": e.get("area", ""), "replaces": e["id"]}
        return h.section(".panel.group")[h.b[e["topic"]], " ", tag(KINDS[e["kind"]]), e.get("area") and [" ", tag(e["area"])], h.div(".two.becomes")[
                h.div[h.div(".soft")["Text now"], h.p(".text")[closely(e["content"], x["content"], None)]],
                h.div(".suggested-text")[h.div(".soft")[h.b["Suggested text"], " ", tag("By " + m["name"]) if m else None], h.p(".text")[closely(x["content"], e["content"], None)]]],
            h.div(".row")[button("Accept suggestion", runs("save", {"conflict": "This entry was changed in the meantime. Reload the page."}, **whole, content=x["content"]), ".main"), button([icon("pen"), "Edit"], opens("edit-clearer", project=project, id=e["id"])),
                button("Keep my text", runs("keep-apart", project=project, what="clear-no", ids=[e["id"]]))]]
    if not m:
        state = "This needs the optional text model. To install it, run the setup again and say yes to it."
    elif not d["long"]:
        state = "No text has a sentence so long that it is worth it."
    else:
        state = [f"Read {d['read']} of {count(d['long'], 'long text')}. ", d["full"] and d["read"] < d["long"] and "It reads on when you have settled some of these. "]
    return h.div("#topic_suggestions")[h.h2[f"{TOPIC_LISTS['clear']} ({len(d['suggested'])})"],
        soft(f"{m['name'] if m else 'The text model'} reads the texts with long sentences and suggests a clearer one. Only what differs is marked. Where the result lost something or isn't clearer, nothing is suggested, and that is often so. Nothing changes before you accept, and the old text stays in the history."),
        h.p(".counted")[state], m and drafting(c, project, clear=without),
        d["suggested"] and paged_here(c, project, "settings", d["suggested"], lambda rows: map(one, rows))]


def edit_clearer(c, project, id):
    """The suggested text, to change before it is saved"""
    x = next((x for x in c.get("clearer-texts", project=project)["suggested"] if x["entry"]["id"] == id), None)
    if not x:
        raise c.problems("This entry was changed in the meantime. Close this and reload the page.")
    e = x["entry"]
    return ask("Edit suggested text", "Save this text", runs("save", {"conflict": "This entry was changed in the meantime. Close this and reload the page."}, project=project, topic=e["topic"], kind=e["kind"], area=e.get("area", ""), replaces=id),
        with_rewrite(c, project, text_field("Suggested text", "content", x["content"])), reason_field(e.get("reason", "")), version(e["content"], None, signed(e), above="Text now"), name=e["topic"], text="Your text becomes the current one. The old one stays in the history.")


def suggestion_tab(c, p, after):
    """Changes one suggestion before it counts: which topics are in it, and the name, area and text of the entry they become."""
    project, d = p["project"], c.get("compare-topics", project=p["project"])
    g = next((g for g in d["merge"] if key_of(g) in c.rest.split("&")), None)
    if not g:
        return nothing(["This suggestion changed in the meantime, or was accepted. ", h.a(href=project_link(project, "settings&topics"))["See all suggestions"], "."])
    ids, found = [e["id"] for e in g["entries"]], c.get("entries", project=project)
    kind, back = g["entries"][0]["kind"], goes(project_link(project, "settings&topics"))
    return [h.h2["Edit suggestion"], soft("No entry changes before you accept it."),
        h.form(".panel", {"data-values": True, "data-part": "suggested_text", "data-on": "ids use"} | runs("merge-topics", project=project, was=ids) | back)[
            titled("Topics that become one", pick([(e["id"], e["topic"]) for e in found["entries"] if e["kind"] == kind], ids, "ids", "Choose topics", "{n} topics", "Find a topic")),
            h.div(".pair.fields")[titled("New topic", name_list("topic", "a topic", [g["topic"], *sorted({e["topic"] for e in g["entries"]} - {g["topic"]})], g["topic"])),
                titled("Area", name_list("area", "an area", found["all_areas"], g["area"], "No area"))],
            suggested_text(c, project, ids, content=g["content"], reason=g["reason"], draft=g["draft"], use="draft" if g["draft"] and not g.get("edited") else "*"),
            foot(h.button(".main")["Accept suggestion"], button("Save for later", runs("edit-suggestion", project=project, was=ids) | back),
                g.get("edited") and button("Undo my changes", {"data-alone": True} | runs("edit-suggestion", project=project, ids=ids, back=True) | back))]]


def suggested_text(c, project, ids=(), use="*", content="", reason="", changed="", draft="", rewrite=False, waiting=False, now=False, **_):
    """The text of the new entry, above what the topics say now. It starts again when somebody chooses other topics or another text.
    waiting: it is made from imported items with the same topic, so they are called by where they come from. now: the text model starts by itself, as this is all that the window is for."""
    ids = {int(i) for i in ids}
    found = waiting_ones(c, project, ids) if waiting else [e for e in c.get("entries", project=project)["entries"] if e["id"] in ids]
    called = {e["id"]: f"text {n}, {e['found'] or e['author']}" if waiting else e["topic"] for n, e in enumerate(found, 1)}
    if rewrite:
        content = draft = c.get("draft-merge", project=project, ids=sorted(ids), waiting=waiting)["content"]
        use = "draft"
    if changed and not waiting and not (changed == "use" and draft):
        draft = next((g["draft"] for g in c.get("compare-topics", project=project)["merge"] if {e["id"] for e in g["entries"]} == ids), "")
    use = use if any(str(e["id"]) == use for e in found) or draft and use == "draft" else "*"
    if changed:
        these = [e for e in found if use in ("*", "draft", str(e["id"]))]
        content, reason = "\n".join(dict.fromkeys(e["content"] for e in these)), one_reason([e.get("reason") for e in these])
        content = draft if use == "draft" else content
    model = c.get("drafting", project=project)
    return h.div("#suggested_text", aria_live="polite")[
        h.input(type="hidden", name="draft", value=draft),
        h.label["Start from", choice([*([("draft", "The suggested text, which can have mistakes")] if draft else []), ("*", "All texts, one below the other"), *((str(e["id"]), f"Only {called[e['id']]}") for e in found)], use, name="use"), small("This starts the text below again.")],
        text_field("Text", "content", content, "Leave only what counts."),
        not draft and len(found) > 1 and found[0]["kind"] != "question" and model.get("ready") and h.div(".row")[button([icon("pen"), "Write one clear text"], {"data-field": "content", "data-by-itself": now, "data-rewrite": f"{model['name']} is writing. If it has to start first, this takes a little longer."}), h.span(".soft", role="status")],
        use == "draft" and [soft(f"Suggested by {model.get('name', 'the text model')}. It can have mistakes. Below, the words that it left out or changed are marked."), other_meaning("\n".join(e["content"] for e in found), content), kept_facts("\n".join(e["content"] for e in found), content)],
        reason_field(reason),
        h.h3["What they say now"], (version(h.p(".text")[closely(e["content"], content)] if use == "draft" else e["content"], e.get("reason"), found_in(e["found"], when(e["created_at"])) if waiting else signed(e), above=h.b[called[e["id"]].capitalize() if waiting else e["topic"]]) for e in found)]


TOPIC_LISTS = {"merge": "Merge into one topic", "area": "Group in an area", "clear": "Clearer texts", "apart": "Left as they are"}
SETTINGS = {"brief": "Brief", "github": "GitHub", "topics": "Topics", "models": "Local models", "import": "Import", "computers": "Computers", "more": "More", "about": "About MemorAIse!"}
HOME = "https://github.com/andreamoro/MemorAIse"


def settings_tab(c, p, after):
    name, admin, now = p["project"], c.me["admin"], next((w for w in c.rest.split("&")[:1] if w in SETTINGS), "brief")
    def github():
        g = c.get("github", project=name)
        return [h.p[["Connected to ", h.a(href=f"https://github.com/{g['repo']}", target="_blank", rel="noreferrer")[g["repo"]], f", {'with a token' if g['has_token'] else 'without a token'}. The Work page shows its open issues. "] if g["connected"] else
                "Not connected. When it is, the Work page shows the repository's open issues, with the questions and decisions that belong to them. ", f"MemorAIse! reads them, and sets the label “{g['label']}” on issues that are on hold here. It changes nothing else on GitHub." if g["label"] else "MemorAIse! only reads them, and changes nothing on GitHub." if g["connected"] else "Choose below what MemorAIse! may do there."],
            g["connected"] and h.div(".panel")[sync_line(c, name, g | {"stamp": None}), h.div(".row")[button([icon("magnifying-glass"), "Check GitHub now"], runs("check-github", project=name)), after.get("action") == "check-github" and not g["problem"] and said("Checked. Every issue was read again.")]],
            connect_github(c, name, g) if admin else soft("Only the admin can change this.")]
    def more():
        return [h.h2["Navigation bar"], hide_start(c), soft("For all projects, in this browser."),
            admin and [h.h2["Delete project"], h.p["Deletes the project's memory, with every entry and its history, and makes the project files stop working. Other projects aren't affected."],
            button("Delete this project", opens("delete", project=name), ".danger")]]
    def about():
        version = c.browser.get("version") or ""
        out = lambda address, text, says: h.div[h.a(href=HOME + address, target="_blank", rel="noreferrer")[text], soft(says)]
        return [h.p["You use version ", h.b[version], ". MemorAIse! is open source."] if version else None, h.div(".panel")[
            out("", "MemorAIse! on GitHub", "The code, new versions and the guide."),
            out("/discussions", "Discussions", "For questions and ideas."),
            out(f"/issues/new?template=bug.yml&version={quote(version)}", "Report a bug", "Opens a form on GitHub with your version filled in. Nothing else is sent. It is public, so leave out passwords, tokens and private texts.")]]
    part = {"brief": lambda: edit_brief(p, after), "github": github, "topics": lambda: topics_tab(c, p, after), "import": lambda: [h.h2["From a file"], import_file(c, name), h.h2["From an agent"], from_agent(c, p)], "models": lambda: [h.p["They run on the server's computer, and all projects share them."], models(c)],
            "computers": lambda: [computers(c, name), button([icon("computer"), "Change this in Access"], goes("#/?access"))], "more": more, "about": about}[now]
    chosen = f"topics&{next((v for v in TOPIC_LISTS if v in c.rest.split('&')), 'merge')}" if now == "topics" else now
    menu = [x for key, label in SETTINGS.items() for x in [(key, label, None), *((f"topics&{v}", part_, None) for v, part_ in TOPIC_LISTS.items() if key == now == "topics")]]         # the lists of the topics stand below them, so that there is one menu
    return sided(views(name, "settings", chosen, menu), part())


def delete(c, project):
    return ask("Delete this project?", "Delete for good", runs("delete", project=project) | goes("#/"), field(f"Type {project} to confirm", "typed", data_same=project),
        name=project, text="This can't be undone, except from a backup.", danger=True)


TABS = {"start": ("Quick start", start_tab, "rocket"), "entries": ("Agent Memory", entries_tab, "thumbtack"), "tree": ("Decision tree", tree_tab, "sitemap"), "questions": ("Questions", questions_tab, "circle-question"), "work": ("Work", work_tab, "hammer"),
        "conflicts": ("Conflicts", conflicts_tab, "code-compare"), "activity": ("Agent activity", activity_tab, "robot"), "areas": ("Areas", areas_tab, "layer-group"), "settings": ("Settings", settings_tab, "gear"),
        "suggestion": ("Edit suggestion", suggestion_tab, None),                  # from the Settings
        "doubles": ("Remove the duplicates", doubles_tab, None)}                    # from Questions


# ---------------------------------------------------------------- computers and their projects

def unused_soon(c, **_):
    """Checked quietly while the Access page is open: whether anything changed on a computer, so the page shows it by itself. Always, because right after Allow there is no file yet that could be waited for."""
    computers = c.get("computers")["computers"]
    state = [[k["id"], p["project"], p["has_file"], bool(p["last_used"]), bool(p["disconnected"]), bool(p["refused_at"]), p["failed"], p["agents"]] for k in computers for p in k["projects"]]
    return h.div("#unused-soon", data_soon=True, data_state=json.dumps(state))


def access(c, after):
    d = c.get("computers")
    computers, possible, shown = d["computers"], d["possible"], c.browser.get("shown") or []
    is_here = lambda k: k["name"].lower() == c.here.lower()
    here, others = next((k for k in computers if is_here(k)), None), [k for k in computers if not is_here(k)]

    few = len(others) < 5                                       # then all of them show, without choosing first
    has = {p["project"]: p for p in here["projects"]} if here else {}
    mine = [has.get(p, {"project": p}) for p in here["possible"]] if here else []
    needs = lambda p: not p.get("last_used") or p.get("disconnected") or p.get("refused_at") or p.get("failed")
    unused = [p for p in mine if needs(p)]
    waiting = [p for p in unused if p.get("refused_at") or p.get("failed")] or [p for p in unused if p.get("has_file") and not p.get("last_used")] or (unused if len(unused) == 1 else [])      # these show the command itself, as it is the next step

    def project(k, p, allowed):
        values, next_one = {"id": k["id"], "project": p["project"]}, k is here and p in waiting
        return h.li(data_project=p["project"])[h.div(".row.between.tight")[h.div[p["project"], h.div(".soft")["Not connected yet" if next_one and not p.get("refused_at") and not p.get("failed") else state_of(p)], "imports" in p and import_flags(p)], h.div(".row.tight")[
            not next_one and needs(p) and button("Connect", opens("connect-computer", project=p["project"], computer=k["name"], here=k is here)),
            glyph_button("download", "Create a new file", opens("new-file", **values, name=k["name"])) if p.get("has_file") else glyph_button("download", "Download a file instead", opens("project-file", **values, allow=not allowed)),
            k is here and allowed and glyph_button("link-slash", "Remove access", opens("remove-access", **values), ".danger")]],
            next_one and h.div(".next")[h.b[f"{'To repair it' if p.get('refused_at') or p.get('failed') else 'Next'}: open a terminal in the folder of {p['project']}, and run this"], system_choice(), command(connect_command(c.origin)),
                soft("If no agent is connected there yet, it asks which ones to connect. If it shows a code, allow it at the top of this page. When it's done, this page says so by itself.")]]

    def computer(k, projects):
        has = [p["project"] for p in k["projects"]]
        return h.li({"data-id": str(k["id"]), "data-find": f"{k['name']} {k['person'] or ''}", "data-here": few or k is here or any(p["refused_at"] for p in k["projects"])})[h.div[
            h.div(".row.between.tight")[h.div[h.b[icon("laptop"), " ", k["name"]], k is here and [" ", tag("This computer")], k["person"] and h.div(".soft")[f"Belongs to {k['person']}"]],
                h.div(".row.tight")[any(p["has_file"] for p in k["projects"]) and button([icon("robot"), "Missing an agent?"], opens("missing-agent", id=k["id"])),
                    glyph_button("right-left", "I'm on another computer", opens("other-computer")) if k is here else glyph_button("list-check", "Choose projects", opens("choose-projects", id=k["id"])),
                    glyph_button("trash-can", "Remove this computer", opens("remove-computer", id=k["id"], name=k["name"]), ".danger")]],
            h.ul(".files")[(project(k, p, p["project"] in has) for p in projects)] if projects else soft("No projects yet.")]]

    allowed = after.get("action") == "allow-computer" and f"{after['sent']['name']} is allowed{'' if after['sent']['project'] else ', without pairing its folder'}. The command there finishes by itself."
    return [
        page_top("Access", button([icon("computer"), "New computer"], opens("connect-computer"), "" if waiting else ".main")), allowed and h.p(role="status")[allowed],
        not c.me["admin"] and h.form({"data-asks": True})[field("Code", "code", "To allow a computer of yours, run the connect command there and type the code it shows.", placeholder="K7P-42M", maxlength=9, autocapitalize="characters"), foot(h.button(".main")["Find"])],
        asking(c), unused_soon(c), len(computers) + len(possible) > 3 and search_field("Find a computer or project", data_narrows=True), h.p(".soft", data_none=True, hidden=True)["Nothing matches."],
        not here and h.div(".panel")[name_form([k["name"] for k in computers], c.here)],
        not few and pick([(k["id"], f"{k['name']} ({k['person']})" if k["person"] else k["name"]) for k in others], shown, "shown", f"Choose from {count(len(others), 'computer')}", f"{{n}} of {count(len(others), 'computer')} shown"),
        computers and items([here and computer(here, mine), (computer(k, k["projects"]) for k in others)])]


def missing_agent(c, id):
    """Connects one more agent on a computer that is connected already, or updates one that lacks something new. The agents are chosen here, so the command doesn't ask."""
    k, _ = one_computer(c, id)
    there = {a: [p["project"] for p in k["projects"] if a in p["agents"]] for a in c.me["agents"]}
    known = [f"{c.me['agents'][a]['name']} in {', '.join(projects)}" for a, projects in there.items() if projects]
    far = k["name"].lower() != c.here.lower()
    return window("Missing an agent?", far and not c.network() and warn(UNREACHABLE), h.div({"data-part": "agents"})[far and h.input(type="hidden", name="far", value="yes"), path(
        ("Choose the agents", [known and h.p[f"Connected now: {'; '.join(known)}."], h.p["Choose the ones to connect. If a connected one lacks a newer command, choose it too: that updates it. The others stay as they are."],
            pick([(a, about["name"]) for a, about in c.me["agents"].items()], [], "agents", "Choose your agents")]),
        (f"Run this on {k['name']}", [h.p["Open a terminal in the project's folder. The command doesn't ask for the agents again."], system_choice(), agents(c, far=far)]),
        ("Restart the agent", "If it was open, close it and open it again in that folder."))], name=k["name"])


def name_form(names, now, *buttons):
    """Which computer this browser is on. dashboard.js keeps the name, and adds a new one to the server."""
    which = h.div(".fields")[titled("Which computer is this?", name_list("name", "a computer", names, now, plain=True), small("Choose it if it is on the server already, or create a new one. This browser remembers it."))] if names \
        else field("Computer name", "name", "It is shown as the author of what this computer's agents save.", maxlength=40, placeholder="laptop", value=now)
    return form(which, "Use this name", {"data-names": json.dumps(names)}, *buttons)


def other_computer(c):
    return window("Are you on another computer?", h.p["Nothing is deleted or disconnected. This only changes which computer the page shows as this one, and you can change it back."],
        name_form([k["name"] for k in c.get("computers")["computers"]], c.here, button("Cancel", CLOSES)))


def refuse(c, code):
    r = find_request(c, code)
    return ask("Refuse this computer?", "Refuse", runs("refuse-computer", code=code), name=(r["computer"] or r)["name"], text="The command there stops, and nothing is connected. To ask again, run it again.", danger=True)


def asking(c, code="", find=False):
    """The computers that ask to be allowed, kept up to date while the page is open. The admin sees them all; others type the code their computer shows."""
    found = c.get("requests", code=code)["requests"] if c.me["admin"] or code else []
    if find and not found:
        raise c.problems("No computer is waiting with this code. Check it, or run the command there again.")
    return h.div("#asking", aria_live="polite")[(h.section(".panel.asks")[
        h.div(".row.between")[h.div[h.b[(r["computer"] or r)["name"]], " has a new folder to connect" if r["computer"] else " wants to connect"], h.span(".code")[r["code"]]],
        soft(f"In the folder {r['folder'] or '/'}, from the address {r['address']}, ", when(r["asked_at"]), ". Allow it only if that computer shows the same code."),
        h.div(".row")[button("Allow", opens("allow", code=r["code"]), ".main"), button("Refuse", opens("refuse", code=r["code"]))]] for r in found)]


ALONE = "/"          # stands for no project, as no project can have that name
FRESH = "+"          # for one that is created there


def find_request(c, code):
    r = next(iter(c.get("requests", code=code)["requests"]), None)
    if not r:
        raise c.problems("this computer is no longer waiting. Run the command there again")
    return r


def allow(c, code):
    """Two steps: is it the right computer, then whether its folder is paired with a project. Nothing is saved before the last button."""
    r, computers = find_request(c, code), c.get("computers")["computers"]
    name = next((k["name"] for k in computers if k["name"].lower() == r["name"].lower()), r["name"])
    which, second = pair(c, code, name)
    return window("Connect a new folder?" if r["computer"] else "Allow this computer?", h.form(runs("allow-computer", code=code, projects=[]) | {"data-part": "pair", "data-on": "name project subfolders"})[steps(
        ("Check the code" if r["computer"] else "Check the computer", [
            h.div(".compare")[h.span(".code")[r["code"]], h.div[h.b["Compare the code"], small("The computer must show the same one. If not, somebody else is asking.")]],
            not r["computer"] and h.div(".asked")[h.div(".fields")[titled("Which computer is it?", name_list("name", "a computer", [k["name"] for k in computers], name, plain=True), which)]]],
            [button("Next", NEXT, ".main"), button("Cancel", CLOSES)]),
        ("Choose its project", second, [h.button(".main")["Allow"], button("Back", BACK)]), upright=True)],
        name=(r["computer"] or r)["name"])


def pair(c, code, name="", project=None, projects=(), subfolders=(), changed="", new_project="", **_):
    """The second step, which depends on the computer chosen in the first."""
    r, d = find_request(c, code), c.get("computers")
    k = next((k for k in d["computers"] if (k["id"] == r["computer"]["id"] if r["computer"] else k["name"] == name)), None)
    may, has = k["possible"] if k else d["possible"], k["projects"] if k else []
    if changed in ("project", "subfolders"):
        project = ALONE if project is None else project
    else:
        likely, projects = [p for p in may if p.split("/")[-1] == slug(r["folder"])], ()
        project = likely[0] if len(likely) == 1 else "" if may else FRESH if c.me["admin"] else ALONE
    others = [p for p in may if p != project and p not in [q["project"] for q in has]]
    return [
        h.span("#which.soft")["On the server already. Choose it only if it is the same computer." if k else "New. If you added it before under another name, choose that one."],
        h.div("#pair.asked")[h.input(type="hidden", name="computer", value=json.dumps(k and k["id"]), data_json=True), r["computer"] and h.input(type="hidden", name="name", value=r["computer"]["name"]), h.div[
            h.label[f"Which project is in {r['folder'] or 'its folder'}?", choice([("", "Choose"), *([(FRESH, "Create a new project")] if c.me["admin"] else []), *((p, p) for p in may), (ALONE, "No project for now")], project, name="project", required=True, data_empty=ALONE),
                h.span(".soft")[project == ALONE and "The computer is allowed, and the command there ends without pairing the folder. Run it again when you want to pair one."]],
            project == FRESH and field("Name of the new project", "new_project", maxlength=100, value=new_project or slug(r["folder"])),
            project not in ("", ALONE) and h.div[check("Its subfolders are parts of this project", name="subfolders", value="yes", checked=bool(subfolders)),
                small("Each gets its own area, named after it, such as frontend. All share this project's memory. Not needed for ordinary code folders."),
                subfolders and warn("Only for parts of one project. Are the subfolders separate projects? Then refuse this request, and run the connect command in each subfolder instead, with no project file in the folder above.")],
            not may and not c.me["admin"] and soft("You have no projects yet. Ask the admin for access to one."),
            any(p["project"] == project and p["has_file"] for p in has) and warn(f"{k['name']} already has a project file for {project}. That one stops working, and this folder gets a new one."),
            h.div(".fields")[h.div[others and [h.b["Other projects it may use"], pick([(p, p) for p in others], projects, "projects", "None"), small("In their folders it then connects without asking again.")]]]]]]


def add_computer(c):
    return ask("Add a computer by hand", "Add computer", runs("add-computer", projects=[]),
        field("Computer name", "name", "Any name you recognise it by. It is shown as the author of what its agents save.", maxlength=40, placeholder="laptop"), project_boxes(c.get("computers")["possible"]))


def one_computer(c, id):
    k = next((k for k in c.get("computers")["computers"] if k["id"] == id), None)
    if not k:
        raise c.problems("this computer is no longer there")
    return k, [p["project"] for p in k["projects"]]


def choose_projects(c, id):
    k, has = one_computer(c, id)
    return ask("Choose projects", "Save", runs("change-computer", id=id, projects=[]), project_boxes(k["possible"], has), name=k["name"], text="If you untick a project, its file on this computer stops working.")


def remove_computer(c, id, name):
    return ask("Remove this computer?", "Remove computer", runs("remove-computer", id=id), name=name, text="All its project files stop working. What its agents saved stays.", danger=True)


def remove_access(c, id, project):
    k, has = one_computer(c, id)
    return ask("Remove access?", "Remove access", runs("change-computer", id=id, projects=[p for p in has if p != project]), name=project, danger=True,
        text=f"The project file on {k['name']} stops working, so its agents can't use this project any more. What they saved stays.")


def new_file(c, id, project, name):
    return ask("Create a new file?", "Create new file", opens("project-file", id=id, project=project, replace=True), name=f"{project} on {name}",
        text=["The file that is in the project's folder now keeps working until the new one is used for the first time. After that, only the new one works. ",
              "To connect, or to repair a connection, you don't need this: the command gets the right file by itself. ",
              button("Show the command", opens("connect-computer", project=project, computer=name, here=name.lower() == c.here.lower()), ".link")])


def project_file(c, id, project, allow=False, replace=False):
    """Makes the file, then shows numbered steps from the file to a working agent. The token is in this window only."""
    if allow:
        c.get("change-computer", id=id, projects=[*one_computer(c, id)[1], project])
    r = c.get("project-file", id=id, project=project, replace=replace)
    if r["status"] == "exists":
        return new_file(c, id, project, one_computer(c, id)[0]["name"])
    computer, project = r["computer"], r["project"]
    # Every project and computer gets its own name, so that several downloads can be told apart. connect.py gives it the name that the agents look for.
    file_name = ".".join(["MemorAIse.project", *(re.sub(r"[^\w.-]+", "-", n) for n in (project, computer)), "toml"])
    text = (f"# MemorAIse! The project this folder belongs to.\n# Computer: {' '.join(computer.split())}\n# The token is a secret, so keep this file out of git.\n"
            f"url = \"{c.origin}\"\nproject = \"{project}\"\ntoken = \"{r['token']}\"\nserver = \"{r['server']}\"\n")
    chosen = [a for a in c.me["agents"] if a in (c.browser.get("agents") or [])]
    return window("Set up this project", steps(
        ("Save the file", [
            h.p[h.b[file_name], f" is downloaded. Put it in the project's folder on {computer}."],
            c.only_here() and warn("This file works only on this computer. ", ["To connect another one, run one command there. ", button("Show the command", opens("connect-computer"))] if c.network() else UNREACHABLE),
            soft("It holds a secret token, and you get it only now. If you lose the file, create a new one on the Access page."),
            h.details[h.summary["Show what is in the file"], to_copy(text, data_file=file_name)]],
            [button("Next", NEXT, ".main"), button("Download again", {"data-save": True})]),
        ("Connect the agents", [
            h.p[f"Choose your agents, and run the command in the project's folder on {computer}."],
            h.div({"data-part": "agents"})[h.div(".pair.fields")[titled("Agents", pick([(a, about["name"]) for a, about in c.me["agents"].items()], chosen, "agents", "Choose your agents")), system_choice()], agents(c, chosen)],
            h.div({"data-part": "tested"})[h.input(type="hidden", name="id", value=id), h.input(type="hidden", name="project", value=project), h.p["Then test it:"], h.div(".row")[button("Test", {"data-set": "{}"}), h.div("#tested", role="status")]]],
            [button("Next", NEXT, ".main"), button("Back", BACK)]),
        ("Start working", [
            h.p["Open the agent in the project's folder, or restart it if it was open. Decisions and known mistakes now load by themselves. The first time, any agent may ask for your approval, such as whether you trust the folder."],
            h.p["Then try these in the agent:"], h.ul[(h.li[h.b[command], " ", does, "."] for command, does in FIRST)]],
            [button("Done", CLOSES, ".main")])), name=project)


def tested(c, id, project, **_):
    """Whether the connect command reached the server with the file. A new file starts as never used, so this is only about that one."""
    k = one_computer(c, int(id))[0]
    if any(p["project"] == project and p["last_used"] and not p["new_file"] and not p["disconnected"] for p in k["projects"]):
        return h.div("#tested")[h.p(".good")[icon("check"), h.b[f" {k['name']} is connected to {project}."]]]
    return h.div("#tested")[h.p(".bad")[f"Nothing has arrived from {k['name']} yet. Is the file in the project's folder, and did the command run there without an error?"]]


def agents(c, agents=(), far="", **_):
    """The command for the agents chosen, and what it changes"""
    chosen = {a: about for a, about in c.me["agents"].items() if a in agents}
    if not chosen:
        return h.div("#agents")[h.pre(".command", tabindex="0", data_nothing=True)["Choose at least one agent to see the command."]]
    names = lambda which: [about["name"] for about in chosen.values() if which(about)]
    reads, own = names(lambda a: a["reads_project"]), names(lambda a: not a["reads_project"])
    many = len(reads) > 1
    return h.div("#agents")[command(connect_command(far and c.network() or c.origin, list(chosen))), h.details[h.summary["What the command changes"], h.ul(".soft")[(h.li[text] for text in (
        "Downloads the small MemorAIse! connector from this server to ~/.local/share/MemorAIse.",
        reads and f"Adds MemorAIse! to the project's .mcp.json, which {' and '.join(reads)} {'read' if many else 'reads'}. It holds no token, so you can commit it. Also approves it for you in this project, so {'they don' if many else 'it doesn'}'t ask.",
        own and f"Registers MemorAIse! in the settings of {' and '.join(own)}, which can't read .mcp.json.",
        "Lets the agents read, search and save memories, pass on your answers, and claim work, without asking. Retiring one still asks.",
        f"Adds the automatic loading of decisions and commands such as /add-memory to the settings of {' and '.join(names(lambda a: True))}.") if text)]]]


# ---------------------------------------------------------------- people

def people(c, after):
    d = c.get("people")

    def person(p):
        change = lambda text, what, style="": button(text, opens(what, id=p["id"]), style)
        return h.li[h.div(".row.between")[h.div[h.b[p["name"]], h.div(".soft")[", ".join(p["projects"]) or "No projects"]],
            h.div(".row")[change("Projects", "change-access"), change("New password", "new-password"), change("Remove", "remove-person", ".danger")]]]
    return [page_top("People", add_button("Add person", opens("add-person"))),
        soft("People see and change only the projects you give them, and add their own computers. You, the admin, see every project."),
        items(map(person, d["people"])) if d["people"] else nothing("Only you can sign in for now.")]


def one_person(c, id):
    d = c.get("people")
    p = next((p for p in d["people"] if p["id"] == id), None)
    if not p:
        raise c.problems("this person is no longer there")
    return p, d["projects"]


def add_person(c):
    return ask("Add person", "Add person", opens("person-added", projects=[]), field("Username", "name", maxlength=40, placeholder="anna", autocapitalize="none"), project_boxes(c.get("people")["projects"]))


def change_access(c, id):
    p, projects = one_person(c, id)
    return ask("Projects", "Save", runs("change-access", id=id, projects=[]), project_boxes(projects, p["projects"]), name=p["name"], text="For a project you untick, the project files of this person's computers stop working.")


def new_password(c, id):
    return ask("New password", "Create password", opens("password-made", id=id), name=one_person(c, id)[0]["name"], text="The current password stops working, and this person is signed out. Their agents keep working.", danger=True)


def remove_person(c, id):
    return ask("Remove", "Remove person", runs("remove-person", id=id), name=one_person(c, id)[0]["name"], danger=True,
        text="This person can't sign in any more, and the project files of their computers stop working. What they saved stays.")


def login_details(action):
    """Runs the action and shows the password it made. It is in this window only."""
    def show(c, **values):
        r = c.get(action, **values)
        address = c.network() or f"this machine's network address, port {c.origin.rpartition(':')[2]}"
        return window("Login details", h.p["Give this to the person. The password is shown only now."],
            to_copy(f"Address:  {address}\nUsername: {r['name']}\nPassword: {r['password']}"), h.div(".row")[button("Done", CLOSES)], name=r["name"])
    return show


# ---------------------------------------------------------------- backups

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def size(n):
    return f"{max(1, round(n / 1e3))} KB" if n < 1e6 else f"{n / 1e6:.1f} MB"


def backups(c, after):
    b = c.get("backups")
    last = next((f for f in b["files"] if f["kind"] == "Automatic"), None)
    return [
        page_top("Backups", button("Back up now", runs("back-up-now"), ".main")),
        b["problem"] and warn(f"The last backup failed: {b['problem']}. MemorAIse! tries again every 10 minutes."),
        h.p[h.b["Last automatic backup: "], [when(last["at"]), ". "] if last else "none. ", h.b["Next: "], [when(b["next"]), "."] if b["next"] else "none, because automatic backups are off."],
        backup_settings(b, after) if c.rest.split("&")[0] == "settings" else backups_taken(c, c.rest, after["answer"]["ids"] if after.get("action") == "delete-backups" else ())]


def backup_views(b, now):
    return views("", "backups", now, (("taken", "Backups taken", len(b["files"])), ("settings", "Settings", None)))


def backups_taken(c, rest="", deleted=(), **_):
    """deleted: the ones that the admin just chose to delete. While one of them is still being deleted, this looks again every few seconds."""
    c.rest, b = rest, c.get("backups")
    there = {f["id"]: f for f in b["files"]}
    busy, kept = any(f["deleting"] for f in b["files"]), sum(i in there and not there[i]["deleting"] for i in deleted)
    waits, gone = sum(i in there for i in deleted) - kept, sum(i not in there for i in deleted)

    def row(f):
        what = f"{f['kind']}, {f['name']}"
        return h.li[h.input(type="checkbox", name="ids", value=f["id"], aria_label=f"Tick {what}", disabled=f["deleting"]),
            h.div(".about")[h.div[h.b[when(f["at"])], " ", tag(f["kind"]), " ", small(size(f["size"]))], h.div(".soft.text")[f["name"], f["elsewhere"] and f", in {f['elsewhere']}"],
                f["problem"] and h.div(".bad.text")[f"Not deleted. {f['problem']}"]],
            h.div(".acts")[small("Being deleted...") if f["deleting"] else icon_button("trash-can", f"Delete {what}", opens("delete-backups", ids=[f["id"]]), ".danger")]]
    return h.div("#backups_taken", data_soon=busy, data_soon_with=json.dumps({"rest": rest, "deleted": list(deleted)}))[
        sided(backup_views(b, "taken"), soft("A backup holds every project's memory, and the people and computers with access."),
        deleted and h.p(role="status")[gone > 0 and f"Deleted {count(gone, 'backup')}. ", waits > 0 and f"{count(waits, 'backup is', 'backups are')} still being deleted. ", kept > 0 and h.span(".bad")[f"{count(kept, 'backup')} could not be deleted. The list says why."]],
        chosen_from(paged_here(c, "", "backups", b["files"], lambda rows: h.ul(".list.proposed.taken", data_ticks=True)[map(row, rows)]), [button([icon("trash-can"), "Delete"], opens("delete-backups"), ".danger"), button([icon("trash-can"), "Delete old backups"], {"data-alone": True} | opens("delete-old-backups"), ".danger")]) if b["files"] else nothing("No backups yet."),
        h.p(".soft.text")[f"They are in {b['full_folder']} on the server, unless a line names another folder. To restore one, run there: ~/MemorAIse/memoraise restore FILE. It brings back all projects at once, and keeps a copy of what it replaces."])]


def delete_backups(c, ids=(), **_):
    files = c.get("backups")["files"]
    chosen = [f for f in files if f["id"] in ids]
    if not ids:
        raise c.problems("Tick at least one first.")
    if not chosen:
        raise c.problems("These backups are gone already. Reload the page.")
    one = len(chosen) == 1
    return ask("Delete this backup?" if one else f"Delete these {len(chosen)} backups?", "Delete" if one else f"Delete {len(chosen)} backups", runs("delete-backups", ids=[f["id"] for f in chosen]),
        len(chosen) == len(files) and warn("No other backup is left after this. If the database is lost or damaged before the next one is made, nothing can bring your projects back."),
        name=chosen[0]["name"] if one else None, danger=True, text="This can't be undone. Your projects and their entries stay as they are.")


def delete_old_backups(c, **_):
    """The same ones that the server deletes by itself after its next automatic backup"""
    b = c.get("backups")
    old, days = [f for f in b["files"] if f["old"] and not f["deleting"]], count(b["keep_days"], "day")
    stay = "The newest automatic backup and the newest one from before an update always stay, and so do those made by hand or before a restore."
    if not old:
        return window("No old backups", h.p[f"No backup is older than {days} and can go. {stay}"], soft("The number of days is in ", h.a(href="#/?backups&settings")["Settings"], "."), h.div(".row")[button("Close", CLOSES)])
    kinds = [(kind, sum(f["kind"] == kind for f in old)) for kind in dict.fromkeys(f["kind"] for f in old)]
    return ask("Delete the old backup?" if len(old) == 1 else f"Delete {len(old)} old backups?", "Delete" if len(old) == 1 else f"Delete {len(old)} backups", runs("delete-backups", ids=[f["id"] for f in old]), danger=True,
        text=[h.p[f"These are older than {days}. Deleting them frees {size(sum(f['size'] for f in old))}, and can't be undone."],
            h.ul[(h.li[h.b[f"{kind}: {n}"], ", ", [when(made[-1]), " to ", when(made[0])] if n > 1 else when(made[0])] for kind, n in kinds for made in [[f["at"] for f in old if f["kind"] == kind]])], soft(stay)])


def backup_settings(b, after):
    on = bool(b["times"])

    def time(value):
        return h.span(".time")[h.input(type="time", name="times", required=True, value=value, aria_label="Time", data_list=True), h.button(type="button", aria_label="Remove this time", data_remove=True)["\u00d7"]]
    schedule = h.div("#schedule", hidden=not on)[
        h.fieldset(data_needs="Add a time, or turn automatic backups off.")[h.legend["Times"], h.div(".row", data_times=True)[map(time, b["times"] or ["03:00"])], h.template[time("")],
            h.div(".row")[button("Add a time", {"data-add-time": True}), small(f"By the server's clock. It is {b['clock']} there now.")]],
        h.fieldset(data_needs="Choose at least one day, or turn automatic backups off.")[h.legend["Days"], h.div(".row")[(check(d.capitalize(), name="days", value=d, checked=not b["days"] or d in b["days"]) for d in WEEKDAYS)]],
        field("Keep for how many days", "keep_days", "Older automatic backups and copies from before an update are deleted, but never the newest of each. Copies you made by hand stay.", type="number", min=1, step=1, value=b["keep_days"])]
    return sided(backup_views(b, "settings"), h.div(".panel")[form([check("Back up automatically", checked=on, data_switches="schedule"), schedule,
        field("Folder", "folder", "A name alone is a folder beside the server's settings. For another disk or a NAS, make a folder on it, and give its full path. If the disk is away, you see a warning here and on the Projects page.", value=b["folder"])],
        "Save", runs("change-backups", times=[], days=[], keep_days=b["keep_days"]) | {"data-saves": True}, all_saved("Saved. It applies from now on." if after.get("action") == "change-backups" else "Everything is saved."))])


# ---------------------------------------------------------------- help

def help_page(c, name="", at="", *_):
    """The documentation in docs/, which the browser formats. at: the section to go to"""
    d = c.get("help", page=name or "README")
    title = dict(d["pages"]).get(name)

    def contents():
        return h.ul[(h.li[h.a({"href": f"#/?help&{page}"}, current(page == name))[text],
            page == name and d["sections"] and h.ul[(h.li[h.a(href=f"#/?help&{page}&{key}")[words]] for key, words in d["sections"])]] for page, text in d["pages"])]
    return [crumbs(("Help", title and "#/?help"), *([(title, None)] if title else [])),
        h.div(".help")[h.nav(aria_label="Help pages")[contents()], h.details(".pick")[h.summary[title or "Choose a page"], h.div[contents()]],
            h.article(".md", data_markdown=True, data_help=json.dumps({"page": name or "README", "sizes": d["sizes"]}), data_at=at)[d["text"]]]]


# ---------------------------------------------------------------- what the server calls

PAGES = {"access": (access, False), "people": (people, True), "backups": (backups, True)}         # name -> the page, and whether it is for the admin alone
WINDOWS = {"ask-agent": ask_agent, "drop-passing": drop_passing, "own-topics": own_topics, "edit-beside": edit_beside, "replace-with-double": replace_with_double, "merge-proposals": merge_proposals, "connect-computer": connect_computer, "new-project": new_project, "missing-agent": missing_agent, "details": details, "edit": edit, "retire": retire, "answer": answer, "work-item": work_item, "addressed": addressed, "drop-question": drop_question, "drop-imported": drop_imported,
           "choose-issues": choose_issues, "choose-depends": choose_depends, "hold": hold, "disconnect-github": disconnect_github,
           "delete": delete, "delete-backups": delete_backups, "delete-old-backups": delete_old_backups, "allow": allow, "refuse": refuse, "other-computer": other_computer, "end-claim": end_claim, "settle": settle_conflict,  "edit-clearer": edit_clearer, "edit-overlap": edit_overlap, "settle-overlaps": settle_overlaps, "add-computer": add_computer, "choose-projects": choose_projects, "remove-computer": remove_computer, "remove-access": remove_access, "new-file": new_file, "project-file": project_file,
           "add-person": add_person, "change-access": change_access, "new-password": new_password, "remove-person": remove_person, "person-added": login_details("add-person"), "password-made": login_details("new-password")}
PARTS = {"overlap_card": overlap_card, "edit-proposal": edit_proposal, "dropped_because": dropped_because, "rewritten": rewritten, "synced": synced, "backups_taken": backups_taken, "topic_suggestions": topic_suggestions, "proposals": proposals, "pairs_row": pairs_row, "same_ones": same_ones, "area_list": area_list, "suggested_text": suggested_text, "entries": entries, "opened": opened, "existing": existing, "proposed_on": proposed_on, "activity": activity, "asking": asking, "pair": pair, "agents": agents, "repositories": repositories, "download": download, "tested": tested, "computers": computers, "unused_soon": unused_soon, "drafting": drafting, "models": models}
OPEN_TO_ALL = {"page", "connect-computer"}           # what can be seen without signing in. The page is then the one to sign in on


def page(c, path="", tab="", after=None, entry="", front=""):
    """A whole page: its title, the links at the top right and the content. after: the action that was just run, what was sent and the answer
    entry, front: the topic that is open in the list of entries, and which of its tabs"""
    c.entry, c.front = entry, front
    after = after or {}
    if not c.me:
        content = sign_in()
    else:
        try:
            if not path:
                c.rest = tab.partition("&")[2]
            show, admin_only = PAGES.get(tab.partition("&")[0], (None, False))
            content = project_page(c, path, tab, after) if path else help_page(c, *tab.split("&")[1:]) if tab.split("&")[0] == "help" else show(c, after) if show and (c.me["admin"] or not admin_only) else home(c, after)
        except c.problems as e:
            content = h.div(".panel")[h.p(".bad", role="alert")[str(e)], h.div(".row")[button("Try again", {"data-again": True}), path and h.a(href="#/")["All projects"]]]
    # The page got its version from this server, and one with another version is loaded again. Nobody sees it before signing in
    footer = c.me and c.browser.get("version") and h.footer[f"MemorAIse! {c.browser['version']}"]
    return [h.title[f"{path} - MemorAIse!" if path and c.me else "MemorAIse!"], who(c, "" if path else tab.split("&")[0]), h.main("#app")[c.browser.get("old") and h.meta(http_equiv="refresh", content=f"0; url=/?updated#/{quote(path)}" + (f"?{quote(tab, safe='&=%')}" if tab else "")), content, footer]]            # the browser loads the page again, with the new style and script. Without ?updated it would only jump within the page


def render(what, c, values):
    """The HTML of a page, a window or a part. A part has the id of what it replaces."""
    show = page if what == "page" else WINDOWS.get(what) or PARTS.get(what)
    return str(h.fragment[show(c, **values)]) if show else None
