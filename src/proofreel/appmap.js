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

// Each flow is a band: a screen stands one column right of the screen it was first reached from.
function layout() {
  const at = new Map(), bands = [], wires = [];
  let y = 0;
  for (const flow of M.flows) {
    const mine = M.screens.filter(s => s.flow === flow.id), ids = new Set(mine.map(s => s.id));
    const kids = id => mine.filter(s => s.from === id && s.id !== id);
    const tall = s => Math.min(CARD.most, Math.round(CARD.w * s.h / s.w)) + CARD.name;
    let next = y + BAND.top, right = 0;
    const place = (s, depth, top) => {
      if (at.has(s.id)) return top;
      const spot = { x: BAND.side + depth * (CARD.w + GAP.x), y: top, w: CARD.w, h: tall(s) };
      at.set(s.id, spot);
      right = Math.max(right, spot.x + spot.w);
      let below = top;
      for (const kid of kids(s.id)) if (!at.has(kid.id)) { wires.push([s.id, kid.id, kid.press]); below = place(kid, depth + 1, below); }
      return Math.max(below, top + spot.h + GAP.y);
    };
    const roots = [SCREENS.get(flow.start), ...mine.filter(s => !ids.has(s.from))].filter(s => s.flow === flow.id);
    for (const s of [...roots, ...mine]) if (!at.has(s.id)) next = place(s, 0, next);
    bands.push({ flow, n: mine.length, box: { x: 0, y, w: right + BAND.side, h: next - GAP.y + BAND.bottom - y } });
    y = next - GAP.y + BAND.bottom + BAND.apart;
  }
  const proposed = PROPOSALS.length ? { x: 0, y, w: 2 * BAND.side + PROPOSALS.length * (CARD.w + GAP.y) - GAP.y, h: BAND.top + CARD.name + 120 + BAND.bottom } : null;
  return { at, bands, wires, proposed, w: Math.max(...bands.map(b => b.box.w), proposed?.w || 0), h: proposed ? y + proposed.h : y - BAND.apart };
}
const L = layout(), world = $("#world");

function wire([from, to]) {
  const a = L.at.get(from), b = L.at.get(to), path = document.createElementNS(SVG, "path");
  const y1 = a.y + a.h / 2, y2 = b.y + b.h / 2, x1 = a.x + a.w, mid = b.x - 24;
  path.setAttribute("d", `M${x1} ${y1}H${mid}V${y2}H${b.x - 3}M${b.x - 11} ${y2 - 6}L${b.x - 3} ${y2}L${b.x - 11} ${y2 + 6}`);
  path.dataset.from = from;
  path.dataset.to = to;
  return path;
}

function draw() {
  for (const { flow, n, box: b } of L.bands)
    world.append(box(h("div", { class: "band" }, h("h2", { text: flow.title }), h("p", { text: [plural(n, "screen"), flow.about].filter(Boolean).join(" · ") }), h("b", { class: "big", text: flow.title })), b));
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
  world.append(box(h("div", { class: "band proposed" }, h("h2", { text: "Proposed, not in the app" }), h("p", { text: "Designs to review. Open one next to the screen it would change." }), h("b", { class: "big", text: "Proposed" })), L.proposed));
  PROPOSALS.forEach((p, n) => world.append(box(h("button", { type: "button", class: "card proposal", "aria-label": `Open the proposal ${p.title}`, onclick: () => pick(() => compare(p)) },
    h("span", { class: "shot" }, h("span", { class: "say", text: p.about || "" })), h("span", { class: "name" }, h("span", { text: p.title, title: p.title }))),
    { x: BAND.side + n * (CARD.w + GAP.y), y: L.proposed.y + BAND.top, w: CARD.w, h: 120 + CARD.name })));
}
const heat = id => document.querySelectorAll(".wires path").forEach(p => p.classList.toggle("hot", id !== null && (p.dataset.from === id || p.dataset.to === id)));

const camera = Camera($("#canvas"), ({ x, y, k }) => { world.style.transform = `translate(${x}px, ${y}px) scale(${k})`; world.style.setProperty("--big", `${22 / k}px`); world.classList.toggle("far", k < 0.3); },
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
