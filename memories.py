#!/usr/bin/env python3
"""The project's shared memories in the terminal, without an AI. Run it in a folder with a project file.

    memoraise                       opens the panel
    memoraise list [WORDS]          lists the memories with their ids, or searches them
    memoraise add TOPIC TEXT        adds a note. --decision or --mistake makes it one of those, --area NAME and --why TEXT are optional
    memoraise remove ID --why TEXT  retires one. It stays in the history
    memoraise import [FILE]         sends a list of open items, such as open-items.md or TODO.md, to the dashboard, where you choose what to keep

Needs only Python 3.8 or newer, and connect.py beside it.
"""
import json, os, shutil, sys, textwrap, unicodedata

import connect

connect.state["agent"] = "console"


def call(path, tool, **arguments):
    reply = connect.forward(path, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}, 30)
    if "error" in reply:
        raise connect.Problem(reply["error"]["message"])
    text = reply["result"]["content"][0]["text"]
    if reply["result"].get("isError"):
        raise connect.Problem(text)
    return json.loads(text)


def memories(path):
    c = call(path, "get_context", all_notes=True)
    notes = [{**n, "kind": "note", "content": n["preview"]} for n in c["notes"]]
    texts = [[clean(line) for line in c.get(name, "").split("\n") if line] for name in ("saved", "to_do")]      # a server older than 0.36.1 sends none
    return c["project"], sorted(c["decisions"] + c["mistakes"] + notes, key=lambda m: (m.get("area", ""), m["topic"])), *texts


def clean(text):
    """One line without control characters: an entry must not be able to steer the terminal."""
    return "".join(c if unicodedata.category(c)[0] != "C" else " " for c in " ".join(text.split()))


def width(text):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def fit(text, size):
    text = clean(text)
    if width(text) > size:
        while width(text) > size - 1:
            text = text[:-1]
        text += "…"
    return text + " " * (size - width(text))


def row(m, columns):
    return f"{m['id']:>5}  {fit(m['topic'], 24)}  {fit(m['kind'], 8)}  {fit(m.get('area', ''), 12)}  {fit(m['content'], max(10, columns - 60))}"


HEAD = f"{'ID':>5}  {'Topic':24}  {'Kind':8}  {'Area':12}  Text"


# ---------------------------------------------------------------- commands

def option(args, name):
    if name not in args:
        return None
    i = args.index(name)
    if i + 1 == len(args):
        raise connect.Problem(f"{name} needs a value")
    value = args[i + 1]
    del args[i:i + 2]
    return value


def run(path, args):
    what, args = args[0], args[1:]
    if what == "list":
        found, saved, to_do = (call(path, "search", query=" ".join(args), limit=25)["results"], [], []) if args else memories(path)[1:]
        columns = shutil.get_terminal_size((160, 24)).columns
        table = [HEAD, *(row(m, columns).rstrip() for m in found)] if found else ["Nothing found."] if args else []
        print("\n\n".join("\n".join(part) for part in (saved, table, to_do) if part))
    elif what == "add":
        area, why = option(args, "--area"), option(args, "--why")
        kind = "decision" if "--decision" in args else "mistake" if "--mistake" in args else "note"
        args = [a for a in args if a not in ("--decision", "--mistake")]
        if len(args) < 2:
            raise connect.Problem('give a topic and a text: memoraise add database "Use DuckDB"')
        print(say_saved(call(path, "save", topic=args[0], content=" ".join(args[1:]), kind=kind, area=area, reason=why or "")))
    elif what == "remove" and args and args[0].isdigit():
        why = option(args, "--why")
        if not why or len(args) > 1:
            raise connect.Problem(f'say why, because it stays in the history: memoraise remove {args[0]} --why "No longer true"')
        print(say_removed(call(path, "retire", id=int(args[0]), reason=why)))
    elif what == "import":
        print(call(path, "import_questions", file=" ".join(args) or which_file(path))["message"])
    else:
        raise connect.Problem("use list, add TOPIC TEXT, remove ID --why TEXT or import FILE. memoraise help explains them")


def which_file(path):
    found = connect.lists_in(path.parent)
    if not sys.stdin.isatty():
        raise connect.Problem("name the file: memoraise import " + (found[0] if found else "open-items.md"))
    for n, name in enumerate(found, 1):
        print(f"  {n}. {clean(name)}")
    try:
        said = input(f"Which file? {'A number, or a' if found else 'A'} path in this project's folder: ").strip()
    except EOFError:
        said = ""
    if not said:
        raise connect.Problem("nothing was sent")
    return found[int(said) - 1] if said.isdigit() and 0 < int(said) <= len(found) else said


