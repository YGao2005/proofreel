"""The design gates of a plan (docs/plans.md): a plan is checked before a person reads it, so the person judges the
design and not the holes. Each problem is {gate, id, problem}."""

import re
from pathlib import Path

from . import Problem, plan

MORE = "edge cases belong in the decision exits and Checks"
TEMPORARY = re.compile(r"\b(for now|temporar(?:y|ily)|later|v1|stub|hack|workaround|quick fix|todo)\b", re.I)
SKIPPED = ("exists", "removed")


def check(folder):
    """The problems of a plan folder, in gate order. A plan that load() refuses has one format problem."""
    try:
        machine = plan.load(folder)
    except Problem as problem:
        return [{"gate": "format", "id": "machine.json", "problem": str(problem)}]
    return problems(machine) + screens(folder, machine)


def screens(folder, machine):
    """A state the person sees and no screens.js: the page draws its card empty, and a reviewer reads that as broken."""
    seen = [s["id"] for s in machine["states"] if s.get("sees") and s.get("kind", "atomic") == "atomic"
            and s.get("shape") != "process"]
    if not seen or (Path(folder) / "screens.js").is_file():
        return []
    return [{"gate": "screens", "id": "screens.js", "problem": f"{len(seen)} states the person sees ({', '.join(seen[:3])}"
             f"{', ...' if len(seen) > 3 else ''}) have no mock screen, so the page shows them empty. Add screens.js "
             "with a mock for each (docs/plan-format.md)."}]


def summary(found):
    if not found:
        return "Plan check passed."
    gates = len({p["gate"] for p in found})
    return f"Plan check: {len(found)} problem{'s' if len(found) > 1 else ''} in {gates} gate{'s' if gates > 1 else ''}."


def lines(found):
    return [f"{p['gate']}: {p['id']}: {p['problem']}" for p in found]


def problems(machine):
    tree, found = Tree(machine), []
    for gate in (coverage, flow, proof, deep, temporary, scale):
        found += [{"gate": gate.__name__, "id": id, "problem": text} for id, text in gate(tree)]
    return found


class Tree:
    """The machine with the lookups that the gates share."""

    def __init__(self, machine):
        self.m = machine
        self.states = {s["id"]: s for s in machine["states"]}
        self.work = machine["work"]
        self.modules = machine.get("modules", [])
        self.scale = machine.get("scale", [])
        self.kids = {}
        for s in machine["states"]:
            if s.get("parent"):
                self.kids.setdefault(s["parent"], []).append(s["id"])

    def up(self, id):
        """The state and its ancestors, nearest first."""
        out = []
        while id:
            out.append(id)
            id = self.states[id].get("parent")
        return out

    def down(self, id):
        out = [id]
        for kid in self.kids.get(id, []):
            out += self.down(kid)
        return out

    def real(self, id):
        return self.states[id].get("view_of") or id

    def is_end(self, id):
        s = self.states[id]
        return s.get("shape") == "end" or bool(s.get("final")) or id == self.m["main"][-1]["id"]


def coverage(tree):
    covered = {s for w in tree.work for s in w.get("states", [])}
    for s in tree.m["states"]:
        if s.get("status") in SKIPPED or s["id"] in tree.kids:
            continue
        owner = s["from"] if s.get("kind") == "decision" and s.get("from") in tree.states else s["id"]
        if not covered & set(tree.up(owner)):
            yield s["id"], "no work package builds this state"
    asked = {r for w in tree.work for r in w.get("requirements", [])}
    for r in tree.m["requirements"]:
        if r["id"] not in asked:
            yield r["id"], "no work package proves this requirement"
    for m in tree.modules:
        owners = [w["id"] for w in tree.work if m["id"] in w.get("modules", [])]
        if len(owners) != 1:
            yield m["id"], "no work package builds this module" if not owners else f"{' and '.join(owners)} both build this module"
    seen = {}
    for w in tree.work:
        for path in w.get("owns", []):
            if seen.setdefault(path, w["id"]) != w["id"]:
                yield w["id"], f"{path} is also owned by {seen[path]}"
    after = {w["id"]: w.get("depends", []) for w in tree.work}
    for id, deps in after.items():
        for d in deps:
            if d not in after:
                yield id, f"depends on {d}, and the plan has no such work package"
    for id in after:
        stack, seen = [d for d in after[id] if d in after], set()
        while stack:
            d = stack.pop()
            if d == id:
                yield id, "depends on itself through a cycle"
                break
            if d not in seen:
                seen.add(d)
                stack += [x for x in after[d] if x in after]


def flow(tree):
    plain = [t for t in tree.m["transitions"] if not t.get("global")]
    for s in tree.m["states"]:
        guarded = [t for t in plain if t["from"] == s["id"] and t.get("guard")]
        if len(guarded) > 1 and any(not t.get("via") for t in guarded):
            yield s["id"], "two or more exits have a guard, so they must go through a decision (via)"
        if s.get("kind") == "decision":
            out = [t for t in plain if t.get("via") == s["id"]]
            if len(out) < 2:
                yield s["id"], "a decision needs two or more exits"
            if any(not (t.get("branch") or "").strip() for t in out):
                yield s["id"], "every exit of a decision needs a branch label"
    yield from cannot_end(tree)
    yield from example_gate(tree)


