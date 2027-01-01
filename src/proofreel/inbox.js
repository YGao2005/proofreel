const TOKEN = document.querySelector('meta[name="inbox-token"]').content;
const NS = "http://www.w3.org/2000/svg";
const ICONS = { check: "M5 12.5l4.5 4.5L19 7.5", x: "M6.5 6.5l11 11M17.5 6.5l-11 11", back: "M15 5l-7 7 7 7", next: "M5 12h14M13 6l6 6-6 6", note: "M4 5h16v11H10l-4 4v-4H4zM12 8.5v4M10 10.5h4", comment: "M4 5h16v11H10l-4 4v-4H4z" };
const VERDICT = { works: ["Works", "ok"], problem: ["Problem", "bad"], shown: ["No checks", ""] };
const PLAN = ["Plan", "accent"];
const DECIDED = { approve: ["Approved", "ok"], approve_next: ["Approved, next mission", "ok"], needs_work: ["Needs work", "bad"], reject: ["Rejected", ""] };
const COMPOSE = {
  next: ["Next mission for this session", "Add an Import button that reads the same format.", "Approve and send", "approve_next", true],
  work: ["What needs work?", "Say what to change.", "Send", "needs_work", true],
  reject: ["Why reject it? (optional)", "The agent closes the branch.", "Reject", "reject", false],
};
const el = id => document.querySelector(id);
const queueEl = el(".queue"), mainEl = el(".main"), barEl = el(".bar"), railEl = el(".rail-items"), drawer = el(".drawer"), openBtn = el("#open-queue"), hintEl = el(".note-hint");