def say_saved(r):
    if r["status"] == "conflict":
        now = r.get("current")
        raise connect.Problem(f"not saved: '{now['topic']}' already exists as {now['id']}: {clean(now['content'])}. Replace it in the panel (memoraise), "
                              "or use another topic" if now else "not saved: someone changed it in the meantime")
    return {"saved": f"Saved as {r.get('id')}.", "moved": "Moved to another area."}.get(r["status"], "It was saved like this already.")


def say_removed(r):
    if r["status"] != "retired":
        raise connect.Problem(f"there is no current memory {r['id']}")
    return f"Removed {r['id']}. It stays in the history."


# ---------------------------------------------------------------- the panel

if os.name == "nt":
    import msvcrt

    def typing_mode(on):
        """Windows reads single keys without a special mode."""

    def key():
        k = msvcrt.getwch()
        if k in "\x00\xe0":
            return {"H": "up", "P": "down", "I": "pageup", "Q": "pagedown"}.get(msvcrt.getwch(), "")
        return {"\r": "enter", "\x1b": "esc", "\x08": "back", "\x03": "q"}.get(k, k)
else:
    import codecs, select, termios, tty

    normal = []

    def typing_mode(on):
        """On: keys arrive one by one, unseen. Off: the terminal as it was, for typing whole lines."""
        fd = sys.stdin.fileno()
        if not normal:
            normal.append(termios.tcgetattr(fd))
        tty.setraw(fd, termios.TCSADRAIN) if on else termios.tcsetattr(fd, termios.TCSADRAIN, normal[0])

    def key():
        fd = sys.stdin.fileno()
        decoder, k = codecs.getincrementaldecoder("utf-8")("ignore"), ""
        while not k:
            data = os.read(fd, 1)
            if not data:
                return "q"                              # the terminal is gone
            k = decoder.decode(data)
        if k == "\x1b":
            more = ""
            while select.select([fd], [], [], 0.05)[0] and len(more) < 6:
                more += os.read(fd, 1).decode("latin-1")
                if more[-1].isalpha() or more[-1] == "~":
                    break
            return {"": "esc", "[A": "up", "OA": "up", "[B": "down", "OB": "down", "[5~": "pageup", "[6~": "pagedown"}.get(more, "")
        return {"\r": "enter", "\n": "enter", "\x7f": "back", "\x08": "back", "\x03": "q"}.get(k, k)


BOLD, SOFT, PICKED, PLAIN = "\x1b[1m", "\x1b[2m", "\x1b[7m", "\x1b[0m"


def draw(lines):
    sys.stdout.write("\x1b[H\x1b[2J" + "\r\n".join(lines))
    sys.stdout.flush()


def ask(label, now=""):
    typing_mode(False)
    try:
        return input(f"{label}{f' [{clean(now)}]' if now else ''}: ").strip() or now
    finally:
        typing_mode(True)


def edit(path, m=None):
    """Asks line by line. Enter keeps what is in brackets."""
    draw([f"{BOLD}{'Replace ' + m['topic'] if m else 'Add a memory'}{PLAIN}", f"{SOFT}Ctrl+C cancels.{' Enter keeps what is in brackets.' if m else ''}{PLAIN}", "", ""])
    m = m or {}
    topic = m.get("topic") or ask("Topic, short and stable")
    text = ask("Text", m.get("content", ""))
    kind = m.get("kind") or {"d": "decision", "m": "mistake"}.get(ask("Decision, note or mistake? d/n/m", "n").lower()[:1], "note")
    area = ask("Area, empty for the whole project", m.get("area", ""))
    why = ask("Why, optional")
    if not topic or not text:
        return "Nothing saved: it needs a topic and a text."
    return say_saved(call(path, "save", topic=topic, content=text, kind=kind, area=area, reason=why, replaces=m.get("id")))


def details(path, topic):
    versions = call(path, "history", topic=topic)["versions"]
    columns, lines = min(100, shutil.get_terminal_size().columns), [f"{BOLD}{clean(topic)}{PLAIN}", ""]
    for v in versions:
        lines += [f"{SOFT}{v['id']}, {v['status']}, {v['kind']}{', ' + v['area'] if v.get('area') else ''}, by {clean(v['author'])}{', found ' + clean(v['imported']['found']) if v.get('imported', {}).get('found') else ''}{', dated ' + v['imported']['decided_on'] if v.get('imported', {}).get('decided_on') else ''}, {v['created_at'][:16].replace('T', ' ')} UTC{PLAIN}"]
        for part in v["content"].split("\n") + ([f"Why: {v['reason']}"] if v.get("reason") else []):
            lines += textwrap.wrap(clean(part), columns - 2) or [""]
        lines.append("")
    top = 0
    while True:
        size = shutil.get_terminal_size().lines - 2
        top = max(0, min(top, len(lines) - size))
        draw(lines[top:top + size] + [f"{SOFT}Up and down scroll. Any other key goes back.{PLAIN}"])
        k = key()
        if k not in ("up", "down", "pageup", "pagedown"):
            return
        top += {"up": -1, "down": 1, "pageup": -size, "pagedown": size}[k]


