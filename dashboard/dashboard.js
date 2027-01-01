"use strict";
// The server builds every page, window and part (pages.py). This file fetches them, puts them in place, and makes them respond.
// What an attribute such as data-action means is explained at the top of parts.py.

const box = document.getElementById("box");

// ------------------------------------------------------------ asking the server

const HERE = "MemorAIse computer", AGENTS = "MemorAIse agents", SIZE = "MemorAIse items per page", START = "MemorAIse hides quick start", SHUT = "MemorAIse hides areas";                        // what this browser remembers
const slim = matchMedia("(max-width: 46rem)");                                       // where the areas are above the list, and closed until they are needed
const shown = new Set();                                                                // the other computers that are shown on the Access page
// The computer that this browser runs on can't be found out by a page, so the connect command passes it in the address, or the person types it once.
const browser = () => ({ version: document.documentElement.dataset.version, origin: location.origin, zone: Intl.DateTimeFormat().resolvedOptions().timeZone, here: localStorage.getItem(HERE),
  agents: (localStorage.getItem(AGENTS) ?? "").split(" "), shown: [...shown], size: Number(localStorage.getItem(SIZE)), hides_start: localStorage.getItem(START) === "yes", shut: slim.matches || localStorage.getItem(SHUT) === "yes" });

async function ask(address, data) {
  let r;
  try {
    r = await fetch(address, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  } catch { throw Error("The MemorAIse! server isn't answering. Check that it is running, then try again."); }
  if (r.ok) return r;
  const e = Error((await r.json().catch(() => ({ error: `The server failed (${r.status}). Its terminal shows why.` }))).error);
  if (r.status === 401 && address !== "/api/login") { e.signedOut = true; named = row = ""; box.close(); show(); }           // the address stays, for after signing in
  throw e;
}
const call = async (action, data) => (await ask("/api/" + action, data)).json();
async function html(what, values) {
  const t = document.createElement("template");
  t.innerHTML = await (await ask("/html/" + what, { values, browser: browser() })).text();        // htpy put in all texts as text
  local(t.content);
  return t.content;
}

// ------------------------------------------------------------ putting it in place

const SHOW = { time: { dateStyle: "medium", timeStyle: "short" }, day: { dateStyle: "medium" }, short: { day: "numeric", month: "short" }, month: { month: "short" } };
const written = (t, how) => { const d = new Date(/^\d{4}-\d\d-\d\d$/.test(t) ? t + "T12:00" : t); return how === "time" ? d.toLocaleString([], SHOW.time) : d.toLocaleDateString([], SHOW[how]); };
// Times in this browser's language and time zone, and Markdown as formatted text.
function local(root) {
  for (const e of root.querySelectorAll("time")) e.textContent = written(e.getAttribute("datetime"), e.dataset.show);
  for (const e of root.querySelectorAll("[data-says]")) {
    const text = e.dataset.says.replace("{day}", written(e.dataset.day, e.dataset.show));
    if (e.tagName === "title") e.textContent = text; else { e.title = text; if (e.tagName === "BUTTON") e.ariaLabel = text; }
  }
  for (const e of root.querySelectorAll("[data-markdown]")) e.replaceChildren(...blocks(e.textContent, JSON.parse(e.dataset.help ?? "null")));
}

// Each new element takes the place of the one with its id.
function swap(content) {
  for (const e of [...content.children]) {
    const old = box.open && box.querySelector("#" + CSS.escape(e.id)) || document.getElementById(e.id), focus = old?.contains(document.activeElement) && document.activeElement;
    if (!old) continue;
    old.replaceWith(e); ready(e);
    const typed = focus?.type === "search" && focus.name && e.querySelector(`[name="${focus.name}"]`);               // somebody may still be typing
    if (typed) { const at = focus.selectionStart; typed.value = focus.value; typed.focus({ preventScroll: true }); typed.setSelectionRange(at, at); }
    else if (focus) (focus.name ? e.querySelector(`[name="${focus.name}"]`) : focus.matches(".day") ? e.querySelector("[aria-pressed=true]") : null)?.focus({ preventScroll: true });
  }
}

if (location.search === "?updated") history.replaceState(null, "", "/" + location.hash);            // page() in pages.py sends here a page that was open during an update
let showing = 0;
// after: the action that was just run, for a page that says what happened
// from: the button that leads here, if the page that it is on should stay when this one can't be had
async function show(after, from) {
  const mine = ++showing, [path, tab = ""] = decodeURIComponent(location.hash.replace(inAddress()?.[0] ?? "", "").replace(/^#\/?/, "")).split("?");
  if (!path && tab.startsWith("access=")) {               // from the connect command
    localStorage.setItem(HERE, tab.slice(7, 47)); history.replaceState(null, "", "#/?access"); return show();
  }
  const entry = entryNamed(), front = document.querySelector("#app .now [aria-selected=true]")?.dataset.tab;
  if (entry && path && !/^entries\b/.test(tab)) { history.replaceState(null, "", `#/${path.split("/").map(encodeURIComponent).join("/")}?entries&entry=${encodeURIComponent(entry)}`); return show(after, from); }          // an address from when an entry had a window on every page
  let page;
  try { page = await html("page", { path, tab, after, entry, front: row && inAddress()?.[1] === row ? front : "" }); }
  catch (e) {
    if (e.signedOut || mine !== showing) return;
    if (from?.back) { history.replaceState(null, "", from.back); throw e; }
    const again = h("button", { type: "button" }, "Try again"); again.dataset.again = "";
    return document.getElementById("app").replaceChildren(h("div", { className: "panel" }, h("p", { className: "bad", role: "alert" }, e.message), h("div", { className: "row" }, again)));
  }
  if (mine !== showing) return;
  unsaved = false;                     // a form that stays says it again
  document.title = page.querySelector("title").textContent; page.querySelector("title").remove();
  const moved = page.querySelector("[data-moved]");                                      // the page chose what to show first, and its address says so
  if (moved && !inAddress()) history.replaceState(null, "", moved.dataset.moved);
  swap(page);
  const now = document.querySelector("#app .now");
  if (now) { named = row = inAddress()[1]; now.scrollIntoView({ block: "nearest" }); } else row = "";
  document.querySelector("#app [autofocus]")?.focus();
  await openNamed();
}

function open(content) {
  const x = h("button", { type: "button", className: "x", ariaLabel: "Close", onclick: leave }, "\u00d7"), body = h("div", {}, [...content.childNodes]);
  box.replaceChildren(x, body); typed = false;
  if (!box.open) box.showModal();
  ready(body);
  (body.querySelector("[autofocus]") ?? [...body.querySelectorAll("[contenteditable], summary, input:not([type=hidden]), select, textarea")].find(e => e.checkVisibility()) ?? x).focus();
  box.scrollTop = 0;
  body.querySelector("[data-by-itself]")?.click();
}
// While an entry is open in the list, or the window of a question or a work item, the address names it, so that it can be copied (data-address).
let named = "", row = "";              // row: the entry. A window above it can have its own name meanwhile
function setNamed(what) {
  const now = location.hash || "#/", bare = named ? now.replace("&" + named, "").replace(/\?$/, "") : now;
  named = what ?? row;
  history.replaceState(null, "", named ? `${bare}${bare.includes("?") ? "" : "?"}&${named}` : bare);
}
const inAddress = () => location.hash.match(/&((entry|question|work)=([^&]*))/);
// The brief isn't in the list, and has a window
const entryNamed = () => { const [, , word, value] = inAddress() ?? []; return word === "entry" && decodeURIComponent(value) !== "project-brief" ? decodeURIComponent(value) : ""; };
async function openNamed() {
  const [, all, word, value] = inAddress() ?? [];
  if (!all || entryNamed() || box.open || !document.querySelector("nav[aria-label=Project]")) return;
  const before = location.hash, project = decodeURIComponent(before.replace(/^#\/?/, "").split("?")[0]);
  let content;
  try { content = await html("addressed", { project, word, value: decodeURIComponent(value) }); }
  catch (e) {
    if (e.signedOut) return;
    content = h("div", {}, h("h2", {}, "This can't be shown"), h("p", { role: "alert" }, e.message));
  }
  if (location.hash === before && !box.open) { named = all; open(content); }
}
const close = () => { if (named) setNamed(); box.close(); };
// Closed by the person: what they wrote is lost only if they close twice.
let typed = false;
box.addEventListener("input", ev => { if (ev.target.matches("textarea, [contenteditable]")) typed = true; });
function leave(ev) {
  if (!typed) return close();
  typed = false; ev?.preventDefault();
  fail([...box.querySelectorAll(".foot")].find(e => e.checkVisibility()) ?? box.querySelector("h2"), Error("What you wrote isn't saved. Close again to discard it."));
}
box.addEventListener("cancel", leave);
box.onclose = () => { if (box.open) return; if (named) setNamed(); box.replaceChildren(); };          // a token must not stay in the page

// A long text on a page, such as the brief or a new version of an entry: the first click on what leads away only says that it isn't saved
let unsaved = false;
function keeps() {
  const form = unsaved && document.querySelector("#app [data-keeps]");
  unsaved = false;
  if (!form) return false;
  form.warned = true;                  // until more is written
  const tab = form.closest("[data-panel][hidden]"); if (tab) front(tab.parentElement.querySelector(`[data-tab=${tab.dataset.panel}]`));
  fail(form.querySelector(".foot"), Error("What you wrote isn't saved. Do that again to discard it."));
  form.scrollIntoView({ block: "nearest" });
  return true;
}
addEventListener("click", ev => {
  if (ev.target.closest("a[href^='#'], #app :is([data-opens], [data-set]:not([data-values] *), [data-leaves], [data-inline], .opened button:is([data-go], [data-action], [data-window]))") || document.querySelector("#app .edited") && ev.target.closest("#app :is(button:is([data-go], [data-action], [data-window]), [data-filter] input)") ? keeps() : false) { ev.preventDefault(); ev.stopPropagation(); }
}, true);
addEventListener("beforeunload", ev => { if (unsaved) ev.preventDefault(); });

function fail(near, e) {
  if (e.signedOut) return;
  if (near.parentElement?.tagName === "P") near = near.parentElement;       // not in the middle of a sentence
  const foot = near.classList.contains("foot");         // there it stays in sight, beside the buttons
  (foot ? near : near.parentElement).querySelector(":scope > .bad[role=alert]")?.remove();
  near[foot ? "append" : "after"](h("p", { className: "bad", role: "alert" }, e.message));
}

// ------------------------------------------------------------ what buttons, forms and fields do

// The values given with data-with, and those of the fields in root. Ticks and repeated fields become lists, even with nothing ticked.
function values(root, given) {
  const d = { ...JSON.parse(given?.dataset.with ?? "{}") }, lists = new Set();
  for (const e of root?.querySelectorAll("[name]") ?? []) {
    if (e.disabled || e.closest(".opened") !== root.closest(".opened")) continue;          // what is open in a list is a form of its own
    if (e.type === "checkbox" || "list" in e.dataset) {
      if (!lists.has(e.name)) { lists.add(e.name); d[e.name] = []; }
      if (e.type !== "checkbox" || e.checked) d[e.name].push(e.value);
    } else d[e.name] = "json" in e.dataset ? JSON.parse(e.value) : e.type === "number" ? Number(e.value) : e.value === e.dataset.empty ? null : e.value;
  }
  return d;
}

// Turning the page of a list goes to its start, which can be far down
let turned = "";
document.addEventListener("click", ev => { turned = ev.target.closest(".pages a")?.closest("[data-top]")?.dataset.top ?? ""; }, true);
const toTop = id => { const e = document.getElementById(id); if (e && e.getBoundingClientRect().top < 0) e.scrollIntoView(); };
let told;              // what was just done, for the page that comes next
// Does what the attributes of a button or a form say.
async function act(e, d) {
  if (e.dataset.window) {
    open(await html(e.dataset.window, d));
    if (e.dataset.address) setNamed(e.dataset.address);
    if (e.tagName === "FORM" || e.dataset.window === "project-file") show();              // it changed something
    return;
  }
  if (e.dataset.action) {
    const answer = await call(e.dataset.action, d), problem = JSON.parse(e.dataset.problems ?? "{}")[answer.status];
    if (problem) throw Error(problem);
    if (answer.status === "taken") return open(await html(e.dataset.taken, { ...d, topic: answer.topic }));          // nothing was done yet: the person looks first
    if (/^(add|allow)-computer$/.test(e.dataset.action)) shown.add(answer.id);
    if (e.dataset.action === "retire") { row = ""; if (!box.open) setNamed(); }
    if (box.open) close();
    told = { action: e.dataset.action, sent: { ...d, text: undefined }, answer };      // a file that was read needn't go back
    if (!e.dataset.go) { const after = told; told = undefined; return show(after); }
  }
  if (e.dataset.go) { if (location.hash === e.dataset.go) { if (box.open) close(); const after = told; told = undefined; await show(after); if (after) scrollTo(0, 0); } else {          // what was done stands at the top
    const back = e.tagName === "BUTTON" && !e.dataset.action && (location.hash || "#/");
    await new Promise((done, stop) => { arrived = { done, stop, back }; location.hash = e.dataset.go; });
  } }
}
let settled = -1;      // the place of the group of duplicates whose button was pressed last
let arrived;           // what a button waits for, while its page is on the way

// A button that started something is gray until that is finished, also if the page is drawn again meanwhile, and says so beside it when it takes a while.
const working = new Map(), keyOf = b => JSON.stringify([b.dataset.window, b.dataset.action, b.dataset.with, b.dataset.go]);
const same = key => [...document.querySelectorAll("button")].filter(b => keyOf(b) === key);
function rests(b, says) {
  b.disabled = true;
  if (says && !b.classList.contains("icon-only") && !b.parentElement.querySelector(":scope > .moment")) b.parentElement.append(h("span", { className: "soft moment", role: "status" }, says));
}
async function during(b, work) {
  const key = keyOf(b), says = b.dataset.waits ?? "One moment\u2026";
  if (working.has(key)) return;
  working.set(key, ""); rests(b);
  const slow = setTimeout(() => { working.set(key, says); for (const x of same(key)) rests(x, says); }, 700);
  try { await work(); }
  catch (e) { fail((b.isConnected ? b : same(key)[0] ?? b).closest(".foot") ?? (b.isConnected ? b : same(key)[0] ?? b), e); }
  finally { clearTimeout(slow); working.delete(key); for (const x of new Set([b, ...same(key)])) { x.disabled = false; x.parentElement?.querySelector(":scope > .moment")?.remove(); x.closest("[data-choices]")?.count?.(); } }
}

// Buttons that do something in the page itself
const DO = {
  close: () => leave(),
  opens: b => unfold(b),
  tab: b => front(b),
  edits: b => {
    const panel = b.closest("[data-panel]"), form = panel.querySelector("form"), says = panel.querySelector(".says-now"), on = form.hidden;
    if (!on) { form.reset(); unframe(form.querySelector(".rewritten > .row > button")); form.look(); }
    form.hidden = !on; says.hidden = on;
    if (on && b.dataset.edits === "rewrite") setTimeout(() => form.querySelector("[data-rewrite]").click());
    if (on) { const text = form.querySelector("textarea"); text.focus(); text.setSelectionRange(text.value.length, text.value.length); } else says.querySelector("[data-edits]").focus();
  },
  inline: b => editHere(b),
  shuts: b => shut(b.closest(".edited")),
  dismiss: b => { b.closest("[data-part]").querySelector("textarea").focus(); unframe(b); },
  again: () => show(),
  copy: async b => {
    const text = b.parentElement.querySelector("pre"), says = b.nextElementSibling;
    if (navigator.clipboard) await navigator.clipboard.writeText(text.textContent);
    else {                                                // over http browsers have no clipboard, except on localhost, but still copy what is selected
      getSelection().selectAllChildren(text);
      const done = document.execCommand("copy");
      if (!done) throw Error("The browser doesn't allow it. The text is selected, so copy it with the keyboard.");
      getSelection().removeAllRanges();
    }
    b.parentElement.classList.add("copied"); says.textContent = "Copied";
    setTimeout(() => { b.parentElement.classList.remove("copied"); says.textContent = ""; }, 2000);
  },
  save: b => save(b.closest("[data-step]").querySelector("[data-file]")),
  turn: async b => {
    const step = b.closest("[data-step]"), root = b.closest("[data-part]");
    if (!turn(step, Number(b.dataset.turn)) || !("load" in b.dataset)) return;
    document.getElementById(root.dataset.part).textContent = b.dataset.load;
    await part(root); first(document.getElementById(root.dataset.part)?.closest("[data-step]"));
  },
  set: b => { const root = b.closest("[data-part]") ?? b.closest("[data-values]"); for (const [k, v] of Object.entries(JSON.parse(b.dataset.set))) { const field = root.querySelector(`[name="${k}"]`), list = field.closest(".named"); if (list) list.set(v); else field.value = v; } if (b.dataset.at) history.pushState(null, "", b.dataset.at); if (!("part" in root.dataset)) return; const top = b.closest("[data-top]")?.dataset.top; return part(root).then(() => top && toTop(top)); },
  draft: async b => {                                      // the text model writes what the option stands for. Without it the option itself is filled in
    const says = b.closest("dialog").querySelector("[data-drafting]"), field = b.closest("dialog").querySelector(`[name=${b.dataset.field}]`), was = field.value;
    says.textContent = " " + b.dataset.draft;
    try { b.dataset.fill = (await call("draft-answer", JSON.parse(b.dataset.with))).text; delete b.dataset.draft; says.textContent = ""; }
    catch (e) { says.textContent = " " + e.message; }
    if (b.isConnected && field.value === was) DO.fill(b);
  },
  fill: b => {                                             // as if it was typed, so that undo brings back what was there
    const field = b.closest("[data-part=rewritten], dialog, .opened").querySelector(`[name=${b.dataset.field}]`);
    field.focus(); field.select();
    if (!document.execCommand("insertText", false, b.dataset.fill)) field.value = b.dataset.fill;
    unframe(field.closest("[data-part=rewritten]")?.querySelector(".rewritten"), b.closest(".suggested-text"));
  },
  rewrite: async b => {                                    // the text stays as it is if this fails
    const root = b.closest("[data-part]"), field = `[name=${b.dataset.field}]`, text = root.querySelector(field), says = b.nextElementSibling;
    if (!text.value.trim()) return text.focus();
    const byItself = "byItself" in b.dataset, was = JSON.stringify(values(root, root));               // then nobody asked, so the text can be changed meanwhile, and stays if it was
    delete b.dataset.byItself;
    says.textContent = b.dataset.rewrite; text.readOnly = !byItself;
    try {
      const content = await html(root.dataset.part, { ...values(root, root), rewrite: true });
      if (!root.isConnected || byItself && JSON.stringify(values(root, root)) !== was) return;
      swap(content);
      if (!byItself) root.querySelector(field).focus();
    }
    finally { says.textContent = ""; text.readOnly = false; }
  },
  addTime: b => { const t = b.closest("fieldset"); const e = t.querySelector("template").content.cloneNode(true); t.querySelector("[data-times]").append(e); t.querySelector("[data-times]").lastElementChild.querySelector("input").focus(); },
  remove: b => b.parentElement.remove(),
  scroll: b => { const row = b.parentElement.querySelector("nav"); row.scrollBy({ left: b.dataset.scroll * row.clientWidth * .8, behavior: "smooth" }); },
};
// The suggested text goes away once it was used or refused. After it was used, a link brings the own text back.
function unframe(b, used) {
  const root = b?.closest(".rewritten");
  if (!root) return;
  root.querySelectorAll(".suggested-text, .suggested-text ~ *").forEach(e => e.remove());
  const back = root.querySelector("[data-fill]"); if (back) back.hidden = !used;
}
// A form takes the place of an item in a list, and the item comes back when it is closed.
async function editHere(b) {
  const item = b.closest("li, section"), mine = ++unfolding, content = await html(b.dataset.inline, JSON.parse(b.dataset.with));
  if (mine !== unfolding || !item.isConnected) return;
  const open = document.querySelector("#app .edited"); if (open) shut(open);
  item.append(content); item.classList.add("edited"); item.back = b;
  const form = item.lastElementChild; ready(form);
  form.querySelector("textarea").focus({ preventScroll: true });
  item.scrollIntoView({ block: "nearest" });
}
function shut(item) {
  item.lastElementChild.remove(); item.classList.remove("edited"); unsaved = false;
  item.back.focus();
}
// Opens an entry below its row, one at a time, and closes it with a second click. The row stays where it is on the screen.
let unfolding = 0;
async function unfold(b) {
  const li = b.closest("li"), mine = ++unfolding, fold = () => { const now = document.querySelector("#app .now"); now?.querySelector(".opened").remove(); now?.classList.remove("now"); now?.querySelector("[data-opens]")?.setAttribute("aria-expanded", "false"); row = ""; };
  if (li.classList.contains("now")) { fold(); return setNamed(); }
  const content = await html("opened", JSON.parse(b.dataset.with)), at = b.getBoundingClientRect().top;
  if (mine !== unfolding || !li.isConnected) return;
  fold(); setNamed();
  li.append(content); li.classList.add("now"); b.ariaExpanded = "true"; ready(li.lastElementChild);
  row = "entry=" + encodeURIComponent(b.dataset.opens); setNamed();
  scrollBy(0, b.getBoundingClientRect().top - at);
}
function front(b) {
  for (const t of b.parentElement.children) { t.ariaSelected = String(t === b); t.tabIndex = t === b ? 0 : -1; }
  for (const p of b.closest(".opened").querySelectorAll("[data-panel]")) p.hidden = p.dataset.panel !== b.dataset.tab;
}
document.addEventListener("keydown", ev => {                      // the arrows go from tab to tab, as in every program
  const by = { ArrowRight: 1, ArrowLeft: -1 }[ev.key], tabs = by && ev.target.matches?.("[data-tab]") && [...ev.target.parentElement.children];
  if (tabs) { ev.preventDefault(); const to = tabs[(tabs.indexOf(ev.target) + by + tabs.length) % tabs.length]; front(to); to.focus(); }
});
function save(file) {
  const a = h("a", { href: URL.createObjectURL(new Blob([file.textContent])), download: file.dataset.file });
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function turn(step, by) {
  if (by > 0 && [...step.querySelectorAll("input, select, textarea")].some(e => !e.reportValidity())) return false;
  const all = [...box.querySelectorAll("[data-step]")], other = all[all.indexOf(step) + by];
  step.hidden = true; other.hidden = false; box.scrollTop = 0;
  if (step.parentElement.ariaCurrent) { step.parentElement.ariaCurrent = null; other.parentElement.ariaCurrent = "step"; }
  first(other);
  return true;
}
const first = step => ([...step?.querySelectorAll("summary, input:not([type=hidden]), select") ?? []].find(e => e.checkVisibility()) ?? box.querySelector(".x"))?.focus();
// Enter goes to the next step, as a click on Next does
document.addEventListener("keydown", ev => {
  const next = ev.key === "Enter" && !ev.defaultPrevented && ev.target.matches?.("[data-step] input") && ev.target.closest("[data-step]").querySelector("[data-turn='1']");
  if (next) { ev.preventDefault(); next.click(); }
});

document.addEventListener("click", async ev => {
  const b = ev.target.closest("button"), what = b && Object.keys(DO).find(k => k in b.dataset);
  if (!b || !what && !b.dataset.window && !b.dataset.action && !b.dataset.go) return;
  if (!what) return during(b, () => act(b, values("alone" in b.dataset ? null : b.closest("[data-values]"), b)));
  b.disabled = !["set", "scroll", "opens", "tab", "edits"].includes(what);                            // a button that is off loses the focus
  try { await DO[what](b); }
  catch (e) { fail(b.closest(".foot") ?? b, e); }
  finally { if (what !== "scroll") b.disabled = false; }
});

document.addEventListener("submit", async ev => {
  ev.preventDefault();
  const f = ev.target, ok = f.querySelector(".foot > .main:not([type=button])"), other = JSON.parse(ev.submitter?.dataset.with ?? "{}");      // a second button that saves in another way
  ok.disabled = f.sending = true;
  try {
    await f.pending;
    f.check?.();
    if ("asks" in f.dataset) await wait(f.querySelector("input").value, true);
    else if ("names" in f.dataset) await useName(f);
    else await act(f, { ...values(f, f), ...other });
  } catch (e) { fail(ok.closest(".foot"), e); }
  finally { ok.disabled = f.sending = false; f.look?.(); }
});

// Fetches a part again after one of its fields changed. The newest request wins.
function part(root, changed = "") {
  const mine = root.latest = (root.latest ?? 0) + 1;
  if (root.querySelector(".opened")) { row = ""; setNamed(); }                          // the list is drawn again, with every entry closed
  if ("load" in root.dataset) document.getElementById(root.dataset.part).textContent = root.dataset.load;
  return root.pending = (async () => {
    try {
      const content = await html(root.dataset.part, { ...values(root, root), changed });
      if (mine !== root.latest || !root.isConnected) return;
      swap(content);
    } catch (e) {
      if (e.signedOut || mine !== root.latest) return;
      document.getElementById(root.dataset.part)?.replaceChildren(h("p", { className: "bad", role: "alert" }, e.message));
    }
  })();
}
let timer;
const changed = ev => {
  const e = ev.target, root = e.closest("[data-part]");
  if ("shows" in e.dataset) for (const x of e.closest("li, [data-part], form").querySelectorAll("[data-for]")) x.hidden = x.dataset.for !== e.value;
  if (e.closest(".opened") && !root?.closest(".opened")) return;                         // a field of the open entry, and not a filter of the list around it
  if (root?.querySelector(".opened") && keeps()) return;
  if (!root || !e.name || root.dataset.on && !root.dataset.on.split(" ").includes(e.name)) return;
  if (e.name === "agents") localStorage.setItem(AGENTS, values(root).agents.join(" "));      // because the next project on this computer usually needs the same
  clearTimeout(timer);
  if (ev.type === "input") timer = setTimeout(() => part(root, e.name), 250); else part(root, e.name);
};
document.addEventListener("change", ev => { if (ev.target.type !== "search") changed(ev); });
document.addEventListener("input", ev => { if (ev.target.type === "search") changed(ev); });

// ------------------------------------------------------------ dropdowns with ticks or a search

document.addEventListener("change", ev => {
  const list = ev.target.closest(".pick[data-none]");
  if (!list) return;
  const all = list.querySelector("[data-every]"), boxes = [...list.querySelectorAll("input[name]")];
  if (ev.target === all) for (const b of boxes) b.checked = all.checked;
  const on = boxes.filter(b => b.checked);
  if (all) { all.checked = on.length === boxes.length; all.indeterminate = on.length > 0 && !all.checked; }
  list.querySelector("summary span").textContent = all?.checked ? list.dataset.all : !on.length ? list.dataset.none : list.dataset.some?.replace("{n}", on.length) ?? on.map(i => i.parentElement.textContent).join(", ");
});
// The filters on Questions: the page shows only what is ticked, and the list stays open. The address holds the choice, so the tabs keep it.
const ticks = key => ({ is: w => w.startsWith(key + "="), words: (on, all) => all ? [] : on.length ? on.map(x => `${key}=` + encodeURIComponent(encodeURIComponent(x))) : [key + "="] });
const FILTERS = {
  by: ticks("by"), model: ticks("model") };
document.addEventListener("change", async ev => {
  const list = ev.target.closest("[data-filter]");
  if (!list) return;
  const name = list.dataset.filter, boxes = [...list.querySelectorAll("input[name]")], on = boxes.filter(b => b.checked).map(b => b.value), at = [...list.querySelectorAll("input")].indexOf(ev.target);
  const [page, ...rest] = location.hash.split("&");
  history.replaceState(null, "", [page, ...FILTERS[name].words(on, on.length === boxes.length), ...rest.filter(w => !FILTERS[name].is(w) && !/^\d+$/.test(w))].join("&"));
  await show();
  const again = document.querySelector(`[data-filter=${name}]`);
  if (again) { again.open = true; again.querySelectorAll("input")[at]?.focus(); }
});
let finding;
document.addEventListener("input", ev => {           // the search on Questions, which goes into the address like the filters
  if (!("finds" in ev.target.dataset)) return;
  clearTimeout(finding);
  const words = ev.target.value.trim(), here = location.hash.split("?")[0];
  finding = setTimeout(() => {
    const [page, ...rest] = location.hash.split("&");
    if (!ev.target.isConnected && !document.querySelector("#app [data-finds]") || !page.startsWith(here + "?questions") || keeps()) return;
    history.replaceState(null, "", [page, ...rest.filter(w => !w.startsWith("find=") && !/^\d+$/.test(w)), ...(words ? ["find=" + encodeURIComponent(encodeURIComponent(words))] : [])].join("&"));
    return show();
  }, 250);
});
document.addEventListener("input", ev => {           // a search in the list, which keeps what is ticked
  if ("findTick" in ev.target.dataset) for (const x of ev.target.parentElement.querySelectorAll("label")) x.hidden = !x.textContent.toLowerCase().includes(ev.target.value.trim().toLowerCase());
});
const closePick = e => { const open = document.querySelector(".pick[open]"); if (open && (e.key === "Escape" || e.type === "pointerdown" && !open.contains(e.target))) { open.open = false; if (e.key) e.preventDefault(); } };       // Escape closes only the list, not the window around it
addEventListener("pointerdown", closePick); addEventListener("keydown", closePick);

const plain = text => text.trim().replace(/\s+/g, " ");
const slug = text => text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "");     // as the server writes names

function nameList(root) {
  const whole = root.querySelector("details"), title = whole.querySelector("summary"), find = whole.querySelector("input"), hidden = root.lastElementChild;
  const fresh = whole.querySelector("[data-new]"), names = [...whole.querySelectorAll("[data-name]")], { what, none, fresh: add } = root.dataset, clean = "plain" in root.dataset ? plain : slug;
  const same = text => names.find(b => b.dataset.name && b.dataset.name.toLowerCase() === text.toLowerCase())?.dataset.name;
  root.set = v => { hidden.value = v; title.textContent = v || none || `Choose ${what}`; if (whole.open) { whole.open = false; title.focus(); } };
  const choose = v => { root.set(v); hidden.dispatchEvent(new Event("change", { bubbles: true })); };
  const draw = () => {
    const text = clean(find.value);
    fresh.textContent = text ? `${add}: ${text}` : add; fresh.hidden = !!text && !!same(text);
    for (const b of names) b.hidden = b.dataset.name ? !b.dataset.name.toLowerCase().includes(text.toLowerCase()) : !!text;
  };
  fresh.onclick = () => {
    const text = clean(find.value);
    if (text) return choose(text);
    find.placeholder = "Type the new name"; for (const b of [fresh, ...names]) b.hidden = true; find.focus();
  };
  for (const b of names) b.onclick = () => choose(b.dataset.name);
  find.oninput = draw;
  find.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); const v = clean(find.value); if (v) choose(same(v) ?? v); } };
  whole.ontoggle = () => { if (whole.open) { find.value = ""; find.placeholder = `Find ${what}`; draw(); find.focus(); } };
}

// ------------------------------------------------------------ what new content needs, each for the elements that have it

const READY = {
  ".named": nameList,
  "[data-puts]": e => e.addEventListener("change", async () => {
    const { area, was, topic, ...d } = JSON.parse(e.dataset.puts), root = e.closest("[data-part]"), to = e.querySelector("[name=area]").value;
    if (to === area) return;
    const mine = root.latest = (root.latest ?? 0) + 1;
    e.inert = true;
    try {
      try { await call("move-entries", { project: d.project, ids: [d.id], area: to }); } catch (x) { e.querySelector(".named").set(area); throw x; }
      const list = values(root, root), content = await html("entries", { ...list, entry: topic, was: list.area === "*" ? was : list.area });          // one area in sight: the entry stays in its list
      if (mine !== root.latest || !root.isConnected) return;
      const top = () => root.querySelector(".now").getBoundingClientRect().top, at = top();
      swap(content); scrollBy(0, top() - at);
      root.querySelector(".now .puts summary").focus({ preventScroll: true });
    } catch (x) { fail(e.parentElement, x); } finally { e.inert = false; }
  }),
  "nav [aria-current]": e => { e.parentElement.scrollLeft = e.offsetLeft - 60; },              // on a phone, the open tab in sight
  ".areas": e => {
    const list = e.querySelector("nav"), now = list.querySelector("[aria-current]"), see = () => { if (now) list.scrollTop = now.offsetTop - list.clientHeight / 3; };
    see(); e.ontoggle = () => { if (!slim.matches) localStorage.setItem(SHUT, e.open ? "no" : "yes"); see(); };
  },
  // A row of tabs that can be wider than the page: arrows at its ends while there is more, the wheel turns it, and the open tab is in sight
  ".bar nav": e => {                                                                     // the names that open beside their icon
    const links = [...e.children], name = a => a.querySelector(".name"), full = a => parseFloat(name(a).style.getPropertyValue("--open"));
    const measure = () => { for (const a of links) { const n = name(a), was = n.style.width; n.style.width = "0"; n.style.setProperty("--open", `${n.scrollWidth + 1}px`); n.style.width = was; } };
    measure(); document.fonts.ready.then(measure);
    // A name that closes on the left moves the icons after it. So it waits until the name under the mouse is open, and until the mouse stays on that one when it closes
    const shut = a => a.offsetWidth - name(a).offsetWidth + (a.hasAttribute("aria-current") ? full(a) : 0);
    let on, x, timer;
    const close = () => {
      const a = links[on], end = links.slice(0, on).reduce((sum, b) => sum + shut(b), e.getBoundingClientRect().left) + a.offsetWidth - name(a).offsetWidth + full(a);
      if (x < end - 4) { timer = 0; for (const b of links) name(b).style.width = ""; }
    };
    e.onpointermove = ev => {
      const at = links.indexOf(ev.target.closest("a")); x = ev.clientX;
      if (at < 0 || ev.pointerType !== "mouse" || slim.matches) return;
      if (at === on) { if (timer === null) close(); return; }
      const wide = links.map((b, i) => i < at && !b.hasAttribute("aria-current") ? name(b).offsetWidth : 0); on = at;
      let over = wide.reduce((sum, w, i) => sum + w + shut(links[i]), links[at].hasAttribute("aria-current") ? 0 : full(links[at])) - e.clientWidth;
      wide.forEach((w, i) => { const less = Math.min(w, Math.max(over, 0)); wide[i] -= less; over -= less; });          // no more than the bar has room for, so nothing moves to the right
      links.forEach((b, i) => { if (!b.hasAttribute("aria-current")) name(b).style.width = wide[i] ? `${wide[i]}px` : ""; });
      clearTimeout(timer); timer = setTimeout(() => { timer = null; close(); }, 200);
    };
    e.onpointerleave = () => { clearTimeout(timer); on = undefined; for (const a of links) name(a).style.width = ""; };
  },
  ".scrolls": e => {
    const row = e.querySelector("nav"), [back, on] = e.querySelectorAll("[data-scroll]"), now = row.querySelector("[aria-current]");
    const draw = () => { const most = row.scrollWidth - row.clientWidth; e.classList.toggle("fits", most < 2); back.disabled = row.scrollLeft < 2; on.disabled = row.scrollLeft > most - 2; };
    row.onscroll = draw; new ResizeObserver(draw).observe(row);
    row.addEventListener("wheel", ev => {
      if (Math.abs(ev.deltaX) > Math.abs(ev.deltaY) || (ev.deltaY < 0 ? back : on).disabled) return;
      ev.preventDefault(); row.scrollLeft += ev.deltaY;
    }, { passive: false });
    draw(); if (now) row.scrollLeft += now.getBoundingClientRect().left - row.getBoundingClientRect().left - row.clientWidth / 3;
  },
  ".pick[data-all]": e => { const all = e.querySelector("[data-every]"); all.indeterminate = !all.checked && !!e.querySelector("input[name]:checked"); },
  "[data-system]": e => { if (navigator.userAgent.includes("Windows")) e.value = "ps1"; e.dispatchEvent(new Event("change", { bubbles: true })); },
  "[data-file]": save,
  // The command for the system that is chosen beside it
  "#agents": e => {
    const system = e.closest("[data-part]").querySelector("[data-system]").value;
    for (const x of e.querySelectorAll("[data-for]")) x.hidden = x.dataset.for !== system;
  },
  // What is there already on the topic decides what the form does.
  "#existing[data-submit]": e => {
    const f = e.closest("form"), fields = JSON.parse(e.dataset.fields ?? "{}");
    f.dataset.action = e.dataset.action; f.dataset.with = JSON.stringify({ ...JSON.parse(f.dataset.with), ...JSON.parse(e.dataset.with) });
    f.querySelector(".foot > .main").textContent = e.dataset.submit;
    if ("kind" in fields) { const kind = f.querySelector("[name=kind]"); kind.value = fields.kind; for (const x of f.querySelectorAll("[data-for]")) x.hidden = x.dataset.for !== fields.kind; }
    if ("area" in fields) f.querySelector("[name=area]").closest(".named").set(fields.area);
  },
  "[name=topic]": e => { e.form.check = () => { if (!e.value) throw Error("Choose a topic, or create a new one."); }; },
  "[name=repo][type=hidden]": ({ form }) => { form.check = () => { if (!form.querySelector("[name=repo]").value) throw Error("Choose a repository."); }; },
  "[data-same]": e => { e.form.check = () => { if (e.value.trim() !== e.dataset.same) throw Error(`That isn't ${e.dataset.same}.`); }; },
  ".rich": e => {
    const text = e.parentElement.querySelector("[name=content]"), says = e.parentElement.querySelector("[data-limit]"), limit = Number(says.dataset.limit);
    richText(e, text.value, t => { text.value = t; says.textContent = `${t.length.toLocaleString()} of ${limit.toLocaleString()} characters, with the formatting.`; says.className = t.length > limit ? "bad" : "soft"; text.form.look?.(); });
    text.form.check = () => {
      if (!text.value) throw Error("Write something first.");
      if (text.value.length > limit) throw Error(`This is too long by ${text.value.length - limit} character${text.value.length - limit === 1 ? "" : "s"}.`);
    };
  },
  // Turns the fields of an element on and off, and checks that enough is chosen
  "[data-switches]": e => {
    const on = document.getElementById(e.dataset.switches), draw = () => { on.hidden = !e.checked; for (const i of on.querySelectorAll("input")) i.disabled = !e.checked; };
    e.onchange = draw; draw();
    e.form.check = () => { for (const f of e.checked ? on.querySelectorAll("[data-needs]") : []) if (![...f.querySelectorAll("input")].some(i => i.type !== "checkbox" || i.checked)) throw Error(f.dataset.needs); };
  },
  "button": b => { const key = keyOf(b); if (working.has(key)) rests(b, working.get(key)); },
  "#asking": () => again(),
  "#unused-soon[data-soon]": e => { const look = () => setTimeout(async () => {
    if (!e.isConnected) return;
    try { const content = await html("unused_soon", {}); if (!e.isConnected) return; if (content.firstElementChild.dataset.state !== e.dataset.state) return show(); } catch (x) { if (x.signedOut) return; }
    look();                                 // also after a request that failed, such as during an update of the server
  }, 5000); look(); },
  // A text that fits in its two lines, with nothing else to tell, can't be opened
  ".in-full:not([data-more])": e => { const text = e.querySelector(".clip"); if (!e.open && text.clientHeight && text.scrollHeight <= text.clientHeight + 1) e.replaceWith(Object.assign(document.createElement("div"), { className: text.className, textContent: text.textContent })); },
  "[data-soon]:not(#unused-soon)": e => { setTimeout(async () => { if (e.isConnected) try { swap(await html(e.id, JSON.parse(e.dataset.soonWith || "{}"))); } catch { } }, e.dataset.soon === "now" ? 0 : 5000); },
  "[data-redraws]": () => { if (!busy()) redraw(); },
  // Whether the page still shows what the server has. If not, it is drawn again, but never while somebody is in the middle of something
  "[data-synced]": e => { setTimeout(async () => {
    if (!e.isConnected) return;
    try {
      const content = await html("synced", JSON.parse(e.dataset.with)), changed = content.firstElementChild.dataset.synced !== e.dataset.synced;
      if (!e.isConnected) return;
      if (changed && !busy()) {
        return redraw();
      }
      if (changed) content.firstElementChild.dataset.synced = e.dataset.synced;         // so that it is seen again next time
      swap(content);
    } catch (x) { if (!x.signedOut && e.isConnected) READY["[data-synced]"](e); }
  }, 30000); },
  // A part that takes a while: fetched as soon as its window is open
  "[data-now]": async e => { try { const content = await html(e.id, JSON.parse(e.dataset.with)); if (e.isConnected) { swap(content); first(document.getElementById(e.id)); } } catch (x) { if (!x.signedOut && e.isConnected) e.replaceChildren(h("p", { className: "bad", role: "alert" }, x.message)); } },
  // A chosen file is read here, and its text goes in the field below, where it can be seen before anything is sent
  "[data-reads]": e => { e.onchange = async () => {
    const file = e.files[0], text = e.form.querySelector("[name=text]");
    e.setCustomValidity(""); text.value = e.form.querySelector("[name=file]").value = "";
    if (!file) return;
    if (file.size > 1e6) e.setCustomValidity("This file is too big. A text file of up to 1 MB works.");
    else {
      const bytes = new Uint8Array(await file.arrayBuffer()), wide = bytes[0] === 255 && bytes[1] === 254 ? "utf-16le" : bytes[0] === 254 && bytes[1] === 255 ? "utf-16be" : "";
      let read;
      try { read = new TextDecoder(wide || "utf-8", { fatal: true }).decode(bytes); } catch { read = new TextDecoder("windows-1252").decode(bytes); }
      if (read.includes("\0")) e.setCustomValidity("This isn't a text file. Save it as text or Markdown first, or paste its text below.");
      else { text.value = read; e.form.querySelector("[name=file]").value = file.name; }
    }
    e.reportValidity();
  };
    e.form.querySelector("[name=text]").addEventListener("input", () => { if (!e.validity.valid) { e.setCustomValidity(""); e.value = ""; } }); },
  "[data-narrows]": e => { e.oninput = narrow; narrow(); },
  "[data-choices]": e => {
    const all = e.querySelector("[data-all]"), says = e.querySelector("[data-count]"), ticks = () => [...e.querySelectorAll("[name=ids]")];
    e.count = () => { const n = ticks().filter(t => t.checked).length; if (all) { all.checked = n > 0 && n === ticks().length; all.indeterminate = n > 0 && !all.checked; } says.textContent = n ? `${n} ticked` : ""; for (const b of e.querySelectorAll(":scope > .panel [data-action]")) b.disabled = !n || b.closest(".moving")?.querySelector("[name=area]").value === "*"; };          // moving also needs a place to go
    e.addEventListener("change", ev => { if (all && ev.target === all) for (const t of ticks()) t.checked = all.checked; if (ev.target === all || ["ids", "area"].includes(ev.target.name)) e.count(); });
    e.count();
  },
  // A group of topics for one area: its button says what will happen
  "[data-moves]": e => {
    const go = e.querySelector("[data-action=share-area]"), boxes = [...e.querySelectorAll("[name=ids]")], area = e.querySelector("[name=area]");
    e.addEventListener("change", () => { const n = boxes.filter(b => b.checked).length; go.disabled = !n; go.textContent = n ? `Put ${n} topic${n > 1 ? "s" : ""} in ${area.value || "an area"}` : "Tick a topic first"; });
  },
  // Nothing to save until a field differs from what it was. Fields that don't show don't count, and one that comes later, such as GitHub's list, was like that from the start.
  "[data-saves], [data-keeps]": f => {
    const now = () => { const d = values(f, f); for (const e of f.querySelectorAll("[data-for][hidden] [name]")) delete d[e.name]; return Object.fromEntries(Object.entries(d).map(([k, v]) => [k, JSON.stringify(v)])); };
    const was = now(), button = f.querySelector(".foot > .main"), says = f.querySelector("[data-saved]");
    f.look = () => {
      if (!f.isConnected || f.sending) return;
      const is = now(), same = Object.keys(is).every(k => !(k in was) || is[k] === was[k]);
      if (same) for (const k in is) was[k] ??= is[k];
      if ("saves" in f.dataset) button.disabled = same; if (says) says.hidden = !same;
      if ("keeps" in f.dataset) unsaved = !same && !f.warned;
    };
    for (const what of ["input", "change", "click"]) f.addEventListener(what, () => { if (what === "input") f.warned = false; setTimeout(f.look); });          // after what the field itself does
    f.look();
  },
  // What was written in the groups of a long list stays in this browser tab until it is settled, also when the page is drawn again
  "[data-drafts]": e => {
    const at = f => `draft ${e.dataset.drafts} ${f.name}`, fields = () => [...e.querySelectorAll("[name^='text-'], [name^='topic-']")], put = (f, v) => { const list = f.closest(".named"); if (list) list.set(v); else f.value = v; };
    const was = new Map(fields().map(f => [f, f.value])), marks = () => { for (const two of e.querySelectorAll("[data-stays]")) {
      const text = e.querySelector(`[name="${two.dataset.stays}"]`).value, on = [...two.children].find(x => JSON.parse(x.querySelector("[data-set]").dataset.set)[two.dataset.stays] === text);
      if (on) for (const x of two.children) x.classList.toggle("on", x === on);
    } };
    for (const f of fields()) { const v = sessionStorage.getItem(at(f)); if (v !== null) put(f, v); }
    const keep = () => setTimeout(() => { for (const f of was.keys()) if (f.value === was.get(f)) sessionStorage.removeItem(at(f)); else sessionStorage.setItem(at(f), f.value); marks(); });
    for (const what of ["input", "change", "click"]) e.addEventListener(what, keep);
    marks();
    // After one is settled, the next one is right below the bar at the top
    const groups = [...e.querySelectorAll("[data-ticks] > section")], bar = e.querySelector(".stays"), next = groups[Math.min(settled, groups.length - 1)];
    if (settled >= 0 && next && bar.querySelector(":scope > [role=status]")) requestAnimationFrame(() => scrollBy(0, next.getBoundingClientRect().top - bar.getBoundingClientRect().bottom - 16));
    settled = -1;
    e.addEventListener("click", ev => { settled = ev.target.closest("button") ? groups.indexOf(ev.target.closest("[data-ticks] > section")) : -1; });
  },
  // The list came into a form that was there already
  "form #repositories": e => e.closest("form").look?.(),
  "[data-ticks]": e => e.closest("[data-choices]")?.count?.(),
};
function ready(root) { for (const [what, make] of Object.entries(READY)) for (const e of [...(root.matches(what) ? [root] : []), ...root.querySelectorAll(what)]) make(e); }

// ------------------------------------------------------------ the Access page

let code = "", waiting;
// Fetches who asks to be allowed, and shows it if it changed.
async function wait(asked = code, find = false) {
  const content = await html("asking", { code: asked, find }), text = content.firstElementChild.innerHTML;
  code = asked;
  if (text !== document.getElementById("asking")?.innerHTML) swap(content);
}
// Whether somebody is in the middle of something on the page
function busy() { return unsaved || document.querySelector("#app .edited") || working.size || document.hidden || box.open || getSelection().toString() || document.querySelector("#app .pick[open]") || [...document.querySelectorAll("#app input[name=ids]")].some(i => i.checked !== i.defaultChecked) || document.activeElement?.matches("#app :is(input, select, textarea, [contenteditable])"); }

// Draws the page again, and leaves what is folded and where it is scrolled to as they were
async function redraw() {
  const name = d => d.querySelector("summary").textContent, shut = [...document.querySelectorAll("#app details:not([open])")].map(name), wide = [...document.querySelectorAll("#app details[open]")].map(name), at = scrollY;
  await show();
  for (const d of document.querySelectorAll("#app details")) if (shut.includes(name(d))) d.open = false; else if (wide.includes(name(d))) d.open = true;
  scrollTo(0, at);
}
// Somebody comes back to this tab: what was answered elsewhere meanwhile, such as in another tab or by an agent, must not stand here as if it were open. An Undo on the page stays
document.addEventListener("visibilitychange", () => { if (!document.hidden && !busy() && document.querySelector("#app h1") && !document.querySelector("#app [role=status] button")) redraw(); });

function again() {
  clearTimeout(waiting);
  waiting = setTimeout(async () => {
    if (!document.getElementById("asking")) { code = ""; return; }
    try { await wait(); } catch (e) { if (e.signedOut) return; }
    again();
  }, 3000);
}

async function useName(f) {
  const name = plain(values(f).name);
  if (!name) throw Error("Choose a computer, or create a new one.");
  if (!JSON.parse(f.dataset.names).some(n => n.toLowerCase() === name.toLowerCase())) await call("add-computer", { name, projects: [] });      // at once, so that no other browser or address has to ask again
  localStorage.setItem(HERE, name); if (box.open) close(); await show();
}

// A computer shows if it is ticked. While searching, all that match show: by their name with every project, otherwise with the matching projects.
function narrow() {
  const search = document.querySelector("[data-narrows]"), words = (search?.value ?? "").toLowerCase().split(/\s+/).filter(Boolean), has = text => words.every(w => text.toLowerCase().includes(w));
  const items = [...document.querySelectorAll("[data-find]")];
  for (const item of items) {
    const name = item.dataset.find, all = has(name), rows = [...item.querySelectorAll("[data-project]")];
    for (const r of rows) r.hidden = !all && !has(`${name} ${r.dataset.project}`);
    item.hidden = words.length ? !all && rows.every(r => r.hidden) : !("here" in item.dataset) && !shown.has(Number(item.dataset.id));
  }
  document.querySelector("#app > [data-none]").hidden = !words.length || items.some(i => !i.hidden);
}
// How many items a list shows: remembered for every list, which then starts at its first page
document.addEventListener("change", ev => {
  if (!("size" in ev.target.dataset)) return;
  localStorage.setItem(SIZE, ev.target.value);
  const root = ev.target.closest("[data-part]"), start = ev.target.dataset.size, top = ev.target.closest("[data-top]").dataset.top;
  if (root) { root.querySelector("[name=page]").value = "1"; part(root).then(() => toTop(top)); }
  else if (decodeURIComponent(location.hash) !== decodeURIComponent(start)) { turned = top; location.hash = start; }
  else show().then(() => toTop(top));
});
// The section of the help that the address names, or else the top of the page
const toSection = () => { if (document.querySelector("#app .now")) return document.querySelector("#app .now").scrollIntoView({ block: "start" }); const name = document.querySelector("[data-at]")?.dataset.at, e = name && document.querySelector(`[data-section="${CSS.escape(name)}"]`); if (e) e.scrollIntoView(); else scrollTo(0, 0); };
// Quick start in the navigation bar, or not
document.addEventListener("change", ev => {
  if (ev.target.name !== "hide_start") return;
  localStorage.setItem(START, ev.target.checked ? "yes" : "no");
  if (ev.target.dataset.stay) history.replaceState(null, "", ev.target.dataset.stay);
  show();
});
document.addEventListener("change", ev => { if (ev.target.name === "shown") { shown[ev.target.checked ? "add" : "delete"](Number(ev.target.value)); narrow(); } });

addEventListener("hashchange", async () => { const from = arrived, after = told; arrived = told = undefined; const top = turned; turned = ""; named = row = ""; if (box.open) box.close(); try { await show(after, from); } catch (e) { return from.stop(e); } from?.done(); if (top) toTop(top); else toSection(); });
show().then(toSection);