function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") node.textContent = v; else if (k.startsWith("on")) node.addEventListener(k.slice(2), v); else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) node.append(kid);
  return node;
}
const icon = name => {
  const svg = document.createElementNS(NS, "svg"), path = document.createElementNS(NS, "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "icon"); svg.setAttribute("aria-hidden", "true");
  path.setAttribute("d", ICONS[name]); svg.append(path); return svg;
};
const waited = at => {
  const m = Math.max(0, Math.floor((Date.now() / 1000 - at) / 60)), days = Math.floor(m / 1440);
  return days >= 2 ? `${days} days` : days ? "yesterday" : m < 60 ? `${m}m` : `${Math.floor(m / 60)}h ${m % 60}m`;
};
const clock = at => new Date(at * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
const stamp = at => new Date(at * 1000).toDateString() === new Date().toDateString() ? clock(at) : `${new Date(at * 1000).toLocaleDateString([], { weekday: "short" })} ${clock(at)}`;
const who = i => [i.from, i.pr ? `#${i.pr}` : [i.repo, i.branch].filter(Boolean).join("/")].filter(Boolean).join(" · ");
const place = i => [i.repo && i.branch ? `${i.repo}/${i.branch}` : i.repo, i.pr ? `PR #${i.pr}` : ""].filter(Boolean).join(" · ");
const holding = i => i.decision && !i.picked && Date.now() / 1000 < i.decision.at + i.hold;
const delivery = i => i.picked ? [`Picked up by ${i.from || "the agent"} at ${clock(i.picked.at)}`, "ok"] : holding(i) ? ["Sending…", "warn"] : ["Not picked up yet", "warn"];
// The comments of an item as the inbox knows them now: a box that stays open must not save an old list.
const notesOf = i => (i && (list.find(x => x.id === i.id) || i).comments) || [];
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
// Where a comment points, for the person: what was picked and the point in its picture.
const spot = a => [a.label || a.tag || "The page", a.x !== undefined && a.y !== undefined ? `x ${a.x}, y ${a.y}` : ""].filter(Boolean).join(" · ");

let screen = "list", list = [], apps = [], appDrawn = "", tag = "", drawn = "", sending = "", view = "waiting", selected = null, mode = null, typed = "", planTold = null;
// Comment mode: on or off, the open comment (a new pick, or a saved one by its number), and the list of comments.
let commenting = false, draft = null, notesOpen = false;
const drafts = {};
// A replaced item left the queue: a newer run of its flow took its place.
const live = () => list.filter(i => !i.superseded_by);
const shown = () => view === "app" ? [] : view === "waiting" ? live().filter(i => !i.decision) : live().filter(i => i.decision).sort((a, b) => b.decision.at - a.decision.at);
const stateOf = i => i ? `${i.id} ${!!i.decision} ${!!i.picked} ${holding(i)} ${!!i.cleaned}` : "";
const onTheirWay = () => list.filter(holding).map(i => i.id).join(" ");
const current = () => shown().find(i => i.id === selected);
const frame = () => mainEl.querySelector("iframe");

function renderQueue() {
  sending = onTheirWay();
  document.querySelectorAll(".seg button").forEach(b => {
    b.setAttribute("aria-pressed", String(b.dataset.view === view));
    if (b.dataset.view === "app") { b.hidden = !apps.length; return; }
    b.querySelector(".n").textContent = live().filter(i => !!i.decision === (b.dataset.view === "sent")).length;
  });
  const rows = shown();
  el("#count").textContent = view === "waiting" ? rows.length : "";
  railEl.replaceChildren(...rows.map(i => h("button", { type: "button", "aria-current": String(i.id === selected), "aria-label": i.title, title: `${i.title}\n${i.from}`,
    onclick: () => select(i.id) }, (i.from || "?")[0].toUpperCase(), h("span", { class: `dot ${i.decision ? delivery(i)[1] : (VERDICT[i.verdict] || [])[1] || ""}` }))));
  el("#open-app").hidden = !apps.length;
  el("#open-app").setAttribute("aria-pressed", String(view === "app"));
  if (view === "app") { queueEl.replaceChildren(...apps.map(appRow)); return; }
  if (!rows.length) { queueEl.replaceChildren(h("p", { class: "none", text: view === "waiting" ? "Nothing waits for you." : "No decisions sent yet." })); return; }
  queueEl.replaceChildren(...rows.map(i => {
    const [label, css] = i.decision ? DECIDED[i.decision.verdict] : i.kind === "plan" ? PLAN : VERDICT[i.verdict] || [];
    const state = i.decision ? delivery(i) : null;
    return h("button", { type: "button", class: "row", "aria-current": String(i.id === selected), onclick: () => select(i.id) },
      h("span", { class: "title", text: i.title, title: i.title }), label ? h("span", { class: `chip ${css}`, text: label }) : null,
      h("span", { class: "sub" }, h("span", { class: "fold", text: who(i) }),
        h("span", { class: "when mono", text: stamp(i.decision ? i.decision.at : i.added) })),
      state ? h("span", { class: "sub" }, h("span", { class: `chip ${state[1]}`, text: state[0] })) : null);
  }));
}

function showScreen(name) { screen = name; document.querySelector(".app").dataset.screen = name; }

function select(id) {
  selected = id; mode = null; typed = ""; commenting = false; showScreen("item"); drawer.hidden = true; openBtn.setAttribute("aria-expanded", "false");
  renderItem();
}

// The current app: its map fills the page, and the bar says which version it shows and how old that is.
const appRow = a => h("button", { type: "button", class: "row", "aria-current": String(a.id === (selectedApp() || {}).id), onclick: () => { selected = a.id; drawer.hidden = true; showScreen("item"); renderItem(); } },
  h("span", { class: "title", text: a.title }), h("span", { class: "sub" }, h("span", { class: "fold", text: plural(a.screens, "screen") }), h("span", { class: "when mono", text: stamp(a.recorded) })));
const selectedApp = () => apps.find(a => a.id === selected) || apps[0];
const age = a => a.behind === null ? ["Can't tell if this is current", "warn"] : a.behind ? [`${plural(a.behind, "change")} to the app since`, "warn"] : ["Up to date", "ok"];
function renderApp() {
  const a = selectedApp();
  drawn = ""; commenting = false; notesOpen = false; mode = null;
  renderQueue();
  renderBar(null);
  if (!a) return;
  const [said, css] = age(a), where = a.branch ? a.branch.split("/").pop() : "";
  barEl.querySelector(".who").replaceChildren(h("b", { text: `${a.title} now` }), h("span", { class: `chip ${css}`, text: said }),
    h("span", { class: "fold wide", text: `${plural(a.screens, "screen")}, recorded ${stamp(a.recorded)} from ${[where, a.commit.slice(0, 9)].filter(Boolean).join(" at ")}` }),
    ...(a.line ? [h("span", { class: "fold wide", text: `Since the map before: ${a.line}` })] : []));
  if (appDrawn === a.url && frame()) return;
  appDrawn = a.url;
  mainEl.replaceChildren(h("iframe", { sandbox: "allow-scripts", src: a.url, title: `${a.title} now` }));
}
async function refreshApps() {
  const answer = await fetch("/apps", { cache: "no-store" });
  if (!answer.ok) return;
  const next = await answer.json();
  if (JSON.stringify(next) === JSON.stringify(apps)) return;
  apps = next;
  view === "app" ? renderApp() : renderQueue();
}

function renderItem() {
  if (view === "app") return renderApp();
  appDrawn = "";
  const i = current();
  drawn = stateOf(i);
  closeDraft(false);
  notesOpen = false;
  if (!i || i.decision) commenting = false;
  renderQueue();
  renderBar(i);
  mainEl.replaceChildren();
  planTold = null;
  if (!i) {
    mainEl.append(h("div", { class: "empty-pane" }, h("h1", { text: view === "waiting" ? "Nothing waits for you" : "No decisions sent yet" }),
      view === "waiting" ? h("p", {}, "An agent adds a proof with ", h("code", { text: "proofreel inbox add" }), ". It shows here.") : null));
    return;
  }
  if (i.cleaned) {
    const after = Math.round((i.cleaned - i.decision.at) / 86400);
    mainEl.append(h("div", { class: "empty-pane" }, h("h1", { text: "This page was cleaned up" }),
      h("p", { text: `On ${new Date(i.cleaned * 1000).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}, ${plural(after, "day")} after the decision. ${notesOf(i).length ? "The decision and the comments stay" : "The decision stays"} here.` }),
      h("p", {}, "Change how long pages stay with ", h("code", { text: "proofreel clean --auto on --inbox-days N" }), ".")));
    return;
  }
  mainEl.append(...(i.previous ? [changesView(i)] : []), h("iframe", { sandbox: "allow-scripts", allow: "fullscreen", src: `${i.url}?comments`, title: `${i.kind === "plan" ? "Plan" : "Review page"}: ${i.title}` }));
}

// What changed since the run before of the same flow. A link moves the page in the frame to that step.
function changesView(i) {
  const c = i.changes;
  if (!c) return h("p", { class: "changes" }, h("b", { text: "What changed" }), ` since ${i.previous}: the pages have no steps to compare.`);
  const go = link => ev => { ev.preventDefault(); const f = frame(); if (f) f.src = `${i.url}?comments${link}`; };
  const row = (s, what = "") => h("li", {}, s.link ? h("a", { href: s.link, onclick: go(s.link), text: s.caption }) : h("span", { text: s.caption }), what ? h("span", { class: "what", text: what }) : null);
  const group = (title, steps, what = () => "") => steps.length ? [h("h3", { text: title }), h("ul", {}, steps.map(s => row(s, what(s))))] : null;
  return h("details", { class: "changes", open: c.changed.length + c.added.length + c.removed.length > 0 },
    h("summary", {}, h("b", { text: "What changed" }), ` since ${i.previous}: ${c.line}`),
    group("Changed", c.changed, s => s.what.join(" · ")), group("Added", c.added), group("Removed", c.removed),
    c.same.length ? h("details", {}, h("summary", { text: `${c.same.length} same` }), h("ul", {}, c.same.map(s => row(s)))) : null);
}

// A plan page runs in a sandboxed frame without the token: it sends its answers here, and this page saves them.
const tellPlan = (i, hello) => {
  planTold = JSON.stringify(i.answers || {});
  frame()?.contentWindow.postMessage({ proofreel: "plan", op: "answers", answers: i.answers || {}, drafts: hello ? drafts[i.id] || {} : null }, "*");
};
addEventListener("message", async ev => {
  const m = ev.data, i = current();
  if (i?.kind !== "plan" || ev.source !== frame()?.contentWindow || m?.proofreel !== "plan") return;
  if (m.op === "hello") tellPlan(i, true);
  else if (m.op === "draft") { const d = drafts[i.id] ||= {}; if (m.text == null) delete d[m.key]; else d[m.key] = String(m.text); }
  else if (m.op === "set") {
    const answer = await post("/answer", { id: i.id, key: m.key, patch: m.patch });
    const body = await answer.json().catch(() => ({}));
    ev.source.postMessage({ proofreel: "plan", op: "saved", n: m.n, error: answer.ok ? null : body.error || "Not saved. Try again." }, "*");
    await refresh();
  }
});
const post = (path, body) => fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Inbox-Token": TOKEN }, body: JSON.stringify(body) });

function renderBar(i) {
  barEl.replaceChildren(h("button", { type: "button", class: "btn tool back", "aria-label": "Back to the queue", onclick: () => showScreen("list") }, icon("back"), "Queue"));
  hintEl.hidden = !commenting;
  if (!i) { barEl.append(h("div", { class: "who" }, h("b", { text: "Review inbox" }))); return; }
  const sep = wide => h("span", { class: `sep${wide ? " wide" : ""}`, text: "·" });
  barEl.append(h("div", { class: "who" }, i.kind === "plan" ? h("span", { class: `chip ${PLAN[1]}`, text: PLAN[0] }) : null, h("span", { text: i.from || "An agent" }), i.repo ? [sep(true), h("span", { class: "mono fold wide", text: place(i) })] : null,
    !i.decision ? [sep(), h("span", { text: `waiting ${waited(i.added)}` })] : null));
  barEl.append(notesBar(i));
  if (notesOpen) barEl.append(notesList(i));
  if (i.decision) {
    const [label, css] = DECIDED[i.decision.verdict], [state] = delivery(i);
    barEl.append(h("div", { class: "acts sent" }, h("span", { class: `chip ${css}`, text: label }),
      h("span", { class: "said fold", text: i.decision.text.split("\n")[0], title: `${i.decision.text}\nSent at ${stamp(i.decision.at)}. ${state}.` }),
      h("span", { class: "state", text: state }),
      i.picked ? null : h("button", { type: "button", class: "btn tool", text: "Undo", onclick: () => undo(i) })));
    return;
  }
  const label = text => h("span", { class: "label", text });
  const press = m => { if (mode !== m) typed = ""; mode = mode === m ? null : m; notesOpen = false; renderBar(i); };
  const n = notesOf(i).length, these = n ? ` with ${plural(n, "comment")}` : "";
  barEl.append(h("div", { class: "acts" },
    h("button", { type: "button", class: "btn tool", "aria-pressed": String(mode === "reject"), "aria-label": "Reject", onclick: () => press("reject") }, icon("x"), label("Reject")),
    h("button", { type: "button", class: "btn bad", "aria-pressed": String(mode === "work"), "aria-label": "Needs work", title: `Needs work${these} (W)`, onclick: () => press("work") }, icon("note"), label("Needs work")),
    h("button", { type: "button", class: "btn", "aria-pressed": String(mode === "next"), "aria-label": "Approve and give a next mission", title: "Approve, then a next mission (Shift A)", onclick: () => press("next") }, icon("next"), label("Approve + next")),
    h("button", { type: "button", class: "btn primary", "aria-label": "Approve", title: `Approve${these} (A)${n ? ". The agent makes the tweaks, with no second look" : ""}${i.on_approve ? `. Then: ${i.on_approve}` : ""}`, onclick: () => send(i, "approve") }, icon("check"), label("Approve"), h("kbd", { text: "A" }))));
  if (!mode) return;
  const [title, hint, button, verdict, need] = COMPOSE[mode], required = need && !(mode === "work" && i.kind === "plan");
  const box = h("textarea", { id: "decide-box", placeholder: n && verdict === "needs_work" ? "Anything else? (optional)" : hint, rows: "3" }), error = h("p", { class: "error", role: "alert" });
  box.value = typed;
  const go = h("button", { type: "button", class: `btn ${mode === "reject" ? "" : "primary"}`, text: button });
  const check = () => { go.disabled = required && !box.value.trim() && !(verdict === "needs_work" && n); };
  check();
  box.addEventListener("input", () => { typed = box.value; check(); });
  go.addEventListener("click", () => send(i, verdict, box.value.trim(), error));
  box.addEventListener("keydown", ev => { if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey) && !go.disabled) go.click(); });
  barEl.append(h("div", { class: "drop", role: "dialog", "aria-label": title }, h("div", { class: "compose" }, h("label", { for: "decide-box", text: title }), box,
    mode === "next" && i.on_approve ? h("p", { class: "hint", text: `Approve first: ${i.on_approve}` }) : null,
    n ? h("p", { class: "hint", text: `With ${plural(n, "comment")} on the page.` }) : null, error,
    h("div", { class: "end" }, h("span", { class: "hint", text: `Goes to ${i.from || "the agent"}` }), h("button", { type: "button", class: "btn tool", text: "Cancel", onclick: () => press(mode) }), go))));
  requestAnimationFrame(() => box.focus());
}

