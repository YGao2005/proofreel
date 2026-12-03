// The comment layer of the review inbox. The inbox server adds this script to the page that it shows in its frame:
// the frame has no origin of its own, so the inbox cannot reach into it. The script tells the inbox what the person
// picked, and draws the numbered pins of the comments. It never sends a decision: only the inbox page has the token.
// WHY: an IIFE inside an IIFE: the script is added to pages it does not know, so it declares no global name.
(() => {
const Comments = (() => {
  // The point (cx, cy) of a box, in the natural pixels of a picture of size nw x nh drawn into it with object-fit
  // `fit` (centered). Null when the point is outside the picture, for example in the bars of `contain`.
  function naturalPoint(box, nw, nh, fit, cx, cy) {
    if (!nw || !nh || !box.width || !box.height) return null;
    let scale = [box.width / nw, box.height / nh];
    if (fit === "contain" || fit === "scale-down") scale = Array(2).fill(Math.min(...scale, fit === "scale-down" ? 1 : Infinity));
    else if (fit === "cover") scale = Array(2).fill(Math.max(...scale));
    else if (fit === "none") scale = [1, 1];
    const w = nw * scale[0], h = nh * scale[1];
    const x = (cx - box.left - (box.width - w) / 2) / scale[0], y = (cy - box.top - (box.height - h) / 2) / scale[1];
    return x < 0 || y < 0 || x > nw || y > nh ? null : { x: Math.round(x), y: Math.round(y) };
  }

  // A CSS selector that finds el again in the same page: from the nearest ancestor with a unique id, by tag and place.
  // No classes, because a page changes them as it runs (a lit state, a pressed button).
  function selectorOf(el, unique = () => true) {
    const parts = [];
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const tag = node.localName;
      if (node.id && /^[A-Za-z][\w-]*$/.test(node.id) && unique(`#${node.id}`)) { parts.unshift(`#${node.id}`); break; }
      if (tag === "body" || tag === "html") { parts.unshift(tag); break; }
      let n = 1, more = false;
      for (let s = node.previousElementSibling; s; s = s.previousElementSibling) if (s.localName === tag) n++;
      for (let s = node.nextElementSibling; s && !more; s = s.nextElementSibling) more = s.localName === tag;
      parts.unshift(n > 1 || more ? `${tag}:nth-of-type(${n})` : tag);
    }
    return parts.join(" > ");
  }

  const quote = text => {
    const t = (text || "").replace(/\s+/g, " ").trim();
    return t ? ` "${t.length > 60 ? t.slice(0, 59) + "…" : t}"` : "";
  };
  // What the person picked, in a few words: a kind and the start of its text.
  function labelOf({ tag, role, text, svg, name, area }) {
    const kind = /^h[1-6]$/.test(tag) || role === "heading" ? "Heading"
      : tag === "a" || role === "link" ? "Link"
      : tag === "button" || role === "button" || role === "tab" ? "Button"
      : ["input", "textarea", "select"].includes(tag) ? "Field"
      : tag === "li" ? "List item" : tag === "p" ? "Paragraph" : tag === "td" || tag === "th" ? "Table cell"
      : tag === "tr" ? "Table row" : tag === "pre" || tag === "code" ? "Code" : tag === "canvas" ? "Canvas"
      : svg ? "Diagram part" : tag === "svg" ? "Diagram" : area ? "Area" : text ? "Text" : `The ${tag} box`;
    return kind + quote(name || text);
  }

  // Only the view part of a hash: a review page also writes the paused time (&t=12.3) there. A hash that names an
  // element of the page (#pricing) only scrolls to it, so it is no view: pins stay when a link jumps there.
  const viewOf = (hash, target = () => false) => {
    const view = (hash || "").replace(/[&?]t=[\d.]+/, "").replace(/^#$/, "");
    return view && target(view.slice(1)) ? "" : view;
  };

  if (typeof window === "undefined" || window.parent === window || window.__proofreelComments) {
    return { naturalPoint, selectorOf, labelOf, viewOf };
  }
  window.__proofreelComments = true;
  // A proofreel review page (its runs are in <script id="runs">) shows its last run when the hash names none.
  let runs = null;
  const lastRun = () => {
    if (runs === null) {
      try { const el = document.getElementById("runs"); runs = el && el.type === "application/json" ? JSON.parse(el.textContent).length : 0; } catch (err) { runs = 0; }
    }
    return runs ? `#run-${runs}` : "";
  };
  const view = () => viewOf(location.hash, id => { try { return !!document.getElementById(decodeURIComponent(id)); } catch (err) { return false; } }) || lastRun();

  const send = data => window.parent.postMessage({ proofreel: data.type, ...data }, "*");
  const host = document.createElement("proofreel-comments");
  host.setAttribute("style", "all: initial; position: fixed; inset: 0; pointer-events: none; z-index: 2147483647;");
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `<style>
    :host { all: initial; }
    .box { position: fixed; display: none; box-sizing: border-box; border: 2px solid #0962cc; border-radius: 4px;
      background: rgb(9 98 204 / .08); pointer-events: none; }
    .box span { position: absolute; left: -2px; bottom: 100%; margin-bottom: 2px; padding: 2px 6px; border-radius: 4px;
      background: #0962cc; color: #fff; font: 600 11px/14px system-ui, sans-serif; white-space: nowrap; }
    .pin { position: fixed; display: grid; place-items: center; min-width: 24px; height: 24px; padding: 0 5px;
      box-sizing: border-box; transform: translateY(-100%); border-radius: 12px 12px 12px 2px; border: 2px solid #fff;
      background: #0962cc; color: #fff; font: 600 12px/1 system-ui, sans-serif; cursor: pointer; pointer-events: auto;
      box-shadow: 0 2px 8px rgb(0 0 0 / .3); transition: transform 150ms; }
    .pin[hidden] { display: none; }
    .pin.draft { background: #fff; color: #0962cc; border-color: #0962cc; }
    .pin.flash { transform: translateY(-100%) scale(1.35); }
  </style><div class="box"><span></span></div><div class="pins"></div>`;
  const box = root.querySelector(".box"), pinsEl = root.querySelector(".pins");
  const cursor = document.createElement("style");
  cursor.textContent = "html.proofreel-commenting, html.proofreel-commenting * { cursor: crosshair !important; }";
  let on = false, editable = false, comments = [], draft = null, loop = 0, hovered = null;
  const clips = new WeakMap();

  const mount = () => {
    const full = document.fullscreenElement;
    (full && !["video", "img", "canvas", "iframe"].includes(full.localName) ? full : document.documentElement).append(host);
  };
  mount();
  document.addEventListener("fullscreenchange", mount);

  const media = el => ["img", "video", "canvas"].includes(el.localName);
  function pickAt(x, y) {
    const stack = document.elementsFromPoint(x, y).filter(e => e !== host && e !== document.documentElement);
    const big = stack.find(e => media(e) && e.getBoundingClientRect().width >= 64);
    let el = big || stack[0];
    if (el && el instanceof SVGElement && el.localName !== "svg") el = el.closest("a, text, g") || el;
    return el || null;
  }

  function pathOf(url) {
    if (!url) return "";
    if (url.startsWith("data:") || url.startsWith("blob:")) return "embedded";
    const u = new URL(url, location.href), base = location.pathname.replace(/[^/]*$/, "");
    if (u.host !== location.host) return u.href;
    return decodeURIComponent(u.pathname.startsWith(base) ? u.pathname.slice(base.length) : u.pathname);
  }

  function headingOf(el) {
    let found = "";
    for (const h of document.querySelectorAll("h1, h2, h3, h4, h5, h6, [role=heading]")) {
      if (h === el) continue;
      if (h.contains(el) || h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) found = h.textContent;
      else break;
    }
    return found.replace(/\s+/g, " ").trim();
  }

  function describe(el, x, y, selected) {
    const r = el.getBoundingClientRect(), tag = el.localName;
    const anchor = { tag, selector: selectorOf(el, s => document.querySelectorAll(s).length === 1), hash: view(),
      heading: headingOf(el), fx: r.width ? (x - r.left) / r.width : 0.5, fy: r.height ? (y - r.top) / r.height : 0.5 };
    const fit = getComputedStyle(el).objectFit;
    const at = (w, h, f) => { const p = naturalPoint(r, w, h, f, x, y); if (p) Object.assign(anchor, p, { w, h }); };
    if (tag === "img") {
      Object.assign(anchor, { kind: "image", src: pathOf(el.currentSrc || el.src), text: el.alt || el.title || "" });
      at(el.naturalWidth, el.naturalHeight, fit);
      anchor.label = anchor.src === "embedded" ? "Embedded image" : `Image ${anchor.src}`;
    } else if (tag === "video") {
      Object.assign(anchor, { kind: "video", src: pathOf(el.currentSrc || el.src), t: el.currentTime });
      at(el.videoWidth, el.videoHeight, fit);
      try { if (typeof window.proofreelMoment === "function") anchor.moment = String(window.proofreelMoment(el) || ""); } catch (err) {}
      anchor.label = `Video ${anchor.moment || `at ${el.currentTime.toFixed(1)} s`}`;
    } else if (selected) {
      Object.assign(anchor, { kind: "text", text: selected, label: `Text${quote(selected)}` });
    } else {
      const text = ["input", "textarea", "select"].includes(tag) ? "" : el.innerText || el.textContent || "";
      const name = el.getAttribute("aria-label") || el.getAttribute("placeholder") || el.getAttribute("title") || "";
      Object.assign(anchor, { kind: "element", label: labelOf({ tag, role: el.getAttribute("role"), text, name,
        svg: el instanceof SVGElement && tag !== "svg", area: el.childElementCount > 1 }) });
      if (tag === "canvas") at(el.width, el.height, "fill");
    }
    return anchor;
  }

  // The element of an anchor in the page as it is now, or null. The page may have drawn itself again since.
  function find(anchor) {
    if (!anchor || !anchor.selector || view() !== (anchor.hash || "")) return null;
    try { return document.querySelector(anchor.selector); } catch (err) { return null; }
  }

  // The boxes that clip el (scrolling or hidden overflow), found once per element.
  function clipsOf(el) {
    if (!clips.has(el)) {
      const list = [];
      for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
        const s = getComputedStyle(p);
        if (s.overflowX !== "visible" || s.overflowY !== "visible") list.push(p);
      }
      clips.set(el, list);
    }
    return clips.get(el);
  }

  // Where the pin of an anchor goes in the frame, or null when its element is not in view.
  function spot(anchor) {
    const el = find(anchor);
    if (!el || !el.isConnected) return null;
    if (el.localName === "video" && anchor.t !== undefined && Math.abs(el.currentTime - anchor.t) > 0.5) return null;
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) return null;
    const x = r.left + (anchor.fx ?? 0.5) * r.width, y = r.top + (anchor.fy ?? 0.5) * r.height;
    const inside = b => x >= b.left - 1 && x <= b.right + 1 && y >= b.top - 1 && y <= b.bottom + 1;
    if (!inside({ left: 0, top: 0, right: innerWidth, bottom: innerHeight })) return null;
    return clipsOf(el).every(c => inside(c.getBoundingClientRect())) ? { x, y } : null;
  }

  function draw() {
    const all = [...comments.map(c => [c.n, c.anchor, ""]), ...(draft ? [["+", draft, "draft"]] : [])];
    while (pinsEl.children.length > all.length) pinsEl.lastChild.remove();
    all.forEach(([n, anchor, css], i) => {
      let pin = pinsEl.children[i];
      if (!pin) {
        pin = document.createElement("div");
        pin.addEventListener("click", ev => { ev.stopPropagation(); if (pin.dataset.n !== "+") send({ type: "open", n: +pin.dataset.n, point: { x: parseFloat(pin.style.left), y: parseFloat(pin.style.top) } }); });
        pinsEl.append(pin);
      }
      const at = spot(anchor);
      if (pin.dataset.n !== String(n)) { pin.dataset.n = String(n); pin.textContent = String(n); }
      pin.className = `pin ${css}`;
      pin.hidden = !at;
      if (at) { pin.style.left = `${at.x}px`; pin.style.top = `${at.y}px`; }
    });
    if (on && hovered) outline(hovered);
    loop = on || all.length ? requestAnimationFrame(draw) : 0;
  }
  const wake = () => { if (!loop) loop = requestAnimationFrame(draw); };

  function outline(el) {
    hovered = el && el.isConnected ? el : null;
    if (!hovered) { box.style.display = "none"; return; }
    const r = el.getBoundingClientRect(), tag = el.localName;
    Object.assign(box.style, { display: "block", left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px`, height: `${r.height}px` });
    box.firstChild.textContent = { img: "Image", video: "Video" }[tag] || labelOf({ tag, role: el.getAttribute("role"),
      text: el.textContent.trim() ? "-" : "", svg: el instanceof SVGElement && tag !== "svg", area: el.childElementCount > 1 }).replace(/ ".*/, "");
    box.firstChild.style.bottom = r.top < 20 ? "auto" : "";
  }

  const ours = ev => ev.composedPath().includes(host);
  const swallow = ev => { if (on && !ours(ev)) { ev.stopPropagation(); ev.stopImmediatePropagation(); } };
  const block = ev => { if (on && !ours(ev)) { ev.preventDefault(); ev.stopPropagation(); ev.stopImmediatePropagation(); } };
  // WHY: pointerdown and mousedown keep their default, so a drag still selects words; the page's own handlers never
  // see them, and the click that follows is blocked, so links, buttons, and the video do nothing.
  for (const name of ["pointerdown", "mousedown", "touchend"]) window.addEventListener(name, swallow, true);
  for (const name of ["click", "dblclick", "auxclick", "dragstart", "submit"]) window.addEventListener(name, block, true);
  window.addEventListener("pointermove", ev => { if (on && ev.pointerType === "mouse") outline(pickAt(ev.clientX, ev.clientY)); }, true);
  window.addEventListener("pointerup", ev => {
    if (!on || ours(ev) || ev.button !== 0) return;
    swallow(ev);
    const sel = getSelection(), words = sel && !sel.isCollapsed ? sel.toString().replace(/\s+/g, " ").trim() : "";
    let el = pickAt(ev.clientX, ev.clientY), x = ev.clientX, y = ev.clientY;
    if (words) {
      const range = sel.getRangeAt(0), common = range.commonAncestorContainer;
      el = common.nodeType === 1 ? common : common.parentElement;
      const rects = range.getClientRects(), last = rects[rects.length - 1];
      if (last) { x = last.right; y = last.top + last.height / 2; }
    }
    if (!el || el === document.body) return;
    draft = describe(el, x, y, words.slice(0, 200));
    wake();
    send({ type: "pick", anchor: draft, point: { x, y } });
  }, true);
  window.addEventListener("pointerleave", () => outline(null));
  window.addEventListener("keydown", ev => {
    if (ev.metaKey || ev.ctrlKey || ev.altKey || (ev.target.closest && ev.target.closest("input, textarea, select, [contenteditable]"))) return;
    const key = ev.key.toLowerCase();
    if (key === "c" && editable || key === "escape" && on) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      send({ type: "key", key });
    }
  }, true);

  function show(n) {
    const c = comments.find(c => c.n === n);
    if (!c) return;
    if (view() !== (c.anchor.hash || "")) location.hash = c.anchor.hash || "";
    setTimeout(() => {
      const el = find(c.anchor);
      if (!el) return;
      if (el.localName === "video" && c.anchor.t !== undefined) { el.pause(); el.currentTime = c.anchor.t; }
      el.scrollIntoView({ block: "center", behavior: "smooth" });
      const pin = [...pinsEl.children].find(p => p.dataset.n === String(n));
      if (pin) { pin.classList.add("flash"); setTimeout(() => pin.classList.remove("flash"), 600); }
    }, 60);
  }

  window.addEventListener("message", ev => {
    const data = ev.data;
    if (ev.source !== window.parent || !data || typeof data.proofreel !== "string") return;
    if (data.proofreel === "state") {
      const was = on;
      editable = !!data.editable;
      on = editable && !!data.on;
      // WHY: a comment names one moment of a video; a video that plays on moves away from it.
      if (on && !was) document.querySelectorAll("video").forEach(v => v.pause());
      comments = Array.isArray(data.comments) ? data.comments : [];
      draft = data.draft || null;
      document.documentElement.classList.toggle("proofreel-commenting", on);
      if (on && !cursor.isConnected) document.head.append(cursor);
      if (!on) { outline(null); if (!draft) getSelection()?.removeAllRanges(); }
      wake();
    } else if (data.proofreel === "show") show(data.n);
  });
  send({ type: "ready" });
  return { naturalPoint, selectorOf, labelOf, viewOf };
})();
if (typeof module === "object" && module.exports) module.exports = Comments;
})();
