(() => {
  try { const th = new URLSearchParams(location.search).get("theme"); if (th) document.documentElement.dataset.theme = th; } catch (e) { }
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const M = JSON.parse($("#machine").textContent), B = JSON.parse($("#built").textContent || "null"), CH = JSON.parse($("#checks").textContent || "[]");
  const S = new Map(M.states.map(s => [s.id, s]));
  const kids = new Map();
  for (const s of M.states) if (s.parent) { if (!kids.has(s.parent)) kids.set(s.parent, []); kids.get(s.parent).push(s.id); }
  const ancestors = id => { const a = []; let p = S.get(id)?.parent; while (p) { a.unshift(p); p = S.get(p).parent; } return a; };
  const regionOf = id => ancestors(id)[0] || id;
  const unitOf = id => [...ancestors(id), id][1] || id;
  const MAIN = M.main.map(m => m.id), VIA = new Map(M.main.map(m => [m.id, m.via]));
  const SURF = { desktop: "desktop", menubar: "menu bar", alert: "alert", settings: "settings", system: "system", ...M.surface_labels };
  const viewsOf = new Map();
  for (const s of M.states) if (s.view_of) { if (!viewsOf.has(s.view_of)) viewsOf.set(s.view_of, []); viewsOf.get(s.view_of).push(s.id); }
  const subOf = id => [...new Set([id, ...(viewsOf.get(id) || [])].flatMap(x => (S.get(x).surfaces || []).map(v => SURF[v] || v)))].join(" · ");

  const DX = new Map(M.decisions.map(d => {
    const x = (typeof DecisionInfo !== "undefined" && DecisionInfo.of(d.id)) || {}, options = d.options || [];
    return [d.id, { kind: x.kind || d.kind || "rule", lead: x.lead ?? d.lead ?? false, ctx: x.ctx || d.ctx || "", opts: x.opts || d.opts || [], options,
      pick: x.pick ?? (typeof d.pick === "number" ? d.pick : Math.max(0, options.indexOf(d.pick))), eng: d.id.startsWith("d-eng-") }];
  }));
  const CALLS = M.decisions.filter(d => !DX.get(d.id).eng), ENG = M.decisions.filter(d => DX.get(d.id).eng);
  const picked = d => FB.get("decision:" + d.id)?.choice != null;
  const groupOf = d => d.answered || (DX.get(d.id).lead && picked(d)) ? "done" : DX.get(d.id).lead ? "open" : "mine";
  const openCalls = () => CALLS.filter(d => groupOf(d) === "open");
  const callsOn = id => CALLS.filter(d => (d.state_ids || []).some(s => rep(s) === id));
  const reqsOn = id => M.requirements.filter(r => (r.states || []).some(s => rep(s) === id));
  const STEPS = new Map((B?.steps || []).map(s => [s.key, s]));
  const FR = new Map();
  (B?.steps || []).forEach(st => (st.states || []).forEach(id => { if (!FR.has(id)) FR.set(id, []); FR.get(id).push(st); }));
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs = {}, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; return n; };
  const IC = {
    check: '<path d="M3.5 8.5l3 3 6-7"/>', arrow: '<path d="M3 8h9.5M9 4.5 12.5 8 9 11.5"/>', comment: '<path d="M3 3.5h10v7H7.5L4.5 13v-2.5H3z"/>',
    prev: '<path d="M10 3.5 5.5 8l4.5 4.5"/>', next: '<path d="M6 3.5 10.5 8 6 12.5"/>', down: '<path d="M4 6l4 4 4-4"/>',
    flag: '<path d="M4 14V2.5M4 3h8l-1.8 3L12 9H4"/>', where: '<circle cx="8" cy="8" r="2"/><circle cx="8" cy="8" r="5.5"/>',
  };
  const icon = n => `<svg class="ic" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[n]}</svg>`;

  const toast = t => { const n = $("#toast"); n.textContent = t; n.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => n.classList.remove("on"), 2400); };
  const STORE = document.querySelector('meta[name="proofreel-store"]')?.content;
  const FB = (() => {
    const map = new Map(), drafts = new Map(), subs = [];
    let db = null, put, sendDraft = () => { }, reload = () => { };
    const emit = () => subs.forEach(f => f());
    const fill = docs => { map.clear(); for (const [k, v] of Object.entries(docs)) map.set(k, v); emit(); };
    if (STORE === "inbox") {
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
      const KEY = "plan-answers:" + M.id;
      try { const raw = localStorage.getItem(KEY); if (raw) fill(JSON.parse(raw)); } catch (e) { }
      put = async (k, body) => {
        if (db) return db.collection("answers").doc(k).set(body);
        try { localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(map))); } catch (e) { }
      };
      (async () => {
        if (!window.claude?.use) return;
        const d = await window.claude.use("db");
        if (!d) return;
        db = d;
        db.collection("answers").onSnapshot(snap => fill(Object.fromEntries(snap.docs.filter(x => x.exists).map(x => [x.id, x.data()]))), () => { db = null; emit(); });
      })().catch(() => { });
    }
    return {
      get: k => map.get(k), on: f => subs.push(f),
      count: test => [...map.entries()].filter(([k, v]) => test(k) && (v.note || v.choice != null)).length,
      draftOf: k => drafts.has(k) ? drafts.get(k) : (map.get(k)?.note || ""),
      draft(k, text) { if (text == null) drafts.delete(k); else drafts.set(k, text); sendDraft(k, text ?? null); },
      async set(k, patch) {
        const body = { ...(map.get(k) || {}), ...patch, at: Date.now() };
        map.set(k, body); emit();
        try { await put(k, body, patch); return true; }
        catch (e) { toast(e?.code === "permission_denied" || e?.code === "not_granted" ? "You can view this page but not answer on it." : e?.message || "Not saved. Try again."); reload(); return false; }
      },
    };
  })();

  const q = new URLSearchParams(location.search);
  const state = { mode: q.get("mode") === "review" ? "review" : "plan", tab: q.get("tab") || "summary", sel: null, flow: null, step: 0, open: q.get("open"), hot: null, edges: false };

  const framesOf = id => FR.get(id) || [];
  const shotOf = id => framesOf(id).find(f => f.img && f.ok !== false) || framesOf(id).find(f => f.img) || null;
  const verdict = id => { const fr = framesOf(id); return !fr.length ? "away" : fr.some(f => f.ok === false) ? "bad" : fr.some(f => f.img) ? "ok" : "text"; };
  const reqStatus = r => {
    if (r.fails) return "failed";
    const st = (r.steps || []).map(k => STEPS.get(k)).filter(Boolean);
    if (!st.length) return "open";
    if (st.some(s => s.ok === false)) return "failed";
    return st.every(s => s.ok === true) ? "passed" : "shown";
  };
  const RS = { passed: "Passed", failed: "Failed", shown: "Shown, not checked", open: "Not proven yet" };
  const HOWG = { proof: "Shown in the app run", test: "Proved by a test", you: "You look at it" };
  const HOWL = { proof: "A hidden copy of the app runs these steps and checks what it drew.", test: "A unit or load test. It does not show on this page.", you: "No machine check can judge this. You look at the screens." };
  const ctx = document.createElement("canvas").getContext("2d");
  const measure = (t, font) => { ctx.font = font; return ctx.measureText(t).width; };
  const F_LB = '600 13px "IBM Plex Sans", system-ui, sans-serif', F_MN = '600 14.5px "IBM Plex Sans", system-ui, sans-serif', F_SB = '400 11px "IBM Plex Mono", ui-monospace, monospace', F_EL = '500 11px "IBM Plex Mono", ui-monospace, monospace';
  const G = { gap: 84, mainH: 58, decH: 78, rowH: 44, rowGap: 8, lblH: 16, headH: 30, moreH: 30, exitH: 24, indent: 22, top: 30, endW: 44 };
  const HOME = MAIN[0], isDec = id => S.get(id)?.kind === "decision", isEnd = id => S.get(id)?.shape === "end";
  const edgeHidden = id => !state.edges && !!S.get(id)?.edge;
  const clip = (t, n) => t.length > n ? t.slice(0, n - 1) + "…" : t;
  const wrap2 = (t, n) => { if (t.length <= n) return [t]; const w = t.split(" "); let a = ""; while (w.length && (a + " " + w[0]).trim().length <= n) a = (a + " " + w.shift()).trim(); return [a, w.join(" ")]; };
  let L = null, REP = new Map();
  const rep = id => REP.get(id) || id;
  const branchTo = (id, col) => {
    const ts = M.transitions.filter(t => !t.global && t.to === id);
    const t = (col && ts.find(t => t.via === col)) || (col && ts.find(t => t.from === col)) || ts.find(t => t.trigger) || ts.find(t => t.by !== "user") || ts[0];
    return t ? { text: (col && t.via === col ? t.branch : t.event) || "", trigger: !!t.trigger } : null;
  };
  const exitsOf = (d, skip) => {
    const by = new Map();
    for (const t of M.transitions) if (t.via === d && !skip(t)) { if (!by.has(t.to)) by.set(t.to, []); by.get(t.to).push(t.branch || t.event); }
    return [...by].map(([to, ls]) => ({ t: "exit", id: "exit:" + d + ":" + to, to, lb: { text: ls.join(" · ") }, of: d }));
  };
  // WHY: a side state with no anchor hangs under the main step it comes from: the nearest main state (or decision) before it, else the first.
  const cameFrom = id => {
    const seen = new Set([id]);
    for (let edge = [id]; edge.length;) {
      const next = [];
      for (const x of edge) for (const t of M.transitions) {
        if (t.global || t.to !== x) continue;
        for (const f of [t.via, t.from]) {
          if (!f || seen.has(f)) continue;
          if (MAIN.includes(f)) return f;
          seen.add(f); next.push(f);
        }
      }
      edge = next;
    }
    return HOME;
  };
  function layout() {
    const anchorOf = new Map(), atomsAt = new Map();
    for (const s of M.states) {
      if (!s.parent || s.view_of || s.kind === "history" || kids.has(s.id) || MAIN.includes(s.id)) continue;
      const u = unitOf(s.id);
      const a = regionOf(s.id) === M.before ? "before" : s.anchor || S.get(u).anchor || MAIN.filter(m => m === u || ancestors(m).includes(u)).pop() || cameFrom(s.id);
      anchorOf.set(s.id, a);
      const k = a + "|" + u; if (!atomsAt.has(k)) atomsAt.set(k, { col: a, u, atoms: [] }); atomsAt.get(k).atoms.push(s.id);
    }
    const cols = [{ key: "before" }, ...MAIN.map(m => ({ key: m, main: m }))];
    const pos = new Map(), rows = [];
    REP = new Map();
    for (const s of M.states) if (s.kind === "decision" && kids.has(s.from)) REP.set(s.from, s.id);
    let x = 0, H = 0;
    for (const c of cols) {
      const list = [];
      const grps = [...atomsAt.values()].filter(g => g.col === c.key), here = new Set(grps.flatMap(g => g.atoms.filter(a => !edgeHidden(a))));
      if (c.main) list.push({ t: isDec(c.main) ? "dmain" : "main", id: c.main });
      if (c.main && isDec(c.main)) { const nx = MAIN[MAIN.indexOf(c.main) + 1]; list.push(...exitsOf(c.main, t => here.has(t.to) || (t.to === nx && t.branch === VIA.get(nx)))); }
      for (const grp of grps) {
        const shown = grp.atoms.filter(a => !edgeHidden(a)), hidden = grp.atoms.filter(edgeHidden);
        if (kids.has(grp.u) && grp.u !== regionOf(grp.u) && grp.atoms.length > 1) list.push({ t: "head", id: grp.u, n: grp.atoms.length });
        else if (c.key === "before" && !list.some(r => r.t === "head")) list.push({ t: "head", id: regionOf(grp.u), n: grp.atoms.length });
        shown.forEach(a => { list.push({ t: isDec(a) ? "dec" : "atom", id: a, lb: branchTo(a, c.main) }); if (isDec(a)) list.push(...exitsOf(a, () => false).map(x => ({ ...x, sub: true }))); });
        if (hidden.length) { const mid = "more:" + c.key + ":" + grp.u; list.push({ t: "more", id: mid, n: hidden.length }); hidden.forEach(a => REP.set(a, mid)); }
      }
      if (!list.length) continue;
      const lbW = r => r.lb ? measure(clip(r.lb.text, 34), F_EL) + (r.lb.trigger ? 18 : 4) : 0;
      const wOf = r => r.t === "main" ? measure(S.get(r.id).label, F_MN) + 40 : r.t === "dmain" ? Math.max(...wrap2(S.get(r.id).label, 16).map(l => measure(l, F_LB))) + 70
        : r.t === "exit" ? Math.max(Math.min(measure(r.lb.text, F_EL), 260), measure("→ " + S.get(r.to).label, F_EL) + 34) + G.indent * (r.sub ? 2 : 1) + 12
        : r.t === "atom" || r.t === "dec" ? Math.max(measure(S.get(r.id).label, F_LB) + (r.t === "dec" ? 30 : 0), measure(subOf(r.id), F_SB), lbW(r) - G.indent) + 32 + G.indent + (isEnd(r.id) ? G.endW + 8 : 0) : 0;
      const w = Math.round(Math.min(320, Math.max(c.main && isDec(c.main) ? 150 : 196, ...list.map(wOf))));
      let y = c.main ? 0 : G.mainH + 18;
      for (const r of list) {
        if (r.t === "main") { pos.set(r.id, { x, y, w, h: G.mainH, t: "main", col: c.key }); y += G.mainH + 18; continue; }
        if (r.t === "dmain") { const dw = Math.min(w, Math.max(...wrap2(S.get(r.id).label, 16).map(l => measure(l, F_LB))) + 70); pos.set(r.id, { x: x + (w - dw) / 2, y: G.mainH / 2 - G.decH / 2, w: dw, h: G.decH, t: "dmain", col: c.key, ls: wrap2(S.get(r.id).label, 16) }); y = G.mainH / 2 + G.decH / 2 + 18; continue; }
        if (r.t === "head") { y += 6; pos.set(r.id, { x: x + G.indent, y, w: w - G.indent, h: G.headH - 8, t: "head", col: c.key, n: r.n }); y += G.headH; continue; }
        if (r.lb) y += G.lblH;
        if (r.t === "exit") { const ix = x + G.indent * (r.sub ? 2 : 1), n = Math.floor((x + w - ix) / measure("n", F_EL)) - 1, ls = wrap2(r.lb.text, n).map(l => clip(l, n)); y += (ls.length - 1) * G.lblH; r.lb = { ...r.lb, ls }; pos.set(r.id, { x: ix, y, w: Math.min(w - (ix - x), measure("→ " + S.get(r.to).label, F_EL) + 34), h: G.exitH, t: "exit", col: c.key, lb: r.lb, to: r.to, of: r.of, sub: r.sub }); y += G.exitH + G.rowGap; continue; }
        const h = r.t === "more" ? G.moreH : G.rowH, rw = w - G.indent - (r.t === "atom" && isEnd(r.id) ? G.endW + 8 : 0);
        pos.set(r.id, { x: x + G.indent, y, w: rw, h, t: r.t, col: c.key, n: r.n, lb: r.lb });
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
      return { label: ph.label, x: x0, w: x1 - x0, ids: [...pos.keys()].filter(id => cs.some(c => c.key === pos.get(id).col)) };
    }).filter(Boolean);
    const edges = new Map(), bands = new Map();
    const add = (a, b, t) => { if (a === b || !pos.has(a) || !pos.has(b)) return; const k = a + ">" + b; if (!edges.has(k)) edges.set(k, { key: k, a, b, ts: [] }); if (t) edges.get(k).ts.push(t); };
    for (const t of M.transitions) {
      if (t.global) { const k = t.event.split(/[,;(]/)[0].trim(); if (!bands.has(k)) bands.set(k, new Set()); if (t.to !== t.from) bands.get(k).add(t.to); continue; }
      const a = rep(t.from), b = rep(t.to);
      if (t.via && pos.has(t.via)) { add(a, t.via, t); add(t.via, b, t); } else add(a, b, t);
    }
    for (let i = 1; i < MAIN.length; i++) {
      const k = MAIN[i - 1] + ">" + MAIN[i];
      if (!edges.has(k)) edges.set(k, { key: k, a: MAIN[i - 1], b: MAIN[i], ts: [] });
      edges.get(k).spine = true;
    }
    const BY = H + 40;
    L = { pos, cols: rows, phases, edges: [...edges.values()], bands, W: x - G.gap, BY, H: BY + 40 + 24 * Math.ceil(bands.size / 2), Y0: -G.top - 34 };
  }
  const portOf = (p, right) => ({ x: right ? p.x + p.w : p.x, y: p.y + p.h / 2 });
  const geom = e => {
    const p = L.pos.get(e.a), qq = L.pos.get(e.b);
    if (e.spine) { const y = G.mainH / 2; return { d: `M${p.x + p.w},${y} L${qq.x - 2},${y}`, lx: (p.x + p.w + qq.x) / 2, ly: y - 9 }; }
    if (p.col === qq.col) {
      const up = p.y > qq.y, rx = Math.max(p.x + p.w, qq.x + qq.w), y1 = p.y + p.h / 2 + (up ? -5 : 5), y2 = qq.y + qq.h / 2 + (up ? -5 : 5), bulge = 26 + Math.min(60, Math.abs(y2 - y1) * 0.12) + (y1 > y2 ? 16 : 0);
      return { d: `M${p.x + p.w},${y1} C${rx + bulge},${y1} ${rx + bulge},${y2} ${qq.x + qq.w + 2},${y2}`, lx: rx + bulge * 0.75 + 4, ly: (y1 + y2) / 2 + (y1 > y2 ? 12 : -4), anchor: "start" };
    }
    const right = qq.x > p.x, a = portOf(p, right), b = portOf(qq, !right), x2 = b.x + (right ? -2 : 2), dx = Math.max(40, Math.abs(x2 - a.x) * 0.45) * (right ? 1 : -1);
    return { d: `M${a.x},${a.y} C${a.x + dx},${a.y} ${x2 - dx},${b.y} ${x2},${b.y}`, lx: (a.x + x2) / 2, ly: (a.y + b.y) / 2 - 6 };
  };

  const svg = $("#chart"), defs = el("defs"), world = el("g");
  for (const [id, cls] of [["arr", "arrow"], ["arr-hot", "arrow hot"], ["arr-spine", "arrow spine"]]) {
    const m = el("marker", { id, viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse", markerUnits: "userSpaceOnUse" });
    m.append(el("path", { d: "M0,0 L10,5 L0,10 z", class: cls })); defs.append(m);
  }
  svg.append(defs, world);
  const layers = {};
  let nodeEls = new Map(), edgeEls = new Map(), phaseEls = [];
  const byOf = ts => ts.some(t => t.by === "user") ? "user" : ts.some(t => t.by === "time") ? "time" : ts.length ? "system" : "user";
  const shortEv = t => t.event.length > 34 ? t.event.slice(0, 32) + "…" : t.event;
  const pill = (x, y, w, h, text, cls) => { const g = el("g", { class: cls }); g.append(el("rect", { x, y, width: w, height: h, rx: h / 2 }), el("text", { x: x + w / 2, y: y + h / 2 + 4, "text-anchor": "middle" }, text)); return g; };
  function node(id, p) {
    if (p.t === "head") {
      const g = el("g", { class: "head" }), up = S.get(id).label.toUpperCase();
      g.append(el("text", { x: p.x + 2, y: p.y + 15, class: "ht" }, up));
      g.append(el("text", { x: p.x + 10 + measure(up, '600 10.5px "IBM Plex Sans"') + up.length * 0.84, y: p.y + 15, class: "hn" }, String(p.n)));
      return g;
    }
    if (p.t === "exit") {
      const g = el("g", { class: "exit", "data-id": rep(p.to), role: "button", tabindex: "-1", "aria-label": `${p.lb.text}: go to ${S.get(p.to).label}` });
      g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: p.h / 2, class: "box" }));
      g.append(el("text", { x: p.x + 12, y: p.y + p.h / 2 + 4 }, "→ " + S.get(p.to).label));
      return g;
    }
    if (p.t === "more") {
      const g = el("g", { class: "more-r", "data-edges": "1", role: "button", tabindex: "0", "aria-label": `Show ${p.n} edge cases` });
      g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: 7, class: "box" }), el("rect", { x: p.x + 3, y: p.y + 3, width: p.w - 6, height: p.h - 6, rx: 5, class: "box in" }));
      g.append(el("text", { x: p.x + 12, y: p.y + 19.5, class: "mt" }, `+${p.n} edge case${p.n > 1 ? "s" : ""}`));
      return g;
    }
    const s = S.get(id), main = p.t === "main", proc = s.shape === "process";
    if (p.t === "dmain") {
      const g = el("g", { class: `st dec main s-${s.status}`, "data-id": id, role: "button", tabindex: "0", "aria-label": `Decision: ${s.label}` });
      const cx = p.x + p.w / 2, cy = p.y + p.h / 2, pts = `${p.x},${cy} ${cx},${p.y} ${p.x + p.w},${cy} ${cx},${p.y + p.h}`;
      g.append(el("polygon", { points: pts, class: "halo" }), el("polygon", { points: pts, class: "box" }));
      p.ls.forEach((l, i) => g.append(el("text", { x: cx, y: cy + 4.5 + (i - (p.ls.length - 1) / 2) * 15, "text-anchor": "middle", class: "lb" }, l)));
      return g;
    }
    const g = el("g", { class: `st s-${s.status} v-${verdict(id)}${main ? " main" : ""}${proc ? " proc" : ""}${p.t === "dec" ? " dec" : ""}`, "data-id": id, role: "button", tabindex: "0", "aria-label": (p.t === "dec" ? "Decision: " : "") + s.label });
    g.append(el("rect", { x: p.x - 4, y: p.y - 4, width: p.w + 8, height: p.h + 8, rx: 11, class: "halo" }));
    g.append(el("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: proc ? 3 : main ? 9 : 7, class: "box" }));
    if (proc) g.append(el("path", { d: `M${p.x + 7},${p.y} V${p.y + p.h} M${p.x + p.w - 7},${p.y} V${p.y + p.h}`, class: "bars" }));
    else if (p.t === "dec") { const cy = p.y + p.h / 2, dx = p.x + 16; g.append(el("polygon", { points: `${dx - 8},${cy} ${dx},${cy - 8} ${dx + 8},${cy} ${dx},${cy + 8}`, class: "dg" })); }
    else g.append(el("rect", { x: p.x + 0.5, y: p.y + 8, width: 3, height: p.h - 16, rx: 1.5, class: "stripe" }));
    const tx = p.x + (proc ? 16 : p.t === "dec" ? 32 : 14);
    if (p.t === "dec") g.append(el("text", { x: tx, y: p.y + p.h / 2 + 4.5, class: "lb" }, s.label));
    else { g.append(el("text", { x: tx, y: p.y + (main ? 25 : 19), class: main ? "lb mn" : "lb" }, s.label)); g.append(el("text", { x: tx, y: p.y + (main ? 43 : 34), class: "sb" }, subOf(id))); }
    return g;
  }
  function render() {
    world.textContent = "";
    for (const k of ["ph", "rl", "edge", "node", "lbl", "xr", "big"]) { layers[k] = el("g"); world.append(layers[k]); }
    nodeEls = new Map(); edgeEls = new Map(); phaseEls = [];
    for (const ph of L.phases) {
      const g = el("g", { class: "phase" });
      g.append(el("rect", { x: ph.x, y: L.Y0, width: ph.w, height: L.BY - L.Y0 - 14, rx: 14 }));
      g.append(el("text", { x: ph.x + 18, y: L.Y0 + 24, class: "pl" }, ph.label));
      layers.ph.append(g);
      const big = el("g", { class: "pbig" });
      big.append(el("text", { x: ph.x + ph.w / 2, y: L.BY * 0.42, "text-anchor": "middle", class: "pb" }, ph.label));
      const sub = el("text", { x: ph.x + ph.w / 2, y: L.BY * 0.42 + 46, "text-anchor": "middle", class: "ps" });
      big.append(sub); layers.big.append(big);
      phaseEls.push({ ph, sub });
    }
    for (const c of L.cols) {
      const all = [...L.pos].filter(([, p]) => p.col === c.key && p.t !== "main" && p.t !== "dmain"), ids = all.filter(([, p]) => !p.sub);
      for (const [did, dp] of ids.filter(([, p]) => p.t === "dec")) {
        const xs = all.filter(([, p]) => p.sub && p.of === did); if (!xs.length) continue;
        const dx = dp.x + 16, lst = xs[xs.length - 1][1];
        let d = `M${dx},${dp.y + dp.h / 2 + 8} V${lst.y + lst.h / 2}`;
        for (const [, p] of xs) d += ` M${dx},${p.y + p.h / 2} H${p.x - 2}`;
        layers.rl.append(el("path", { d, class: "rl dx" }));
      }
      if (!ids.length) continue;
      const mp = L.pos.get(c.main), rx = c.x + 9, top = c.main ? (mp.t === "dmain" ? G.mainH : G.mainH) : ids[0][1].y, last = ids[ids.length - 1][1];
      let d = mp?.t === "dmain" ? `M${mp.x + mp.w / 2},${mp.y + mp.h} V${G.mainH + 6} H${rx} ` : "";
      d += `M${rx},${top} L${rx},${last.y + last.h / 2 - 6} Q${rx},${last.y + last.h / 2} ${rx + 6},${last.y + last.h / 2} L${last.x},${last.y + last.h / 2}`;
      for (const [, p] of ids.slice(0, -1)) if (p.t !== "head") d += ` M${rx},${p.y + p.h / 2} L${p.x},${p.y + p.h / 2}`;
      layers.rl.append(el("path", { d, class: "rl" }));
      for (const [id, p] of all) {
        if (p.lb) {
          const t = clip(p.lb.text, 34);
          if (p.lb.ls) { p.lb.ls.forEach((l, i) => layers.rl.append(el("text", { x: p.x + 2, y: p.y - 4 - (p.lb.ls.length - 1 - i) * 13, class: "bl" }, l))); continue; }
          if (p.lb.trigger) layers.rl.append(pill(p.x, p.y - G.lblH, measure(t, F_EL) + 16, 14, t, "trg"));
          else layers.rl.append(el("text", { x: p.x + 2, y: p.y - 4, class: "bl" }, t));
        }
        if (p.t === "atom" && isEnd(id)) { const ex = p.x + p.w + 8; layers.rl.append(el("path", { d: `M${p.x + p.w},${p.y + p.h / 2} H${ex}`, class: "rl" })); layers.node.append(pill(ex, p.y + p.h / 2 - 10, G.endW, 20, "End", "term end")); }
      }
    }
    for (const [id, p] of L.pos) { const g = node(id, p); layers.node.append(g); if (p.t !== "head") nodeEls.set(id, g); }
    const hp = L.pos.get(HOME); layers.node.append(pill(hp.x - 66, G.mainH / 2 - 11, 52, 22, "Start", "term start"));
    layers.rl.append(el("path", { d: `M${hp.x - 14},${G.mainH / 2} H${hp.x - 2}`, class: "ed spine", "marker-end": "url(#arr-spine)" }));
    const lp = L.pos.get(MAIN[MAIN.length - 1]);
    if (isEnd(MAIN[MAIN.length - 1])) { layers.rl.append(el("path", { d: `M${lp.x + lp.w},${G.mainH / 2} H${lp.x + lp.w + 22}`, class: "ed spine", "marker-end": "url(#arr-spine)" })); layers.node.append(pill(lp.x + lp.w + 24, G.mainH / 2 - 11, G.endW, 22, "End", "term end")); }
    const band = el("g", { class: "band" });
    band.append(el("rect", { x: -26, y: L.BY - 4, width: L.W + 52 + (isEnd(MAIN[MAIN.length - 1]) ? 70 : 0), height: L.H - L.BY + 4, rx: 14 }));
    band.append(el("text", { x: -8, y: L.BY + 20, class: "pl" }, "ANY TIME"));
    [...L.bands].forEach(([ev, tos], i) => {
      const x = 90 + (i % 2) * (L.W / 2), y = L.BY + 20 + Math.floor(i / 2) * 24, to = [...new Set([...tos].filter(b => S.get(b) && !isDec(b)).map(b => S.get(b).label))], first = [...tos].find(b => S.get(b) && !isDec(b));
      const g = el("g", { class: "bi", "data-id": first ? rep(first) : "", role: "button", tabindex: "-1" });
      g.append(el("text", { x, y, class: "be" }, clip(ev, 46)));
      g.append(el("text", { x: x + measure(clip(ev, 46), F_EL) + 10, y, class: "bt" }, to.length ? "→ " + to.join(" / ") : "→ queued, no change"));
      band.append(g);
    });
    layers.ph.append(band);
    for (const e of L.edges) {
      if (!e.spine) continue;
      const gm = geom(e);
      const path = el("path", { d: gm.d, class: "ed spine", "marker-end": "url(#arr-spine)" });
      layers.edge.append(path);
      const txt = VIA.get(e.b) || "";
      let lbl = null;
      if (txt) { lbl = el("g", { class: "el sp" }); lbl.append(el("text", { x: gm.lx, y: gm.ly, "text-anchor": "middle" }, txt)); layers.lbl.append(lbl); }
      edgeEls.set(e.key, { path, lbl, e });
    }
    for (const e of L.edges) {
      if (e.spine) continue;
      const gm = geom(e);
      const path = el("path", { d: gm.d, class: `ed by-${byOf(e.ts)}`, "marker-end": "url(#arr)" });
      layers.edge.append(path);
      const txt = e.ts.length ? (e.ts[0].via === e.a ? e.ts[0].branch : shortEv(e.ts[0])) + (e.ts.length > 1 ? `  +${e.ts.length - 1}` : "") : "";
      let lbl = null;
      if (txt) { lbl = el("g", { class: "el" }); lbl.append(el("text", { x: gm.lx, y: gm.ly, "text-anchor": gm.anchor || "middle" }, txt)); layers.lbl.append(lbl); }
      edgeEls.set(e.key, { path, lbl, e });
    }
    applyCam(); paint();
  }
  function badge(id, text, cls = "badge") {
    const g = nodeEls.get(id), p = L.pos.get(id); if (!g || !p) return;
    const w = Math.max(18, measure(text, '600 10.5px "IBM Plex Mono"') + 10), b = el("g", { class: cls }), x = cls === "badge" ? p.x - 6 : p.x + p.w - w + 6;
    b.append(el("rect", { x, y: p.y - 8, width: w, height: 16, rx: 8 }));
    b.append(el("text", { x: x + w / 2, y: p.y + 3.5, "text-anchor": "middle" }, text));
    if (cls.startsWith("dq")) b.append(el("title", {}, "A product call that needs your answer"));
    g.append(b);
  }
  function paint() {
    svg.classList.toggle("v-mode", state.mode === "review");
    for (const g of nodeEls.values()) { g.classList.remove("sel", "hl", "now"); g.querySelectorAll(".badge,.dq").forEach(b => b.remove()); }
    for (const { path, lbl, e } of edgeEls.values()) { path.classList.remove("hot"); path.setAttribute("marker-end", e.spine ? "url(#arr-spine)" : "url(#arr)"); lbl?.classList.remove("hot", "lab"); }
    layers.xr.textContent = "";
    const hotEdge = (a, b, label, via) => {
      if (via && L.pos.has(via)) { hotEdge(a, via, false); hotEdge(via, b, label); return; }
      const ra = rep(a), rb = rep(b); if (ra === rb) return;
      let x = edgeEls.get(ra + ">" + rb);
      if (!x && L.pos.has(ra) && L.pos.has(rb)) { const e = { key: ra + ">" + rb, a: ra, b: rb, ts: [] }, path = el("path", { d: geom(e).d, class: "ed by-system" }); layers.xr.append(path); x = { path, lbl: null, e }; }
      if (x) { x.path.classList.add("hot"); x.path.setAttribute("marker-end", "url(#arr-hot)"); if (label) x.lbl?.classList.add("hot", "lab"); }
    };
    const hl = id => nodeEls.get(rep(id))?.classList.add("hl");
    let focusing = false;
    if (state.flow) {
      focusing = true;
      const f = state.flow, marks = new Map();
      f.steps.forEach((id, i) => { hl(id); const r = rep(id); if (!marks.has(r)) marks.set(r, []); marks.get(r).push(i + 1); if (i) { const t = M.transitions.find(t => t.from === f.steps[i - 1] && t.to === id && t.via); hotEdge(f.steps[i - 1], id, i === state.step, t?.via); if (t?.via) hl(t.via); } });
      for (const [id, ns] of marks) badge(id, ns.length > 2 ? `${ns[0]}·${ns[1]}·…` : ns.join("·"));
      nodeEls.get(rep(f.steps[state.step]))?.classList.add("now");
    } else if (state.hot?.length) { focusing = true; state.hot.forEach(hl); }
    if (state.sel && !state.flow) {
      focusing = true;
      const r = state.sel;
      nodeEls.get(r)?.classList.add("sel", "hl");
      for (const t of M.transitions) {
        if (t.global) continue;
        if (rep(t.from) === r && rep(t.to) !== r) { hotEdge(t.from, t.to, true, t.via); hl(t.to); if (t.via) hl(t.via); }
        if (rep(t.to) === r && rep(t.from) !== r) { hotEdge(t.from, t.to, false, t.via); hl(t.from); }
        if (t.via === r) { hotEdge(r, t.to, true); hl(t.to); hl(t.from); }
      }
    }
    if (state.mode === "plan" && !state.flow) for (const id of nodeEls.keys()) { const n = callsOn(id).filter(d => groupOf(d) === "open").length; if (n) badge(id, n > 1 ? `?${n}` : "?", "dq q-open"); }
    svg.classList.toggle("focusing", focusing);
    for (const { ph, sub } of phaseEls) {
      const n = ph.ids.filter(id => S.get(id)).length, open = new Set(ph.ids.flatMap(callsOn).filter(d => groupOf(d) === "open")).size;
      sub.innerHTML = `${n} states${open ? ` · <tspan class="open">${open} for you</tspan>` : ""}`;
    }
  }
  const cv = $("#canvas"), cam = { x: 0, y: 0, k: 1 };
  const applyCam = () => { world.setAttribute("transform", `translate(${cam.x},${cam.y}) scale(${cam.k})`); svg.classList.toggle("far", cam.k < 0.42); };
  let tid = 0;
  const tween = (to, ms = 440) => {
    const from = { ...cam }, t0 = performance.now(), id = ++tid;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) ms = 0;
    const step = now => { if (id !== tid) return; const f = ms ? Math.min(1, (now - t0) / ms) : 1, e = 1 - Math.pow(1 - f, 3);
      cam.x = from.x + (to.x - from.x) * e; cam.y = from.y + (to.y - from.y) * e; cam.k = from.k + (to.k - from.k) * e; applyCam(); if (f < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };
  const free = () => {
    const narrow = innerWidth < 760, r = $("#side").getBoundingClientRect(), l = 0;
    return { x: l + 12, y: 64, w: (narrow ? innerWidth : r.left) - l - 24, h: (narrow ? innerHeight * 0.5 : innerHeight) - 76 };
  };
  const center = (cx, cy, k, ms) => { const f = free(); tween({ k, x: f.x + f.w / 2 - cx * k, y: f.y + f.h / 2 - cy * k }, ms); };
  const fitBox = (b, pad = 32, maxK = 1.1, ms) => { const f = free(), k = Math.max(0.12, Math.min(maxK, (f.w - 2 * pad) / b.w, (f.h - 2 * pad) / b.h)); center(b.x + b.w / 2, b.y + b.h / 2, k, ms); };
  const fitAll = ms => fitBox({ x: -24, y: L.Y0, w: L.W + 48, h: L.H - L.Y0 }, 20, 1.1, ms);
  const open = () => { const f = free(), k = Math.min(1, (f.w - 40) / (L.W + 48), (f.h - 40) / (L.H - L.Y0));
    if (k >= 0.5) return fitAll(0);
    const kk = Math.max(0.5, Math.min(0.75, (f.h - 40) / (L.H - L.Y0))); cam.k = kk; cam.x = f.x + 16 + 24 * kk; cam.y = f.y + f.h / 2 - ((L.Y0 + L.H) / 2) * kk; applyCam(); };
  const fitIds = ids => { const ps = [...new Set(ids.map(rep))].map(id => L.pos.get(id)).filter(Boolean); if (!ps.length) return;
    const x = Math.min(...ps.map(p => p.x)), y = Math.min(...ps.map(p => p.y)); fitBox({ x, y, w: Math.max(...ps.map(p => p.x + p.w)) - x, h: Math.max(...ps.map(p => p.y + p.h)) - y }, 60, 1, 480); };
  const follow = id => {
    const p = L.pos.get(rep(id)); if (!p) return;
    const f = free(), k = Math.max(cam.k, 0.9), sx = p.x * k + cam.x, sy = p.y * k + cam.y;
    if (k !== cam.k || sx < f.x + 20 || sy < f.y + 20 || sx + p.w * k > f.x + f.w - 20 || sy + p.h * k > f.y + f.h - 20) center(p.x + p.w / 2, p.y + p.h / 2, k, 480);
  };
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
      tid++; const [a, b] = [...pointers.values()], k = Math.min(3, Math.max(0.12, drag.k * Math.hypot(a.x - b.x, a.y - b.y) / drag.pinch));
      cam.x = drag.mx - (drag.mx - drag.cx) * (k / drag.k); cam.y = drag.my - (drag.my - drag.cy) * (k / drag.k); cam.k = k; applyCam(); return;
    }
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!dragged && Math.hypot(dx, dy) > 4) { dragged = true; tid++; cv.classList.add("dragging"); cv.setPointerCapture(e.pointerId); }
    if (dragged) { cam.x = drag.cx + dx; cam.y = drag.cy + dy; applyCam(); }
  });
  const up = e => { pointers.delete(e.pointerId); if (!pointers.size) { drag = null; cv.classList.remove("dragging"); } };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  const zoomAt = (mx, my, k) => { k = Math.min(3, Math.max(0.12, k)); cam.x = mx - (mx - cam.x) * (k / cam.k); cam.y = my - (my - cam.y) * (k / cam.k); cam.k = k; applyCam(); };
  cv.addEventListener("wheel", e => {
    e.preventDefault(); tid++;
    const pinch = e.ctrlKey || e.metaKey, mouse = e.deltaMode !== 0 || (Math.abs(e.deltaY) >= 50 && e.deltaX === 0 && Number.isInteger(e.deltaY));
    if (pinch || mouse) zoomAt(e.clientX, e.clientY, cam.k * Math.exp(-e.deltaY * (pinch ? 0.01 : 0.0018)));
    else { cam.x -= e.deltaX; cam.y -= e.deltaY; applyCam(); }
  }, { passive: false });
  const setEdges = on => { if (state.edges === on) return; state.edges = on; layout(); render(); if (state.sel) follow(state.sel); };
  const hit = t => {
    if (t.closest("[data-edges]")) return setEdges(true);
    const n = t.closest("[data-id]");
    if (!n) return state.flow ? null : select(null);
    const id = n.getAttribute("data-id");
    if (state.flow) { const i = state.flow.steps.findIndex(s => rep(s) === id); if (i >= 0) return goStep(i); closeFlow(false); }
    select(id);
  };
  svg.addEventListener("click", e => { if (dragged) { dragged = false; return; } hit(e.target); });
  svg.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); hit(e.target); } });
  $("#fit").addEventListener("click", () => fitAll(420));
  const cropRO = new ResizeObserver(es => es.forEach(e => {
    const c = e.target, [x, y, w, h] = c.dataset.crop.split(",").map(Number), cw = c.clientWidth, ch = c.clientHeight, k = Math.min(cw / w, ch / h);
    c.firstElementChild.style.transform = `scale(${k}) translate(${(cw - w * k) / 2 / k - x}px,${(ch - h * k) / 2 / k - y}px)`;
  }));
  const crop = (html, box = [0, 0, 640, 400]) => `<div class="crop" data-crop="${box.join(",")}"><div class="cin">${html}</div></div>`;
  const TABS = [
    { id: "summary", t: "Summary", keys: k => k.startsWith("understood:") || k.startsWith("scale:") },
    { id: "examples", t: "Examples", keys: k => k.startsWith("example:") },
    { id: "product", t: "Product", keys: k => k.startsWith("decision:") && !k.startsWith("decision:d-eng-") },
    { id: "code", t: "Code", keys: k => k.startsWith("decision:d-eng-") || k.startsWith("module:") || k.startsWith("work:") },
    { id: "checks", t: "Checks", keys: k => k.startsWith("requirement:") },
  ];
  const noteBox = key => `<textarea class="note" data-note="${key}" rows="2" placeholder="Comment for Claude. Empty means fine.">${esc(FB.draftOf(key))}</textarea>`;
  const item = (key, head, body, hot = []) => {
    const open = state.open === key, f = FB.get(key) || {};
    return `<div class="it${open ? " open" : ""}${f.note || f.choice != null ? " has" : ""}" data-k="${key}" data-hot='${esc(JSON.stringify(hot))}'>
      <button class="ih" aria-expanded="${open}">${head}<span class="cv">${icon("down")}</span></button>
      ${open ? `<div class="ibody">${body()}${noteBox(key)}</div>` : f.note ? `<div class="cm">${esc(f.note)}</div>` : ""}</div>`;
  };
  const line = (key, html) => {
    const c = FB.get(key)?.note, open = state.open === key;
    return `<div class="uln${c ? " has" : ""}${open ? " open" : ""}" data-l="${key}"><div class="lt">${html}</div><span class="ci" title="Comment">${icon("comment")}</span>
      ${open ? noteBox(key) : c ? `<div class="cm">${esc(c)}</div>` : ""}</div>`;
  };
  const chips = ids => { const u = [...new Set(ids.map(rep))].filter(id => L.pos.has(id) && L.pos.get(id).t !== "head" && S.get(id)); return u.length ? `<div class="chips">${u.map(id => `<button class="chip" data-go="${id}">${esc(S.get(id).label)}</button>`).join("")}</div>` : ""; };
  const where = ids => ids.length ? `<div class="where"><button class="lnk" data-fit='${esc(JSON.stringify(ids))}'>${icon("where")}Show on the chart</button>${chips(ids)}</div>` : "";
  const pickOf = d => { const x = DX.get(d.id), f = FB.get("decision:" + d.id); return f?.choice != null ? x.options[f.choice] : x.options[x.pick]; };

  const decision = d => {
    const x = DX.get(d.id), f = FB.get("decision:" + d.id) || {}, g = groupOf(d), yours = f.choice != null && f.choice !== x.pick;
    const head = `<span class="ht"><b>${esc(d.question)}</b><span class="pk${yours ? " yours" : ""}">${icon("arrow")}<span>${esc(pickOf(d))}</span>${yours ? `<em>your pick</em>` : ""}</span></span>`;
    const body = () => `${x.ctx ? `<p class="ctx">${esc(x.ctx)}</p>` : ""}
      <div class="opts">${x.options.map((o, j) => { const info = x.opts[j] || {}, mine = f.choice != null ? f.choice === j : g !== "open" && x.pick === j;
        return `<button class="opt${mine ? " mine" : ""}" data-pick="${j}" aria-pressed="${mine}">${info.shot ? crop(info.shot.html, info.shot.crop) : ""}<span class="ob"><b>${esc(o)}</b>
          ${j === x.pick ? `<span class="otag">${d.answered ? "Decided" : "My pick"}</span>` : ""}${f.choice === j && j !== x.pick ? `<span class="otag you">Your pick</span>` : ""}
          ${info.sees ? `<span class="os">${esc(info.sees)}</span>` : ""}${info.cost ? `<span class="oc"><em>Cost</em> ${esc(info.cost)}</span>` : ""}</span></button>`; }).join("")}</div>
      ${d.why ? `<p class="whyp"><b>Why${d.answered ? "" : " I pick it"}:</b> ${esc(d.why)}</p>` : ""}${d.answered ? `<p class="meta">Decided ${esc(d.answered)}.</p>` : ""}
      ${where(d.state_ids || [])}`;
    return item("decision:" + d.id, head, body, d.state_ids || []);
  };
  const capOf = s => esc(s.caption) + (s.note ? ` <small class="meta">${esc(s.note)}</small>` : "");
  const statusIcon = st => `<i class="rs r-${st}" title="${RS[st]}">${st === "passed" ? icon("check") : st === "failed" ? "!" : "–"}</i>`;
  const stepStatus = s => !s ? "open" : s.ok === true ? "passed" : s.ok === false ? "failed" : "shown";
  const reqItem = r => {
    const st = reqStatus(r);
    const head = `${state.mode === "review" ? statusIcon(st) : ""}<span class="ht"><span>${esc(r.text)}</span>${state.mode === "review" && r.fails ? `<em class="bad">${esc(r.fails)}</em>` : ""}</span>`;
    const body = () => {
      const steps = (r.steps || []).map(k => ({ k, s: STEPS.get(k) }));
      return `<p class="ctx">${HOWL[r.how]}</p>
        ${steps.length ? `<ol class="steps">${steps.map(({ k, s }) => `<li>${statusIcon(stepStatus(s))}<span>${(s ? capOf(s) : esc(k))}</span></li>`).join("")}</ol>` : ""}
        ${where(r.states || [])}`;
    };
    return item("requirement:" + r.id, head, body, r.states || []);
  };
  const topicItem = id => { const d = M.decisions.find(d => d.id === id); if (d) return decision(d); const r = M.requirements.find(r => r.id === id); return r ? reqItem(r) : ""; };
  const exampleItem = x => {
    const topics = new Set(x.steps.flatMap(s => s.topics || []));
    const head = `<span class="ht"><b>${esc(x.title)}</b><span class="pk"><span>${esc(x.who)}</span></span></span><span class="how">${x.steps.length} steps</span>`;
    const body = () => `<p class="ctx">${esc(x.setup)}</p><button class="btn primary play" data-play="${x.id}">${icon("next")}Play on the chart</button>
      <ol class="story">${x.steps.map((s, i) => `<li><button class="lnk" data-play="${x.id}" data-at="${i}">${esc(S.get(s.state)?.label || s.state)}</button><span>${esc(s.says)}</span></li>`).join("")}</ol>
      ${topics.size ? `<h4>Topics it brings in</h4><div class="chips">${[...topics].map(t => `<span class="chip tp">${esc(M.decisions.find(d => d.id === t)?.question || M.requirements.find(r => r.id === t)?.text || t)}</span>`).join("")}</div>` : ""}`;
    return item("example:" + x.id, head, body, x.steps.map(s => s.state));
  };
  const wTitle = w => w.title || w.goal || w.id;
  const workItem = w => {
    const head = `<span class="wn">${M.work.indexOf(w) + 1}</span><span class="ht"><b>${esc(wTitle(w))}</b></span>${w.size ? `<span class="how">${esc(w.size)}</span>` : ""}`;
    const body = () => `${w.depends?.length ? `<p class="meta">After ${w.depends.map(id => esc(wTitle(M.work.find(o => o.id === id) || { id }).split(":")[0])).join(", ")}</p>` : ""}${w.notes ? `<p class="ctx">${esc(w.notes)}</p>` : ""}${w.owns?.length ? `<h4>Files</h4><ul class="files">${w.owns.map(o => `<li>${esc(o)}</li>`).join("")}</ul>` : ""}
      ${w.interface ? `<h4>Interface</h4><pre>${esc(w.interface)}</pre>` : ""}${w.tests ? `<h4>Tests</h4><p class="ctx">${esc(w.tests)}</p>` : ""}${w.modules?.length ? `<h4>Builds modules</h4><ul class="files">${w.modules.map(id => `<li>${esc(M.modules?.find(m => m.id === id)?.job || id)}</li>`).join("")}</ul>` : ""}${where(w.states || [])}`;
    return item("work:" + w.id, head, body, w.states || []);
  };
  const ASKS = [["job", "The general job"], ["callers", "Next callers"], ["load", "At 1M users"], ["implied", "What it implies"]];
  const beyond = () => (M.scale || []).length ? `<section><h3>Beyond what you asked</h3><p class="lede">What I checked past your words. Click a line that is off.</p>${ASKS.map(([ask, title]) => {
    const list = M.scale.filter(s => s.ask === ask);
    return list.length ? `<h4 class="sub">${title}</h4>${list.map(s => line("scale:" + s.id, `<span class="ud">${esc(s.text)}</span>${s.decision ? ` <button class="lnk" data-dec="${esc(s.decision)}">Your call${icon("arrow")}</button>` : ""}`)).join("")}` : "";
  }).join("")}</section>` : "";
  const checkResult = () => {
    if (!CH.length) return `<section><p class="pcheck">${icon("check")}Plan check passed</p></section>`;
    const gates = [...new Set(CH.map(p => p.gate))];
    return `<section class="ask"><h3>Plan check <span class="n">${CH.length} problem${CH.length > 1 ? "s" : ""}</span></h3>${gates.map(g => `<h4 class="sub">${esc(g)}</h4><ul class="plist">${CH.filter(p => p.gate === g).map(p => `<li><b>${esc(p.id)}</b> ${esc(p.problem)}</li>`).join("")}</ul>`).join("")}</section>`;
  };
  const moduleItem = m => {
    const head = `<span class="ht"><b>${esc(m.job)}</b></span><span class="how">${esc(m.owner)}</span>`;
    const list = (title, xs) => xs?.length ? `<h4>${title}</h4><ul class="files">${xs.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
    const body = () => `<h4>Interface</h4><pre>${esc(m.interface)}</pre><h4>Hides</h4><p class="ctx">${esc(m.hides)}</p>${m.why ? `<p class="ctx"><b>${esc(m.owner === "new" ? "Why new" : "Why reused")}:</b> ${esc(m.why)}</p>` : ""}
      ${list("Callers", m.callers)}${list("Next callers", m.next_callers)}
      ${m.twice ? `<h4>Two shapes, one kept</h4><p class="ctx">A: ${esc(m.twice.a)}</p><p class="ctx">B: ${esc(m.twice.b)}</p><p class="ctx"><b>Kept:</b> ${esc(m.twice.kept)}</p>` : ""}
      ${m.stores ? `<h4>Stores</h4><p class="ctx">${esc(m.stores.what || "")}</p><p class="meta">Growth: ${esc(m.stores.growth || "")} · Kept: ${esc(m.stores.retention || "")}</p>` : ""}
      ${list("Calls", (m.calls || []).map(c => `${c.to}: ${c.cost}`))}`;
    return item("module:" + m.id, head, body, []);
  };
  const ACROSS = "Across the flow";
  const phaseOf = ids => { for (const id of ids || []) { const p = L.phases.find(ph => ph.ids.includes(rep(id))); if (p) return p.label; } return ACROSS; };
  const subs = (list, f, keyOf, order) => {
    const m = new Map(); for (const x of list) { const k = keyOf(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); }
    if (m.size === 1) return `<p class="lede">All ${esc([...m.keys()][0].toLowerCase())}.</p><div class="items">${list.map(f).join("")}</div>`;
    return order.filter(k => m.has(k)).map(k => { const ph = L.phases.find(p => p.label === k);
      return `<h4 class="sub"${ph ? ` data-hot='${esc(JSON.stringify(ph.ids))}'` : ""}>${esc(k)} <span class="n">${m.get(k).length}</span></h4><div class="items">${m.get(k).map(f).join("")}</div>`; }).join("");
  };
  const byPhase = idsOf => [x => phaseOf(idsOf(x)), [...L.phases.map(p => p.label), ACROSS]];
  const group = (title, list, f, note, split) => list.length ? `<section${title.includes("flag") ? ` class="ask"` : ""}><h3>${title} <span class="n">${list.length}</span></h3>${note ? `<p class="lede">${note}</p>` : ""}${split ? subs(list, f, ...split) : `<div class="items">${list.map(f).join("")}</div>`}</section>` : "";
  const decIds = d => d.state_ids || [];

  const glance = (tab, title, text, warn) => `<button class="gl" data-tab="${tab}"><span class="gt"><b>${title}</b><span>${text}</span></span>${warn ? `<em>${warn}</em>` : ""}${icon("next")}</button>`;
  const tabBody = {
    summary() {
      const fn = M.requirements.filter(r => r.kind === "functional").length, nf = M.requirements.length - fn;
      if (state.mode === "review") {
        if (!B?.steps) return `<section><h2>Nothing is built yet</h2><p class="lede">When a build run is attached, this tab shows which checks passed and which screens failed.</p></section>`;
        const ids = [...L.pos.keys()].filter(id => S.get(id) && !isDec(id)), bad = ids.filter(id => verdict(id) === "bad"), none = ids.filter(id => verdict(id) === "away");
        const by = st => M.requirements.filter(r => reqStatus(r) === st).length;
        const n = ok => B.steps.filter(s => s.ok === ok).length;
        return `<section><h2>Build</h2><p class="lede">${n(true)} proof checks passed, ${n(false)} failed, ${n(null)} only shown.</p>
          <div class="glance">${glance("checks", "Checks", `${by("passed")} passed · ${by("open") + by("shown")} not proven`, by("failed") ? `${by("failed")} failed` : "")}</div></section>
          ${bad.length ? `<section><h3>Screens that failed <span class="n">${bad.length}</span></h3>${chips(bad)}</section>` : ""}
          ${none.length ? `<section><h3>Screens no proof reached <span class="n">${none.length}</span></h3>${chips(none)}</section>` : ""}`;
      }
      return `<section><h2>What I understood</h2><p class="lede">Click a line that is off and say what is wrong.</p>${M.understood.map((u, i) => line("understood:" + u.id, `<b class="uh"><span>${i + 1}</span>${esc(u.short || "")}</b><span class="ud">${esc(u.text)}</span>`)).join("")}</section>
        ${beyond()}
        <section><h3>The plan</h3><div class="glance">
          ${glance("examples", "Examples", `${(M.examples || []).map(x => x.who.split(" ")[0]).join(", ")} walk${(M.examples || []).length === 1 ? "s" : ""} the flow, step by step`)}
          ${glance("product", "Product", `${CALLS.length} calls · ${CALLS.filter(d => groupOf(d) === "done").length} decided by you`, openCalls().length ? `${openCalls().length} for you` : "")}
          ${glance("code", "Code", `${ENG.length} choices · ${(M.work || []).length} work packages`)}
          ${glance("checks", "Checks", `${fn} it does · ${nf} it is`)}</div></section>`;
    },
    examples() {
      return `<p class="lede tl">Real people going through the flow, step by step. Play one to walk it on the chart.</p>
        <section><div class="items">${(M.examples || []).map(exampleItem).join("")}</div></section>`;
    },
    product() {
      const by = g => CALLS.filter(d => groupOf(d) === g);
      return `<p class="lede tl">What a person sees and does. Open a row to see the options.</p>
        ${group(`${icon("flag")}Needs your answer`, by("open"), decision)}${group("My picks", by("mine"), decision, "These stand unless you comment or pick another option.", byPhase(decIds))}${group("Decided by you", by("done"), decision)}`;
    },
    code() {
      const by = g => ENG.filter(d => groupOf(d) === g);
      return `${checkResult()}<p class="lede tl">How it is built. I make these calls; they are here so you can see them.</p>
        ${group("My choices", [...by("open"), ...by("mine")], decision, "", byPhase(decIds))}${group("Decided with you", by("done"), decision)}${group("Modules", M.modules || [], moduleItem, "Each module hides one decision behind a small interface.")}${group("Build order", M.work || [], workItem, "Each package is one PR with its own tests.")}`;
    },
    checks() {
      if (state.mode === "review") return ["failed", "open", "shown", "passed"].map(st => group(RS[st], M.requirements.filter(r => reqStatus(r) === st), reqItem)).join("");
      const how = [r => HOWG[r.how], Object.values(HOWG)];
      return `<p class="lede tl">What must be true when it ships, and how I prove it.</p>
        ${group("It does", M.requirements.filter(r => r.kind === "functional"), reqItem, "", how)}${group("It is", M.requirements.filter(r => r.kind === "nonfunctional"), reqItem, "", how)}`;
    },
  };

  function storyPanel() {
    const f = state.flow, st = f.ex.steps[state.step], id = st.state, data = { ...f.ex.data, ...st.data };
    return `<div class="fstep"><button class="btn small icon" id="fprev" aria-label="Previous step">${icon("prev")}</button><span><b>${esc(f.ex.title)}</b><br>Step ${state.step + 1} of ${f.ex.steps.length} · ← → to move</span><button class="btn small icon" id="fnext" aria-label="Next step">${icon("next")}</button></div>
      <div class="big">${isDec(id) ? `<div class="decbig">${esc(S.get(id).label)}</div>` : `<div class="bmock"><div class="cin">${Screens.html(id, data)}</div></div>`}</div>
      <section><p class="who">${esc(f.ex.who)}</p><p class="says">${esc(st.says)}</p><p class="meta"><button class="lnk" data-go="${rep(id)}">${esc(S.get(id)?.label || id)}</button> · ${esc(subOf(id))}</p></section>
      ${(st.topics || []).length ? `<section><h3>At this step</h3><div class="items">${st.topics.map(topicItem).join("")}</div></section>` : ""}`;
  }
  function decisionPanel(id) {
    const s = S.get(id), out = M.transitions.filter(t => t.via === id);
    return `<section><p class="meta">Decision after <button class="lnk" data-go="${rep(s.from)}">${esc(S.get(s.from).label)}</button></p><h2 class="dq2">${esc(s.label)}</h2></section>
      <section><h3>Branches <span class="n">${out.length}</span></h3><div class="outs">${out.map(t => `<button class="out" data-go="${rep(t.to)}"><span><b>${esc(t.branch)}</b> · ${esc(t.event)}</span>${icon("arrow")}<b>${esc(S.get(t.to).label)}</b></button>`).join("")}</div></section>
      ${group("Product calls here", callsOn(id), decision)}`;
  }
  function screenPanel(id) {
    if (state.flow) return storyPanel();
    if (isDec(id)) return decisionPanel(id);
    const s = S.get(id), shot = state.mode === "review" ? shotOf(id) : null, fr = framesOf(id);
    const outs = [...new Map(M.transitions.filter(t => rep(t.from) === id && rep(t.to) !== id && S.get(rep(t.to))).map(t => [rep(t.to), t])).values()];
    return `<div class="big">${shot ? `<img src="${esc(shot.img)}" alt="">` : `<div class="bmock"><div class="cin">${Screens.html(id)}</div></div>${state.mode === "review" ? `<span class="nopic">No picture: plan mock</span>` : ""}`}</div>
      <section><h2>${esc(s.label)}</h2><p class="meta">${esc(subOf(id))}</p>${s.sees ? line("state:" + id, esc(s.sees)) : ""}
        ${state.mode === "review" ? fr.length ? `<ol class="steps">${fr.map(f => `<li>${statusIcon(stepStatus(f))}<span>${capOf(f)}</span></li>`).join("")}</ol>` : `<p class="lede">No proof step reaches this screen yet.</p>` : ""}</section>
      ${group("Checks here", reqsOn(id), reqItem)}${state.mode === "plan" ? group("Product calls here", callsOn(id), decision) : ""}
      ${outs.length ? `<section><h3>Ways out</h3><div class="outs">${outs.map(t => `<button class="out" data-go="${rep(t.to)}"><span>${esc(t.event)}</span>${icon("arrow")}<b>${esc(S.get(rep(t.to)).label)}</b></button>`).join("")}</div></section>` : ""}`;
  }

  function renderSide() {
    const body = $("#sbody"), top = body.scrollTop, id = state.flow ? rep(state.flow.steps[state.step]) : state.sel;
    $("#tabs").innerHTML = TABS.map((t, i) => {
      const n = t.id === "product" && state.mode === "plan" ? openCalls().length : t.id === "checks" && state.mode === "review" ? M.requirements.filter(r => reqStatus(r) === "failed").length : 0, c = FB.count(t.keys);
      return `<button role="tab" data-tab="${t.id}" aria-selected="${!id && state.tab === t.id}" title="${t.t} (${i + 1})">${t.t}${n ? `<span class="tn">${n}</span>` : ""}${c ? `<span class="tcm" title="${c} comment${c > 1 ? "s" : ""}">${icon("comment")}${c}</span>` : ""}</button>`;
    }).join("");
    body.innerHTML = id ? `<div class="crumb"><button class="lnk" id="back">${icon("prev")}${TABS.find(t => t.id === state.tab).t}</button></div>${screenPanel(id)}` : tabBody[state.tab]();
    body.scrollTop = state.keep ? top : 0;
    state.keep = false;
    body.querySelectorAll(".bmock .cin").forEach(c => { const w = c.parentElement.clientWidth; c.style.transform = `scale(${w / 640})`; c.parentElement.style.height = `${400 * w / 640}px`; });
    body.querySelectorAll(".crop").forEach(c => cropRO.observe(c));
    const i = TABS.findIndex(t => t.id === state.tab), nx = TABS[i + 1];
    const on = FB.get("review")?.approved, c = FB.count(() => true);
    $("#sfoot").innerHTML = `${STORE === "inbox" ? "" : on ? `<span class="ok">${icon("check")}Approved</span><button class="lnk" data-appr>Undo</button>` : `<button class="btn primary" data-appr>Approve the ${state.mode === "plan" ? "plan" : "build"}</button>`}
      <small>${c ? `${c} comment${c > 1 ? "s" : ""}. ` : ""}No comment means fine.</small>${!id && nx ? `<button class="btn ghost nx" data-tab="${nx.id}">${nx.t}${icon("next")}</button>` : ""}`;
  }
  const side = $("#side");
  side.addEventListener("click", e => {
    const t = e.target;
    const tab = t.closest("[data-tab]"); if (tab) { state.tab = tab.dataset.tab; state.open = null; state.sel = null; closeFlow(false); paint(); renderSide(); return; }
    if (t.closest("[data-appr]")) { FB.set("review", { approved: !FB.get("review")?.approved }); return; }
    const go = t.closest("[data-go]"); if (go) { closeFlow(false); select(go.dataset.go); return; }
    const fit = t.closest("[data-fit]"); if (fit) { fitIds(JSON.parse(fit.dataset.fit)); return; }
    const dec = t.closest("[data-dec]"); if (dec) { const id = dec.dataset.dec; state.tab = DX.get(id)?.eng ? "code" : "product"; closeFlow(false); state.sel = null; state.open = "decision:" + id; state.hot = null; paint(); renderSide(); return; }
    const pick = t.closest("[data-pick]"); if (pick) { const key = pick.closest(".it").dataset.k, j = +pick.dataset.pick; state.keep = true; FB.set(key, { choice: j === FB.get(key)?.choice ? null : j }); return; }
    const pl = t.closest("[data-play]"); if (pl) { play(pl.dataset.play, +(pl.dataset.at || 0)); return; }
    if (t.closest("#back")) { closeFlow(false); select(null); return; }
    if (t.closest("#fprev")) return goStep(state.step - 1);
    if (t.closest("#fnext")) return goStep(state.step + 1);
    const ih = t.closest(".ih"); if (ih) { const k = ih.parentElement.dataset.k; state.open = state.open === k ? null : k; state.keep = true; renderSide(); return; }
    const ln = t.closest(".uln"); if (ln && !t.closest("textarea")) { const k = ln.dataset.l; state.open = state.open === k ? null : k; state.keep = true; renderSide(); side.querySelector(".uln.open textarea")?.focus(); }
  });
  side.addEventListener("focusout", e => {
    const ta = e.target.closest?.("textarea[data-note]"); if (!ta) return;
    const key = ta.dataset.note, v = ta.value.trim();
    if (v === (FB.get(key)?.note || "")) FB.draft(key, null);
    else { state.keep = true; FB.set(key, { note: v }).then(ok => { if (ok) FB.draft(key, null); }); }
    if (ta.closest(".uln") && state.open === key) setTimeout(() => { if (state.open === key && !document.activeElement?.closest?.(".uln.open")) { state.open = null; state.keep = true; renderSide(); } }, 0);
  });
  side.addEventListener("input", e => { const ta = e.target.closest?.("textarea[data-note]"); if (ta) FB.draft(ta.dataset.note, ta.value); });
  side.addEventListener("keydown", e => { const ta = e.target.closest?.("textarea[data-note]"); if (ta && (e.key === "Escape" || (e.key === "Enter" && (e.metaKey || e.ctrlKey || (ta.closest(".uln") && !e.shiftKey))))) { e.preventDefault(); ta.blur(); } });
  side.addEventListener("mouseover", e => { const it = e.target.closest?.("[data-hot]"), h = it ? JSON.parse(it.dataset.hot) : []; const v = h.length ? h : null; if (JSON.stringify(v) !== JSON.stringify(state.hot)) { state.hot = v; paint(); } });
  side.addEventListener("mouseleave", () => { if (state.hot) { state.hot = null; paint(); } });

  function select(id) {
    state.sel = id ? rep(id) : null; state.open = null; state.hot = null;
    paint(); renderSide();
    if (state.sel) follow(state.sel);
  }
  function play(id, at = 0) {
    const ex = (M.examples || []).find(x => x.id === id); if (!ex) return;
    state.tab = "examples"; state.flow = { id, ex, steps: ex.steps.map(s => s.state) }; goStep(at);
  }
  function closeFlow(redraw = true) { if (!state.flow) return; state.flow = null; if (redraw) select(null); }
  function goStep(i) {
    if (!state.flow) return;
    state.step = Math.max(0, Math.min(state.flow.steps.length - 1, i));
    const id = state.flow.steps[state.step];
    if (edgeHidden(id)) setEdges(true);
    state.sel = rep(id); state.open = null;
    paint(); renderSide(); follow(id);
  }
  addEventListener("keydown", e => {
    if (e.target.closest?.("textarea, input")) return;
    if (state.flow && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); goStep(state.step + (e.key === "ArrowRight" ? 1 : -1)); }
    else if (e.key === "Escape") { closeFlow(false); select(null); }
    else if (/^[1-5]$/.test(e.key) && !e.metaKey && !e.ctrlKey && !e.altKey) { state.tab = TABS[+e.key - 1].id; closeFlow(false); select(null); }
  });

  const setMode = m => { state.mode = m; document.querySelectorAll("#mode button").forEach(b => b.setAttribute("aria-pressed", b.dataset.m === m)); render(); renderSide(); };
  document.querySelectorAll("#mode button").forEach(b => b.addEventListener("click", () => setMode(b.dataset.m)));

  let ready = false;
  FB.on(() => { if (ready && !document.activeElement?.closest?.("textarea")) { state.keep = true; renderSide(); paint(); } });
  (document.fonts?.ready || Promise.resolve()).then(() => {
    layout(); render(); setMode(state.mode); open(); $("#loading").remove(); ready = true;
    if (q.get("sel")) select(q.get("sel"));
    if (q.get("ex")) play(q.get("ex"), +(q.get("step") || 0));
  }).catch(e => { $("#loading").textContent = "This plan cannot be drawn: " + (e?.message || e); $("#loading").setAttribute("role", "alert"); });
})();