// The comment controls in the bar: the mode switch (while the item waits) and the count, which opens the list.
function notesBar(i) {
  const n = notesOf(i).length;
  return h("div", { class: "notes" },
    i.decision ? null : h("button", { type: "button", class: "btn tool", "aria-pressed": String(commenting), title: "Comment on a part of the page (C)", onclick: () => toggleComments() },
      icon("comment"), h("span", { class: "label", text: "Comment" })),
    n ? h("button", { type: "button", class: "btn tool count", "aria-expanded": String(notesOpen), "aria-label": `${plural(n, "comment")}: show the list`, title: "The comments",
      onclick: () => { notesOpen = !notesOpen; mode = null; renderBar(i); } }, i.decision ? icon("comment") : null, String(n)) : null);
}

function notesList(i) {
  const editable = !i.decision;
  return h("div", { class: "drop notes-list", role: "dialog", "aria-label": "Comments" },
    h("div", { class: "head" }, h("b", { text: plural(notesOf(i).length, "comment") }), h("span", { class: "hint", text: editable ? "They go to the agent with your decision." : "Sent with the decision." })),
    h("ol", {}, notesOf(i).map(c => h("li", {},
      h("button", { type: "button", class: "go", title: "Show it on the page", onclick: () => showNote(c.n) },
        h("span", { class: "n", text: String(c.n) }), h("span", { class: "what" }, h("span", { class: "where", text: spot(c.anchor) }), h("span", { class: "text", text: c.text }))),
      editable ? h("span", { class: "tools" },
        h("button", { type: "button", class: "btn tool", text: "Edit", onclick: () => { notesOpen = false; renderBar(i); openDraft(i, c); } }),
        h("button", { type: "button", class: "btn tool", text: "Delete", onclick: () => saveNotes(i, notesOf(i).filter(x => x.at !== c.at)) })) : null))));
}

