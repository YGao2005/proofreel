"""A feature plan: a statechart that a person reviews before an agent builds the feature (docs/plans.md).

A plan folder holds machine.json (docs/plan-format.md), and can hold screens.js and decisions.js. The page shows the
chart; the person's answers are documents keyed <kind>:<id>: decision {choice, note}, understood, example, work,
requirement, and state {note}, and review {note, approved}.
"""

import html
import json
import re
import shutil
import time
from importlib import resources
from pathlib import Path

from . import Problem, plan_check

ASSETS = resources.files("proofreel")
FILES = ("machine.json", "screens.js", "decisions.js", "built.json")
BUILT = "built"
NEEDS = ("id", "title", "brand", "states", "transitions", "main", "phases", "decisions", "examples", "understood",
         "requirements", "work")
LISTS = {"understood": "understood", "scale": "scale", "example": "examples", "decision": "decisions", "module": "modules",
         "work": "work", "requirement": "requirements", "state": "states"}
ASKS = ("job", "callers", "load", "implied")
OWNERS = ("existing", "new")
SHORT = 60
NOTE_ORDER = ("understood", "scale", "example", "decision", "module", "work", "requirement", "state")
NOTE_MAX = 4000
BUILD = "build it by your repo's rules"
VOID = '\'<div class="scr void"></div>\''
DEFAULTS = {"screens.js": f"const Screens = {{ html: () => {VOID}, built: () => {VOID}, has: () => false }};",
            "decisions.js": "const DecisionInfo = { KINDS: Kit.KINDS, of: () => null };"}


def is_plan(folder):
    return (Path(folder) / "machine.json").is_file()


def load(folder):
    """The machine of a plan folder. Problem when it is not one the page can draw."""
    path = Path(folder) / "machine.json"
    try:
        machine = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise Problem(f"{path} is not a plan: {error}") from None
    if missing := [key for key in NEEDS if key not in machine]:
        raise Problem(f"{path} has no {', '.join(missing)}. See docs/plan-format.md.")
    for d in machine["decisions"]:
        if not d.get("id") or not d.get("question") or len(d.get("options", [])) < 2:
            raise Problem(f"Decision {d.get('id', '?')} in {path} needs an id, a question, and two or more options.")
        pick_of(d)
    states = {s["id"]: s for s in machine["states"]}

    def need(owner, field, value):
        if value not in states:
            raise Problem(f"The {field} of {owner} in {path} is {value!r}, and the plan has no such state.")

    for t in machine["transitions"]:
        owner = f"a transition from {t.get('from')!r} to {t.get('to')!r}"
        need(owner, "from", t.get("from"))
        need(owner, "to", t.get("to"))
        if t.get("via") and states.get(t["via"], {}).get("kind") != "decision":
            raise Problem(f"The via of {owner} in {path} is {t['via']!r}, and the plan has no such decision state.")
    for m in machine["main"]:
        need("a main step", "id", m.get("id"))
    if not machine["examples"]:
        raise Problem(f"{path} has no example. A plan needs one example: a person who goes through the flow.")
    for x in machine["examples"]:
        for step in x.get("steps", []):
            need(f"example {x.get('id')}", "state", step.get("state"))
    for r in machine["requirements"]:
        for state in r.get("states", []):
            need(f"requirement {r.get('id')}", "state", state)
    ids = {key: {x.get("id") for x in machine.get(key, [])} for key in ("modules", "requirements", "decisions")}
    for s in machine.get("scale", []):
        if not s.get("id") or not s.get("text") or s.get("ask") not in ASKS:
            raise Problem(f"Scale item {s.get('id', '?')} in {path} needs an id, a text, and an ask: {', '.join(ASKS)}.")
    for m in machine.get("modules", []):
        if not m.get("id") or not m.get("job") or not m.get("interface") or "hides" not in m or m.get("owner") not in OWNERS:
            raise Problem(f"Module {m.get('id', '?')} in {path} needs an id, a job, an interface, hides, and an owner: existing or new.")
    for w in machine["work"]:
        for field, known in (("modules", ids["modules"]), ("requirements", ids["requirements"])):
            for id in w.get(field, []):
                if id not in known:
                    raise Problem(f"The {field} of work {w.get('id')} in {path} name {id!r}, and the plan has no such item.")
        for state in w.get("states", []):
            need(f"work {w.get('id')}", "state", state)
    return machine


