const M = JSON.parse(document.querySelector("#map").textContent), MARKS = JSON.parse(document.querySelector("#marks").textContent);
const $ = s => document.querySelector(s);
const SCREENS = new Map(M.screens.map(s => [s.id, s])), PROPOSALS = M.proposals || [];
const CARD = { w: 300, name: 41, most: 240 }, GAP = { x: 170, y: 36 }, BAND = { side: 32, top: 104, bottom: 32, apart: 72 };
const SVG = "http://www.w3.org/2000/svg";

function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") node.textContent = v; else if (k.startsWith("on")) node.addEventListener(k.slice(2), v); else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat().filter(kid => kid !== null && kid !== undefined && kid !== false));
  return node;
}
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const proposalsFor = id => PROPOSALS.filter(p => p.screens?.includes(id));
const box = (node, { x, y, w, h }) => { Object.assign(node.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` }); return node; };

// Each flow is a band: a screen stands right of the screen it was first reached from, and screens that lead no further share a grid.
function arrange(flow) {
  const mine = M.screens.filter(s => s.flow === flow.id), ids = new Set(mine.map(s => s.id)), at = new Map(), wires = [];
  const kids = id => mine.filter(s => s.from === id && s.id !== id && !at.has(s.id));
  const tall = s => Math.min(CARD.most, Math.round(CARD.w * s.h / s.w)) + CARD.name;
  const put = (s, x, y) => { at.set(s.id, { x, y, w: CARD.w, h: tall(s) }); return y + tall(s) + GAP.y; };
  const step = CARD.w + GAP.x;
  const place = (list, x, top) => {
    const ends = list.filter(s => !kids(s.id).length), across = ends.length > 3 ? Math.ceil(Math.sqrt(ends.length)) : 1;
    for (let n = 0; n < ends.length; n += across) top = Math.max(...ends.slice(n, n + across).map((s, c) => put(s, x + c * step, top)));
    for (const s of list) {
      if (at.has(s.id)) continue;
      const below = put(s, x, top), next = kids(s.id);
      wires.push(...next.map(kid => [s.id, kid.id, kid.press]));
      top = Math.max(below, place(next, x + step, top));
    }
    return top;
  };
  const roots = mine.filter(s => s.id === flow.start || !ids.has(s.from));
  let below = place(roots, BAND.side, BAND.top);
  for (const s of mine) if (!at.has(s.id)) below = place([s], BAND.side, below);
  return { flow, n: mine.length, at, wires, w: Math.max(...[...at.values()].map(b => b.x + b.w)) + BAND.side, h: below - GAP.y + BAND.bottom };
}
// Bands stand in rows. The row width is the one that shows the whole map largest in this window.
function rows(boxes, wide) {
  let x = 0, y = 0, deep = 0, w = 0;
  const spots = boxes.map(b => {
    if (x && x + b.w > wide) { x = 0; y += deep + BAND.apart; deep = 0; }
    const spot = { x, y, w: b.w, h: b.h };
    x += b.w + BAND.apart; deep = Math.max(deep, b.h); w = Math.max(w, spot.x + b.w);
    return spot;
  });
  return { spots, w, h: y + deep };
}
function layout() {
  const made = M.flows.map(arrange), boxes = [...made];
  if (PROPOSALS.length) boxes.push({ w: 2 * BAND.side + PROPOSALS.length * (CARD.w + GAP.y) - GAP.y, h: BAND.top + CARD.name + 120 + BAND.bottom });
  const size = r => Math.max(r.w / innerWidth, r.h / (innerHeight - 52));
  const widths = boxes.flatMap((_, from) => boxes.slice(from).map((_, n) => boxes.slice(from, from + n + 1).reduce((sum, b) => sum + b.w + BAND.apart, 0)));
  const { spots, w, h } = widths.map(wide => rows(boxes, wide)).reduce((best, r) => size(r) < size(best) ? r : best);
  const at = new Map(made.flatMap((b, n) => [...b.at].map(([id, spot]) => [id, { ...spot, x: spot.x + spots[n].x, y: spot.y + spots[n].y }])));
  return { at, w, h, wires: made.flatMap(b => b.wires), bands: made.map((b, n) => ({ flow: b.flow, n: b.n, box: spots[n] })), proposed: PROPOSALS.length ? spots.at(-1) : null };
}
const L = layout(), world = $("#world");

function wire([from, to]) {
  const a = L.at.get(from), b = L.at.get(to), path = document.createElementNS(SVG, "path");
  const y1 = a.y + a.h / 2, y2 = b.y + b.h / 2, x1 = a.x + a.w, mid = b.x - 24, lane = x1 + GAP.x - 24;
  // To a later column of a grid, the line runs in the space above the row, so no card hides it.
  const over = mid > lane ? `H${lane}V${b.y - GAP.y / 2}` : "";
  path.setAttribute("d", `M${x1} ${y1}${over}H${mid}V${y2}H${b.x - 3}M${b.x - 11} ${y2 - 6}L${b.x - 3} ${y2}L${b.x - 11} ${y2 + 6}`);
  path.dataset.from = from;
  path.dataset.to = to;
  return path;
}

const name = (text, b) => Object.assign(h("b", { class: "big", text, "aria-hidden": "true" }), { style: `left:${b.x}px;top:${b.y}px` });

function draw() {
  for (const { flow, n, box: b } of L.bands)
    world.append(box(h("div", { class: "band" }, h("h2", { text: flow.title }), h("p", { text: [plural(n, "screen"), flow.about].filter(Boolean).join(" · ") })), b), name(flow.title, b));
  const wires = document.createElementNS(SVG, "svg");
  wires.setAttribute("class", "wires");
  wires.append(...L.wires.map(wire));
  world.append(wires);
  for (const s of M.screens) {
    const many = proposalsFor(s.id).length;
    world.append(box(h("button", { type: "button", class: "card", "data-id": s.id, "aria-label": `Open ${s.title}`, onclick: () => pick(() => open(s.id)),
      onpointerenter: () => heat(s.id), onpointerleave: () => heat(null) },
      h("span", { class: "shot" }, h("img", { src: s.image, alt: "", loading: "lazy", draggable: "false" })),
      h("span", { class: "name" }, h("span", { text: s.title, title: s.title }),
        MARKS[s.id] ? h("span", { class: "chip accent", text: MARKS[s.id] === "added" ? "New" : "Changed" }) : null,
        many ? h("span", { class: "chip new", text: plural(many, "proposal") }) : null)), L.at.get(s.id)));
  }
  for (const [, to, press] of L.wires) {
    const b = L.at.get(to);
    if (press) world.append(Object.assign(h("span", { class: "press", text: press, title: press }), { style: `left:${b.x - 24 - 66}px;top:${b.y + b.h / 2}px` }));
  }
  if (!L.proposed) return;
  world.append(box(h("div", { class: "band proposed" }, h("h2", { text: "Proposed, not in the app" }), h("p", { text: "Designs to review. Open one next to the screen it would change." })), L.proposed), name("Proposed", L.proposed));
  PROPOSALS.forEach((p, n) => world.append(box(h("button", { type: "button", class: "card proposal", "aria-label": `Open the proposal ${p.title}`, onclick: () => pick(() => compare(p)) },
    h("span", { class: "shot" }, h("span", { class: "say", text: p.about || "" })), h("span", { class: "name" }, h("span", { text: p.title, title: p.title }))),
    { x: L.proposed.x + BAND.side + n * (CARD.w + GAP.y), y: L.proposed.y + BAND.top, w: CARD.w, h: 120 + CARD.name })));
}
const heat = id => document.querySelectorAll(".wires path").forEach(p => p.classList.toggle("hot", id !== null && (p.dataset.from === id || p.dataset.to === id)));

const camera = Camera($("#canvas"), ({ x, y, k }) => { world.style.transform = `translate(${x}px, ${y}px) scale(${k})`; world.style.setProperty("--big", `${14 / k}px`); world.classList.toggle("far", k < 0.3); },
  () => ({ x: 0, y: 52, w: innerWidth, h: innerHeight - 52 }));
// A card that gets the keyboard moves into view.
world.addEventListener("focusin", ev => {
  const card = ev.target.closest(".card"), r = card.getBoundingClientRect();
  if (card.matches(":focus-visible") && (r.left < 0 || r.top < 52 || r.right > innerWidth || r.bottom > innerHeight))
    camera.center(card.offsetLeft + card.offsetWidth / 2, card.offsetTop + card.offsetHeight / 2, Math.max(camera.cam.k, 0.6), 200);
});
const pick = act => { if (!camera.tookDrag()) act(); };
const fitAll = ms => camera.fitBox({ x: 0, y: 0, w: L.w, h: L.h }, 24, 1, ms);

// The open screen: its picture at full size, with a spot over each thing a person can press.
const viewer = $("#viewer");
let trail = [], marked = false, beside = null, opener = null;
const open = id => { opener ||= document.activeElement; trail = [...trail, id]; beside = null; show(); };
const compare = p => { opener ||= document.activeElement; if (p.screens?.length && !p.screens.includes(trail.at(-1))) trail = [...trail, p.screens[0]]; beside = p; show(); };
const back = () => { if (beside && trail.length) beside = null; else trail = trail.slice(0, -1); trail.length ? show() : close(); };
function close() { const at = trail.at(-1); trail = []; beside = null; viewer.hidden = true; opener?.focus(); opener = null; if (at) heat(at); }

function follow(b) {
  if (b.to) return open(b.to);
  viewer.querySelector(".hint")?.remove();
  viewer.querySelector(".shown").append(h("div", { class: "hint", role: "status", text: `${b.label}: ${b.why}` }));
}
const spot = (s, b) => {
  const [x, y, w, t] = b.at, node = h("button", { type: "button", class: `spot${b.to ? "" : " ends"}`, title: b.to ? `${b.label}: ${SCREENS.get(b.to).title}` : `${b.label}: ${b.why}`,
    "aria-label": b.label, onclick: () => follow(b) });
  Object.assign(node.style, { left: `${100 * x / s.w}%`, top: `${100 * y / s.h}%`, width: `${100 * w / s.w}%`, height: `${100 * t / s.h}%` });
  return node;
};
function size() {
  const room = viewer.querySelector(".fitted"), shown = viewer.querySelector(".shown");
  if (!room || !shown) return;
  const s = SCREENS.get(trail.at(-1)), k = Math.min(room.clientWidth / s.w, room.clientHeight / s.h, 1.25);
  shown.style.width = `${s.w * k}px`;
  shown.style.height = `${s.h * k}px`;
}
function show() {
  const s = SCREENS.get(trail.at(-1)), plans = s ? proposalsFor(s.id) : [];
  const now = s ? h("div", { class: "half" }, beside ? h("span", { class: "chip accent tag", text: "In the app now" }) : null,
    h("div", { class: "fitted" }, h("div", { class: `shown${marked ? " marked" : ""}` }, h("img", { src: s.image, alt: s.title }), (s.buttons || []).map(b => spot(s, b))))) : null;
  const then = beside ? h("div", { class: "half" }, h("span", { class: "chip new tag", text: s ? "Proposed, not in the app" : "Proposed. The app has no screen like this yet" }), h("iframe", { src: beside.page, sandbox: "allow-scripts", title: beside.title })) : null;
  viewer.replaceChildren(...[
    h("div", { class: "head" }, h("button", { type: "button", class: "btn", text: "Map", title: "Back to the map (Esc)", onclick: close }),
      h("button", { type: "button", class: "btn", text: "Back", title: "The screen before (Backspace)", disabled: trail.length < 2 && !beside, onclick: back }),
      h("h2", { text: beside ? `${beside.title}${s ? `, next to ${s.title}` : ""}` : s.title }),
      s ? h("button", { type: "button", class: "btn", "aria-pressed": String(marked), text: "Show buttons", onclick: () => { marked = !marked; show(); } }) : null),
    h("div", { class: "stage" }, now, then), beside ? null : about(s, plans)].filter(Boolean));
  viewer.classList.toggle("wide", !!beside);
  viewer.hidden = false;
  size();
  viewer.querySelector(".btn").focus({ preventScroll: true });
  $("#live").textContent = s ? s.title : beside.title;
}
function about(s, plans) {
  const all = s.buttons || [], goes = all.filter(b => b.to), ends = all.filter(b => !b.to);
  const list = (items, line) => h("ul", {}, items.map(line));
  return h("aside", { class: "about" },
    h("h3", { text: M.flows.find(f => f.id === s.flow).title }), s.about ? h("p", { text: s.about }) : null,
    plans.length ? [h("h3", { text: "Proposed for this screen" }), list(plans, p => h("li", {}, h("button", { type: "button", onclick: () => compare(p) }, h("b", { text: p.title }), h("i", { text: "Show it next to this screen" }))))] : null,
    h("h3", { text: `${goes.length} of ${plural(all.length, "button")} open a screen` }),
    list(goes, b => h("li", {}, h("button", { type: "button", onclick: () => follow(b) }, h("b", { text: b.label }), h("i", { text: SCREENS.get(b.to).title })))),
    ends.length ? [h("h3", { text: "The others" }), list(ends, b => h("li", {}, h("span", {}, h("b", { text: b.label }), h("i", { text: b.why }))))] : null);
}

function gaps() {
  const missing = M.missing || [], all = M.screens.flatMap(s => s.buttons || []), ends = all.filter(b => !b.to);
  const reasons = Object.entries(Object.groupBy(ends, b => b.why)).sort((a, b) => b[1].length - a[1].length);
  $("#gaps").textContent = missing.length ? `${missing.length} not shown` : "What is left out";
  $("#missing").replaceChildren(h("h3", { text: "Not in this map" }), missing.length ? h("ul", {}, missing.map(m => h("li", {}, h("b", { text: m.title }), " ", h("span", { text: m.why })))) : h("p", { text: "Nothing that the recorder knows of." }),
    h("h3", { text: `${all.length - ends.length} of ${plural(all.length, "button")} open a screen` }), h("p", { text: "The pictures are the real app. You press what it can press; typing, hover and motion do not play." }),
    h("ul", {}, reasons.map(([why, list]) => h("li", { text: `${list.length}: ${why}` }))));
}

draw();
gaps();
$("#flows").append(...L.bands.map(b => h("button", { type: "button", text: b.flow.title, onclick: () => camera.fitBox(b.box, 24, 1, 420) })),
  ...(L.proposed ? [h("button", { type: "button", text: "Proposed", onclick: () => camera.fitBox(L.proposed, 24, 1, 420) })] : []));
$("#fit").addEventListener("click", () => fitAll(420));
$("#gaps").addEventListener("click", () => { $("#missing").hidden = !$("#missing").hidden; $("#gaps").setAttribute("aria-expanded", String(!$("#missing").hidden)); });
$("#find").addEventListener("input", ev => {
  const words = ev.target.value.trim().toLowerCase(), cards = [...world.querySelectorAll(".card[data-id]")];
  const hit = s => [s.title, ...(s.buttons || []).map(b => b.label)].some(t => t.toLowerCase().includes(words));
  cards.forEach(c => c.classList.toggle("found", !!words && hit(SCREENS.get(c.dataset.id))));
  world.classList.toggle("finding", !!words);
});
addEventListener("resize", size);
addEventListener("keydown", ev => {
  if (ev.target.closest("input") || viewer.hidden || ev.metaKey || ev.ctrlKey || ev.altKey) return;
  if (ev.key === "Escape") close();
  else if (ev.key === "Backspace") back();
});
fitAll(0);