function showNote(n) {
  notesOpen = false;
  renderBar(current());
  const f = frame();
  if (f && f.contentWindow) f.contentWindow.postMessage({ proofreel: "show", n }, "*");
}

// Tell the page frame what to draw: the pins, the new pick, and whether a click picks.
function tell(i = current()) {
  const f = frame();
  if (!f || !f.contentWindow) return;
  f.contentWindow.postMessage({ proofreel: "state", on: commenting && !!i && !i.decision, editable: !!i && !i.decision,
    comments: notesOf(i).map(({ n, text, anchor }) => ({ n, text, anchor })), draft: draft && draft.n === undefined ? draft.anchor : null }, "*");
}

function toggleComments(on = !commenting) {
  const i = current();
  commenting = on && !!i && !i.decision;
  if (!commenting) closeDraft(false);
  renderBar(i);
  tell(i);
}

// The comment box, next to the point that was picked, or under the bar when there is no point.
function openDraft(i, what) {
  closeDraft(false);
  const editable = !i.decision, editing = what.n !== undefined;
  draft = { ...what, id: i.id };
  const box = h("textarea", { id: "note-box", rows: "3", placeholder: "What should change here?", readonly: !editable }), error = h("p", { class: "error", role: "alert" });
  box.value = what.text || "";
  const go = h("button", { type: "button", class: "btn primary", text: editing ? "Save" : "Comment", disabled: !box.value.trim() });
  box.addEventListener("input", () => { go.disabled = !box.value.trim(); });
  box.addEventListener("keydown", ev => { if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey) && !go.disabled) go.click(); });
  go.addEventListener("click", async () => {
    const text = box.value.trim(), notes = notesOf(i);
    const next = editing ? notes.map(c => c.at === what.at ? { ...c, text } : c) : [...notes, { text, anchor: what.anchor, at: Date.now() / 1000 }];
    if (await saveNotes(i, next, error)) closeDraft();
  });
  const pop = h("div", { class: "note-box", role: "dialog", "aria-label": editing ? `Comment ${what.n}` : "New comment" },
    h("div", { class: "compose" },
      h("div", { class: "pick" }, h("span", { class: "chip accent", text: editing ? String(what.n) : "New" }), h("span", { class: "fold", text: spot(what.anchor || {}), title: spot(what.anchor || {}) })),
      box, error,
      h("div", { class: "end" }, editable ? h("span", { class: "hint", text: "Goes with your decision" }) : null,
        editable && editing ? h("button", { type: "button", class: "btn tool", text: "Delete", onclick: async () => { if (await saveNotes(i, notesOf(i).filter(x => x.at !== what.at), error)) closeDraft(); } }) : null,
        h("button", { type: "button", class: "btn tool", text: editable ? "Cancel" : "Close", onclick: () => closeDraft() }), editable ? go : null)));
  document.body.append(pop);
  const f = frame(), at = what.point && f ? f.getBoundingClientRect() : null;
  if (at && innerWidth >= 700) {
    const w = pop.offsetWidth, ht = pop.offsetHeight, x = at.left + what.point.x, y = at.top + what.point.y;
    pop.style.left = `${Math.max(8, Math.min(x + 12, innerWidth - w - 8))}px`;
    pop.style.top = `${y + 16 + ht < innerHeight - 8 ? y + 16 : Math.max(8, y - ht - 36)}px`;
  } else pop.classList.add("docked");
  tell(i);
  requestAnimationFrame(() => box.focus());
}

