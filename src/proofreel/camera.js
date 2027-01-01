// The open canvas of a plan page and a map page: drag to move, wheel or pinch to zoom, and animated moves.
// draw({x, y, k}) paints a camera, and free() is the part of the window that no panel covers.
function Camera(surface, draw, free) {
  const LEAST = 0.06, MOST = 3, cam = { x: 0, y: 0, k: 1 }, pointers = new Map();
  let turn = 0, drag = null, dragged = false;
  const apply = () => draw(cam);
  const within = k => Math.min(MOST, Math.max(LEAST, k));
  const tween = (to, ms = 440) => {
    const from = { ...cam }, t0 = performance.now(), id = ++turn;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) ms = 0;
    const step = now => {
      if (id !== turn) return;
      const f = ms ? Math.min(1, (now - t0) / ms) : 1, e = 1 - Math.pow(1 - f, 3);
      for (const axis of ["x", "y", "k"]) cam[axis] = from[axis] + (to[axis] - from[axis]) * e;
      apply();
      if (f < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const center = (cx, cy, k, ms) => { const f = free(); tween({ k, x: f.x + f.w / 2 - cx * k, y: f.y + f.h / 2 - cy * k }, ms); };
  const fitBox = (b, pad = 32, maxK = 1.1, ms) => {
    const f = free(), k = Math.max(LEAST, Math.min(maxK, (f.w - 2 * pad) / b.w, (f.h - 2 * pad) / b.h));
    center(b.x + b.w / 2, b.y + b.h / 2, k, ms);
  };
  const zoomAt = (mx, my, to, from = cam) => {
    const k = within(to), x = mx - (mx - from.x) * (k / from.k), y = my - (my - from.y) * (k / from.k);
    Object.assign(cam, { x, y, k });
    apply();
  };
  const spread = () => { const [a, b] = [...pointers.values()]; return { gap: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 }; };
  surface.addEventListener("pointerdown", e => {
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 1) { drag = { x: e.clientX, y: e.clientY, from: { ...cam } }; dragged = false; }
    if (pointers.size === 2) { drag = { pinch: spread(), from: { ...cam } }; dragged = true; }
  });
  surface.addEventListener("pointermove", e => {
    if (!drag || !pointers.has(e.pointerId)) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (drag.pinch) {
      if (pointers.size !== 2) return;
      turn++;
      zoomAt(drag.pinch.mx, drag.pinch.my, drag.from.k * spread().gap / drag.pinch.gap, drag.from);
      return;
    }
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!dragged && Math.hypot(dx, dy) > 4) { dragged = true; turn++; surface.classList.add("dragging"); surface.setPointerCapture(e.pointerId); }
    if (dragged) { Object.assign(cam, { x: drag.from.x + dx, y: drag.from.y + dy }); apply(); }
  });
  const up = e => { pointers.delete(e.pointerId); if (!pointers.size) { drag = null; surface.classList.remove("dragging"); } };
  surface.addEventListener("pointerup", up);
  surface.addEventListener("pointercancel", up);
  surface.addEventListener("wheel", e => {
    e.preventDefault();
    turn++;
    const pinch = e.ctrlKey || e.metaKey, mouse = e.deltaMode !== 0 || (Math.abs(e.deltaY) >= 50 && e.deltaX === 0 && Number.isInteger(e.deltaY));
    if (pinch || mouse) zoomAt(e.clientX, e.clientY, cam.k * Math.exp(-e.deltaY * (pinch ? 0.01 : 0.0018)));
    else { cam.x -= e.deltaX; cam.y -= e.deltaY; apply(); }
  }, { passive: false });
  // True when the click that follows a drag must not pick anything.
  const tookDrag = () => { const took = dragged; dragged = false; return took; };
  return { cam, apply, tween, center, fitBox, tookDrag };
}