def panel(path):
    project, found, _, to_do = memories(path)
    at = top = 0
    words, typing, said = "", False, ""
    while True:
        columns, height = shutil.get_terminal_size()
        shown = [m for m in found if all(w in clean(f"{m['id']} {m['topic']} {m['kind']} {m.get('area', '')} {m['content']}").lower() for w in words.lower().split())]
        at = max(0, min(at, len(shown) - 1))
        waits = to_do if height > 14 else []
        size = max(1, height - 6 - len(waits))
        top = max(at - size + 1, min(top, at))
        lines = [f"{BOLD}MemorAIse! {clean(project)}{PLAIN}  {len(shown)} of {len(found)} memories", f"Filter: {words}{'_' if typing else ''}" if words or typing else "",
                 f"{SOFT}{HEAD[:columns - 1]}{PLAIN}"]
        lines += [(PICKED if i == at else "") + row(m, columns)[:columns - 1] + PLAIN for i, m in enumerate(shown[top:top + size], top)]
        lines += [""] * (height - 2 - len(waits) - len(lines)) + [fit(line, columns - 1) for line in waits] + [fit(said, columns - 1),
                  SOFT + fit("Type to filter, Enter: done, Esc: clear" if typing else "Enter: open, a: add, e: replace, d: remove, /: filter, r: reload, q: quit", columns - 1) + PLAIN]
        draw(lines)
        k, said = key(), ""
        if k in ("up", "down", "pageup", "pagedown"):
            at += {"up": -1, "down": 1, "pageup": -size, "pagedown": size}[k]
        elif typing:
            if k in ("enter", "esc"):
                typing, words = False, words if k == "enter" else ""
            else:
                words = words[:-1] if k == "back" else words + k if len(k) == 1 and k.isprintable() else words
        elif k in ("q", "esc"):
            return
        elif k == "/":
            typing = True
        else:
            try:
                m = shown[at] if shown else None
                if k == "enter" and m:
                    details(path, m["topic"])
                elif k == "a":
                    said = edit(path)
                elif k == "e" and m:
                    full = call(path, "read", topic=m["topic"]).get("entry")
                    if not full:
                        said = "Someone removed it in the meantime."
                    elif "\n" in full["content"]:
                        said = "This one has several lines. Replace it in the dashboard, or ask your agent to."
                    else:
                        said = edit(path, full)
                elif k == "d" and m:
                    draw([f"{BOLD}Remove {m['id']}, {clean(m['topic'])}?{PLAIN}", "", fit(m["content"], columns - 1), "", "Agents stop seeing it. It stays in the history, with your reason. Without a reason, nothing changes.", "", ""])
                    why = ask("Why")
                    said = say_removed(call(path, "retire", id=m["id"], reason=why)) if why else "Nothing removed."
                elif k != "r":
                    continue
                project, found, _, to_do = memories(path)
            except (KeyboardInterrupt, EOFError):
                said = "Cancelled."
            except connect.Problem as e:
                said = str(e)


def main():
    if sys.argv[1:] and sys.argv[1] in ("help", "-h", "--help"):
        sys.exit(print(__doc__.strip()))
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    path = connect.project_file()
    try:
        if not path:
            raise connect.Problem(f"there is no {connect.FILE} in this folder or above it. Download it from the Access page, save it in the project's folder, and run the connect command there")
        connect.keep_out_of_git(path)
        if sys.argv[1:]:
            return run(path, sys.argv[1:])
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise connect.Problem("the panel needs a terminal of its own. Here, use memoraise list, add or remove")
        if os.name == "nt":
            os.system("")                               # turns on escape codes in older Windows consoles
        sys.stdout.write("\x1b[?1049h")                 # a separate screen, so the terminal looks as before afterwards
        typing_mode(True)
        try:
            panel(path)
        finally:
            typing_mode(False)
            sys.stdout.write("\x1b[?1049l")
            sys.stdout.flush()
    except connect.Problem as e:
        sys.exit(f"memoraise: {e}")
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