function closeDraft(redraw = true) {
  const had = !!draft;
  draft = null;
  el(".note-box")?.remove();
  if (had && redraw) tell();
}

async function saveNotes(i, notes, error = null) {
  const answer = await fetch("/comments", { method: "POST", headers: { "Content-Type": "application/json", "X-Inbox-Token": TOKEN },
    body: JSON.stringify({ id: i.id, comments: notes.map(({ text, anchor, at }) => ({ text, anchor, at })) }) });
  if (!answer.ok) {
    const message = (await answer.json().catch(() => ({}))).error || "The comment was not saved.";
    if (error) error.textContent = message; else toast(message);
    return false;
  }
  const saved = await answer.json();
  list = list.map(x => x.id === saved.id ? saved : x);
  renderBar(current());
  tell();
  return true;
}

async function send(i, verdict, text = "", error = null) {
  if (draft && el("#note-box")?.value.trim() && !el("#note-box").readOnly) {
    const message = "Save or cancel the open comment first.";
    if (error) error.textContent = message; else toast(message);
    return;
  }
  const answer = await fetch("/decide", { method: "POST", headers: { "Content-Type": "application/json", "X-Inbox-Token": TOKEN }, body: JSON.stringify({ id: i.id, verdict, text, notes: drafts[i.id] || {} }) });
  if (!answer.ok) {
    const message = (await answer.json().catch(() => ({}))).error || "The decision was not sent.";
    if (error) error.textContent = message; else toast(message);
    return;
  }
  delete drafts[i.id];
  mode = null; typed = ""; commenting = false;
  const sent = await answer.json(), n = notesOf(sent).length;
  await refresh();
  toast(`${DECIDED[verdict][0]}${n ? ` with ${plural(n, "comment")}` : ""}: ${i.title}. It goes to ${i.from || "the agent"} in ${sent.hold} s.`, i);
}

