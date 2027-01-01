"use strict";
// Markdown, and the field to write formatted text in. This is the browser's part of the work, because a page from the server can't do it.

function h(tag, props, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children.flat(3).filter(c => c !== null && c !== undefined && c !== false));
  return e;
}

// Only elements made here end up in the page, never HTML from the text. What isn't understood, such as a table, stays as it was written.

const INLINE = /\\([\\`*_[\]#>.)+-])|(?<!`)(`+)(?!`)([^\n]+?)(?<!`)\2(?!`)|\[((?:\\.|[^\]\\])+)\]\(((?:https?:\/\/|mailto:)[^\s)]+)\)|\*\*(?=\S)((?:\\.|[^\\])+?)(?<=\S)\*\*(?!\*)|\*(?=[^\s*])((?:\\.|[^\\])+?)(?<=[^\s])\*(?!\*)|(?<![\p{L}\p{N}_])_(?=\S)((?:\\.|[^\\])+?)(?<=\S)_(?![\p{L}\p{N}_])|(https?:\/\/[^\s<>()\\`]*[^\s<>()\\`.,;:!?*_'"])/gu;
// The help can also have pictures, tables, and links to its other pages. help: {page, sizes: {picture: [width, height]}}
const HELP = new RegExp(INLINE.source + String.raw`|(!?)\[([^\]]+)\]\((?:([\w-]+)\.md)?(?:#([\w-]+))?(images\/[\w.-]+)?\)`, "gu");
const picture = (help, src, alt, width) => { const [w, height] = help.sizes[src] ?? []; return h("img", { src: "/help/" + src, alt, loading: "lazy", ...w && { width: width ?? w, height: width ? height * width / w : height } }); };
const sectionName = text => text.toLowerCase().replace(/[^\p{L}\p{N}_ -]/gu, "").replaceAll(" ", "-");          // as GitHub names them, so that a link works in both
const cells = line => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map(c => c.trim().replaceAll("\\|", "|"));
const anchor = (href, ...text) => h("a", { href, target: "_blank", rel: "noreferrer" }, ...text);
function inline(text, help) {
  const out = [], plain = t => t.split("\n").forEach((line, i) => { if (i) out.push(h("br")); if (line) typeof out.at(-1) === "string" ? out.push(out.pop() + line) : out.push(line); });
  let at = 0;
  for (const m of text.matchAll(help ? HELP : INLINE)) {
    plain(text.slice(at, m.index)); at = m.index + m[0].length;
    const [, escaped, , code, label, href, strong, em, em2, url, bang, name, page, section, src] = m;
    if (escaped) plain(escaped);
    else if (name) out.push(bang ? picture(help, src, name) : h("a", { href: `#/?help&${page ?? help.page}${section ? "&" + section : ""}` }, inline(name, help)));
    else out.push(code ? h("code", {}, code.replace(/^ (.*\S.*) $/, "$1")) : href ? anchor(href, inline(label, help)) : strong ? h("strong", {}, inline(strong, help)) : url ? anchor(url, url) : h("em", {}, inline(em ?? em2, help)));
  }
  plain(text.slice(at));
  return out;
}

const ITEM = /^( *)([-*+]|\d{1,9}[.)])(?: +(.*)|)$/, RULE = /^ {0,3}([-*_])( *\1){2,} *$/;
const starts = line => /^(#{1,6} |> ?|```)/.test(line) || RULE.test(line) || /^ *([-*+]|1[.)]) +\S/.test(line);
function blocks(text, help) {
  const lines = text.replace(/\r/g, "").replace(/\t/g, "    ").split("\n"), out = [];
  for (let i = 0; i < lines.length;) {
    const line = lines[i], head = /^(#{1,6}) +(.*?)(?: +#+)? *$/.exec(line), item = ITEM.exec(line);
    if (!line.trim()) i++;
    else if (line.startsWith("```")) {
      const from = ++i;
      while (i < lines.length && !/^``` *$/.test(lines[i])) i++;
      out.push(h("pre", {}, h("code", {}, lines.slice(from, i++).join("\n"))));
    } else if (head) { const e = h("h" + head[1].length, {}, inline(head[2], help)); if (help) e.dataset.section = sectionName(e.textContent); out.push(e); i++; }
    else if (help && /^\|/.test(line) && /^\|[ :|-]+\|$/.test(lines[i + 1]?.trim())) {
      const row = (tag, line) => h("tr", {}, cells(line).map(c => h(tag, {}, inline(c, help)))), top = row("th", line), rows = [];
      for (i += 2; lines[i]?.startsWith("|"); i++) rows.push(row("td", lines[i]));
      out.push(h("div", { className: "table" }, h("table", {}, h("thead", {}, top), h("tbody", {}, rows))));
    } else if (help && line.startsWith("<img ")) {
      const about = name => RegExp(`${name}="([^"]*)"`).exec(line)?.[1];
      out.push(picture(help, about("src"), about("alt"), about("width"))); i++;
    }
    else if (RULE.test(line)) { out.push(h("hr")); i++; }
    else if (line.startsWith(">")) {
      const inner = [];
      while (i < lines.length && lines[i].startsWith(">")) inner.push(lines[i++].replace(/^> ?/, ""));
      out.push(h("blockquote", {}, blocks(inner.join("\n"), help)));
    } else if (item) {
      const deep = item[1].length, numbered = /\d/.test(item[2]), list = h(numbered ? "ol" : "ul");
      if (numbered && parseInt(item[2]) !== 1) list.start = parseInt(item[2]);
      for (let m; i < lines.length && (m = ITEM.exec(lines[i])) && m[1].length <= deep + 1 && /\d/.test(m[2]) === numbered && !RULE.test(lines[i]);) {
        const inner = [m[3] ?? ""], width = m[1].length + 1;
        for (i++; i < lines.length; i++) {
          const indent = lines[i].search(/\S/);
          if (indent < 0 ? !/^ {2}/.test(lines.slice(i).find(l => l.trim()) ?? "") : indent < width) break;
          inner.push(lines[i].slice(Math.min(Math.max(indent, 0), m[1].length + m[2].length + 1)));
        }
        const parts = blocks(inner.join("\n"), help);
        list.append(h("li", {}, parts[0]?.tagName === "P" ? [[...parts[0].childNodes], parts.slice(1)] : parts));
        while (i < lines.length - 1 && !lines[i].trim() && ITEM.test(lines[i + 1])) i++;
      }
      out.push(list);
    } else {
      const from = i++;
      while (i < lines.length && lines[i].trim() && !starts(lines[i])) i++;
      out.push(h("p", {}, inline(lines.slice(from, i).map(l => l.trim()).join("\n"), help)));
    }
  }
  return out;
}

// The way back. Reads the elements that browsers make while someone writes, too.
const BLOCK = /^(P|DIV|H[1-6]|UL|OL|LI|PRE|BLOCKQUOTE|HR|TABLE|TBODY|TR|SECTION|ARTICLE)$/;
const escape = (text, alone) => alone && inline(text).every(n => typeof n === "string" || n.textContent === n.getAttribute("href")) && !/\\[\\`*_[\]#>.)+-]/.test(text) ? text
  : text.replace(/(https?:\/\/[^\s<>()\\`]*[^\s<>()\\`.,;:!?*_'"])|\\(?=[\\`*_[\]#>.)+-]|$)|`|(?<!\s)\*|\*(?!\s)|(?<![\p{L}\p{N}])_|_(?![\p{L}\p{N}])|\[(?=[^\]]*\]\()/gu, (m, url) => url ?? "\\" + m);
function inlineMarkdown(nodes, within) {
  return nodes.map(n => {
    if (n.nodeType === 3) return escape(n.data.replace(/[\s\u200b]+/g, " "), nodes.length === 1 && !within);
    if (n.nodeType !== 1 || /^(STYLE|SCRIPT|META|TITLE)$/.test(n.tagName)) return "";
    if (n.tagName === "BR") return "\n";
    if (n.tagName === "CODE") { const t = n.textContent.replace(/\s+/g, " "); const fence = "`".repeat(1 + Math.max(0, ...(t.match(/`+/g) ?? []).map(x => x.length))); return !t.trim() ? t : /`|^ .* $/.test(t) ? `${fence} ${t} ${fence}` : fence + t + fence; }
    const inner = inlineMarkdown([...n.childNodes], true), [, before, text, after] = /^(\s*)([^]*?)(\s*)$/.exec(inner), href = n.tagName === "A" && n.getAttribute("href");
    const style = n.getAttribute("style") ?? "", weight = /font-weight: *(\w+)/.exec(style)?.[1];
    const mark = (weight ? /^(bold|[6-9]00)$/.test(weight) : /^(B|STRONG)$/.test(n.tagName)) && !n.closest("h1, h2, h3, h4, h5, h6") ? "\u0001" : /^(I|EM)$/.test(n.tagName) || /font-style: *italic/.test(style) ? "*" : "";
    if (!text) return inner;
    if (/^(https?:\/\/|mailto:)/.test(href)) return before + (n.textContent.trim() === href ? href : `[${text}](${href.replace(/[\s()]/g, c => "%" + c.charCodeAt().toString(16))})`) + after;
    return before + mark + text + mark + after;
  }).join("").replace(/\u0001\u0001/g, "");             // \u0001 is bold until the end, so that two bold pieces side by side become one
}
function markdown(root) {
  const out = []; let run = [];
  const flush = () => {
    const text = inlineMarkdown(run).replace(/\u0001/g, "**").split("\n").map(l => l.trim().replace(/^(#{1,6} |> ?|```|[-+*](?= |$)|[-_*]{3,}$)/, "\\$1").replace(/^(\d{1,9})([.)])(?= |$)/, "$1\\$2")).join("\n").trim();
    if (text) out.push(text);
    run = [];
  };
  for (const n of root.childNodes) {
    if (!BLOCK.test(n.tagName) && !(n.nodeType === 1 && [...n.querySelectorAll("*")].some(e => BLOCK.test(e.tagName)))) { run.push(n); continue; }
    flush();
    const level = /^H([1-6])$/.exec(n.tagName);
    if (level) { const t = inlineMarkdown([...n.childNodes]).replace(/\u0001/g, "**").replace(/\s+/g, " ").trim(); if (t) out.push("#".repeat(level[1]) + " " + t); }
    else if (n.tagName === "HR") out.push("---");
    else if (n.tagName === "PRE") out.push("```\n" + n.textContent.replace(/\n$/, "") + "\n```");
    else if (n.tagName === "BLOCKQUOTE") out.push(markdown(n).replace(/^/gm, "> ").replace(/ $/gm, ""));
    else if (/^[UO]L$/.test(n.tagName)) {
      let number = n.start ?? 1; const items = [];
      for (const li of n.children) {
        const sub = /^[UO]L$/.test(li.tagName), inner = sub ? markdown({ childNodes: [li] }) : markdown(li).replace(/\n\n(?=[-*+] |\d+[.)] )/g, "\n");
        if (sub && items.length) { items[items.length - 1] += "\n" + inner.replace(/^(?=.)/gm, "   "); continue; }        // some browsers put a list directly in a list
        if (inner) items.push((n.tagName === "UL" ? "- " : `${number++}. `) + inner.replace(/\n(?=.)/g, n.tagName === "UL" ? "\n  " : "\n   "));
      }
      if (items.length) out.push(items.join("\n"));
    } else { const inner = markdown(n); if (inner) out.push(inner); }
  }
  flush();
  return out.join("\n\n");
}

// Makes a field to write formatted text in work. The server sent its buttons. changed gets the text as Markdown.
function richText(root, text, changed) {
  const area = root.querySelector(".md"), address = root.querySelector(".address"), url = address.querySelector("input");
  area.append(...blocks(text));
  const run = (command, value) => { area.focus(); document.execCommand(command, false, value); update(); };
  const inside = tag => { const n = getSelection().anchorNode, e = n && (n.nodeType === 1 ? n : n.parentElement); const found = e?.closest(tag); return found && area.contains(found) ? found : null; };
  const HEADS = "h1, h2, h3, h4, h5, h6";
  let touched = false, range;
  const value = () => { if (!touched) return text.trim(); const copy = area.cloneNode(true); copy.normalize(); return markdown(copy); };
  const add = () => {
    const href = url.value.trim();
    if (!/^(https?:\/\/|mailto:)\S+$/.test(href)) { url.setCustomValidity("Start with https:// or http://"); url.reportValidity(); return; }
    const s = getSelection(); area.focus(); s.removeAllRanges(); s.addRange(range); address.hidden = true;
    if (s.isCollapsed && !inside("a")) run("insertHTML", anchor(href, href).outerHTML); else run("createLink", href);
  };
  url.oninput = () => url.setCustomValidity("");
  url.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); add(); } else if (e.key === "Escape") { e.preventDefault(); address.hidden = true; area.focus(); } };
  address.querySelector("button").onclick = add;
  const link = () => {
    const on = inside("a"), s = getSelection();
    if (on) { s.selectAllChildren(on); return run("unlink"); }
    if (!s.rangeCount || !area.contains(s.anchorNode)) { area.focus(); s.selectAllChildren(area); s.collapseToEnd(); }
    range = s.getRangeAt(0).cloneRange(); url.value = ""; address.hidden = false; url.focus();
  };
  const tools = { bold: [() => run("bold"), () => !inside(HEADS) && document.queryCommandState("bold")], italic: [() => run("italic"), () => document.queryCommandState("italic")],
    heading: [() => run("formatBlock", inside(HEADS) ? "p" : "h2"), () => inside(HEADS)], "list-ul": [() => run("insertUnorderedList"), () => inside("ul, ol")?.tagName === "UL"],
    "list-ol": [() => run("insertOrderedList"), () => inside("ul, ol")?.tagName === "OL"], link: [link, () => inside("a")] };
  const buttons = [...root.querySelectorAll("[data-tool]")];
  for (const b of buttons) { b.onclick = tools[b.dataset.tool][0]; b.onmousedown = e => e.preventDefault(); }        // the selection stays
  const mark = () => { if (!area.isConnected) return document.removeEventListener("selectionchange", mark); for (const b of buttons) b.ariaPressed = String(!!(area.contains(getSelection().anchorNode) && tools[b.dataset.tool][1]())); };
  const update = () => { touched = true; mark(); changed(value()); };
  area.oninput = e => {
    if (/^delete/.test(e.inputType) && !area.textContent.trim() && !area.querySelector("li")) {        // all deleted: not still a heading
      const p = h("p", {}, h("br")); area.replaceChildren(p); getSelection().collapse(p, 0);
    }
    update();
  };
  area.onfocus = () => { document.execCommand("defaultParagraphSeparator", false, "p"); document.execCommand("styleWithCSS", false, false); if (!area.firstChild) document.execCommand("formatBlock", false, "p"); };
  // Pasted Markdown and pasted formatted text both arrive formatted, and only with the formatting that Markdown has.
  area.onpaste = area.ondrop = e => {
    const data = e.clipboardData ?? e.dataTransfer, html = data.getData("text/html"), raw = data.getData("text/plain");
    e.preventDefault();
    const made = blocks(/<(b|strong|i|em|h[1-6]|li|a)\b/i.test(html) ? markdown(new DOMParser().parseFromString(html, "text/html").body) : raw);
    if (made.length === 1 && made[0].tagName === "P") made.splice(0, 1, ...made[0].childNodes);
    if (!made.length) return;
    if (!made.some(n => BLOCK.test(n.tagName))) return run("insertHTML", h("div", {}, made).innerHTML);
    // Paragraphs and lists go between the two halves of the block that the cursor is in. insertHTML would mix them into it.
    area.focus();
    const s = getSelection(), at = s.getRangeAt(0), empty = n => !n.textContent.trim();
    at.deleteContents();
    let top = at.startContainer;
    while (top !== area && top.parentNode !== area) top = top.parentNode;
    if (top === area) at.insertNode(top = h("p"));
    else {
      const rest = document.createRange(); rest.setStart(at.startContainer, at.startOffset); rest.setEndAfter(top);
      const tail = rest.extractContents(); if (!empty(tail)) top.after(tail);
    }
    top.after(...made); if (empty(top)) top.remove();
    s.selectAllChildren(made.at(-1)); s.collapseToEnd(); update();
  };
  document.addEventListener("selectionchange", mark);
  changed(value());
}
