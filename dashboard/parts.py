"""What the dashboard's pages and windows are made of, each written once. They only turn values into HTML with htpy,
which puts every text in as text: agents wrote it. Nothing here reads the database or knows about the web.

Attributes that start with data- tell dashboard.js what to do. It is the only other half of a part:
  data-window, data-with     open this window, with these values
  data-address              what the address says while that window is open, so that it can be copied. The page opens the window again from it
  data-action, data-with     run this action with these values and the form's own, then close the window and draw the page again
  data-problems              what to say for an answer with this status, instead of going on
  data-load                  on a Next button: fetches the part with the next step, and says this meanwhile. With data-part: says this while the part is fetched
  data-part, data-on         a change of a field in here (or of those named in data-on) fetches this part again
  data-saves / data-saved    a form that stays open on its page: its button is off, and it says that all is saved, until a field differs from what is saved
  data-waits                what stands beside this button while its work takes long, instead of "One moment…"
  data-fill, data-field      writes this text into that field of the window or open entry. A suggested text then goes away, and data-dismiss only does that
  data-rewrite, data-field   fetches the part again with rewrite, and shows this text until then. With data-by-itself it starts when the window opens
  data-opens, data-with      a row of the list of entries: unfolds the entry below it, or folds it again. The address names it meanwhile
  data-tab / data-panel      a tab in an open entry, and what it shows
  data-edits                 turns the text of an open entry into a field, and back. With "rewrite" the suggested text starts at once
  data-puts                  the area of an open entry: a choice moves it at once, and the entry stays open where it is
  data-inline, data-with     opens this part as a form in the place of the item of a list, one at a time. data-shuts closes it again
  data-keeps                 a form on a page whose text isn't lost at once: the first click on what leads away only warns
  data-leaves                a button that draws such a page again, so it warns too
  data-shows / data-for      a dropdown that shows only what is meant for its value
"""
import json
import pathlib
import re
from urllib.parse import quote, unquote

import htpy as h

ICONS = json.loads(pathlib.Path(__file__).with_name("icons.json").read_text(encoding="utf-8"))     # Font Awesome glyphs: width, path


# ---------------------------------------------------------------- texts