let toastTimer = null;
function toast(text, i) {
  el(".toast")?.remove();
  clearTimeout(toastTimer);
  const box = h("div", { class: "toast", role: "status" }, h("span", { text }), i ? h("button", { type: "button", class: "btn tool", text: "Undo", onclick: () => undo(i) }) : null);
  document.body.append(box);
  toastTimer = setTimeout(() => box.remove(), (i ? i.hold || 10 : 4) * 1000);
}

async function undo(i) {
  const answer = await post("/undo", { id: i.id });
  const body = await answer.json().catch(() => ({}));
  el(".toast")?.remove();
  if (!answer.ok) { toast(body.error || "The decision was not taken back."); return; }
  view = "waiting"; selected = i.id; mode = null;
  await refresh();
  renderItem();
  toast(`Taken back: ${i.title} waits again.`);
}

async function refresh() {
  const answer = await fetch("/items", { cache: "no-store", headers: tag ? { "If-None-Match": tag } : {} });
  const changed = answer.status !== 304;
  if (changed) { list = await answer.json(); tag = answer.headers.get("ETag"); }
  // The person reads an item that a newer run replaced: show the newer run.
  for (let i; (i = list.find(x => x.id === selected)) && i.superseded_by;) selected = i.superseded_by;
  if (view !== "app" && !current()) selected = (shown()[0] || {}).id;
  if (stateOf(current()) !== drawn) renderItem();
  else {
    if (changed || onTheirWay() !== sending) renderQueue();
    // WHY: comments may change from another device; draw them again, but keep a box that is open.
    if (changed && !mode && !notesOpen) renderBar(current());
    if (changed) tell();
  }
  const i = current();
  if (i?.kind === "plan" && planTold !== null && JSON.stringify(i.answers || {}) !== planTold) tellPlan(i);
}

