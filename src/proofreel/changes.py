"""What changed between two runs of one flow: their steps, matched by key.

A review folder gives the steps of its newest run, or of each journey of its newest suite run, and a session folder
the steps of its run (page.steps). A page
that proofreel did not make gives its steps in steps.json next to it (docs/inbox.md). A picture is compared by its
content: a shot by the hash of its bytes, a steps.json step by the picture hash that the page wrote.
"""

import hashlib
import json
from pathlib import Path

from . import Problem, page

STEPS = "steps.json"
WORDS = {True: "Pass", False: "Fail", None: "Not checked"}


def steps(folder):
    """{key: {key, caption, ok, facts, picture, link}} of a page folder, or None when it has no steps."""
    folder = Path(folder)
    if (folder / STEPS).is_file():
        return given(folder / STEPS)
    session = folder / "run.json"
    runs = page.load_runs(folder) or ([page.upgrade(json.loads(session.read_text()))] if session.is_file() else [])
    if not runs:
        return None
    suite = page.suite_of(runs[-1])
    newest = [(n, r) for n, r in enumerate(runs) if suite and page.suite_of(r) == suite] or [(len(runs) - 1, runs[-1])]
    found = {}
    for n, run in newest:
        for s in page.steps(run):
            key = f"{run['title']}: {s['key']}" if suite else s["key"]
            shot = folder / run["base"] / s["shot"] if s["shot"] else None
            found[key] = {"key": key, "caption": s["caption"], "ok": s["ok"], "facts": s["facts"],
                          "picture": hashlib.sha256(shot.read_bytes()).hexdigest() if shot and shot.is_file() else None,
                          "link": f"#run-{n + 1}&t={max(0, s['t'] - 0.2):.1f}"}
    return found


def given(path):
    """The steps a page wrote in steps.json. Problem when it is not a list of steps with a key, a caption, and ok."""
    try:
        listed = json.loads(path.read_text())["steps"]
        found = {}
        for s in listed:
            if not s.get("key") or not isinstance(s.get("caption"), str) or s.get("ok") not in (True, False, None):
                raise ValueError(f"step {s.get('key', '?')} needs a key, a caption, and ok (true, false, or null)")
            if s["key"] in found:
                raise ValueError(f"two steps have the key {s['key']}")
            anchor = s.get("anchor")
            found[s["key"]] = {"key": s["key"], "caption": s["caption"], "ok": s["ok"], "facts": s.get("facts"),
                               "picture": s.get("picture"), "link": f"#{anchor}" if isinstance(anchor, str) and anchor else None}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise Problem(f"{path} is not a list of steps: {error}. See docs/inbox.md.") from None
    return found


def between(before, after):
    """What changed from the steps before to the steps after, or None when either page has no steps. Each changed
    step says what changed: its verdict (Pass → Fail), caption, facts, or picture."""
    if before is None or after is None:
        return None
    short = lambda s: {"key": s["key"], "caption": s["caption"], "link": s["link"]}
    changed, same = [], []
    for key, now in after.items():
        if was := before.get(key):
            what = [f"{WORDS[was['ok']]} → {WORDS[now['ok']]}"] if was["ok"] != now["ok"] else []
            what += [field for field in ("caption", "facts", "picture") if was[field] != now[field]]
            if what:
                changed.append({**short(now), "what": what})
            else:
                same.append(short(now))
    added = [short(s) for key, s in after.items() if key not in before]
    removed = [{**short(s), "link": None} for key, s in before.items() if key not in after]
    counts = [f"{len(added)} added" if added else "", f"{len(removed)} removed" if removed else "",
              f"{len(changed)} changed", f"{len(same)} same"]
    return {"line": ", ".join(c for c in counts if c), "added": added, "removed": removed, "changed": changed, "same": same}