def pick_of(decision):
    """The index of the recommended option."""
    pick, options = decision.get("pick"), decision["options"]
    if isinstance(pick, int) and not isinstance(pick, bool) and 0 <= pick < len(options):
        return pick
    if pick in options:
        return options.index(pick)
    raise Problem(f"The pick of decision {decision['id']} is not one of its options.")


def page(folder, store=""):
    """The review page of a plan folder. store "inbox" saves answers through the inbox page that frames it."""
    folder = Path(folder)
    machine = load(folder)
    brand = machine.get("brand") or machine["title"]
    parts = {
        "TITLE": html.escape(machine.get("review_title") or f"{brand} plan review"), "BRAND": html.escape(brand),
        "STORE": '<meta name="proofreel-store" content="inbox">' if store == "inbox" else "",
        "CSS": ASSETS.joinpath("plan.css").read_text(), "KIT": ASSETS.joinpath("plan-kit.js").read_text(),
        "APP": ASSETS.joinpath("plan.js").read_text(),
        "DATA": js(machine),
        "SCREENS": read(folder, "screens.js"), "DECISIONS": read(folder, "decisions.js"),
        "CHECKS": js(plan_check.problems(machine)), "BUILT": js(built(folder)),
    }
    return re.sub(r"/\*([A-Z]+)\*/", lambda m: parts[m[1]], ASSETS.joinpath("plan.html").read_text())


def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def built(folder):
    """The built proof of a plan folder (built.json), or None. Problem when it is not one the page can draw."""
    path = Path(folder) / "built.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text())
        steps = data["steps"]
        for s in steps:
            if not s.get("key") or not s.get("caption") or s.get("ok") not in (True, False, None) or not isinstance(s.get("states"), list):
                raise ValueError(f"step {s.get('key', '?')} needs a key, a caption, ok (true, false, or null), and states")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise Problem(f"{path} is not a built proof: {error}. See docs/plan-format.md.") from None
    return data


def record(session, folder):
    """Write built.json and built/ in a plan folder from a rendered session: one step for each step event, in the
    state that the session was in. Problem when the session names a state that the plan does not have."""
    session, folder = Path(session), Path(folder)
    run_file = session / "run.json"
    if not run_file.is_file():
        raise Problem(f"{session} has no run.json. Run proofreel stop (or render) on it first.")
    run, machine = json.loads(run_file.read_text()), load(folder)
    states = {s["id"]: s["id"] for s in machine["states"]} | {s["label"].lower(): s["id"] for s in machine["states"] if s.get("label")}
    events, visits = run["events"], run["states"]
    out, steps, keys = folder / BUILT, [], set()
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    marks = [e for e in events if e["kind"] in ("step", "state")]
    for n, e in enumerate(marks):
        if e["kind"] != "step":
            continue
        visit = next((v for v in reversed(visits) if v["t"] <= e["t"]), None)
        state = visit and states.get(visit["name"].lower())
        if not state:
            raise Problem(f"Step {e['text']!r} is in state {visit['name'] if visit else 'none'!r}, and the plan has no such state. "
                          "Name each state with proofreel state <state id>.")
        until = next((m["t"] for m in marks[n + 1:]), float("inf"))
        within = [x for x in events if e["t"] <= x["t"] < until]
        verdicts = [x["ok"] for x in within if x["kind"] in ("check", "wait") and "ok" in x]
        shot = next((x["shot"] for x in reversed(within) if x.get("shot")), None)
        key = f"{state}/{re.sub(r'[^a-z0-9]+', '-', e['text'].lower()).strip('-') or 'step'}"
        while key in keys:
            key += "-2"
        keys.add(key)
        step = {"key": key, "caption": e["text"], "ok": all(verdicts) if verdicts else None, "states": [state]}
        if shot and (session / shot).is_file():
            name = f"{key.replace('/', '-')}.jpg"
            shutil.copy(session / shot, out / name)
            step["img"] = f"{BUILT}/{name}"
        steps.append(step)
    if not steps:
        raise Problem(f"{session} has no step events. Mark each step with proofreel step <text>.")
    (folder / "built.json").write_text(json.dumps({"steps": steps}, indent=1, ensure_ascii=False) + "\n")
    return len(steps)


