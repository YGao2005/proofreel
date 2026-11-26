"""A feature plan: a statechart that a person reviews before an agent builds the feature (docs/plans.md).

A plan folder holds machine.json (docs/plan-format.md), and can hold screens.js and decisions.js. The page shows the
chart; the person's answers are documents keyed like the page's own store: d-<decision> {choice, note},
s-<state> {note}, and review {note}.
"""

import html
import json
import re
import time
from importlib import resources
from pathlib import Path

from . import Problem

ASSETS = resources.files("proofreel")
FILES = ("machine.json", "screens.js", "decisions.js")
NEEDS = ("id", "title", "states", "transitions", "main", "phases", "flows", "decisions")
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
        "DATA": json.dumps(machine, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"),
        "SCREENS": read(folder, "screens.js"), "DECISIONS": read(folder, "decisions.js"),
    }
    return re.sub(r"/\*([A-Z]+)\*/", lambda m: parts[m[1]], ASSETS.joinpath("plan.html").read_text())


def read(folder, name):
    return (folder / name).read_text() if (folder / name).is_file() else DEFAULTS[name]


def answer(machine, answers, key, patch):
    """The answers with one document changed. Problem for a key or a field that the plan does not have."""
    decisions = {d["id"]: d for d in machine["decisions"]}
    if key != "review" and key not in decisions and key not in {f"s-{s['id']}" for s in machine["states"]}:
        raise Problem(f"The plan has no decision or state {key}.")
    doc = dict(answers.get(key) or {})
    for field, value in patch.items():
        if field == "note" and isinstance(value, str) and len(value) <= NOTE_MAX:
            doc["note"] = value.strip()
        elif field == "choice" and key in decisions and (value is None or (
                isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(decisions[key]["options"]))):
            doc["choice"] = value
        else:
            raise Problem(f"{key} cannot take {field} {str(value)[:40]!r}.")
    return {**answers, key: {**doc, "at": int(time.time() * 1000)}}


def status(decision, doc):
    """open (a call with no answer), default, comment (a note and no pick), agreed, or changed: as on the page."""
    doc = doc or {}
    if doc.get("choice") is None:
        return "comment" if doc.get("note") else "open" if decision.get("lead") else "default"
    return "agreed" if doc["choice"] == pick_of(decision) else "changed"


def open_calls(machine, answers):
    return [d for d in machine["decisions"] if status(d, answers.get(d["id"])) == "open"]


def told(machine, answers):
    """The answers in one line: the calls, the other changed picks, the notes, and how many went as recommended."""
    calls, changed, notes, kept = [], [], [], 0
    for d in machine["decisions"]:
        doc, options = answers.get(d["id"]) or {}, d["options"]
        st, rec = status(d, doc), options[pick_of(d)]
        said = {"open": "open", "comment": "no pick", "agreed": rec, "default": rec,
                "changed": f"{options[doc.get('choice') or 0]} (recommended: {rec})"}[st]
        if d.get("lead"):
            calls.append(f"{d['id']} = {said}")
        elif st == "changed":
            changed.append(f"{d['id']} = {said}")
        else:
            kept += 1
        if doc.get("note"):
            notes.append(f"{d['id']} {quote(doc['note'])}")
    for s in machine["states"]:
        if note := (answers.get(f"s-{s['id']}") or {}).get("note"):
            notes.append(f"state {s['id']} ({s.get('label', s['id'])}) {quote(note)}")
    if note := (answers.get("review") or {}).get("note"):
        notes.append(f"plan {quote(note)}")
    parts = [f"Calls: {'; '.join(calls)}" if calls else "", f"Changed: {'; '.join(changed)}" if changed else "",
             f"Notes: {'; '.join(notes)}" if notes else "", f"Recommended picks accepted for {kept} others" if kept else ""]
    return ". ".join(p for p in parts if p)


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