window.addEventListener("message", ev => {
  const f = frame(), data = ev.data, i = current();
  if (!f || ev.source !== f.contentWindow || !data || typeof data.proofreel !== "string" || !i) return;
  const point = data.point && Number.isFinite(data.point.x) && Number.isFinite(data.point.y) ? { x: data.point.x, y: data.point.y } : null;
  if (data.proofreel === "ready") tell(i);
  else if (data.proofreel === "pick" && commenting && !i.decision && data.anchor && typeof data.anchor === "object") {
    const text = draft && draft.n === undefined ? el("#note-box")?.value : "";
    openDraft(i, { anchor: data.anchor, point, text });
  } else if (data.proofreel === "open") {
    const c = notesOf(i).find(c => c.n === data.n);
    if (c) openDraft(i, { ...c, point });
  } else if (data.proofreel === "key") {
    if (data.key === "c") toggleComments();
    else if (data.key === "escape") escape();
  }
});

// Escape closes the innermost thing: the comment box, the list, comment mode, then the decision box and the queue.
function escape() {
  if (draft) return closeDraft();
  if (notesOpen) { notesOpen = false; return renderBar(current()); }
  if (commenting) return toggleComments(false);
  mode = null; typed = ""; drawer.hidden = true;
  if (current()) renderBar(current());
}

document.querySelectorAll(".seg button").forEach(b => b.addEventListener("click", () => { view = b.dataset.view; selected = (shown()[0] || {}).id; mode = null; renderItem(); }));
showScreen("list");
el("#open-app").addEventListener("click", () => { view = view === "app" ? "waiting" : "app"; selected = null; mode = null; drawer.hidden = true; if (view !== "app") selected = (shown()[0] || {}).id; renderItem(); });
openBtn.addEventListener("click", () => { drawer.hidden = !drawer.hidden; openBtn.setAttribute("aria-expanded", String(!drawer.hidden)); });
document.addEventListener("keydown", ev => {
  if (ev.target.closest("textarea, input") || ev.metaKey || ev.ctrlKey || ev.altKey) {
    if (ev.key === "Escape") { if (draft) closeDraft(); else if (mode) { mode = null; typed = ""; renderBar(current()); } }
    return;
  }
  const i = current(), key = ev.key.toLowerCase();
  if (key === "[") openBtn.click();
  else if (key === "escape") escape();
  else if (i && !i.decision && key === "c") toggleComments();
  else if (i && !i.decision && key === "a") ev.shiftKey ? (mode = "next", renderBar(i)) : send(i, "approve");
  else if (i && !i.decision && key === "w") { mode = "work"; renderBar(i); }
});
const tick = () => refresh().catch(() => {});
tick();
setInterval(tick, 2000);
const tickApps = () => refreshApps().catch(() => {});
tickApps();
setInterval(tickApps, 30000);
