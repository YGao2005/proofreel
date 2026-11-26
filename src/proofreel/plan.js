(() => {
  try { const th = new URLSearchParams(location.search).get("theme"); if (th) document.documentElement.dataset.theme = th; } catch (e) { }
  const M = JSON.parse(document.getElementById("machine").textContent);
  const S = new Map(M.states.map(s => [s.id, s]));
  const kids = new Map();
  for (const s of M.states) if (s.parent) { if (!kids.has(s.parent)) kids.set(s.parent, []); kids.get(s.parent).push(s.id); }
  const ancestors = id => { const a = []; let p = S.get(id)?.parent; while (p) { a.unshift(p); p = S.get(p).parent; } return a; };
  const regionOf = id => ancestors(id)[0] || id;
  const count = id => (kids.get(id) || []).reduce((n, k) => n + 1 + count(k), 0);
  const STATUS = { exists: "On main", proposed: "Proposed", new: "New", ...M.status_labels };
  const SURF = { "island-closed": "island", "island-open": "island", desktop: "desktop", menubar: "menu bar", alert: "alert", settings: "settings", system: "system", ...M.surface_labels };
  const surfaces = s => [...new Set((s.surfaces || []).map(x => SURF[x] || x))];
  const decisionsFor = new Map();
  M.decisions.forEach((d, i) => { d.n = i + 1; (d.state_ids || []).forEach(id => { if (!decisionsFor.has(id)) decisionsFor.set(id, []); decisionsFor.get(id).push(d); }); });
  const flowsThrough = id => M.flows.filter(f => f.steps.includes(id));
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const $ = s => document.querySelector(s);
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs = {}, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; return n; };

  const IC = {
    search: '<circle cx="7" cy="7" r="4.5"/><path d="M10.5 10.5 14 14"/>',
    x: '<path d="M4.5 4.5l7 7M11.5 4.5l-7 7"/>',
    plus: '<path d="M8 3.5v9M3.5 8h9"/>', minus: '<path d="M3.5 8h9"/>',
    fit: '<path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"/>',
    unfold: '<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M8 5.5v5M5.5 8h5"/>',
    warn: '<path d="M8 2.5 14 13H2z"/><path d="M8 6.5v3M8 11.3v.2"/>',
    architecture: '<rect x="2" y="2.5" width="5" height="4" rx="1"/><rect x="9" y="2.5" width="5" height="4" rx="1"/><rect x="5.5" y="9.5" width="5" height="4" rx="1"/><path d="M4.5 6.5v1.5h7V6.5M8 8v1.5"/>',
    integration: '<path d="M2.5 5.5h8M8 3l2.5 2.5L8 8M13.5 10.5h-8M8 8l-2.5 2.5L8 13"/>',
    policy: '<path d="M4 2.5h6l2.5 2.5v8.5H4z"/><path d="M6 7.5h4.5M6 10h4.5"/>',
    fold: '<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M5.5 8h5"/>',
    key: '<rect x="2" y="3.5" width="12" height="9" rx="2"/><path d="M4.5 6.5h1M7.5 6.5h1M10.5 6.5h1M5 9.5h6"/>',
    play: '<path d="M5 3.2v9.6L12.6 8z" fill="currentColor"/>', pause: '<path d="M5.5 3.5v9M10.5 3.5v9" stroke-width="2.2"/>',
    prev: '<path d="M10 3.5 5.5 8l4.5 4.5"/>', next: '<path d="M6 3.5 10.5 8 6 12.5"/>',
    hide: '<path d="M9 4 5 8l4 4"/><path d="M12.5 3v10"/>',
    panel: '<rect x="2.5" y="3" width="11" height="10" rx="2"/><path d="M6.5 3v10"/>',
    expand: '<path d="M9.5 2.5h4v4M6.5 13.5h-4v-4M13.5 2.5 9 7M2.5 13.5 7 9"/>',
    user: '<circle cx="8" cy="5.5" r="2.5"/><path d="M3.5 13.5c.6-2.4 2.4-3.5 4.5-3.5s3.9 1.1 4.5 3.5"/>',
    system: '<rect x="2.5" y="3" width="11" height="8" rx="1.5"/><path d="M6 13.5h4"/>',
    time: '<circle cx="8" cy="8.8" r="4.8"/><path d="M8 6.5v2.5l1.6 1M6.5 2.2h3"/>',
    comment: '<path d="M3 3.5h10v7H7.5L4.5 13v-2.5H3z"/>',
    check: '<path d="M3.5 8.5l3 3 6-7"/>',
    arrow: '<path d="M3 8h9.5M9 4.5 12.5 8 9 11.5"/>',
    flag: '<path d="M4 14V2.5M4 3h8l-1.8 3L12 9H4"/>',
    copy: '<rect x="5" y="5" width="8.5" height="8.5" rx="1.5"/><path d="M3 10.5V3.5A1 1 0 0 1 4 2.5h6.5"/>',
    where: '<rect x="2.5" y="3" width="11" height="10" rx="1.5"/><path d="M2.5 6.5h11M6 6.5V13"/>',
    when: '<path d="M9 1.8 4 9h4l-1 5.2L12 7H8z"/>',
    rule: '<path d="M3 8a5 5 0 0 1 8.6-3.4M13 8a5 5 0 0 1-8.6 3.4"/><path d="M11.8 2v2.8H9M4.2 14v-2.8H7"/>',
    data: '<ellipse cx="8" cy="4" rx="5" ry="1.8"/><path d="M3 4v8c0 1 2.2 1.8 5 1.8s5-.8 5-1.8V4M3 8c0 1 2.2 1.8 5 1.8S13 9 13 8"/>',
    words: '<path d="M2.5 12.5 5.5 4l3 8.5M3.6 9.5h3.8M10.2 7.4c.4-.5 1-.8 1.6-.8 1 0 1.7.6 1.7 1.7v4.2M13.5 10.2c-.5-.3-1.1-.4-1.7-.4-1 0-1.8.5-1.8 1.4s.7 1.4 1.6 1.4c.9 0 1.5-.5 1.9-1"/>',
  };
  const icon = (n, cls = "") => `<svg class="ic ${cls}" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[n] || ""}</svg>`;
  const fillIcons = root => root.querySelectorAll("i[data-i]").forEach(i => { i.outerHTML = icon(i.dataset.i); });
  fillIcons(document); fillIcons($("#stage-tpl").content);
  const toastEl = $("#toast");
  let toastT = 0;
  const toast = t => { toastEl.textContent = t; toastEl.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => toastEl.classList.remove("on"), 2600); };

  const KINDS = DecisionInfo.KINDS;
  const DX = new Map(M.decisions.map(d => {
    const x = DecisionInfo.of(d.id) || {}, pick = typeof d.pick === "number" ? d.pick : Math.max(0, d.options.indexOf(d.pick));
    return [d.id, { ...x, kind: x.kind || d.kind || "rule", ctx: x.ctx || d.ctx, opts: x.opts || d.opts || [], options: d.options, pick, lead: !!d.lead, eng: d.id.startsWith("d-eng-") }];
  }));

  const STORE = document.querySelector('meta[name="proofreel-store"]')?.content;
  const FB = (() => {
    const map = new Map(), drafts = new Map(), subs = [];
    let mode = "local", me = null, put, sendDraft = () => { }, reload = () => { };
    const emit = () => subs.forEach(f => f());
    const fill = docs => { map.clear(); for (const [k, v] of Object.entries(docs)) map.set(k, v); emit(); };
    if (STORE === "inbox") {
      mode = "inbox";
      const ask = m => parent.postMessage({ proofreel: "plan", ...m }, "*"), waiting = new Map();
      let n = 0;
      addEventListener("message", e => {
        const m = e.data;
        if (e.source !== parent || m?.proofreel !== "plan") return;
        if (m.op === "answers") { if (m.drafts) { drafts.clear(); for (const [k, v] of Object.entries(m.drafts)) drafts.set(k, v); } fill(m.answers || {}); }
        if (m.op === "saved") { waiting.get(m.n)?.(m.error); waiting.delete(m.n); }
      });
      put = (k, body, patch) => new Promise(done => { waiting.set(++n, done); ask({ op: "set", key: k, patch, n }); }).then(error => { if (error) throw new Error(error); });
      sendDraft = (k, text) => ask({ op: "draft", key: k, text });
      reload = () => ask({ op: "hello" });
      reload();
    } else {
      const KEY = "statechart-feedback:" + M.id;
      let db = null;
      try { const raw = localStorage.getItem(KEY); if (raw) fill(JSON.parse(raw)); } catch (e) { }
      put = async (k, body) => {
        if (db) return db.collection("feedback").doc(k).set(body);
        try { localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(map))); } catch (e) { }
      };
      (async () => {
        if (!window.claude?.use) return;
        const [d, u] = await Promise.all([window.claude.use("db"), window.claude.use("user")]);
        if (!d) return;
        db = d; me = u ? await u.id().catch(() => null) : null;
        db.collection("feedback").onSnapshot(snap => {
          mode = "shared";
          fill(Object.fromEntries(snap.docs.filter(x => x.exists).map(x => [x.id, x.data()])));
        }, () => { db = null; mode = "local"; emit(); });
      })().catch(() => { });
    }
    return {
      get: k => map.get(k), entries: () => [...map.entries()], on: f => subs.push(f), mode: () => mode,
      draftOf: k => drafts.has(k) ? drafts.get(k) : (map.get(k)?.note || ""),
      draft(k, text) { if (text == null) drafts.delete(k); else drafts.set(k, text); sendDraft(k, text ?? null); },
      async set(k, patch) {
        const body = { ...(map.get(k) || {}), ...patch, at: Date.now() };
        if (me) body.by = me;
        map.set(k, body); emit();
        try { await put(k, body, patch); }
        catch (e) { toast(e?.code === "permission_denied" || e?.code === "not_granted" ? "You can view this page but not answer on it." : e?.message || "Not saved. Try again."); reload(); }
      },
    };
  })();
  const dStatus = d => {
    const f = FB.get(d.id);
    if (!f || (f.choice == null && !f.note)) return DX.get(d.id).lead ? "open" : "default";
    if (f.choice == null) return "comment";
    return f.choice === DX.get(d.id).pick ? "agreed" : "changed";
  };
  const ST = { open: "Open", default: "Goes with the recommendation", agreed: "Agreed", changed: "Changed", comment: "Note" };
  const RANK = { open: 0, changed: 1, comment: 2, agreed: 3, default: 4 };
  const LEADS = M.decisions.filter(d => DX.get(d.id).lead), RECS = [...M.decisions.filter(d => !DX.get(d.id).lead && !DX.get(d.id).eng), ...M.decisions.filter(d => !DX.get(d.id).lead && DX.get(d.id).eng)];
  const groupOf = d => DX.get(d.id).lead ? LEADS : RECS;

  const DEMO = { runs: [], seen: new Set(), at: new Map(), bad: null, drift: {} };
  const verdict = id => id === DEMO.bad ? "bad" : DEMO.seen.has(id) ? "ok" : "away";

  const state = { sel: null, flow: null, decision: null, review: false, color: "spec", edges: false };

  const MAIN = M.main.map(m => m.id), VIA = new Map(M.main.map(m => [m.id, m.via]));
  const viewsOf = new Map();
  for (const s of M.states) if (s.view_of) { if (!viewsOf.has(s.view_of)) viewsOf.set(s.view_of, []); viewsOf.get(s.view_of).push(s.id); }
  const hostOf = id => S.get(id)?.view_of || id;
  const unitOf = id => [...ancestors(id), id][1] || id;
  const edgeHidden = id => !state.edges && !!S.get(id)?.edge;
  let REP = new Map();
  const rep = id => REP.get(id) || id;
  const surfacesAll = id => [...new Set([id, ...(viewsOf.get(id) || [])].flatMap(x => surfaces(S.get(x))))];

  const ctx = document.createElement("canvas").getContext("2d");
  const measure = (t, font) => { ctx.font = font; return ctx.measureText(t).width; };
  const F_LB = '600 13px "IBM Plex Sans", system-ui, sans-serif', F_MN = '600 14.5px "IBM Plex Sans", system-ui, sans-serif', F_SB = '400 11px "IBM Plex Mono", ui-monospace, monospace';
  const subOf = id => surfacesAll(id).join(" · ");
  let L = null;

  const G = { gap: 96, mainH: 58, rowH: 44, rowGap: 8, headH: 30, moreH: 30, indent: 22, top: 30 };
  function layout() {
    const anchorOf = new Map(), units = [];
    for (const s of M.states) {
      if (!s.parent || s.view_of || s.kind === "history" || kids.has(s.id)) continue;
      const u = unitOf(s.id);
      if (anchorOf.has(u)) continue;
      const a = regionOf(s.id) === (M.before || "setup") ? "before" : S.get(u).anchor || MAIN.filter(m => m === u || ancestors(m).includes(u)).pop();
      if (!a) throw new Error("No column for " + u);
      anchorOf.set(u, a); units.push(u);
    }
    const cols = [{ key: "before" }, ...MAIN.map(m => ({ key: m, main: m }))];
    const pos = new Map(), rows = [];
    REP = new Map();
    let x = 0, H = 0;
    for (const c of cols) {
      const list = [];
      if (c.main) list.push({ t: "main", id: c.main });
      for (const u of units.filter(u => anchorOf.get(u) === c.key)) {
        const atoms = kids.has(u) ? M.states.filter(s => ancestors(s.id).includes(u) && !kids.has(s.id) && !s.view_of && s.kind !== "history" && !MAIN.includes(s.id)).map(s => s.id) : [u];
        if (!atoms.length) continue;
        const shown = atoms.filter(a => !edgeHidden(a)), hidden = atoms.filter(edgeHidden);
        if (kids.has(u) && u !== regionOf(u)) list.push({ t: "head", id: u, n: atoms.length });
        else if (c.key === "before") list.push({ t: "head", id: regionOf(u), n: atoms.length });
        shown.forEach(a => list.push({ t: "atom", id: a }));
        if (hidden.length) { const mid = "more:" + u; list.push({ t: "more", id: mid, n: hidden.length }); hidden.forEach(a => REP.set(a, mid)); }
      }
      const dedup = list.filter((r, i) => list.findIndex(q => q.id === r.id) === i);
      if (!dedup.length) continue;
      const wOf = r => r.t === "main" ? measure(S.get(r.id).label, F_MN) + 40 : r.t === "atom" ? Math.max(measure(S.get(r.id).label, F_LB), measure(subOf(r.id), F_SB)) + 32 + G.indent : 0;
      const w = Math.round(Math.min(300, Math.max(196, ...dedup.map(wOf))));
      let y = c.main ? 0 : G.mainH + 18;
      for (const r of dedup) {
        if (r.t === "main") { pos.set(r.id, { x, y, w, h: G.mainH, t: "main", col: c.key }); y += G.mainH + 18; continue; }
        if (r.t === "head") { y += 6; pos.set(r.id, { x: x + G.indent, y, w: w - G.indent, h: G.headH - 8, t: "head", col: c.key, n: r.n }); y += G.headH; continue; }
        const h = r.t === "more" ? G.moreH : G.rowH;
        pos.set(r.id, { x: x + G.indent, y, w: w - G.indent, h, t: r.t, col: c.key, n: r.n });
        y += h + G.rowGap;
      }
      c.x = x; c.w = w; c.h = y; H = Math.max(H, y);
      rows.push(c);
      x += w + G.gap;
    }
    for (const s of M.states) {
      if (REP.has(s.id) || pos.has(s.id)) continue;
      if (s.view_of) REP.set(s.id, rep(s.view_of));
      else if (s.kind === "history") REP.set(s.id, rep(MAIN.find(m => ancestors(m).includes(s.parent)) || s.parent));
      else if (!s.parent) REP.set(s.id, s.id);
      else if (kids.has(s.id)) REP.set(s.id, pos.has(s.id) ? s.id : rep(MAIN.find(m => ancestors(m).includes(s.id)) || kids.get(s.id)[0]));
    }
    const phases = M.phases.map(ph => {
      const cs = rows.filter(c => ph.main.length ? ph.main.includes(c.main) : c.key === "before");
      if (!cs.length) return null;
      const x0 = cs[0].x - 22, x1 = cs[cs.length - 1].x + cs[cs.length - 1].w + 22;
      const ids = [...pos.keys()].filter(id => cs.some(c => c.key === pos.get(id).col));
      return { label: ph.label, x: x0, w: x1 - x0, ids };
    }).filter(Boolean);
    const edges = new Map();
    for (const t of M.transitions) {
      const a = rep(t.from), b = rep(t.to);
      if (a === b || !pos.has(a) || !pos.has(b)) continue;
      const k = a + ">" + b;
      if (!edges.has(k)) edges.set(k, { key: k, a, b, ts: [] });
      edges.get(k).ts.push(t);
    }
    for (let i = 1; i < MAIN.length; i++) {
      const k = MAIN[i - 1] + ">" + MAIN[i];
      if (!edges.has(k)) edges.set(k, { key: k, a: MAIN[i - 1], b: MAIN[i], ts: [] });
      edges.get(k).spine = true;
    }
    L = { pos, cols: rows, phases, edges: [...edges.values()], W: x - G.gap, H: H + 10, Y0: -G.top - 34 };
  }

  const y1Up = (p, q) => p.y > q.y;
  const geom = e => {
    const p = L.pos.get(e.a), q = L.pos.get(e.b);
    if (e.spine) { const y = G.mainH / 2; return { d: `M${p.x + p.w},${y} L${q.x - 2},${y}`, lx: (p.x + p.w + q.x) / 2, ly: y - 9 }; }
    if (p.col === q.col) {
      const rx = Math.max(p.x + p.w, q.x + q.w), y1 = p.y + p.h / 2 + (y1Up(p, q) ? -5 : 5), y2 = q.y + q.h / 2 + (y1Up(p, q) ? -5 : 5), bulge = 26 + Math.min(60, Math.abs(y2 - y1) * 0.12) + (y1 > y2 ? 16 : 0);
      return { d: `M${p.x + p.w},${y1} C${rx + bulge},${y1} ${rx + bulge},${y2} ${q.x + q.w + 2},${y2}`, lx: rx + bulge * 0.75 + 4, ly: (y1 + y2) / 2 + (y1 > y2 ? 12 : -4), anchor: "start" };
    }
    const right = q.x > p.x, x1 = right ? p.x + p.w : p.x, x2 = right ? q.x - 2 : q.x + q.w + 2, y1 = p.y + p.h / 2, y2 = q.y + q.h / 2, dx = Math.max(40, Math.abs(x2 - x1) * 0.45) * (right ? 1 : -1);
    return { d: `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`, lx: (x1 + x2) / 2, ly: (y1 + y2) / 2 - 6 };
  };

  const svg = $("#chart");
  const defs = el("defs");
  for (const [id, cls] of [["arr", "arrow"], ["arr-hot", "arrow hot"], ["arr-spine", "arrow spine"]]) {
    const m = el("marker", { id, viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse", markerUnits: "userSpaceOnUse" });
    m.append(el("path", { d: "M0,0 L10,5 L0,10 z", class: cls }));
    defs.append(m);
  }
  svg.append(defs);
  const world = el("g");
  svg.append(world);
  const layers = {};
  let nodeEls = new Map(), edgeEls = new Map(), phaseEls = [];

  const byOf = ts => ts.some(t => t.by === "user") ? "user" : ts.some(t => t.by === "time") ? "time" : ts.length ? "system" : "user";
  const shortEv = t => t.event.length > 34 ? t.event.slice(0, 32) + "…" : t.event;
  const nodeDecs = id => { const out = []; for (const d of M.decisions) if ((d.state_ids || []).some(s => rep(s) === id)) out.push(d); return out; };

  let paint = () => {};
  function render() {
    world.textContent = "";
    for (const k of ["ph", "rail", "edge", "node", "lbl", "xr", "big"]) { layers[k] = el("g", { class: "ly-" + k }); world.append(layers[k]); }
    nodeEls = new Map(); edgeEls = new Map(); phaseEls = [];
    for (const ph of L.phases) {
      const g = el("g", { class: "phase" });
      g.append(el("rect", { x: ph.x, y: L.Y0, width: ph.w, height: L.H - L.Y0 + 14, rx: 14 }));
      g.append(el("text", { x: ph.x + 18, y: L.Y0 + 24, class: "pl" }, ph.label));
      layers.ph.append(g);
      const big = el("g", { class: "pbig" });
      big.append(el("text", { x: ph.x + ph.w / 2, y: L.H * 0.42, "text-anchor": "middle", class: "pb" }, ph.label));
      const sub = el("text", { x: ph.x + ph.w / 2, y: L.H * 0.42 + 46, "text-anchor": "middle", class: "ps" });
      big.append(sub); layers.big.append(big);
      phaseEls.push({ ph, sub });
    }
    for (const c of L.cols) {
      const ids = [...L.pos].filter(([, p]) => p.col === c.key && p.t !== "main");
      if (!ids.length) continue;
      const rx = c.x + 9, top = c.main ? G.mainH : ids[0][1].y, last = ids[ids.length - 1][1];
      let d = `M${rx},${top} L${rx},${last.y + last.h / 2 - 6} Q${rx},${last.y + last.h / 2} ${rx + 6},${last.y + last.h / 2} L${last.x},${last.y + last.h / 2}`;
      for (const [, p] of ids.slice(0, -1)) d += ` M${rx},${p.y + p.h / 2} L${p.x},${p.y + p.h / 2}`;
      layers.rail.append(el("path", { d, class: "rail" }));
    }
    for (const [id, p] of L.pos) {
      if (p.t === "head") {
        const g = el("g", { class: "head", "data-id": id, role: "button", tabindex: "0", "aria-label": S.get(id).label });
        g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: 4, class: "hb" }));
        g.append(el("text", { x: p.x + 2, y: p.y + 15, class: "ht" }, S.get(id).label.toUpperCase()));
        const up = S.get(id).label.toUpperCase();
        g.append(el("text", { x: p.x + 10 + measure(up, '600 10.5px "IBM Plex Sans"') + up.length * 0.84, y: p.y + 15, class: "hn" }, String(p.n)));
        layers.node.append(g); nodeEls.set(id, g); continue;
      }
      if (p.t === "more") {
        const g = el("g", { class: "more-r", "data-edges": "1", role: "button", tabindex: "0", "aria-label": `Show ${p.n} edge cases` });
        g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: 7, class: "box" }));
        g.append(el("text", { x: p.x + 12, y: p.y + 19.5, class: "mt" }, `+${p.n} edge case${p.n > 1 ? "s" : ""}`));
        const ds = nodeDecs(id);
        if (ds.length) addDq(g, id, p);
        layers.node.append(g); nodeEls.set(id, g); continue;
      }
      const s = S.get(id), main = p.t === "main";
      const g = el("g", { class: `st s-${s.status} v-${verdict(id)}${main ? " main" : ""}${s.edge ? " edge" : ""}`, "data-id": id, role: "button", tabindex: "0", "aria-label": `${s.label}, ${STATUS[s.status]}` });
      g.append(el("rect", { x: p.x - 4, y: p.y - 4, width: p.w + 8, height: p.h + 8, rx: 11, class: "halo" }));
      g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: main ? 9 : 7, class: "box" }));
      g.append(el("rect", { x: p.x + 0.5, y: p.y + 8, width: 3, height: p.h - 16, rx: 1.5, class: "stripe" }));
      g.append(el("text", { x: p.x + 14, y: p.y + (main ? 25 : 19), class: main ? "lb mn" : "lb" }, s.label));
      g.append(el("text", { x: p.x + 14, y: p.y + (main ? 43 : 34), class: "sb" }, subOf(id)));
      if (nodeDecs(id).length) addDq(g, id, p);
      layers.node.append(g); nodeEls.set(id, g);
    }
    for (const e of L.edges) {
      const gm = geom(e), by = byOf(e.ts);
      const path = el("path", { d: gm.d, class: `ed by-${by}${e.spine ? " spine" : ""}`, "marker-end": e.spine ? "url(#arr-spine)" : "url(#arr)" });
      layers.edge.append(path);
      const txt = e.spine ? VIA.get(e.b) || "" : e.ts.length && L.pos.get(e.a).col === L.pos.get(e.b).col ? shortEv(e.ts[0]) + (e.ts.length > 1 ? `  +${e.ts.length - 1}` : "") : "";
      let lbl = null;
      if (txt) {
        lbl = el("g", { class: e.spine ? "el sp" : "el" });
        lbl.append(el("text", { x: gm.lx, y: gm.ly, "text-anchor": gm.anchor || "middle" }, txt));
        layers.lbl.append(lbl);
      }
      edgeEls.set(e.key, { path, lbl, e });
    }
    applyCam();
    paint();
  }
  function addDq(g, id, p) {
    const q = el("g", { class: "dq", "data-for": id });
    q.append(el("rect", { x: p.x + p.w - 12, y: p.y - 8, width: 20, height: 16, rx: 8 }));
    q.append(el("text", { x: p.x + p.w - 2, y: p.y + 3.5, "text-anchor": "middle" }));
    g.append(q);
  }

  // layout of the floating chrome
  const app = $("#app"), cv = $("#canvas");
  const narrow = () => innerWidth <= 760;
  const ui = { left: !narrow(), leftTab: "flows", kind: "all", key: false, more: false };
  const rightOpen = () => !!(state.sel || state.flow || state.decision || state.review);
  const wide = () => !state.flow && !!(state.decision || state.review);
  function panels() {
    app.classList.toggle("left-open", ui.left);
    app.classList.toggle("right-open", rightOpen());
    app.classList.toggle("right-wide", wide());
    app.classList.toggle("flowing", !!state.flow);
  }
  const free = () => {
    const W = cv.clientWidth, H = cv.clientHeight, cs = getComputedStyle(app);
    const px = v => parseFloat(cs.getPropertyValue(v)) || 0;
    const lw = ui.left && !narrow() ? 312 : 0, rw = rightOpen() && !narrow() ? (wide() ? 532 : 392) : 0;
    const top = px("--top") + 8, bot = (state.flow ? 76 : 12) + (narrow() && rightOpen() ? H * 0.5 : 0);
    return { x: lw + 8, y: top, w: Math.max(120, W - lw - rw - 16), h: Math.max(120, H - top - bot) };
  };

  // camera
  const cam = { x: 0, y: 0, k: 1 };
  const applyCam = () => { world.setAttribute("transform", `translate(${cam.x},${cam.y}) scale(${cam.k})`); svg.classList.toggle("far", cam.k < 0.42); miniView(); };
  let tweenId = 0;
  const tween = (to, ms = 460) => {
    const from = { ...cam }, t0 = performance.now(), id = ++tweenId;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) ms = 0;
    const step = now => {
      if (id !== tweenId) return;
      const f = ms ? Math.min(1, (now - t0) / ms) : 1, e = 1 - Math.pow(1 - f, 3);
      cam.x = from.x + (to.x - from.x) * e; cam.y = from.y + (to.y - from.y) * e; cam.k = from.k + (to.k - from.k) * e;
      applyCam();
      if (f < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const center = (cx, cy, k, ms) => { const f = free(); tween({ k, x: f.x + f.w / 2 - cx * k, y: f.y + f.h / 2 - cy * k }, ms); };
  const fitBox = (b, pad = 32, maxK = 1.2, ms) => {
    const f = free();
    const k = Math.max(0.12, Math.min(maxK, (f.w - 2 * pad) / b.w, (f.h - 2 * pad) / b.h));
    center(b.x + b.w / 2, b.y + b.h / 2, k, ms);
  };
  const bboxOf = ids => {
    const ps = ids.map(id => L.pos.get(id)).filter(Boolean);
    if (!ps.length) return { x: 0, y: L.Y0, w: L.W, h: L.H - L.Y0 };
    const x = Math.min(...ps.map(p => p.x)), y = Math.min(...ps.map(p => p.y));
    return { x, y, w: Math.max(...ps.map(p => p.x + p.w)) - x, h: Math.max(...ps.map(p => p.y + p.h)) - y };
  };
  const fitAll = ms => fitBox({ x: -24, y: L.Y0, w: L.W + 48, h: L.H - L.Y0 }, 20, 1.1, ms);
  const READ = () => narrow() ? 0.9 : 1;
  const follow = (id, force) => {
    const p = L.pos.get(rep(id)); if (!p) return;
    const f = free(), k = Math.max(cam.k, READ());
    const sx = p.x * k + cam.x, sy = p.y * k + cam.y;
    const inside = k === cam.k && sx > f.x + f.w * 0.08 && sy > f.y + f.h * 0.08 && sx + p.w * k < f.x + f.w * 0.92 && sy + p.h * k < f.y + f.h * 0.92;
    if (force || !inside) center(p.x + p.w / 2, p.y + p.h / 2, k, 520);
  };

  // minimap
  const mini = $("#minisvg"), miniBox = $("#mini");
  let miniK = 1, miniVp = null;
  function drawMini() {
    mini.textContent = "";
    const W = miniBox.clientWidth, H = miniBox.clientHeight, h = L.H - L.Y0;
    miniK = Math.min((W - 12) / L.W, (H - 12) / h);
    const g = el("g", { transform: `translate(${(W - L.W * miniK) / 2},${(H - h * miniK) / 2 - L.Y0 * miniK}) scale(${miniK})` });
    for (const ph of L.phases) g.append(el("rect", { x: ph.x, y: L.Y0, width: ph.w, height: h, rx: 14, class: "mr" }));
    for (const [id, p] of L.pos) if (p.t !== "head") g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: 6, class: "mn" + (p.t === "main" ? " mm" : ""), "data-m": id }));
    miniVp = el("rect", { class: "vp", rx: 4 }); g.append(miniVp);
    mini.append(g); miniView(); miniMarks();
  }
  function miniView() {
    if (!miniVp) return;
    const W = cv.clientWidth, H = cv.clientHeight;
    miniVp.setAttribute("x", -cam.x / cam.k); miniVp.setAttribute("y", -cam.y / cam.k);
    miniVp.setAttribute("width", W / cam.k); miniVp.setAttribute("height", H / cam.k);
  }
  function miniMarks() { mini.querySelectorAll(".mn").forEach(r => r.classList.toggle("hl", !!nodeEls.get(r.dataset.m)?.classList.contains("hl"))); }
  const miniGo = e => {
    const r = miniBox.getBoundingClientRect(), W = r.width, H = r.height;
    const x = (e.clientX - r.left - (W - L.W * miniK) / 2) / miniK, y = (e.clientY - r.top - (H - (L.H - L.Y0) * miniK) / 2) / miniK + L.Y0;
    const k = cam.k; tweenId++;
    cam.x = cv.clientWidth / 2 - x * k; cam.y = cv.clientHeight / 2 - y * k; applyCam();
  };
  miniBox.addEventListener("pointerdown", e => { miniGo(e); miniBox.setPointerCapture(e.pointerId); const mv = ev => miniGo(ev); miniBox.addEventListener("pointermove", mv); miniBox.addEventListener("pointerup", () => miniBox.removeEventListener("pointermove", mv), { once: true }); });

  // pan and zoom
  let drag = null, dragged = false;
  const pointers = new Map();
  cv.addEventListener("pointerdown", e => {
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 1) { drag = { x: e.clientX, y: e.clientY, cx: cam.x, cy: cam.y }; dragged = false; }
    if (pointers.size === 2) { const [a, b] = [...pointers.values()]; drag = { pinch: Math.hypot(a.x - b.x, a.y - b.y), k: cam.k, cx: cam.x, cy: cam.y, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 }; dragged = true; }
  });
  cv.addEventListener("pointermove", e => {
    if (!drag || !pointers.has(e.pointerId)) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (drag.pinch && pointers.size === 2) {
      tweenId++;
      const [a, b] = [...pointers.values()];
      const k = Math.min(3, Math.max(0.12, drag.k * Math.hypot(a.x - b.x, a.y - b.y) / drag.pinch));
      cam.x = drag.mx - (drag.mx - drag.cx) * (k / drag.k); cam.y = drag.my - (drag.my - drag.cy) * (k / drag.k); cam.k = k; applyCam(); return;
    }
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!dragged && Math.hypot(dx, dy) > 4) { dragged = true; tweenId++; cv.classList.add("dragging"); cv.setPointerCapture(e.pointerId); }
    if (dragged) { cam.x = drag.cx + dx; cam.y = drag.cy + dy; applyCam(); }
  });
  const up = e => { pointers.delete(e.pointerId); if (!pointers.size) { drag = null; cv.classList.remove("dragging"); } };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  const zoomAt = (mx, my, k) => { k = Math.min(3, Math.max(0.12, k)); cam.x = mx - (mx - cam.x) * (k / cam.k); cam.y = my - (my - cam.y) * (k / cam.k); cam.k = k; applyCam(); };
  cv.addEventListener("wheel", e => {
    e.preventDefault(); tweenId++;
    const pinch = e.ctrlKey || e.metaKey, mouse = e.deltaMode !== 0 || (Math.abs(e.deltaY) >= 50 && e.deltaX === 0 && Number.isInteger(e.deltaY));
    if (pinch || mouse) zoomAt(e.clientX, e.clientY, cam.k * Math.exp(-e.deltaY * (pinch ? 0.01 : 0.0018)));
    else { cam.x -= e.deltaX; cam.y -= e.deltaY; applyCam(); }
  }, { passive: false });
  svg.addEventListener("click", e => {
    if (dragged) { dragged = false; return; }
    const dq = e.target.closest("[data-dec]"); if (dq) { openDecision(dq.getAttribute("data-dec")); return; }
    if (e.target.closest("[data-edges]")) { setEdges(true); return; }
    const n = e.target.closest("[data-id]");
    if (n) select(n.getAttribute("data-id")); else if (!state.flow) clear();
  });
  svg.addEventListener("keydown", e => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const t = e.target.closest("[data-edges]") || e.target.closest("[data-id]"); if (!t) return;
    e.preventDefault(); e.stopPropagation();
    t.hasAttribute("data-edges") ? setEdges(true) : select(t.getAttribute("data-id"));
  });

  function redo() { layout(); render(); drawMini(); syncEdges(); }
  async function setEdges(on, keep) {
    if (state.edges === on) return;
    const anchor = state.sel || state.flow?.steps[Math.max(0, player.step)];
    state.edges = on; redo();
    if (!keep && anchor) follow(anchor, true);
  }
  const reveal = async ids => { if (ids.some(edgeHidden)) await setEdges(true, true); };

  // painting
  const worst = id => nodeDecs(id).map(dStatus).sort((a, b) => RANK[a] - RANK[b])[0];
  function paintDq() {
    for (const q of svg.querySelectorAll(".dq")) {
      const ds = nodeDecs(q.dataset.for), w = worst(q.dataset.for), open = ds.filter(d => dStatus(d) === "open").length;
      q.setAttribute("class", `dq q-${w}`); q.style.display = w === "default" ? "none" : "";
      q.querySelector("text").textContent = w === "open" ? (open > 1 ? `?${open}` : "?") : w === "agreed" ? "✓" : "•";
      q.dataset.dec = (ds.find(d => dStatus(d) === "open") || ds[0]).id;
    }
  }
  function paintPhases() {
    for (const { ph, sub } of phaseEls) {
      const n = new Set(ph.ids.flatMap(id => [id, ...M.states.filter(s => rep(s.id) === id).map(s => s.id)]).filter(id => S.get(id) && !kids.has(id))).size;
      const open = new Set(ph.ids.flatMap(nodeDecs).filter(d => dStatus(d) === "open")).size;
      sub.innerHTML = `${n} states${open ? ` · <tspan class="open">${open} open</tspan>` : ""}`;
    }
  }
  paint = function () {
    svg.classList.toggle("v-mode", state.color === "built");
    for (const g of nodeEls.values()) { g.classList.remove("sel", "hl", "now"); g.querySelector(".badge")?.remove(); }
    for (const { path, lbl, e } of edgeEls.values()) { path.classList.remove("hot", "drawing"); path.setAttribute("marker-end", e.spine ? "url(#arr-spine)" : "url(#arr)"); lbl?.classList.remove("hot", "lab"); }
    layers.xr.textContent = "";
    const hotEdge = (a, b, label) => {
      const ra = rep(a), rb = rep(b); if (ra === rb) return true;
      let x = edgeEls.get(ra + ">" + rb);
      if (!x && L.pos.has(ra) && L.pos.has(rb)) {
        const e = { key: ra + ">" + rb, a: ra, b: rb, ts: [] }, gm = geom(e);
        const path = el("path", { d: gm.d, class: "ed by-system" }); layers.xr.append(path);
        x = { path, lbl: null, e };
      }
      if (x) { x.path.classList.add("hot"); x.path.setAttribute("marker-end", "url(#arr-hot)"); if (label) x.lbl?.classList.add("hot", "lab"); return true; }
      return false;
    };
    const hl = id => nodeEls.get(rep(id))?.classList.add("hl");
    let focusing = false;
    if (state.flow) {
      focusing = true;
      const f = state.flow, marks = new Map(), s = player.step;
      f.steps.forEach((id, i) => {
        hl(id); const r = rep(id); if (!marks.has(r)) marks.set(r, []); marks.get(r).push(i + 1);
        if (i) hotEdge(f.steps[i - 1], id, i === s);
      });
      for (const [id, ns] of marks) badge(id, ns.length > 2 ? `${ns[0]}·${ns[1]}·…` : ns.join("·"));
      if (s >= 0) nodeEls.get(rep(f.steps[s]))?.classList.add("now");
    } else if (state.decision) {
      focusing = true; (state.decision.state_ids || []).forEach(hl);
    }
    if (state.sel && !state.flow) {
      focusing = true;
      const r = rep(state.sel);
      nodeEls.get(r)?.classList.add("sel", "hl");
      for (const t of M.transitions) {
        if (rep(t.from) === r && rep(t.to) !== r) { hotEdge(t.from, t.to, true); hl(t.to); }
        if (rep(t.to) === r && rep(t.from) !== r) { hotEdge(t.from, t.to); hl(t.from); }
      }
    }
    svg.classList.toggle("focusing", focusing);
    paintDq(); paintPhases(); miniMarks(); renderCov();
  };
  function badge(id, text) {
    const g = nodeEls.get(id), p = L.pos.get(id); if (!g || !p || p.t === "head") return;
    const w = Math.max(18, measure(text, '600 10.5px "IBM Plex Mono"') + 10);
    const b = el("g", { class: "badge" });
    b.append(el("rect", { x: p.x - 6, y: p.y - 8, width: w, height: 16, rx: 8 }));
    b.append(el("text", { x: p.x - 6 + w / 2, y: p.y + 3.5, "text-anchor": "middle" }, text));
    g.append(b);
  }
  function renderCov() {
    const atoms = M.states.filter(s => !kids.has(s.id) && s.parent);
    let parts;
    if (state.color === "built") {
      const c = { ok: 0, bad: 0, away: 0 }; atoms.forEach(s => c[verdict(s.id)]++);
      parts = [[c.ok, "pass", "var(--good)"], [c.bad, "fail", "var(--bad)"], [c.away, "not reached", "var(--line-strong)"]];
    } else {
      const c = { exists: 0, proposed: 0, new: 0 }; atoms.forEach(s => c[s.status]++);
      parts = [[c.exists, STATUS.exists.toLowerCase(), "var(--fg-3)"], [c.proposed, STATUS.proposed.toLowerCase(), "var(--accent)"], [c.new, STATUS.new.toLowerCase(), "var(--new)"]];
    }
    const total = parts.reduce((n, p) => n + p[0], 0), kc = $("#kcov");
    if (kc) kc.innerHTML = `<span class="bar">${parts.map(p => `<i style="width:${p[0] / total * 100}%;background:${p[2]}"></i>`).join("")}</span><span>${parts.map(p => `${p[0]} ${p[1]}`).join(" · ")}</span>`;
    $("#color").title = parts.map(p => `${p[0]} ${p[1]}`).join(", ");
  }
  function renderProg() {
    const n = LEADS.filter(d => dStatus(d) !== "open").length;
    $("#prog").textContent = `${n}/${LEADS.length}`;
    $("#reviewb").title = `${n} of ${LEADS.length} decisions that need your call are answered`;
  }

  // scaled mock screens
  const cropRO = new ResizeObserver(es => es.forEach(e => {
    const c = e.target, [x, y, w, h] = c.dataset.crop.split(",").map(Number), cw = c.clientWidth, ch = c.clientHeight, k = Math.min(cw / w, ch / h);
    c.firstElementChild.style.transform = `scale(${k}) translate(${(cw - w * k) / 2 / k - x}px,${(ch - h * k) / 2 / k - y}px)`;
  }));
  const crop = (html, box = [0, 0, 640, 400], fixed) => `<div class="crop" style="aspect-ratio:${fixed || `${box[2]}/${box[3]}`}" data-crop="${box.join(",")}"><div class="cin">${html}</div></div>`;
  const observeCrops = root => root.querySelectorAll(".crop").forEach(c => cropRO.observe(c));

  // stage
  const stageEl = $("#stage-tpl").content.firstElementChild.cloneNode(true);
  const fit = stageEl.querySelector(".fit"), ptr = stageEl.querySelector(".ptr"), ripple = stageEl.querySelector(".ripple"), capEl = stageEl.querySelector(".cap"), srcEl = stageEl.querySelector(".src");
  new ResizeObserver(() => { fit.style.transform = `scale(${stageEl.clientWidth / 640})`; }).observe(stageEl);
  let shown = null;
  const stage = {
    set(id) {
      const built = state.color === "built", key = (built ? "b:" : "s:") + id;
      const seen = DEMO.seen.has(id), s = S.get(id);
      if (shown !== key) {
        const old = [...fit.querySelectorAll(".shot")];
        const n = document.createElement("div"); n.className = "shot"; n.style.opacity = "0";
        n.innerHTML = !built ? Screens.html(id) : seen ? Screens.built(id) : `<div class="scr void"></div>`;
        fit.append(n); requestAnimationFrame(() => { n.style.opacity = "1"; });
        setTimeout(() => old.forEach(o => o.remove()), 380);
        shown = key;
      }
      const v = verdict(id), drift = built && seen && DEMO.drift[id];
      stageEl.dataset.v = built ? (v === "bad" ? "bad" : drift ? "drift" : seen ? "ok" : "none") : "spec";
      const at = DEMO.at.get(id);
      srcEl.innerHTML = built ? (seen ? `<b>Built</b> ${esc(at.run)} · ${fmt(at.t)} <em>demo</em>` : `<b>Built</b> no frame`) : `<b>Spec</b> proposed screen`;
      capEl.innerHTML = built && !seen ? `<div class="msg"><b>${s.status === "exists" ? "No run reaches this state yet." : "Not built yet."}</b>${flowsThrough(id).length ? `<button class="btn small" data-flow="${flowsThrough(id)[0].id}" data-from="${flowsThrough(id)[0].steps.indexOf(id)}">Play a flow that reaches it</button>` : ""}</div>` : "";
      capEl.querySelectorAll("[data-flow]").forEach(b => b.addEventListener("click", () => openFlow(b.dataset.flow, +b.dataset.from)));
    },
    target(text) {
      const shot = fit.lastElementChild; if (!shot) return null;
      const t = (text || "").toLowerCase();
      let best = null, len = 0;
      for (const c of shot.querySelectorAll("[data-b]")) { const b = c.getAttribute("data-b").toLowerCase().replace(/[▾›|]/g, "").trim(); if (b.length > 2 && t.includes(b) && b.length > len) { best = c; len = b.length; } }
      if (!best) best = shot.querySelector(".b.p, .wb.p, .menu .on, .mrow.on");
      if (!best) return null;
      const r = best.getBoundingClientRect(), f = fit.getBoundingClientRect(), k = stageEl.clientWidth / 640 || 1;
      return { x: (r.left - f.left + r.width / 2) / k, y: (r.top - f.top + r.height / 2) / k };
    },
    pointer(x, y, show) { ptr.style.opacity = show ? "1" : "0"; ptr.style.transform = `translate(${x}px,${y}px)`; },
    click(x, y) { ripple.style.left = x + "px"; ripple.style.top = y + "px"; ripple.classList.remove("go"); void ripple.offsetWidth; ripple.classList.add("go"); },
  };
  srcEl.addEventListener("click", () => setColor(state.color === "built" ? "spec" : "built"));
  stageEl.querySelector(".big").addEventListener("click", () => {
    const o = document.createElement("div"); o.className = "overlay"; o.setAttribute("role", "dialog"); o.setAttribute("aria-label", "Screen, large");
    const home = stageEl.parentElement, next = stageEl.nextSibling;
    o.append(stageEl); document.body.append(o);
    const close = () => { home.insertBefore(stageEl, next); o.remove(); document.removeEventListener("keydown", k, true); };
    const k = e => { if (e.key === "Escape") { e.stopPropagation(); close(); } };
    o.addEventListener("click", e => { if (e.target === o) close(); });
    document.addEventListener("keydown", k, true);
  });

  // player
  const STEP = 2.8;
  const player = { t: 0, playing: false, speed: 1, step: -1, clicked: -1, from: { x: 320, y: 300 }, drawn: null };
  const transitionBetween = (a, b) => M.transitions.find(t => t.from === a && t.to === b)
    || M.transitions.find(t => rep(t.from) === rep(a) && rep(t.to) === rep(b))
    || M.transitions.find(t => (t.from === a || ancestors(a).includes(t.from)) && (t.to === b || ancestors(b).includes(t.to)));
  const total = () => state.flow ? state.flow.steps.length * STEP : 0;
  const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  function onStep(i, fromSeek) {
    const f = state.flow; player.step = i; player.clicked = -1;
    paint();
    follow(f.steps[i]);
    if (i && !fromSeek) {
      const x = edgeEls.get(rep(f.steps[i - 1]) + ">" + rep(f.steps[i]));
      if (x) { x.path.style.setProperty("--len", x.path.getTotalLength()); x.path.classList.add("drawing"); }
    }
    renderRight();
    document.querySelectorAll("#lbody .row[data-step]").forEach(r => r.classList.toggle("cur", +r.dataset.step === i));
    const cur = document.querySelector(`#lbody .row[data-step="${i}"]`), lb = $("#lbody");
    if (cur && lb.scrollHeight > lb.clientHeight) lb.scrollTo({ top: cur.offsetTop - lb.clientHeight / 2 + cur.offsetHeight / 2, behavior: fromSeek ? "auto" : "smooth" });
  }
  let lastT = performance.now();
  function tick(now) {
    const dt = Math.min(0.1, (now - lastT) / 1000); lastT = now;
    if (state.flow) {
      if (player.playing) { player.t = Math.min(total() - 0.001, player.t + dt * player.speed); if (player.t >= total() - 0.002) player.playing = false; }
      const i = Math.floor(player.t / STEP);
      if (i !== player.step) onStep(i, !player.playing);
      const f = state.flow, frac = (player.t % STEP) / STEP;
      const next = i + 1 < f.steps.length ? transitionBetween(f.steps[i], f.steps[i + 1]) : null;
      if (next && next.by === "user" && stageEl.isConnected) {
        const tgt = stage.target(next.event);
        if (tgt) {
          const a = Math.min(1, Math.max(0, (frac - 0.42) / 0.36)), e = a < .5 ? 2 * a * a : 1 - Math.pow(-2 * a + 2, 2) / 2;
          stage.pointer(player.from.x + (tgt.x - player.from.x) * e, player.from.y + (tgt.y - player.from.y) * e, frac > 0.3);
          if (frac > 0.8 && player.clicked !== i && player.playing) { player.clicked = i; stage.click(tgt.x, tgt.y); }
          if (frac > 0.96) player.from = tgt;
        } else stage.pointer(0, 0, false);
      } else stage.pointer(player.from.x, player.from.y, false);
      if (player.drawn !== player.playing) {
        player.drawn = player.playing;
        $("#play").innerHTML = icon(player.playing ? "pause" : "play"); $("#play").setAttribute("aria-label", player.playing ? "Pause" : "Play");
      }
      $("#ptime").textContent = `${fmt(player.t)} / ${fmt(total())}`;
      const pc = player.t / total() * 100; $("#pfill").style.width = pc + "%"; $("#pknob").style.left = pc + "%";
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  const seekStep = i => { player.t = i * STEP + 0.01; player.step = -1; };
  $("#play").addEventListener("click", () => togglePlay());
  $("#prev").addEventListener("click", () => state.flow && seekStep(Math.max(0, player.step - 1)));
  $("#next").addEventListener("click", () => state.flow && seekStep(Math.min(state.flow.steps.length - 1, player.step + 1)));
  $("#speed").addEventListener("click", e => { player.speed = player.speed === 1 ? 2 : player.speed === 2 ? 0.5 : 1; e.currentTarget.textContent = player.speed + "×"; });
  const sc = $("#scrub");
  const seekAt = x => { if (!state.flow) return; const r = sc.getBoundingClientRect(); player.t = Math.max(0, Math.min(total() - 0.01, (x - r.left) / r.width * total())); player.step = -1; };
  sc.addEventListener("pointerdown", e => { seekAt(e.clientX); sc.setPointerCapture(e.pointerId); const mv = ev => seekAt(ev.clientX); sc.addEventListener("pointermove", mv); sc.addEventListener("pointerup", () => sc.removeEventListener("pointermove", mv), { once: true }); });
  const paintTicks = () => { if (state.flow) $("#ticks").innerHTML = state.flow.steps.map((id, i) => `<span class="tk${state.color === "built" && id === DEMO.bad ? " bad" : ""}" style="left:${i / state.flow.steps.length * 100}%"></span>`).join(""); };

  // shared bits of panel markup
  const kindTag = (k, short) => `<span class="kind k-${k}" title="${esc(KINDS[k].hint)}">${icon(k)}${short ? "" : esc(KINDS[k].label)}</span>`;
  const stDot = st => `<span class="sdot st-${st}" title="${ST[st]}"></span>`;
  const chipFor = id => {
    if (state.color === "built") { const v = verdict(id); return `<span class="chip ${v === "away" ? "" : v}">${v === "ok" ? (DEMO.drift[id] ? "Differs" : "Pass") : v === "bad" ? "Fail" : "No frame"}</span>`; }
    const s = S.get(id); return `<span class="chip ${s.status}">${STATUS[s.status]}</span>`;
  };
  const decRow = d => `<button class="drow${state.decision === d ? " on" : ""}" data-dec="${d.id}">${kindTag(DX.get(d.id).kind, true)}<span class="q">${esc(d.question)}</span>${stDot(dStatus(d))}</button>`;
  const bind = (root, sel, fn) => root.querySelectorAll(sel).forEach(b => b.addEventListener("click", e => fn(b, e)));

  // left panel: flows and decisions, or the steps of one flow
  const lhead = $("#lhead"), lbody = $("#lbody");
  function renderLeft() {
    const f = state.flow;
    if (f) {
      lhead.innerHTML = `<button class="btn small icon ghost" id="lback" aria-label="All flows">${icon("prev")}</button><span class="grow"><h2>${esc(f.title)}</h2></span><button class="btn small icon ghost" id="lhide" aria-label="Hide panel">${icon("hide")}</button>`;
      lbody.innerHTML = `<div class="sec"><p>${esc(f.why)}</p></div><div class="rows" style="padding-block:6px">${f.steps.map((id, i) => {
        const t = i ? transitionBetween(f.steps[i - 1], id) : null;
        return `<button class="row" data-step="${i}"><span class="t">${fmt(i * STEP)}</span><span class="n"><b>${esc(S.get(id).label)}</b><small>${t ? esc(t.event) : "start"}</small></span>${chipFor(id)}</button>`;
      }).join("")}</div>`;
      $("#lback").addEventListener("click", closeFlow);
      bind(lbody, ".row[data-step]", r => seekStep(+r.dataset.step));
    } else {
      const open = LEADS.filter(d => dStatus(d) === "open").length;
      lhead.innerHTML = `<span class="seg"><button data-lt="flows" aria-pressed="${ui.leftTab === "flows"}">Flows</button><button data-lt="decisions" aria-pressed="${ui.leftTab === "decisions"}">Decisions${open ? ` <span class="cnt">${open}</span>` : ""}</button>${M.work ? `<button data-lt="build" aria-pressed="${ui.leftTab === "build"}">Build</button>` : ""}</span><span class="grow"></span><button class="btn small icon ghost" id="lhide" aria-label="Hide panel">${icon("hide")}</button>`;
      bind(lhead, "[data-lt]", b => { ui.leftTab = b.dataset.lt; renderLeft(); });
      if (ui.leftTab === "flows") {
        lbody.innerHTML = `<div class="list">${M.flows.map(f => `<button class="item" data-flow="${f.id}"><b>${esc(f.title)}</b><span class="d">${fmt(f.steps.length * STEP)}</span><small>${esc(f.why)}</small></button>`).join("")}</div>`;
        bind(lbody, "[data-flow]", b => openFlow(b.dataset.flow));
      } else if (ui.leftTab === "build") {
        lbody.innerHTML = renderBuild();
        bind(lbody, "[data-dec]", b => openDecision(b.dataset.dec));
      } else {
        const ds = M.decisions.filter(d => ui.kind === "all" || DX.get(d.id).kind === ui.kind);
        const lead = ds.filter(d => DX.get(d.id).lead), rest = ds.filter(d => !DX.get(d.id).lead && !DX.get(d.id).eng), eng = ds.filter(d => !DX.get(d.id).lead && DX.get(d.id).eng);
        const used = new Set(M.decisions.map(d => DX.get(d.id).kind));
        lbody.innerHTML = `<div class="kinds" role="group" aria-label="Filter by type"><button data-k="all" aria-pressed="${ui.kind === "all"}">All</button>${Object.keys(KINDS).filter(k => used.has(k)).map(k => `<button data-k="${k}" aria-pressed="${ui.kind === k}" title="${esc(KINDS[k].label)}">${icon(k)}<span>${esc(KINDS[k].short)}</span></button>`).join("")}</div>
          ${lead.length ? `<div class="grp"><h3>${icon("flag")}Needs your call</h3>${lead.map(decRow).join("")}</div>` : ""}
          ${rest.length ? `<div class="grp"><h3>Recommended: goes ahead unless you change it</h3>${rest.map(decRow).join("")}</div>` : ""}
          ${eng.length ? `<div class="grp"><h3>Engineering: goes ahead unless you change it</h3>${eng.map(decRow).join("")}</div>` : ""}`;
        bind(lbody, "[data-k]", b => { ui.kind = b.dataset.k; renderLeft(); });
        bind(lbody, "[data-dec]", b => openDecision(b.dataset.dec));
      }
    }
    $("#lhide").addEventListener("click", () => { ui.left = false; panels(); });
  }
  $("#openleft").addEventListener("click", () => { ui.left = true; panels(); });

  // right panel
  const rbody = $("#rbody"), rtitle = $("#rtitle");
  function renderRight() {
    panels();
    if (!rightOpen()) return;
    if (rbody.contains(document.activeElement) && document.activeElement.matches("textarea")) return;
    if (state.flow) renderState(state.flow.steps[Math.max(0, player.step)]);
    else if (state.review) renderReview();
    else if (state.decision) renderDecision(state.decision);
    else renderState(state.sel);
    observeCrops(rbody);
  }
  const draftOf = FB.draftOf;
  const SAVED = { shared: "Saved on this page for the team and the agent", inbox: "Saved in the review inbox", local: "Saved in this browser only" };
  const noteBox = (key, placeholder) => {
    return `<div class="notebox" data-key="${key}"><textarea rows="2" placeholder="${esc(placeholder)}">${esc(draftOf(key))}</textarea><div class="arow"><span class="saved">${SAVED[FB.mode()]}</span><button class="btn small" data-save>Save note</button></div></div>`;
  };
  const bindNotes = root => root.querySelectorAll(".notebox").forEach(n => {
    const ta = n.querySelector("textarea"), key = n.dataset.key, save = () => { ta.blur(); FB.draft(key, null); if ((FB.get(key)?.note || "") !== ta.value.trim()) { FB.set(key, { note: ta.value.trim() }); toast("Note saved."); } };
    ta.addEventListener("input", () => FB.draft(key, ta.value));
    n.querySelector("[data-save]").addEventListener("click", save);
    ta.addEventListener("keydown", e => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) save(); if (e.key === "Escape") ta.blur(); });
  });

  function renderState(id) {
    const f = state.flow, s = S.get(id), v = verdict(id), host = hostOf(id), hs = S.get(host), views = viewsOf.get(host) || [];
    const via = f && player.step > 0 ? transitionBetween(f.steps[player.step - 1], id) : null;
    rtitle.innerHTML = f ? `<span class="pt">Step ${Math.max(0, player.step) + 1} of ${f.steps.length}</span>`
      : `<span class="crumbs">${ancestors(host).map(a => `<button data-go="${a}">${esc(S.get(a).label)}</button>`).join(`<span>›</span>`) || "State"}</span>`;
    rbody.textContent = "";
    rbody.append(stageEl);
    stage.set(id);
    if (!f) stage.pointer(0, 0, false);
    const outs = [...new Map(M.transitions.filter(t => t.from === id && t.to !== id).map(t => [t.to + t.event, t])).values()];
    const ins = M.transitions.filter(t => t.to === id);
    const ds = [...new Set([host, ...views].flatMap(x => decisionsFor.get(x) || []))], fs = flowsThrough(id), fb = FB.get("s-" + id);
    const tab = x => `<button role="tab" aria-selected="${x === id}" data-go="${x}"><small>${esc(surfaces(S.get(x))[0] || "")}</small>${esc(x === host ? "Main" : S.get(x).label)}</button>`;
    const built = state.color === "built";
    const nextRow = t => `<button class="nx" data-go="${t.to}">${icon(t.by === "user" ? "user" : t.by === "time" ? "time" : "system", "by")}<span class="ev">${esc(t.event)}${t.guard ? ` <em>if ${esc(t.guard)}</em>` : ""}</span><span class="to">${icon("arrow")}${esc(S.get(t.to).label)}</span></button>`;
    const SHOW = 4;
    rbody.insertAdjacentHTML("beforeend", `
      ${views.length ? `<div class="views" role="tablist" aria-label="Screens of this state">${[host, ...views].map(tab).join("")}</div>` : ""}
      <div class="sec hd"><div class="tl"><h2>${esc(hs.label)}${host !== id ? `<small>${esc(s.label)}</small>` : ""}</h2>${chipFor(id)}<span class="grow"></span>
        ${!f && fs.length ? `<button class="btn small icon ghost" data-flow="${fs[0].id}" data-from="${fs[0].steps.indexOf(id)}" title="Play “${esc(fs[0].title)}” from here" aria-label="Play a flow from here">${icon("play")}</button>` : ""}
        <button class="btn small icon ghost${fb?.note ? " has" : ""}" id="cmt" title="Comment on this state" aria-label="Comment on this state" aria-pressed="${!!fb?.note}">${icon("comment")}</button></div>
        ${via ? `<div class="via">${icon(via.by === "user" ? "user" : via.by === "time" ? "time" : "system")}${esc(via.event)}</div>` : ""}
        ${built && v === "bad" ? `<div class="flag bad"><b>Failed check:</b> ${esc(DEMO.check)}. ${esc(DEMO.got)}</div>` : ""}
        ${built && v === "ok" && DEMO.drift[id] ? `<div class="flag drift"><b>Differs from the spec:</b> ${esc(DEMO.drift[id])}</div>` : ""}
        <div id="cbox" ${fb?.note ? "" : "hidden"}>${noteBox("s-" + id, "What should change in this state?")}</div>
      </div>
      ${!f && outs.length ? `<div class="sec nxs"><h3>What can happen</h3>${outs.map((t, i) => i < SHOW || ui.more ? nextRow(t) : "").join("")}${outs.length > SHOW && !ui.more ? `<button class="more-b" id="moreb">${outs.length - SHOW} more</button>` : ""}</div>` : ""}
      ${ds.length ? `<div class="sec"><h3>Decisions</h3><div class="drows">${ds.map(decRow).join("")}</div></div>` : ""}
      <details class="sec more"><summary>Details</summary>
        <p>${esc(s.sees)}</p>
        ${surfaces(s).length ? `<div class="chips">${surfaces(s).map(x => `<span class="chip plain">${x}</span>`).join("")}</div>` : ""}
        ${kids.has(id) ? `<h3>Inside</h3><div class="chips">${kids.get(id).map(k => `<button class="btn small" data-go="${k}">${esc(S.get(k).label)}</button>`).join("")}</div>` : ""}
        ${!f && ins.length ? `<h3>Comes from</h3><div class="ins">${ins.map(t => `<button class="nx" data-go="${t.from}">${icon(t.by === "user" ? "user" : t.by === "time" ? "time" : "system", "by")}<span class="ev">${esc(t.event)}</span><span class="to">${esc(S.get(t.from).label)}</span></button>`).join("")}</div>` : ""}
        ${!f && fs.length ? `<h3>Flows through it</h3><div class="ins">${fs.map(x => `<button class="nx" data-flow="${x.id}" data-from="${x.steps.indexOf(id)}">${icon("play", "by")}<span class="ev">${esc(x.title)}</span><span class="to">step ${x.steps.indexOf(id) + 1}</span></button>`).join("")}</div>` : ""}
        ${s.notes ? `<h3>Notes</h3><div class="note">${esc(s.notes)}</div>` : ""}
        ${s.evidence ? `<h3>In the code</h3><div class="note mono">${esc(s.evidence)}</div>` : ""}
      </details>`);
    rbody.scrollTop = 0;
    bind(rbody, "[data-go]", b => select(b.dataset.go));
    bind(rtitle, "[data-go]", b => select(b.dataset.go));
    bind(rbody, "[data-flow]", b => openFlow(b.dataset.flow, +b.dataset.from));
    bind(rbody, "[data-dec]", b => openDecision(b.dataset.dec));
    $("#moreb")?.addEventListener("click", () => { ui.more = true; renderRight(); });
    $("#cmt").addEventListener("click", () => { const c = $("#cbox"); c.hidden = !c.hidden; if (!c.hidden) c.querySelector("textarea").focus(); });
    bindNotes(rbody);
  }

  function diagramSvg(dg, all) {
    const names = [...new Set((all || [{ diagram: dg }]).flatMap(o => o.diagram ? [...o.diagram.boxes, ...o.diagram.arrows.flatMap(a => [a[0], a[1]])] : []))];
    const cols = Math.min(3, names.length), rows = Math.ceil(names.length / cols), W = 420, H = 200, bw = 112, bh = 34;
    const at = new Map(names.map((n, i) => { const r = Math.floor(i / cols), c = i % cols, inRow = Math.min(cols, names.length - r * cols);
      return [n, { x: (W / inRow) * (c + 0.5), y: (H / rows) * (r + 0.5) }]; }));
    const has = new Set([...dg.boxes, ...dg.arrows.flatMap(a => [a[0], a[1]])]);
    const edge = (a, b) => { const dx = b.x - a.x, dy = b.y - a.y, t = Math.min(bw / 2 / Math.abs(dx || 1e-6), bh / 2 / Math.abs(dy || 1e-6), 1);
      return [a.x + dx * t, a.y + dy * t]; };
    const arrows = dg.arrows.map(([f, t, l]) => { const a = at.get(f), b = at.get(t); if (!a || !b) return "";
      const [x1, y1] = edge(a, b), [x2, y2] = edge(b, a);
      return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" class="dg-l" marker-end="url(#dg-a)"/>${l ? `<text x="${(x1 + x2) / 2}" y="${(y1 + y2) / 2 - 4}" class="dg-t" text-anchor="middle">${esc(l)}</text>` : ""}`; }).join("");
    const boxes = names.filter(n => has.has(n)).map(n => { const p = at.get(n);
      return `<rect x="${p.x - bw / 2}" y="${p.y - bh / 2}" width="${bw}" height="${bh}" rx="6" class="dg-b"/><text x="${p.x}" y="${p.y + 4}" text-anchor="middle" class="dg-n">${esc(n.length > 18 ? n.slice(0, 17) + "…" : n)}</text>`; }).join("");
    return `<span class="dg"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(dg.boxes.join(", "))}"><defs><marker id="dg-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="dg-h"/></marker></defs>${arrows}${boxes}</svg></span>`;
  }
  function renderBuild() {
    const pkg = w => `<div class="wp"><div class="wh"><b>${esc(w.title)}</b><span class="chip plain">${esc(w.size || "")}</span></div>
      ${w.depends?.length ? `<small>After: ${w.depends.map(id => esc(M.work.find(x => x.id === id)?.title || id)).join(", ")}</small>` : `<small>Starts first</small>`}
      <details><summary>Contract</summary><pre>${esc(w.interface || "")}</pre>${w.owns?.length ? `<p><em>Owns</em> ${w.owns.map(esc).join(", ")}</p>` : ""}${w.tests ? `<p><em>Proof</em> ${esc(w.tests)}</p>` : ""}</details></div>`;
    const actor = a => `<div class="wp"><div class="wh"><b>${esc(a.label)}</b></div><small>${esc((a.states || []).join(" → "))}</small>${a.owner ? `<small>${esc(a.owner)}</small>` : ""}</div>`;
    const table = t => `<div class="wp"><div class="wh"><b>${esc(t.table)}</b><span class="chip plain">${esc(t.change || "")}</span></div><small>${esc(t.where || "")}</small>
      <small>${(t.columns || []).map(c => `${esc(c.name)} ${esc(c.type || "")}${c.change && c.change !== t.change ? ` (${esc(c.change)})` : ""}`).join(" · ")}</small>${t.risk ? `<small><em>Risk</em> ${esc(t.risk)}</small>` : ""}</div>`;
    return `<div class="build">
      <div class="grp"><h3>Work packages, in build order</h3>${M.work.map(pkg).join("")}</div>
      ${M.system?.length ? `<div class="grp"><h3>Backend parts</h3>${M.system.map(actor).join("")}</div>` : ""}
      ${M.data?.length ? `<div class="grp"><h3>Data it keeps</h3>${M.data.map(table).join("")}</div>` : ""}</div>`;
  }

  function renderDecision(d) {
    const x = DX.get(d.id), f = FB.get(d.id) || {}, st = dStatus(d), grp = groupOf(d), i = grp.indexOf(d), N = grp.length;
    rtitle.innerHTML = `<span class="dnav">${kindTag(x.kind)}<span class="grow"></span><button class="btn small icon ghost" data-step-d="-1" aria-label="Previous decision">${icon("prev")}</button><span class="pt">${i + 1} of ${N} ${x.lead ? "calls" : "recommended"}</span><button class="btn small icon ghost" data-step-d="1" aria-label="Next decision">${icon("next")}</button></span>`;
    const opt = (o, j) => {
      const info = x.opts[j] || {}, rec = j === x.pick, mine = f.choice === j;
      return `<button class="opt${rec ? " rec" : ""}${mine ? " mine" : ""}" data-opt="${j}" aria-pressed="${mine}">
        ${info.shot ? crop(info.shot.html, info.shot.crop, "21/10") : info.diagram ? diagramSvg(info.diagram, x.opts) : `<span class="noshot">No screen change</span>`}
        <span class="ob"><span class="on"><b>${esc(o)}</b></span>
        ${rec ? `<span class="tag rec">Recommended</span>` : ""}
        ${info.sees ? `<span class="os">${esc(info.sees)}</span>` : ""}
        ${info.cost ? `<span class="oc"><em>Cost</em> ${esc(info.cost)}</span>` : ""}
        ${info.fails ? `<span class="oc"><em>If it breaks</em> ${esc(info.fails)}</span>` : ""}
        ${info.reversible != null ? `<span class="oc"><em>Undo later</em> ${info.reversible ? "Easy" : "Hard"}</span>` : ""}
        ${info.blocks ? `<span class="oc"><em>Rules out</em> ${esc(info.blocks)}</span>` : ""}</span>
        <span class="mark">${icon("check")}</span></button>`;
    };
    const verdictLine = { open: "Not answered yet.", default: "Goes with the recommendation unless you pick another option.", agreed: "You agreed with the recommendation.", changed: `You picked “${esc(x.options[f.choice] || "")}”.`, comment: "You left a note and no pick." }[st];
    rbody.innerHTML = `
      <div class="sec dh">${x.lead ? `<span class="lead">${icon("flag")}Needs your call</span>` : ""}<h2>${esc(d.question)}</h2>${x.ctx ? `<p>${esc(x.ctx)}</p>` : ""}</div>
      <div class="sec"><h3>Options${x.cap ? ` <span class="cap">${esc(x.cap)}</span>` : ""}</h3><div class="opts n${x.options.length}">${x.options.map(opt).join("")}</div>
        <div class="why"><b>Why it is recommended.</b> ${esc(d.why)}</div></div>
      <div class="sec answer"><div class="arow">${stDot(st)}<span class="grow">${verdictLine}</span>
        ${st !== "agreed" ? `<button class="btn" id="agree">${icon("check")}Agree</button>` : ""}${f.choice != null ? `<button class="btn ghost" id="unpick">Clear pick</button>` : ""}</div>
        ${noteBox(d.id, "A note for the agent: what to change, or what is missing")}
        ${x.lead ? `<button class="btn primary" id="nextopen">${LEADS.some(o => o !== d && dStatus(o) === "open") ? "Next call" : "Done: review"}${icon("next")}</button>` : ""}</div>
      ${(d.state_ids || []).length ? `<div class="sec"><h3>Changes these states</h3><div class="thumbs">${d.state_ids.map(id => `<button class="thumb" data-go="${id}">${crop(Screens.html(id))}<span>${esc(S.get(id).label)}</span></button>`).join("")}</div></div>` : ""}`;
    rbody.scrollTop = 0;
    bind(rbody, "[data-opt]", b => { const j = +b.dataset.opt; FB.set(d.id, { choice: f.choice === j ? null : j }); });
    $("#agree")?.addEventListener("click", () => FB.set(d.id, { choice: x.pick }));
    $("#unpick")?.addEventListener("click", () => FB.set(d.id, { choice: null }));
    $("#nextopen")?.addEventListener("click", nextOpen);
    bind(rbody, "[data-go]", b => select(b.dataset.go));
    bind(rtitle, "[data-step-d]", b => openDecision(grp[(i + +b.dataset.stepD + N) % N].id));
    bindNotes(rbody);
  }
  const nextOpen = () => {
    const i = state.decision ? LEADS.indexOf(state.decision) : -1;
    const n = [...LEADS.slice(i + 1), ...LEADS.slice(0, i + 1)].find(d => d !== state.decision && dStatus(d) === "open");
    if (n) openDecision(n.id); else { toast("Every call is answered. The rest go with the recommendations."); openReview(); }
  };

  function summary() {
    const lines = [`Statechart review: ${document.querySelector(".brand h1").textContent}`];
    const plan = FB.get("review");
    if (plan?.verdict) lines.push(`Plan: ${plan.verdict === "approve" ? "Approved" : "Needs work"}${plan.note ? `. ${plan.note}` : ""}`);
    lines.push("", "Decisions:");
    for (const d of M.decisions) {
      const x = DX.get(d.id), f = FB.get(d.id) || {}, st = dStatus(d);
      const what = st === "agreed" ? `agreed: ${x.options[x.pick]}` : st === "changed" ? `changed to: ${x.options[f.choice]} (recommended: ${x.options[x.pick]})` : st === "comment" ? "note only" : st === "default" ? `recommended by default: ${x.options[x.pick]}` : "open";
      lines.push(`- ${d.id} ${d.question} ${what}${f.note ? `. Note: ${f.note}` : ""}`);
    }
    const sc = FB.entries().filter(([k, v]) => k.startsWith("s-") && v.note);
    if (sc.length) { lines.push("", "State comments:"); sc.forEach(([k, v]) => lines.push(`- ${k.slice(2)} (${S.get(k.slice(2))?.label || ""}): ${v.note}`)); }
    return lines.join("\n");
  }
  function renderReview() {
    rtitle.innerHTML = `<span class="pt">Review</span>`;
    const c = { open: 0, agreed: 0, changed: 0, comment: 0 }; LEADS.forEach(d => c[dStatus(d)]++);
    const recChanged = RECS.filter(d => dStatus(d) !== "default").length;
    const leadOpen = M.decisions.filter(d => DX.get(d.id).lead && dStatus(d) === "open").length;
    const plan = FB.get("review") || {}, N = LEADS.length;
    const sc = FB.entries().filter(([k, v]) => k.startsWith("s-") && v.note && S.has(k.slice(2)));
    const answered = M.decisions.filter(d => !["open", "default"].includes(dStatus(d)));
    rbody.innerHTML = `
      <div class="sec"><h2>${N - c.open} of ${N} calls answered</h2>
        <span class="bar wide">${["agreed", "changed", "comment", "open"].map(k => `<i class="st-${k}" style="width:${c[k] / N * 100}%"></i>`).join("")}</span>
        <div class="legend">${["agreed", "changed", "comment", "open"].map(k => `<span>${stDot(k)}${c[k]} ${ST[k].toLowerCase()}</span>`).join("")}</div>
        <p class="muted">The other ${RECS.length} decisions go with the recommendation${recChanged ? `; you changed or noted ${recChanged}` : ""}.</p>
        <div class="arow">${c.open ? `<button class="btn primary" id="go-open">Answer the open calls</button>` : ""}<button class="btn" id="copy">${icon("copy")}Copy as text</button></div></div>
      <div class="sec"><h3>The whole plan</h3>${STORE === "inbox" ? `<p class="muted">Decide with the inbox buttons. A note that you typed here goes with the decision.</p>` : `<div class="arow"><button class="btn${plan.verdict === "approve" ? " on-good" : ""}" data-verdict="approve" aria-pressed="${plan.verdict === "approve"}">${icon("check")}Approve</button><button class="btn${plan.verdict === "work" ? " on-bad" : ""}" data-verdict="work" aria-pressed="${plan.verdict === "work"}">Needs work</button></div>`}${noteBox("review", "What should change in the plan as a whole?")}</div>
      ${answered.length ? `<div class="sec"><h3>Your answers</h3><div class="drows">${answered.map(d => { const f = FB.get(d.id) || {}, st = dStatus(d), x = DX.get(d.id);
        return `<button class="drow tall" data-dec="${d.id}">${kindTag(x.kind, true)}<span class="q">${esc(d.question)}<small>${st === "changed" ? `Changed to “${esc(x.options[f.choice])}”` : st === "agreed" ? `Agreed: ${esc(x.options[x.pick])}` : ""}${f.note ? `${st !== "comment" ? ". " : ""}“${esc(f.note)}”` : ""}</small></span>${stDot(st)}</button>`; }).join("")}</div></div>` : ""}
      ${sc.length ? `<div class="sec"><h3>Notes on states</h3><div class="drows">${sc.map(([k, v]) => `<button class="drow tall" data-go="${k.slice(2)}">${icon("comment", "kic")}<span class="q">${esc(S.get(k.slice(2)).label)}<small>“${esc(v.note)}”</small></span></button>`).join("")}</div></div>` : ""}`;
    $("#go-open")?.addEventListener("click", nextOpen);
    bind(rbody, "[data-verdict]", b => { const note = draftOf("review").trim(); FB.draft("review", null); FB.set("review", { verdict: plan.verdict === b.dataset.verdict ? null : b.dataset.verdict, note }); });
    bind(rbody, "[data-dec]", b => openDecision(b.dataset.dec));
    bind(rbody, "[data-go]", b => select(b.dataset.go));
    $("#copy").addEventListener("click", () => {
      const text = summary();
      const fallback = () => { const t = document.createElement("textarea"); t.className = "copyout"; t.value = text; t.readOnly = true; $("#copy").after(t); t.select(); toast("Select all and copy."); };
      try { navigator.clipboard.writeText(text).then(() => toast("Copied."), fallback); } catch (e) { fallback(); }
    });
    bindNotes(rbody);
  }
  $("#rclose").addEventListener("click", () => state.flow ? closeFlow() : clear());

  // actions
  const hash = h => { try { history.replaceState(null, "", h ? "#" + h : location.pathname + location.search); } catch (e) { } };
  async function select(id) {
    if (state.flow) {
      const i = state.flow.steps.findIndex(x => x === id || rep(x) === rep(id));
      if (i >= 0) { seekStep(i); return; }
      closeFlow(false);
    }
    if (state.sel !== id) ui.more = false;
    state.sel = id; state.decision = null; state.review = false;
    await reveal([id]);
    paint(); renderRight(); renderLeft(); follow(id, true); hash("s-" + id);
  }
  function clear() { state.sel = null; state.decision = null; state.review = false; paint(); panels(); renderLeft(); hash(""); }
  async function openFlow(fid, from = 0, play = true) {
    const f = M.flows.find(x => x.id === fid); if (!f) return;
    state.flow = f; state.sel = null; state.decision = null; state.review = false;
    if (!narrow()) ui.left = true;
    await reveal(f.steps);
    player.t = from * STEP + 0.01; player.step = -1; player.playing = play; player.from = { x: 320, y: 300 }; player.drawn = null;
    paintTicks(); renderLeft(); panels(); paint();
    fitBox(bboxOf(f.steps.map(rep)), 40, 0.95);
    hash("f-" + fid);
  }
  function closeFlow(full = true) {
    state.flow = null; player.playing = false; player.step = -1;
    if (full) { paint(); panels(); renderLeft(); hash(""); }
  }
  function togglePlay() { if (!state.flow) return; if (player.t >= total() - 0.01) { player.t = 0; player.step = -1; } player.playing = !player.playing; }
  async function openDecision(did) {
    const d = M.decisions.find(x => x.id === did); if (!d) return;
    if (state.flow) closeFlow(false);
    state.decision = d; state.sel = null; state.review = false;
    ui.leftTab = "decisions"; if (!narrow()) ui.left = true;
    const ids = d.state_ids || [];
    await reveal(ids);
    paint(); renderLeft(); renderRight();
    const b = bboxOf(ids.map(rep)), fr = free();
    if (Math.min((fr.w - 120) / b.w, (fr.h - 120) / b.h) >= 0.6) fitBox(b, 60, 1);
    else if (ids.length) { const p = L.pos.get(rep(ids[0])); center(p.x + p.w / 2, p.y + p.h / 2, Math.max(cam.k, READ() * 0.85), 480); }
    lbody.querySelector(`[data-dec="${did}"]`)?.scrollIntoView({ block: "nearest" });
    hash(did);
  }
  function openReview() {
    if (state.flow) closeFlow(false);
    state.review = true; state.decision = null; state.sel = null;
    paint(); renderLeft(); renderRight(); hash("review");
  }
  $("#reviewb").addEventListener("click", () => state.review ? clear() : openReview());
  function setColor(c) {
    state.color = c; document.querySelectorAll("#color button").forEach(x => x.setAttribute("aria-pressed", x.dataset.c === c));
    paintTicks(); paint(); renderLeft(); if (state.sel || state.flow) renderRight();
  }
  bind(document, "#color button", b => setColor(b.dataset.c));
  if (!DEMO.runs.length) $("#color").style.display = "none";
  FB.on(() => { paintDq(); paintPhases(); renderProg(); renderLeft(); if (state.decision || state.review || state.sel) renderRight(); });

  // search
  const q = $("#q"), results = $("#results");
  let hits = [], hi = 0;
  const showHits = () => {
    const t = q.value.trim().toLowerCase();
    if (!t) { results.hidden = true; return; }
    hits = M.states.map(s => { const l = s.label.toLowerCase(); const score = l.startsWith(t) ? 0 : l.includes(t) ? 1 : s.id.includes(t) ? 2 : (s.sees + " " + (s.actions || []).join(" ")).toLowerCase().includes(t) ? 3 : 9; return { s, score }; })
      .filter(x => x.score < 9).sort((a, b) => a.score - b.score).slice(0, 8).map(x => x.s);
    hi = 0;
    results.hidden = !hits.length;
    results.innerHTML = hits.map((s, i) => `<button role="option" aria-selected="${i === hi}" data-i="${i}"><b>${esc(s.label)}</b><span class="by">${esc(S.get(regionOf(s.id)).label)}</span><small>${esc(s.sees.slice(0, 90))}</small></button>`).join("");
    results.querySelectorAll("button").forEach(b => b.addEventListener("mousedown", e => { e.preventDefault(); go(+b.dataset.i); }));
  };
  const go = i => { const s = hits[i]; if (!s) return; q.value = ""; results.hidden = true; q.blur(); select(s.id); };
  q.addEventListener("input", showHits);
  q.addEventListener("keydown", e => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); hi = (hi + (e.key === "ArrowDown" ? 1 : hits.length - 1)) % Math.max(1, hits.length); results.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-selected", i === hi)); }
    if (e.key === "Enter") go(hi);
    if (e.key === "Escape") { q.value = ""; results.hidden = true; q.blur(); }
  });
  q.addEventListener("blur", () => setTimeout(() => { results.hidden = true; }, 120));

  // tools
  const zoomBy = f => { const fr = free(); zoomAt(fr.x + fr.w / 2, fr.y + fr.h / 2, cam.k * f); };
  $("#zin").addEventListener("click", () => zoomBy(1.25));
  $("#zout").addEventListener("click", () => zoomBy(0.8));
  $("#zfit").addEventListener("click", () => fitAll());
  function syncEdges() { const b = $("#fold"); b.innerHTML = icon("warn"); b.title = state.edges ? "Hide edge cases" : "Show edge cases"; b.setAttribute("aria-label", b.title); b.setAttribute("aria-pressed", state.edges); }
  $("#fold").addEventListener("click", () => setEdges(!state.edges));
  $("#keyb").addEventListener("click", () => { ui.key = !ui.key; $("#keypop").hidden = !ui.key; $("#keyb").setAttribute("aria-pressed", ui.key); });
  const line = (dash, txt) => `<div class="k"><svg width="30" height="8"><line x1="0" y1="4" x2="30" y2="4" stroke="var(--fg-2)" stroke-width="1.5" ${dash}/></svg>${txt}</div>`;
  const pillK = (cls, t) => `<svg width="22" height="16"><rect x="1" y="0" width="20" height="16" rx="8" class="${cls}"/><text x="11" y="11.5" text-anchor="middle" font-size="10" font-weight="600" font-family="var(--mono)" class="${cls}">${t}</text></svg>`;
  $("#keypop").innerHTML = `<h3>States in this plan</h3><div class="kcov" id="kcov"></div>
    <h3>Lines: who moves it</h3>${line("", "The person")}${line('stroke-dasharray="5 4"', "The app or the system")}${line('stroke-dasharray="1.5 3.5" stroke-linecap="round"', "A timer")}
    <h3>Left edge: status</h3><div class="k"><span class="sw" style="background:var(--fg-3)"></span>${esc(M.key_labels?.exists || "On main today")}</div><div class="k"><span class="sw" style="background:var(--accent)"></span>${esc(M.key_labels?.proposed || "Proposed in the plan pages")}</div><div class="k"><span class="sw" style="background:var(--new)"></span>${esc(M.key_labels?.new || "New in this plan")}</div>
    <h3>Decision marks</h3><div class="k keyq">${pillK("q-open", "?")}Open. Click it to answer.</div><div class="k keyq">${pillK("q-agreed", "✓")}You agreed.</div><div class="k keyq">${pillK("q-changed", "•")}You picked another option.</div>
    <h3>Move around</h3><div>Drag to move. Pinch or ⌘-scroll to zoom. Press / to find a state. The warning button shows the edge cases.</div>`;
  document.addEventListener("keydown", e => {
    if (e.target.closest("input,select,textarea")) return;
    if (e.key === "/" || (e.key === "k" && (e.metaKey || e.ctrlKey))) { e.preventDefault(); q.focus(); return; }
    if (e.key === "Escape") { if (ui.key) { $("#keyb").click(); return; } if (state.flow) closeFlow(); else clear(); }
    if (state.decision && !state.flow && /^[1-4]$/.test(e.key)) { const j = +e.key - 1; if (j < DX.get(state.decision.id).options.length) rbody.querySelector(`[data-opt="${j}"]`)?.click(); }
    if (state.flow && e.key === " " && !e.target.closest("button")) { e.preventDefault(); togglePlay(); }
    if (state.flow && e.key === "ArrowRight") seekStep(Math.min(state.flow.steps.length - 1, player.step + 1));
    if (state.flow && e.key === "ArrowLeft") seekStep(Math.max(0, player.step - 1));
  });
  addEventListener("resize", () => { if (L) drawMini(); });

  const qs0 = new URLSearchParams(location.search);
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(async () => {
    panels();
    if (qs0.get("edges")) state.edges = true;
    layout(); render(); drawMini(); if (narrow()) { const p = L.pos.get(MAIN[0]); center(p.x + p.w, p.y + 120, 0.62, 0); } else fitAll(0); syncEdges(); renderLeft(); renderProg();
    $("#loading").remove();
    const h = location.hash.slice(1), qs = new URLSearchParams(location.search);
    if (h.startsWith("f-")) openFlow(h.slice(2), +(qs.get("step") || 0), false);
    else if (h.startsWith("s-") && S.has(h.slice(2))) select(h.slice(2));
    else if (h.startsWith("d-")) openDecision(h);
    else if (h === "review") openReview();
    if (qs.get("built")) setColor("built");
  }).catch(err => { $("#loading").textContent = "The chart did not load: " + err.message; });
})();