def cannot_end(tree):
    ahead = {}
    for t in tree.m["transitions"]:
        for a in tree.down(t["from"]):
            ahead.setdefault(a, set()).update(tree.down(t["to"]))
        if t.get("via") in tree.states:
            ahead.setdefault(t["via"], set()).update(tree.down(t["to"]))
    for id, kids in tree.kids.items():
        ahead.setdefault(id, set()).update(kids)
    back = {}
    for a, bs in ahead.items():
        for b in bs:
            back.setdefault(b, set()).add(a)
    good = {id for id in tree.states if tree.is_end(id)}
    stack = list(good)
    while stack:
        for a in back.get(stack.pop(), ()):
            if a not in good:
                good.add(a)
                stack.append(a)
    for s in tree.m["states"]:
        if s.get("status") != "removed" and s["id"] not in good and not (tree.m.get("before") and tree.up(s["id"])[-1] == tree.m["before"]):
            yield s["id"], "no way from this state reaches an end"


def follows(tree, a, b):
    """True when a person can go from state a to state b in one move."""
    a, b = tree.real(a), tree.real(b)
    if a == b:
        return True
    below, above = set(tree.up(a)), set(tree.up(b)) | set(tree.down(b))
    for t in tree.m["transitions"]:
        via = t.get("via")
        if tree.states[a].get("kind") == "decision" and via == a and t["to"] in above:
            return True
        if tree.states[b].get("kind") == "decision" and via == b and t["from"] in below:
            return True
        if t["from"] in below and t["to"] in above:
            return True
    return False


def example_gate(tree):
    examples = tree.m["examples"]
    if not 1 <= len(examples) <= 3:
        yield "examples", f"a plan has one to three examples, and this one has {len(examples)}: {MORE}"
        return
    first = {tree.real(s["state"]) for s in examples[0]["steps"]}
    for m in tree.m["main"]:
        if tree.states[m["id"]].get("kind") != "decision" and m["id"] not in first:
            yield examples[0]["id"], f"the first example has no step in the main state {m['id']}"
    before = tree.m.get("before")
    for x in examples:
        for field in ("who", "setup", "data"):
            if not x.get(field):
                yield x["id"], f"the example has no {field}"
        steps = x["steps"]
        for i, s in enumerate(steps):
            if not (s.get("says") or "").strip():
                yield x["id"], f"step {i + 1} ({s['state']}) says nothing"
        if x is examples[0] and steps and not tree.is_end(tree.real(steps[-1]["state"])):
            yield x["id"], f"the last step ({steps[-1]['state']}) is not an end"
        for i in range(len(steps) - 1):
            a, b = steps[i]["state"], steps[i + 1]["state"]
            if i == 0 and before and tree.up(tree.real(a))[-1] == before:
                continue
            if not follows(tree, a, b):
                yield x["id"], f"step {i + 2} ({b}) does not follow step {i + 1} ({a}) by any transition"


def proof(tree):
    covered = {s for r in tree.m["requirements"] for s in r.get("states", [])}
    for r in tree.m["requirements"]:
        how = r.get("how")
        if how not in ("proof", "test", "you"):
            yield r["id"], "how is missing or is not proof, test, or you"
        elif how == "proof" and not (r.get("steps") or r.get("states")):
            yield r["id"], "a proof requirement needs steps or states"
        elif how == "test" and not r.get("test"):
            yield r["id"], "a test requirement needs the name or path of its test"
        if r.get("kind") == "nonfunctional" and not re.search(r"\d", r.get("text", "")):
            yield r["id"], "a nonfunctional requirement needs a number"
    for s in tree.m["states"]:
        if s.get("edge") and s["id"] not in covered:
            yield s["id"], "an edge state needs a requirement that names it"


def norm(text):
    return re.sub(r"[\W_]+", " ", str(text).lower()).strip()


def deep(tree):
    hid = {}
    for m in tree.modules:
        if not norm(m.get("hides", "")):
            yield m["id"], "shallow: hides nothing"
        elif (other := hid.setdefault(norm(m["hides"]), m["id"])) != m["id"]:
            yield m["id"], f"leak: {other} and {m['id']} hide the same decision"
        if len(m.get("callers", [])) > 1:
            twice = m.get("twice") or {}
            if not all(twice.get(k) for k in ("a", "b", "kept")):
                yield m["id"], "design it twice: two interface shapes (a and b), and which one is kept"


def strings(value, path=""):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from strings(v, f"{path}.{k}" if path else k)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from strings(v, f"{path}[{i}]")


def temporary(tree):
    for x in [*tree.work, *tree.modules]:
        for path, text in strings(x):
            if word := TEMPORARY.search(text):
                yield x["id"], f"no temporary work: {word[0].lower()} in {path}"
    for d in tree.m["decisions"]:
        for path, text in (("why", d.get("why", "")), ("pick", d["options"][plan.pick_of(d)])):
            if word := TEMPORARY.search(text):
                yield d["id"], f"no temporary work: {word[0].lower()} in {path}"


def scale(tree):
    asks = {s["ask"] for s in tree.scale}
    for ask in plan.ASKS:
        if ask not in asks:
            yield ask, "the scale list has no item for this ask"
    decisions = {d["id"] for d in tree.m["decisions"]}
    for s in tree.scale:
        if s.get("decision") and s["decision"] not in decisions:
            yield s["id"], f"names decision {s['decision']}, and the plan has no such decision"
    for m in tree.modules:
        if m.get("stores") and not (m["stores"].get("growth") and m["stores"].get("retention")):
            yield m["id"], "stored data needs its growth and its retention"
        for call in m.get("calls", []):
            if not call.get("cost"):
                yield m["id"], f"the call to {call.get('to', '?')} has no cost"