def count(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def when(t, show="time"):
    """A moment, written by the browser in its own language and time zone. show: time, or only the day, a short day or the month."""
    return h.time(datetime=t, data_show=show)[t] if t else "never"


def soft(*text):
    """An explanation"""
    return h.p(".soft")[text]


def small(*text):
    """A short one, beside or below a field"""
    return h.span(".soft")[text]


def warn(*text, **attributes):
    return h.p(".warn", **attributes)[text]


def tag(text, alert=False):
    return h.span({"class": ["tag", {"alert": alert}]})[text]


def hold_tag(label="On hold"):
    return h.span(".tag.hold")[icon("circle-pause"), label]


def said(text):
    """What just happened"""
    return text and h.span(".soft", role="status")[text]


def nothing(text):
    """Stands where a list would be"""
    return h.div(".panel")[h.p[text]]


def icon(name):
    width, path = ICONS[name]
    return h.svg(".icon", viewBox=f"0 0 {width} 512", aria_hidden="true")[h.path(d=path)]


# ---------------------------------------------------------------- buttons and links

def button(text, does, style=""):
    """style: .main for the usual next step, .danger for what takes something away, .link for one inside a text"""
    return h.button(style, does, type="button")[text]


def small_button(glyph, word, does, style="", what=None):
    """For the line of buttons below an open entry: low, with a glyph and a short word. what says it in full"""
    return h.button(".low" + style, {"title": what, "aria-label": what}, does, type="button")[icon(glyph), word]


def icon_button(name, what, does, style=""):
    """Only an icon, for a list where many lines have the same buttons. what says it aloud, and when the mouse rests on it"""
    return h.button(".icon-only" + style, {"title": what, "aria-label": what, "data-alone": True}, does, type="button")[icon(name)]


def tipped(glyph, name, more=""):
    """What stands in a button or link that shows only its icon. The name appears when the mouse or the keyboard is on it, below a button and beside the icon in a bar, and always stands there on a phone. It needs the class .tipped"""
    return [icon(glyph), h.span(".name")[name], more and h.span(".more")[more]]


def glyph_button(glyph, name, does, style=""):
    return h.button(".tipped" + style, does, type="button")[tipped(glyph, name)]


def add_button(text, does):
    return button([icon("plus"), text], does, ".main")


ADDRESSES = {"entry": ("details", "topic"), "question": ("answer", "id"), "work": ("work-item", "key")}        # word in the address -> the window that it opens, and which of its values stands there


def opens(window, **values):
    at = next((f"{word}={quote(str(values[value]), safe='')}" for word, (name, value) in ADDRESSES.items() if name == window), None)
    return {"data-window": window, "data-with": json.dumps(values), "data-address": at}


def to_entry(project, topic):
    """Leads to an entry, open in the list of Agent Memory. The brief isn't in that list, so it has a window"""
    return opens("details", project=project, topic=topic) if topic == "project-brief" else goes(project_link(project, f"entries&entry={quote(topic, safe='')}"))


def runs(action, problems=None, **values):
    return {"data-action": action, "data-with": json.dumps(values), "data-problems": problems and json.dumps(problems)}


CLOSES = {"data-close": True}


def goes(address):
    return {"data-go": address}


def to_copy(text, style="", what="Copy", **about):
    """A box with a text, and an icon in it that copies the text and then turns into a tick. about: attributes of the text"""
    return h.div(".copy")[h.pre(style, tabindex="0", **about)[text], h.button({"data-copy": True, "title": what, "aria-label": what}, type="button")[icon("copy"), icon("check")], h.span(role="status")]


def project_link(project, tab=""):
    return f"#/{project}" + (f"?{tab}" if tab else "")


def current(yes, what="page"):
    return {"aria-current": what} if yes else {}


# ---------------------------------------------------------------- fields

def hint(text):
    return text and small(text)


def field(text, name, about=None, **more):
    return h.label[text, h.input({"name": name, "required": True, "autocomplete": "off", "type": "text"}, **more), hint(about)]


def why(about=None, required=False):
    return field("Why", "reason", about, required=required)


def text_field(text, name, value="", about=None):
    return h.label[text, h.textarea(name=name, required=True, maxlength=8000, rows=str(min(12, max(3, 2 + value.count("\n") + len(value) // 65))))[value], hint(about)]


def search_field(text, **more):
    return h.input({"type": "search", "placeholder": text, "aria-label": text}, **more)


def check(text, **box):
    return h.label(".check")[h.input({"type": "checkbox"}, **box), text]


def choice(options, value=None, **more):
    """The browser's own dropdown. options: (value, text)"""
    return h.select({}, **more)[(h.option(value=v, selected=v == value)[text] for v, text in options)]


def titled(title, element, *below):
    """For our own dropdowns, which a label can't name"""
    return h.div[h.b[title], element, *below]


def pick(options, chosen, name, none, some=None, find=None, every=None, glyph=None, **more):
    """A dropdown where several can be ticked. It says none, or some with {n} for how many, or else the names of those ticked. find: the name of a search field above them, for a long list.
    every: the text of a first box that ticks all of them, and what the dropdown says then. glyph: an icon in front of what it says"""
    names = ", ".join(text for value, text in options if value in chosen)
    whole = every and all(v in chosen for v, _ in options)
    return h.details(".pick", data_none=none, data_some=some, data_all=every, **more)[
        h.summary[glyph and icon(glyph), h.span[every if whole else none if not names else some.replace("{n}", str(sum(v in chosen for v, _ in options))) if some else names]],
        h.div[find and search_field(find, data_find_tick=True), every and check(every, data_every=True, checked=bool(whole)), (check(text, name=name, value=str(value), checked=value in chosen) for value, text in options)]]


def name_list(name, what, names, value, none=None, plain=False, new="Create new", notes={}):
    """A dropdown of names with a search field, and "Create new", or what new says, to add one in place. none is the text for no name, if that is allowed. value "*": nothing is chosen yet, and the button beside it waits for a choice. notes: {name: what stands beside it}
    plain: a typed name keeps its spaces and capitals, and otherwise becomes like-this, as the server writes it."""
    return h.div(".named", data_none=none, data_what=what, data_plain=plain, data_fresh=new)[
        h.details(".pick")[h.summary[f"Choose {what}" if value == "*" else value or none or f"Choose {what}"],
                           h.div[h.input(type="text", maxlength="60" if new == "Create new" else "200", autocomplete="off", aria_label=f"Find or name {what}"),
                                 h.div(".names")[button("", {"data-new": True}, ".new"), none and button(none, {"data-name": ""}),
                                                 (button([n, n in notes and [" ", small(notes[n])]], {"data-name": n}) for n in names)]]],
        h.input(type="hidden", name=name, value=value)]


def project_boxes(projects, given=()):
    if not projects:
        return soft("There are no projects to choose from yet.")
    return h.fieldset[h.legend["Projects"], (check(p, name="projects", value=p, checked=p in given) for p in projects)]


SYSTEMS = [("sh", "Linux or macOS"), ("ps1", "Windows (PowerShell)")]


def command(commands):
    """The same command for each system. The dropdown says which one is in sight."""
    return [h.div(data_for=system, hidden=system != "sh")[to_copy(text, ".command", "Copy the command")] for system, text in commands.items()]


def system_choice():
    return h.label["System", choice(SYSTEMS, data_shows=True, data_system=True)]


# ---------------------------------------------------------------- forms and windows

def foot(*buttons):
    return h.div(".row.foot")[buttons]


def all_saved(text="Everything is saved."):
    """Beside the button of a form with data-saves, for as long as there is nothing to save"""
    return h.span(".soft", role="status", data_saved=True)[text]


def form(fields, submit, does, *extra, danger=False):
    """danger: it takes something away, so the button is red and doesn't look like the usual next step."""
    return h.form(does)[fields, foot(h.button({"class": ["main", {"danger": danger}]})[submit], *extra)]


def window(title, *content, name=None):
    """name says which one it is about. It stands below the title, because a name can be too long for a title."""
    return [h.h2[title], name and h.p(".subject")[name], *content]


def ask(title, submit, does, *fields, name=None, text=None, danger=False):
    """A window that asks before it does something: a text, fields, and a button beside Cancel."""
    return window(title, h.p[text] if isinstance(text, str) else text, form(fields, submit, does, button("Cancel", CLOSES), danger=danger), name=name)


def step_line(names, n):
    return h.ol(".steps")[(h.li({"class": "done"} if i < n else {}, current(i == n, "step"))[name] for i, name in enumerate(names))]


def steps(*steps, upright=False):
    """Pages of one window with a line of numbers above. steps: (name, content, buttons at the end). dashboard.js shows one at a time.
    upright: the numbers go down instead, each with its step below it."""
    if upright:
        return h.ol(".path.upright")[(h.li(current(n == 0, "step"))[h.b[name], h.div(data_step=True, hidden=n > 0)[content, foot(*buttons)]] for n, (name, content, buttons) in enumerate(steps))]
    names = [name for name, _, _ in steps]
    return [h.div(data_step=True, hidden=n > 0)[step_line(names, n), content, foot(*buttons)] for n, (_, content, buttons) in enumerate(steps)]


NEXT, BACK = {"data-turn": "1"}, {"data-turn": "-1"}


def path(*steps):
    """Numbered instructions, joined by a line. steps: (what to do, more about it)"""
    return h.ol(".path")[(h.li[h.b[title], more] for title, more in steps)]


# ---------------------------------------------------------------- pages

def crumbs(*path):
    """Where this page is: Projects, then each (name, address). The last one is this page"""
    return h.nav(".crumbs", aria_label="Breadcrumb")[
        (h.a(href=address)[name] if address else h.span(current(True))[name] for name, address in [("Projects", "#/"), *path])]


def page_top(name, *buttons):
    return [crumbs((name, None)), h.div(".row.between")[h.h1[name], *buttons]]


def items(rows):
    return h.ul(".list")[rows]


SIZES = 10, 20, 50, 100             # how many items of a long list are shown at once. The browser remembers which one was chosen


def paged(items, at, size, draw, turn, name="list"):
    """A list that can grow long: draws the items of page number at, with links to the other pages below. turn(n) gives the attributes that lead to page n.
    Everything that can hold more than a few items goes through this, on a page and never in a window."""
    pages = max(1, -(-len(items) // size))
    at = min(max(at, 1), pages)
    def to(n, glyph, what):
        if not 1 <= n <= pages:                 # keeps its place, so that nothing moves under the mouse
            return h.span(".icon-only", aria_hidden="true")[icon(glyph)]
        does = turn(n)
        return h.a(".icon-only", {"title": what, "aria-label": what}, does)[icon(glyph)] if "href" in does else icon_button(glyph, what, does)
    return h.div(id=name)[draw(items[(at - 1) * size:at * size]),
        len(items) > SIZES[0] and h.nav(".pages", aria_label="Pages", data_top=name)[to(at - 1, "chevron-left", "Previous page"), h.span[f"Page {at} of {pages}"], to(at + 1, "chevron-right", "Next page"),
            choice([(n, f"{n} per page") for n in SIZES], size, aria_label="Items per page", data_size=turn(1).get("href", ""))]]


def page_number(text):
    return int(text) if str(text).isdecimal() and len(str(text)) < 6 else 1


def computer_cards(computers, state):
    """A project's computers side by side, with the agents seen on each. state gives the line below the name"""
    if not computers:
        return nothing("No computer uses this project yet.")
    return h.ul(".computers")[(h.li[icon("laptop"), h.div[h.b[k["name"]], h.div(".soft")[state(k)],
        k["agents"] and h.div(".agents")[(h.span(".tag")[icon("robot"), " ", a] for a in k["agents"])], import_flags(k)]] for k in computers)]


def import_flags(k):
    """What was imported from a computer into a project: a flag for each kind, which opens to say by whom and when."""
    done, left = [i for i in k["imports"] if i["at"]], [i["name"] for i in k["imports"] if not i["at"]]
    if not k["last_used"] and not done and not k["questions_at"]:
        return None
    def flag(name, glyph, state, *more):
        return h.details(".flag")[h.summary({"class": ["tag", {"done": state == "imported"}]})[icon(glyph), f" {name}: {state} ", icon("check") if state == "imported" else None], h.div(".soft")[more]]
    return h.div(".flags")[
        flag("Questions", "circle-question", "imported", "Last imported from a file ", k["questions_by"] and f"by {k['questions_by']} ", "on ", when(k["questions_at"], "day"), ".") if k["questions_at"] else
            flag("Questions", "circle-question", "not yet", "No list was imported from here. /import-questions in an agent does it."),
        flag("Agent Memory", "brain", "not yet" if not done else f"{len(done)} of {len(done) + len(left)} agents" if left else "imported",
            [["Imported from ", i["name"], " on ", when(i["at"], "day"), ". "] for i in done], left and f"Not yet from {', '.join(left)}. " or not done and "No agent has sent what it remembers. ", (left or not done) and "/import-memories in the agent does it.")]


def line(left, right, *below):
    """A line in a list: what on the left, a time or size on the right, the rest below."""
    return h.li[h.div(".line")[h.div(".row.between")[left, small(right)], *below]]


# ---------------------------------------------------------------- entries

KINDS = {"decision": "Decision", "note": "Note", "mistake": "Mistake"}
KIND_ICONS = {"note": "note-sticky", "mistake": "triangle-exclamation"}


def agent_of(who):
    """"laptop (qwen)" is qwen"""
    m = re.search(r"\(([^)]*)\)", who)
    return m[1] if m else "unknown"


def computer_of(who):
    """"laptop (qwen)" is laptop"""
    return who if who.endswith(" (dashboard)") else re.sub(r" \(.*$", "", who)


def by_person(who):
    return agent_of(who) in ("dashboard", "console")


def made_by(e):
    """"laptop (claude-code 2.1.358, model claude-opus-5-6)\""""
    who, agent = e["author"], agent_of(e["author"])
    if by_person(who) or agent == "unknown":
        return who
    about = f"({agent}{' ' + e['agent_version'] if e.get('agent_version') else ''}, model {e.get('model') or 'unknown'})"
    return re.sub(r"\([^)]*\)", lambda _: about, who, count=1)


def dated(kind, day):
    """The day itself, which must not become the day before in another time zone"""
    return day and [{"decision": "Decided", "question": "Asked"}.get(kind, "Noted"), " on ", when(day + "T12:00:00Z", "day")]


def found_in(where, at):
    """Where the text was when it was imported, which can be another computer than the one where it was decided"""
    return [where and ["Found ", where], at and [", imported on " if where else "Imported on ", at]]


def came_from(e):
    """For an imported one: where it was found, when it was imported, and the day it was decided if that is known. at is missing for those kept before 0.42"""
    i = e["imported"]
    return [found_in(i["found"], i.get("at") and when(i["at"], "day")), i.get("decided_on") and [". ", dated(e.get("kind", "question"), i["decided_on"])]]


def signed(e):
    if e.get("imported"):              # it is older than the day it was kept
        kept = ", chosen by " in e["author"] or by_person(e["author"])              # not if it was closed for its issue before anybody kept it
        return [came_from(e), kept and [". Kept by ", e["author"].split(", chosen by ")[-1].split(" (")[0], ", ", when(e["created_at"])]]
    return [made_by(e), ", ", when(e["created_at"])]


def markdown(text):
    """Formatted by the browser, with the same code as the editor. Until then it is readable as it is."""
    return h.div(".md", data_markdown=True)[text]


def written(tag, body, reason=None, by=None):
    """The text of an entry, why, and who wrote it when. body: a text, or an element for a formatted one."""
    return [getattr(h, tag)(".text")[body] if isinstance(body, str) else body,
            reason and getattr(h, tag)(".text.soft")["Why: ", reason], by and getattr(h, tag)(".soft")[by]]


def version(body, reason=None, by=None, above=None, below=None):
    return h.div(".version")[above and h.div(".soft")[above], written("div", body, reason, by), below]


def entry_row(project, e, show_area, below=None):
    """below: what is unfolded there"""
    return h.li({"class": "now"} if below else {})[button([icon(KIND_ICONS.get(e["kind"], "thumbtack")), h.div[
        h.div(".row")[h.b[e["topic"]], e["kind"] != "decision" and tag(e["kind"]), e["status"] != "current" and tag(e["status"]), show_area and e.get("area") and tag(e["area"]), (tag(f"#{n}") for n in e.get("issues", ())), e.get("on_hold") and hold_tag()],
        h.div(".clip")[e["content"]], h.div(".soft")[came_from(e) if e.get("imported") else [e["author"], ", ", when(e["created_at"])]]]],
        {"data-opens": e["topic"], "data-with": json.dumps({"project": project, "topic": e["topic"], "old": e["status"] != "current"}), "aria-expanded": "true" if below else "false"}, f".item.kind.{e['kind']}" + ("" if e["status"] == "current" else ".old")), below]


def topic_button(project, topic):
    return button(topic, to_entry(project, topic), ".link")


# ---------------------------------------------------------------- charts

def week_chart(weeks, most, start):
    """Changes per week, on one scale for all projects so that they can be compared. start(i) is the first day of week i."""
    def bar(i, n):
        height = n and max(3, 30 * n / most)
        x, r = i * 12, min(3, height)
        return h.g[h.title(data_says=f"7 days from {{day}}: {count(n, 'change')}", data_day=start(i), data_show="short"),
                   h.rect(".hit", x=str(x - 1), y="0", width="12", height="33"),
                   h.path(d=f"M{x} 32V{32 - height + r:g}q0 {-r:g} {r:g} {-r:g}h{10 - 2 * r:g}q{r:g} 0 {r:g} {r:g}V32z") if n else None]
    return h.svg(".weeks", viewBox="0 0 142 33", role="img", aria_label=f"{count(sum(weeks), 'change')} in the last 12 weeks, {weeks[11]} in the last 7 days")[
        h.line(x1="0", x2="142", y1="32.5", y2="32.5"), (bar(i, n) for i, n in enumerate(weeks))]


def agent_days(dates, rows, day, who):
    """One line per agent and one square per day, in whole weeks. rows: (agent, its (date, how many) up to today). day and who: the square that is chosen"""
    level = lambda n: str(1 + sum(n >= x for x in (2, 4, 7)) if n else 0)

    def square(one, date, n):
        chosen = one == who and date.isoformat() == day
        about = {"data-says": f"{one}, {{day}}: {count(n, 'action') if n else 'nothing'}", "data-day": date.isoformat(), "data-show": "day", "data-level": level(n)}
        return h.button(".day", about, {"data-set": json.dumps({"day": "" if chosen else date.isoformat(), "who": "" if chosen else one, "page": "1"}), "aria-pressed": str(chosen).lower()}, type="button") if n else h.span(".day", about)
    return h.div[h.div(".agent-days")[
        h.div(".agent-row", aria_hidden="true")[h.span, h.div(".squares")[(h.span(".soft.from")[when(d.isoformat(), "short")] for d in dates[::7])]],
        (h.div(".agent-row")[h.b[one], h.div(".squares")[(square(one, d, n) for d, n in squares)]] for one, squares in rows)],
        h.div(".legend.soft", aria_hidden="true")["Nothing", (h.span(".day", data_level=str(n)) for n in range(5)), "7 or more a day"]]


def day_chart(days):
    """Columns for the last days, what agents did below and what people did on top. days: (date, by agents, by people)"""
    most = max(4, *(a + b for _, a, b in days))
    step = next(s for s in (n * 10 ** e for e in range(6) for n in (1, 2, 5)) if s * 4 >= most)
    top = step * -(-most // step)
    high = lambda n: n and max(2, 120 * n / top)

    def column(i, date, a, b):
        x, low = 34 + i * 14, high(a)
        part = lambda kind, base, height: h.path(kind, d=f"M{x} {base:g}v{-(height - (r := min(3, height))):g}q0 {-r:g} {r:g} {-r:g}h{10 - 2 * r:g}q{r:g} 0 {r:g} {r:g}v{height - r:g}z")
        square = h.rect(".agents", x=str(x), y=f"{130 - low:g}", width="10", height=f"{low:g}")
        return h.g[h.title(data_says=f"{{day}}: {a} by agents, {b} by people", data_day=date.isoformat(), data_show="day"), h.rect(".hit", x=str(x - 2), y="0", width="14", height="130"),
                   a > 0 and (square if b else part(".agents", 130, low)), b > 0 and part(".people", 130 - (low + 2 if a else 0), max(2, high(b) - 2) if a else high(b))]
    return h.div(".day-chart")[h.div(".key.soft")[h.span(".agents"), "Agents ", h.span(".people"), "People"],
        h.svg(viewBox="0 0 456 139", role="img", aria_label=f"In the last {len(days)} days: {sum(a for _, a, _ in days)} by agents, {sum(b for *_, b in days)} by people")[
            ([h.line(x1="32", x2="454", y1=f"{130 - 120 * n / top:g}", y2=f"{130 - 120 * n / top:g}"), h.text(x="27", y=f"{134 - 120 * n / top:g}", text_anchor="end")[str(n)]] for n in range(0, top + 1, step)),
            (column(i, *d) for i, d in enumerate(days))],
        h.div(".ends.soft", aria_hidden="true")[when(days[0][0].isoformat(), "short"), h.span["Today"]]]


def bars(rows):
    """One bar per name, with its number. rows: (name, how many), the longest first"""
    most = max(n for _, n in rows)
    return h.ul(".bars")[(h.li[h.span[name], h.svg(aria_hidden="true")[h.rect(width=f"{100 * n / most:.1f}%", height="12", rx="3")], h.b[str(n)]] for name, n in rows)]
