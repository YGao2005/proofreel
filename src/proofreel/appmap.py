"""The map of an app as it is now: every recorded screen on one open canvas, and each screen opens with its buttons
working (docs/app-map.md).

A map folder holds map.json and the pictures it names. A recorder of the app's own repo writes it. This module reads
the map, builds its page, says what changed since the map before it, and says how many changes the app got after it
was recorded: a map that cannot tell its age says so.
"""

import hashlib
import html
import json
import re
import subprocess
import time
from importlib import resources
from pathlib import Path

from . import Problem, changes
from . import page as review

ASSETS = resources.files("proofreel")
NEEDS = ("id", "title", "commit", "recorded", "flows", "screens")
LAG_KEPT = 60
_lags = {}


def load(folder):
    """The map of a folder. Problem when a screen has no picture, or a link goes to a screen that is not there."""
    folder = Path(folder).resolve()
    path = folder / "map.json"
    try:
        found = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise Problem(f"{path} is not an app map: {error}") from None
    if missing := [key for key in NEEDS if not found.get(key)]:
        raise Problem(f"{path} has no {', '.join(missing)}. See docs/app-map.md.")
    if not re.fullmatch(r"[a-z0-9-]+", found["id"]):
        raise Problem(f"The id of {path} is {found['id']!r}. Use small letters, digits, and hyphens.")
    flows, screens = {f.get("id") for f in found["flows"]}, {s.get("id") for s in found["screens"]}
    if len(screens) != len(found["screens"]):
        raise Problem(f"Two screens in {path} have the same id.")

    def known(owner, field, value, ids):
        if value not in ids:
            raise Problem(f"The {field} of {owner} in {path} is {value!r}, and the map has no such {field}.")

    def kept(owner, name):
        file = (folder / str(name)).resolve()
        if not file.is_relative_to(folder) or not file.is_file():
            raise Problem(f"{owner} in {path} names {name!r}, and the folder has no such file.")

    for f in found["flows"]:
        known(f"flow {f.get('id')}", "screen", f.get("start"), screens)
    for s in found["screens"]:
        owner = f"screen {s.get('id')}"
        known(owner, "flow", s.get("flow"), flows)
        kept(owner, s.get("image"))
        if s.get("from"):
            known(owner, "screen", s["from"], screens)
        for b in s.get("buttons", []):
            if b.get("to"):
                known(f"button {b.get('label')!r} of {owner}", "screen", b["to"], screens)
            elif not b.get("why"):
                raise Problem(f"Button {b.get('label')!r} of {owner} in {path} goes nowhere and does not say why.")
    for p in found.get("proposals", []):
        owner = f"proposal {p.get('id')}"
        kept(owner, str(p.get("page", "")).partition("?")[0])
        for id in p.get("screens", []):
            known(owner, "screen", id, screens)
    return found


def steps(folder):
    """The screens of a map as steps that changes.between can compare: their title, their buttons, and their picture."""
    return {s["id"]: {"key": s["id"], "caption": s["title"], "ok": None, "facts": sorted(b["label"] for b in s.get("buttons", [])),
                      "picture": s.get("look") or hashlib.sha256((Path(folder) / s["image"]).read_bytes()).hexdigest(),
                      "link": None}
            for s in load(folder)["screens"]}


def page(folder, before=None):
    """The page of a map folder. With the folder of the map before it, the screens that changed are marked."""
    found = load(folder)
    since = changes.between(steps(before), steps(folder)) if before else None
    marks = {s["key"]: word for word in ("added", "changed") for s in since[word]} if since else {}
    parts = {"TITLE": html.escape(f"{found['title']} now"), "TOKENS": review.tokens(), "CSS": ASSETS.joinpath("appmap.css").read_text(),
             "CAMERA": ASSETS.joinpath("camera.js").read_text(), "APP": ASSETS.joinpath("appmap.js").read_text(),
             "DATA": js(found), "MARKS": js(marks)}
    return re.sub(r"/\*([A-Z]+)\*/", lambda m: parts[m[1]], ASSETS.joinpath("appmap.html").read_text())


def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def lag(found):
    """How many commits changed the app after the map was recorded: a number, or None when git cannot say."""
    key = (found["commit"], found.get("repo"), found.get("branch"), tuple(found.get("watch") or []))
    at, count = _lags.get(key, (0, None))
    if time.time() - at > LAG_KEPT:
        count = count_since(*key)
        _lags[key] = (time.time(), count)
    return count


def count_since(commit, repo, branch, watch):
    if not repo or not branch:
        return None
    try:
        done = subprocess.run(["git", "-C", repo, "rev-list", "--count", f"{commit}..{branch}", "--", *watch],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return int(done.stdout) if done.returncode == 0 and done.stdout.strip().isdigit() else None