def read(folder, name):
    return (folder / name).read_text() if (folder / name).is_file() else DEFAULTS[name]


def answer(machine, answers, key, patch):
    """The answers with one document changed. Problem for a key or a field that the plan does not have."""
    kind, _, id = key.partition(":")
    items = {x["id"]: x for x in machine.get(LISTS[kind], [])} if kind in LISTS else {}
    if key != "review" and id not in items:
        raise Problem(f"The plan has no {kind if kind in LISTS else 'answer'} {id or key}.")
    doc = dict(answers.get(key) or {})
    for field, value in patch.items():
        if field == "note" and isinstance(value, str) and len(value) <= NOTE_MAX:
            doc["note"] = value.strip()
        elif field == "choice" and kind == "decision" and (value is None or (
                isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(items[id]["options"]))):
            doc["choice"] = value
        elif field == "approved" and key == "review" and isinstance(value, bool):
            doc["approved"] = value
        else:
            raise Problem(f"{key} cannot take {field} {str(value)[:40]!r}.")
    return {**answers, key: {**doc, "at": int(time.time() * 1000)}}


def status(decision, doc):
    """open (a lead call with no pick), default, comment (a note and no pick), agreed, or changed: as on the page.
    A decision with `answered` was settled before the review: with no pick of the person, it is agreed."""
    doc = doc or {}
    if doc.get("choice") is None:
        if decision.get("answered"):
            return "agreed"
        return "comment" if doc.get("note") else "open" if decision.get("lead") else "default"
    return "agreed" if doc["choice"] == pick_of(decision) else "changed"


def told(machine, answers):
    """The answers in one line: the calls, the other changed picks, the notes, and how many went as recommended."""
    calls, changed, kept = [], [], 0
    for d in machine["decisions"]:
        doc, options = answers.get(f"decision:{d['id']}") or {}, d["options"]
        st, rec = status(d, doc), options[pick_of(d)]
        unpicked = f"{rec} (recommended, not picked)"
        said = {"open": unpicked, "comment": unpicked, "agreed": rec, "default": rec,
                "changed": f"{options[doc.get('choice') or 0]} (recommended: {rec})"}[st]
        if d.get("lead"):
            calls.append(f"{d['id']} = {said}")
        elif st == "changed":
            changed.append(f"{d['id']} = {said}")
        else:
            kept += 1
    notes = []
    for kind in NOTE_ORDER:
        for x in machine.get(LISTS[kind], []):
            if note := (answers.get(f"{kind}:{x['id']}") or {}).get("note"):
                notes.append(f'{kind} {x["id"]} ("{label_of(kind, x)}") {quote(note)}')
    if note := (answers.get("review") or {}).get("note"):
        notes.append(f"plan {quote(note)}")
    parts = [f"Calls: {'; '.join(calls)}" if calls else "", f"Changed: {'; '.join(changed)}" if changed else "",
             f"Notes: {'; '.join(notes)}" if notes else "", f"Recommended picks accepted for {kept} others" if kept else ""]
    return ". ".join(p for p in parts if p)


def label_of(kind, x):
    """The short name of an item, for the agent."""
    text = {"understood": x.get("short"), "scale": x.get("text"), "example": x.get("title"), "decision": x.get("question"),
            "module": x.get("job"), "work": x.get("title") or x.get("goal"), "requirement": x.get("text"),
            "state": x.get("label")}[kind] or x["id"]
    return text if len(text) <= SHORT else text[:SHORT - 1].rstrip() + "…"


def quote(text):
    return '"' + " ".join(text.split()) + '"'


def answered(answers):
    """True when the person picked an option or wrote a note."""
    return any(doc.get("choice") is not None or doc.get("note") for doc in answers.values())


def message(item, machine, answers, verdict, text):
    """What the agent reads for a decision on a plan."""
    title, said, text = item["title"], told(machine, answers), text.strip().rstrip(".")
    match verdict:
        case "approve": return f"Plan approved: {title}. {said + '. ' if said else ''}Then: {item['on_approve'] or BUILD}."
        case "approve_next": return f"Plan approved: {title}. {said + '. ' if said else ''}Next mission: {text}"
        case "needs_work": return f"Plan needs work: {title}. {'. '.join(p for p in (text, said) if p)}."
        case _: return f"Plan rejected: {title}. {text or 'no reason given'}. Do not build it."
