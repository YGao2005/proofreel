const Kit = (() => {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const btns = (list, cls = "b") => list.map(b => {
    let c = cls, t = b;
    if (b[0] === "*") { c += " p"; t = b.slice(1); } else if (b[0] === "!") { c += " d"; t = b.slice(1); }
    return `<span class="${c}" data-b="${esc(t)}">${esc(t)}</span>`;
  }).join("");
  const mbar = rec => `<div class="mb"><div class="l"><b>Safari</b><span>File</span><span>Edit</span><span>View</span><span>History</span></div><div class="r"><span>⌁</span><span class="appicon${rec ? " rec" : ""}" data-b="App menu"></span><span>Wed 10:48</span></div></div>`;
  const pill = w => `<div class="pill" data-b="island">${w ? `<span class="dot ${w.c || ""}"></span>${esc(w.t)}` : ""}</div>`;
  const line = l => typeof l === "string" ? `<div class="ln">${l}</div>`
    : `<div class="${l.c || "ln"}">${l.who ? `<span class="who">${esc(l.who)}</span>` : ""}${l.t}</div>`;
  const card = ({ title = "", tm = "", lines = [], chips = [], b = [], wing = null, body = "" }) =>
    `<div class="card"><div class="hd"><span>${title}</span><span class="tm">${wing ? `<span class="dot ${wing.c || ""}"></span>` : ""}${esc(tm)}</span></div>${lines.map(line).join("")}${chips.length ? `<div class="chs">${chips.map(c => `<span class="ch" data-b="${esc(c)}">${esc(c)}</span>`).join("")}</div>` : ""}${body}${b.length ? `<div class="bs">${btns(b)}</div>` : ""}</div>`;
  const frame = (inner, rec, tag) => `<div class="scr">${mbar(rec)}${inner}${tag ? `<div class="tag">${esc(tag)}</div>` : ""}</div>`;
  const top = (title, b) => `<div class="tp"><h4>${title}</h4><span style="display:flex;gap:5px">${btns(b, "wb")}</span></div>`;
  const chips = list => `<div class="mc">${list.map(c => `<span data-b="${esc(c)}">${esc(c)}</span>`).join("")}</div>`;
  const tabs = (list, on) => `<div class="tabs">${list.map(t => `<span class="${t === on ? "on" : ""}" data-b="${esc(t)}">${t}</span>`).join("")}</div>`;
  const menuAt = (x, y, rows) => `<div class="menu" style="left:${x}px;top:${y}px">${rows.map(r => r === "-" ? '<div class="sp"></div>'
    : `<div class="${r[0] === "*" ? "on" : ""}" data-b="${esc(r.replace(/^\*/, "").split("|")[0])}"><span>${r.replace(/^\*/, "").split("|")[0]}</span><small>${r.split("|")[1] || ""}</small></div>`).join("")}</div>`;
  const dlg = (title, text, b) => `<div class="dlg"><div class="ic"></div><b>${title}</b><p>${text}</p><div class="bs">${b.map(x => { const c = x[0] === "*" ? "p" : x[0] === "!" ? "d" : ""; const t = x.replace(/^[*!]/, ""); return `<span class="${c}" data-b="${esc(t)}">${t}</span>`; }).join("")}</div></div>`;
  const ISL = (o, base = "") => frame(base + card(o), !!o.wing);
  const CLOSED = (w, base = "") => frame(base + pill(w), !!w && w.c !== "grey-x");
  const winWith = (rows, on, main) => `<div class="win"><div class="tb"><i></i><i></i><i></i></div><div class="sd">${rows.map(r => `<div class="${r === on ? "on" : ""}${r[0] === "#" ? " h" : ""}">${r.replace(/^#/, "")}</div>`).join("")}</div><div class="mn">${main}</div></div>`;
  const KINDS = {
    where: { short: "Where", label: "Where it shows", hint: "Which surface or page holds this." },
    when: { short: "When", label: "When it starts", hint: "What triggers an offer or a start." },
    rule: { short: "Behavior", label: "How it behaves", hint: "What happens over time or at a limit." },
    data: { short: "Kept", label: "What is kept", hint: "What is stored, recorded or deleted." },
    words: { short: "Words", label: "What it says", hint: "Names, buttons and messages." },
    architecture: { short: "Build", label: "How it is built", hint: "Which part owns what, and how the parts talk." },
    integration: { short: "Services", label: "Services and calls", hint: "Outside services, connections and what is sent." },
    policy: { short: "Policy", label: "Rules and limits", hint: "Limits, retries, retention and who may do what." },
  };
  return { esc, btns, mbar, pill, line, card, frame, top, chips, tabs, menuAt, dlg, ISL, CLOSED, winWith, KINDS };
})();
