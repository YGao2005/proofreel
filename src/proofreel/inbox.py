"""The review inbox: one local queue of review pages, and the way a decision gets back to the agent.

An item is one JSON file in ~/.proofreel/inbox. `add` queues a proof page or a plan (docs/plans.md). The person
decides in the inbox page, which a small server on 127.0.0.1 shows. `wait` and `check` read the decision from the file,
so they need no server. An item with a flow key replaces the waiting item of the same flow, repo, and branch, and
says what changed since the run before (changes.py).

Next to the queue, the inbox shows the map of each app as it is now (appmap.py). A map takes no decision: a newer one
replaces it.
"""

import contextlib
import fcntl
import hashlib
import hmac
import http.server
import json
import math
import mimetypes
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from importlib import resources
from pathlib import Path
from urllib.parse import unquote

from . import HOME, Problem, __version__, appmap, changes, page, plan, plan_check, session

FOLDER = HOME / "inbox"
PORT = 8790
POLL = 1
HOLD = 10
KEEP_MAX = 500 << 20
# How many finished items the page shows. The page asks for its items every two seconds, so they cannot grow for ever.
SHOWN = 50
MAX_BODY = 1 << 18
MAX_COMMENTS = 50
MAX_COMMENT = 2000
RANGE = re.compile(r"bytes=(\d+)-(\d*)")
ASSETS = resources.files("proofreel")
APPROVE = "merge by your repo's rules"
VERDICTS = ("approve", "approve_next", "needs_work", "reject")
# The fields of a comment's anchor that the frame may set, and the longest text of each. Numbers are rounded.
WORDS = {"kind": 12, "tag": 24, "label": 160, "text": 200, "heading": 120, "selector": 300, "hash": 80, "src": 300,
         "moment": 300}
NUMBERS = ("x", "y", "w", "h", "t", "fx", "fy")


class Replaced(Problem):
    """The item that `wait` waits on was replaced by a newer run of its flow."""


def url(port=PORT):
    return f"http://127.0.0.1:{port}"


def git(*args):
    try:
        done = subprocess.run(["git", *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def here():
    """The repo and branch of the current folder."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return {"repo": Path(common).parent.name if common else "", "branch": git("branch", "--show-current")}


def path_of(id):
    return FOLDER / f"{id}.json"


def load(id):
    if not re.fullmatch(r"[a-z0-9-]+", id) or not path_of(id).exists():
        raise Problem(f"No inbox item {id}. `proofreel inbox list` shows the items.")
    return json.loads(path_of(id).read_text())


def save(item):
    FOLDER.mkdir(parents=True, exist_ok=True)
    page.atomic(path_of(item["id"]), json.dumps(item))


@contextlib.contextmanager
def locked():
    """One writer of the items at a time: the agent's `add` and the person's decision run in two processes."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    with open(FOLDER / "items.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def items():
    """Every item, oldest first."""
    found = [json.loads(p.read_text()) for p in FOLDER.glob("*.json")] if FOLDER.exists() else []
    return sorted(found, key=lambda item: item["added"])


def verdict_of(folder):
    """The verdict of the newest suite run (or newest run) in a review folder. None for a page that is not one."""
    runs = page.load_runs(folder)
    if not runs:
        return None
    newest = page.suite_of(runs[-1])
    verdicts = {r["verdict"] for r in runs if not newest or page.suite_of(r) == newest}
    return "problem" if "problem" in verdicts else "works" if "works" in verdicts else "shown"


def title_of(file):
    runs = page.load_runs(file.parent)
    return (runs[-1].get("suite") or runs[-1])["title"] if runs else file.stem if file.name != "index.html" else file.parent.name


def add(target, title=None, from_="", pr=None, on_approve="", flow=""):
    """Queue a review page (a review folder, or an HTML file) or a plan (a folder with machine.json). Returns the item.
    With a flow key, the item replaces the waiting item of the same flow in this repo and branch (see follow)."""
    file = Path(target).resolve()
    if plan.is_plan(file):
        title = title or plan.load(file)["title"]
        if found := plan_check.check(file):
            raise Problem(f"The plan check found {len(found)} problem{'s' * (len(found) > 1)}; run `proofreel plan check {target}`")
        id = new_id(title)
        return enqueue({"id": id, "kind": "plan", "title": title, "page": str(keep_plan(file, id)), "source": str(file),
                        "verdict": None, "answers": {}}, from_, pr, on_approve, flow)
    file = file / "index.html" if file.is_dir() else file
    if not file.is_file():
        raise Problem(f"{target} is not a review folder, a plan folder, or an HTML page.")
    title = title or title_of(file)
    id = new_id(title)
    return enqueue({"id": id, "title": title, "page": str(keep(file, id)), "source": str(file),
                    "verdict": verdict_of(file.parent)}, from_, pr, on_approve, flow)


def new_id(title):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "item"
    return f"{slug}-{secrets.token_hex(2)}"


def enqueue(item, from_, pr, on_approve, flow):
    item = {**item, "from": from_, "pr": pr, "commit": session.revision(), "on_approve": on_approve,
            "added": stamp(), **here(), **({"flow": flow} if flow else {})}
    with locked():
        item = follow(item) if flow else item
        save(item)
    return item


def follow(item):
    """The new run of a flow: it replaces each waiting item of the same flow, repo, and branch, and links the newest
    item of the flow as previous, decided or not, with what changed since it. Another branch is another agent's work:
    its wait must not end on this run."""
    same = [i for i in items() if (i.get("flow"), i["repo"], i["branch"]) == (item["flow"], item["repo"], item["branch"])]
    if not same:
        return item
    item = {**item, "previous": same[-1]["id"], "changes": compare(same[-1], item)}
    for old in same:
        if not old.get("decision") and not old.get("superseded_by"):
            save({**old, "superseded_by": item["id"], "superseded_at": int(time.time())})
    return item


def compare(before, after):
    """What changed from the page of one item to the page of the next, or None when a page has no steps."""
    return changes.between(changes.steps(Path(before["page"]).parent), changes.steps(Path(after["page"]).parent))


def supersede(old_id, new_id):
    """Replace a waiting item by hand with a newer one, such as one queued before flow keys. Returns the new item."""
    with locked():
        old, new = load(old_id), load(new_id)
        if old_id == new_id:
            raise Problem("An item cannot replace itself.")
        for i in (old, new):
            if i.get("superseded_by"):
                raise Problem(f"{i['id']} was replaced by {i['superseded_by']} already.")
        if old.get("decision"):
            raise Problem(f"{old_id} has a decision. Only a waiting item can be replaced.")
        new = {**({"flow": old["flow"]} if old.get("flow") else {}), **new, "previous": old_id, "changes": compare(old, new)}
        save({**old, "superseded_by": new_id, "superseded_at": int(time.time())})
        save(new)
    return new


def newest(item):
    """The item that replaced this one last, following the chain of replacements."""
    while item.get("superseded_by"):
        item = load(item["superseded_by"])
    return item


def keep(file, id):
    """A copy of the page folder in the inbox, so a later run that writes the same folder does not change the item."""
    size = sum(f.stat().st_size for f in file.parent.rglob("*") if f.is_file())
    if size > KEEP_MAX:
        raise Problem(f"{file.parent} has {size >> 20} MB. The inbox keeps a copy of each page; keep it under {KEEP_MAX >> 20} MB.")
    copy = FOLDER / "pages" / id
    shutil.copytree(file.parent, copy, symlinks=True)
    return copy / file.name


def keep_plan(folder, id):
    """A copy of the plan's files in the inbox, and its page built from the copy."""
    copy = FOLDER / "pages" / id
    copy.mkdir(parents=True)
    for name in plan.FILES:
        if (folder / name).is_file():
            shutil.copy(folder / name, copy / name)
    if (folder / plan.BUILT).is_dir():
        shutil.copytree(folder / plan.BUILT, copy / plan.BUILT)
    page.atomic(copy / "index.html", plan.page(copy, "inbox"))
    return copy / "index.html"


def map_folder():
    return FOLDER / "apps"


def show_app(folder):
    """Show a map folder as the current app, in place of the map of the same id. Returns its record."""
    folder = Path(folder).resolve()
    found = appmap.load(folder)
    with locked():
        old = next((a for a in apps() if a["id"] == found["id"]), None)
        before = Path(old["page"]).parent if old else None
        body = appmap.page(folder, before)
        copy = map_folder() / f"{found['id']}-{secrets.token_hex(4)}"
        shutil.copytree(folder, copy)
        page.atomic(copy / "index.html", body)
        since = changes.between(appmap.steps(before), appmap.steps(copy)) if before else None
        record = {**{k: found.get(k) for k in ("id", "title", "commit", "recorded", "repo", "branch", "watch")},
                  "screens": len(found["screens"]), "page": str(copy / "index.html"), "line": since["line"] if since else ""}
        page.atomic(map_folder() / f"{found['id']}.json", json.dumps(record))
        if before:
            shutil.rmtree(before)
    return record


def apps():
    """The record of each map the inbox shows."""
    return sorted((json.loads(p.read_text()) for p in map_folder().glob("*.json")), key=lambda a: a["title"])


def public_app(app):
    """A map as the inbox page gets it: with how many changes the app got after it was recorded."""
    folder = Path(app["page"]).parent.name
    return {**{k: app[k] for k in ("id", "title", "commit", "recorded", "branch", "screens", "line")},
            "behind": appmap.lag(app), "url": f"/app/{folder}/index.html"}


def machine_of(item):
    return plan.load(Path(item["page"]).parent)


def clean(raw):
    """A comment's anchor from the page frame, cut to the known fields. The frame is the agent's page: never trust it."""
    raw = raw if isinstance(raw, dict) else {}
    anchor = {k: " ".join(raw[k].split())[:n] for k, n in WORDS.items() if isinstance(raw.get(k), str) and raw[k].strip()}
    for k in NUMBERS:
        if isinstance(raw.get(k), (int, float)) and not isinstance(raw[k], bool) and abs(raw[k]) < 1e7:
            anchor[k] = round(raw[k], 3) if k in ("fx", "fy") else round(raw[k], 1) if k == "t" else round(raw[k])
    return anchor


def set_comments(id, comments):
    """Replace the comments of an item that waits for a decision. Returns the item."""
    with locked():
        item = load(id)
        if item.get("decision"):
            raise Problem(f"{id} has a decision already. Undo it to change the comments.")
        if not isinstance(comments, list) or len(comments) > MAX_COMMENTS:
            raise Problem(f"An item takes at most {MAX_COMMENTS} comments.")
        kept = []
        for c in comments:
            text = str(c.get("text", "")).strip()[:MAX_COMMENT] if isinstance(c, dict) else ""
            if text:
                at = c.get("at")
                kept.append({"n": len(kept) + 1, "text": text, "anchor": clean(c.get("anchor")),
                             "at": at if isinstance(at, (int, float)) and not isinstance(at, bool) and 0 < at < 1e11 else int(time.time())})
        item = {**item, "comments": kept}
        save(item)
    return item


def spot(anchor):
    """Where a comment points, in words the agent can find in its own page."""
    a = anchor
    size = f" of {a['w']:g}x{a['h']:g}" if "w" in a and "h" in a else ""
    point = f", point x {a['x']:g}, y {a['y']:g}{size}" if "x" in a and "y" in a else ""
    heading = f'under "{a["heading"]}"' if a.get("heading") else ""
    page = f"page {a['hash']}" if a.get("hash") else ""
    if a.get("kind") == "image":
        embedded = a.get("src", "embedded") == "embedded"
        what = ("Embedded image" if embedded else f"Image {a['src']}") + point
        where = (f'alt "{a["text"]}"' if a.get("text") else "", heading, a.get("selector", "") if embedded else "", page)
    elif a.get("kind") == "video":
        moment = f", {a['moment']}" if a.get("moment") else f" at {a['t']:g} s" if "t" in a else ""
        what = f"Video {a.get('src', '')}".rstrip() + moment + point
        where = ("" if a.get("moment") else page,)
    else:
        what = (a.get("label") or a.get("tag") or "The page") + point
        where = (heading, a.get("selector", ""), page)
    where = "; ".join(x for x in where if x)
    return what + (f" ({where})" if where else "")


def notes(item):
    """The comments block of a decision, indented so each decision still starts a line in `check`."""
    comments = item.get("comments") or []
    if not comments:
        return ""
    lines = [f"Comments on {item.get('source') or item['title']} ({len(comments)}):"]
    lines += [f"{c['n']}. {spot(c['anchor'])}: {' '.join(c['text'].split())}" for c in comments]
    return "".join(f"\n  {line}" for line in lines)


def message(item, verdict, text):
    """What the agent reads."""
    tweaks = " Make the tweaks in the comments below; no second look is needed." if item.get("comments") else ""
    match verdict:
        case "approve": said = f"Approved: {item['title']}.{tweaks} Then: {item['on_approve'] or APPROVE}."
        case "approve_next": said = f"Approved: {item['title']}.{tweaks} Next mission: {text}"
        case "needs_work": said = f"Needs work: {text or 'see the comments.'}"
        case _: said = f"Rejected: {text or 'no reason given'}. Close the branch."
    return said + notes(item)


def stamp():
    """The time now to the millisecond, rounded down: rounded up, a decision could be dated ahead of the clock."""
    return math.floor(time.time() * 1000) / 1000


def decide(id, verdict, text="", drafts=None):
    """Record the decision of the person, with the comments on the page. Returns the item. Problem when it is not
    valid, already made, or the item was replaced. drafts: for a plan, the note texts that the person typed and did
    not save."""
    with locked():
        item, text = load(id), text.strip()
        if verdict not in VERDICTS:
            raise Problem(f"Unknown decision {verdict}.")
        if item.get("decision"):
            raise Problem(f"{id} has a decision already.")
        if item.get("superseded_by"):
            raise Problem(f"{id} was replaced by {item['superseded_by']}, a newer run of its flow. Decide on that one.")
        if item.get("kind") == "plan":
            return decide_plan(item, verdict, text, drafts or {})
        if not text and (verdict == "approve_next" or verdict == "needs_work" and not item.get("comments")):
            raise Problem("This decision needs a text.")
        item = {**item, "decision": {"verdict": verdict, "text": message(item, verdict, text), "at": stamp()}}
        save(item)
    return item


def decide_plan(item, verdict, text, drafts):
    machine, answers = machine_of(item), item.get("answers", {})
    for key, note in drafts.items():
        answers = plan.answer(machine, answers, key, {"note": note})
    said = plan.answered(answers) or item.get("comments")
    if (verdict == "approve_next" and not text) or (verdict == "needs_work" and not text and not said):
        raise Problem("This decision needs a text.")
    item = {**item, "answers": answers, "decision": {
        "verdict": verdict, "text": plan.message(item, machine, answers, verdict, text) + notes(item), "at": stamp()}}
    save(item)
    return item


def answer(id, key, patch):
    """Save one answer of the person on a plan that waits. Returns the item."""
    with locked():
        item = load(id)
        if item.get("kind") != "plan":
            raise Problem(f"{id} is not a plan.")
        if item.get("decision"):
            raise Problem("This plan has a decision. Undo it to change an answer.")
        item = {**item, "answers": plan.answer(machine_of(item), item.get("answers", {}), key, patch)}
        save(item)
    return item


def undo(id):
    """Take back a decision that no agent has read. Returns the item."""
    with locked():
        item = load(id)
        if not item.get("decision"):
            raise Problem(f"{id} has no decision.")
        if item.get("picked"):
            raise Problem(f"{item['from'] or 'The agent'} read it already. Tell it the change yourself.")
        item = {k: v for k, v in item.items() if k != "decision"}
        save(item)
    return item


def delivered(item):
    """A decision goes to the agent HOLD seconds after it is made, so the person can undo a wrong press."""
    return bool(item.get("decision")) and time.time() - item["decision"]["at"] >= HOLD


def pick(item):
    """Mark a decision as read by the agent, and return its text."""
    if not item.get("picked"):
        save({**item, "picked": {"at": int(time.time())}})
    return item["decision"]["text"]


def wait(id, timeout=None):
    """The decision text of an item, once there is one. None when timeout seconds pass first. Replaced, at once, when
    a newer run of its flow replaced it."""
    end = None if timeout is None else time.time() + timeout
    while not delivered(item := load(id)):
        if item.get("superseded_by"):
            new = newest(item)["id"]
            raise Replaced(f"{id} was replaced by {new}, a newer run of the same flow. Now run: proofreel inbox wait {new}")
        if end is not None and time.time() >= end:
            return None
        time.sleep(POLL)
    return pick(item)


def check(only_here=False):
    """The decision texts that no agent has read yet (of this repo and branch with only_here)."""
    place = here()
    return [pick(i) for i in items() if delivered(i) and not i.get("picked")
            and (not only_here or (i["repo"], i["branch"]) == (place["repo"], place["branch"]))]


def listing(replaced=False):
    """One line for each item. A replaced item shows only with replaced."""
    return [f"{i['id']}  {'superseded by ' + i['superseded_by'] if i.get('superseded_by') else 'picked up' if i.get('picked') else 'decided' if i.get('decision') else 'waiting'}"
            f"{', page cleaned up' if i.get('cleaned') else ''}  {'plan: ' if i.get('kind') == 'plan' else ''}{i['title']}  {i['from']}"
            for i in items() if replaced or not i.get("superseded_by")]


def copy_of(item):
    """The inbox's own copy of the item's page folder, or None. An item queued before the inbox kept copies (1.4.0)
    shows the page from the agent's folder or a session, which is not the inbox's to delete."""
    copy = (FOLDER / "pages" / item["id"]).resolve()
    if copy.parent != (FOLDER / "pages").resolve() or not Path(item.get("page", "/")).resolve().is_relative_to(copy):
        return None
    return copy


def done(item):
    """When nothing more happens to an item: its decision was read, or a newer run replaced it. None while it waits."""
    if item.get("superseded_by"):
        return item["superseded_at"]
    return item["decision"]["at"] if item.get("decision") and item.get("picked") else None


def recent():
    """The items the page shows: each one that waits for the person or the agent, and the last SHOWN finished ones."""
    every = items()
    finished = sorted((i for i in every if done(i) is not None), key=done)
    old = {i["id"] for i in finished[:-SHOWN]}
    return [i for i in every if i["id"] not in old]


def version():
    """A tag that changes when an item is added, changed, or deleted. It reads no item."""
    files = sorted((e.name, e.stat().st_mtime_ns, e.inode()) for e in os.scandir(FOLDER) if e.name.endswith(".json"))
    return f'"{hashlib.sha256(repr(files).encode()).hexdigest()[:32]}"'


def stale(days):
    """The items whose page copy can go: done over `days` days ago (at least 1)."""
    cutoff = time.time() - max(days, 1) * 86400
    return [i for i in items() if (at := done(i)) is not None and at < cutoff and copy_of(i)
            and (not i.get("cleaned") or copy_of(i).exists())]


def drop_page(item):
    """Delete the page copy of an item and say so on it. The item keeps its decision and comments. A read or replaced
    item never changes again (no undo, no comments, no second pick), so this write races with nothing."""
    if copy := copy_of(item):
        shutil.rmtree(copy, ignore_errors=True)
    save({**item, "cleaned": item.get("cleaned") or int(time.time())})


def hosts():
    """The extra host names the person opened, one per line in the hosts file."""
    path = FOLDER / "hosts"
    return sorted(set(path.read_text().split())) if path.exists() else []


def set_hosts(names):
    """Replace the extra host names. An empty list closes them all. Problem for a name that is not a plain host."""
    names = sorted({n.strip().lower() for n in names if n.strip()})
    for name in names:
        if not re.fullmatch(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?", name):
            raise Problem(f"{name} is not a plain host name. Use the name only, like box.example.ts.net.")
    FOLDER.mkdir(parents=True, exist_ok=True)
    page.atomic(FOLDER / "hosts", "\n".join(names))
    return names


def token():
    """The secret of this install. The inbox page carries it, and a decision needs it."""
    path = FOLDER / "token"
    if not path.exists():
        FOLDER.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w") as out:
                out.write(secrets.token_hex(16))
    return path.read_text().strip()


def document(secret):
    """The inbox page: the design tokens and base rules of the review page, the inbox's own styles and markup, and its script."""
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Review inbox</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="inbox-token" content="{secret}">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>{page.tokens()}</style>
{ASSETS.joinpath('inbox.html').read_text()}
<script>{ASSETS.joinpath('inbox.js').read_text()}</script>
"""


def public(item):
    """An item as the inbox page gets it. A replaced item leaves out what changed: the page shows only its successor."""
    hidden = ("page", "source", "changes") if item.get("superseded_by") else ("page", "source")
    return {**{k: v for k, v in item.items() if k not in hidden}, "hold": HOLD,
            "url": f"/item/{item['id']}/{Path(item['page']).name}"}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body=b"", kind="text/plain; charset=utf-8", **headers):
        body = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Content-Length": len(body), "X-Content-Type-Options": "nosniff",
                            "Cache-Control": "no-store", **headers}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def reply(self, status, data):
        self.send(status, json.dumps(data), "application/json")

    def local(self):
        """Only a request that names this server as its host: a page on another name cannot reach it."""
        port = self.server.server_port
        host = (self.headers.get("Host") or "").lower()
        return host in (f"127.0.0.1:{port}", f"localhost:{port}") or re.sub(r":\d+$", "", host) in self.server.hosts

    def origin_ok(self):
        port = self.server.server_port
        origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        origins |= {f"{scheme}://{h}" for h in self.server.hosts for scheme in ("http", "https")}
        return (self.headers.get("Origin") or "").lower() in origins

    def do_GET(self):
        if not self.local():
            return self.send(403, "Wrong host.")
        path, _, query = self.path.partition("?")
        if path == "/":
            return self.send(200, document(self.server.secret), "text/html; charset=utf-8")
        if path == "/items":
            # The tag comes first: an item that changes after it is sent again at the next request, never missed.
            tag = version()
            if self.headers.get("If-None-Match") == tag:
                return self.send(304, ETag=tag)
            return self.send(200, json.dumps([public(i) for i in recent()]), "application/json", ETag=tag)
        if path == "/apps":
            return self.send(200, json.dumps([public_app(a) for a in apps()]), "application/json")
        if match := re.fullmatch(r"/item/([a-z0-9-]+)/(.+)", path):
            try:
                return self.serve_file(Path(load(match[1])["page"]), match[2], query)
            except Problem:
                return self.send(404, "Not found.")
        if match := re.fullmatch(r"/app/([a-z0-9-]+)/(.+)", path):
            return self.serve_file(map_folder() / match[1] / "index.html", match[2])
        self.send(404, "Not found.")

    def serve_file(self, page_file, name, query=""):
        folder = page_file.parent.resolve()
        file = (folder / unquote(name)).resolve()
        if not file.is_relative_to(folder) or not file.is_file():
            return self.send(404, "Not found.")
        if "comments" in query.split("&") and file == page_file.resolve() and file.suffix.lower() in (".html", ".htm"):
            # WHY: the frame has no origin of its own, so the inbox cannot reach into it. The script it adds here
            # draws the comment pins and tells the inbox what the person clicked, by postMessage.
            script = f"\n<script>{ASSETS.joinpath('comment.js').read_text()}</script>\n".encode()
            return self.send(200, file.read_bytes() + script, "text/html; charset=utf-8",
                             **{"Content-Security-Policy": "sandbox allow-scripts"})
        size, start, end, status = file.stat().st_size, 0, file.stat().st_size - 1, 200
        if ranged := RANGE.fullmatch(self.headers.get("Range", "")):
            start, end, status = int(ranged[1]), min(int(ranged[2] or end), end), 206
            if start > end:
                return self.send(416, "", **{"Content-Range": f"bytes */{size}"})
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self.send_response(status)
        for header, value in {"Content-Type": kind, "Content-Length": end - start + 1, "Accept-Ranges": "bytes",
                              "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox allow-scripts",
                              **({"Content-Range": f"bytes {start}-{end}/{size}"} if status == 206 else {})}.items():
            self.send_header(header, value)
        self.end_headers()
        try:
            with open(file, "rb") as source:
                source.seek(start)
                left = end - start + 1
                while left and (chunk := source.read(min(left, 1 << 16))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if not self.local() or self.path not in ("/decide", "/undo", "/answer", "/comments"):
            return self.send(404, "Not found.")
        if not self.origin_ok() or not hmac.compare_digest(self.headers.get("X-Inbox-Token", ""), self.server.secret):
            return self.reply(403, {"error": "Not allowed."})
        try:
            size = int(self.headers.get("Content-Length", ""))
            body = json.loads(self.rfile.read(size)) if 0 < size <= MAX_BODY else {}
            match self.path:
                case "/undo": item = undo(body["id"])
                case "/answer": item = answer(body["id"], str(body["key"]), dict(body["patch"]))
                case "/comments": item = set_comments(body["id"], body["comments"])
                case _: item = decide(body["id"], body["verdict"], str(body.get("text", "")), dict(body.get("notes") or {}))
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "Bad request."})
        except Problem as problem:
            return self.reply(409, {"error": str(problem)})
        self.reply(200, public(item))


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 256  # A map page asks for all its pictures at once.


def server(port=PORT):
    """The inbox server, bound to this machine only. Problem when the port is taken."""
    try:
        httpd = Server(("127.0.0.1", port), Handler)
    except OSError as error:
        raise Problem(f"The inbox port {port} is in use ({error.strerror}). Is the inbox running? `proofreel inbox stop` ends it.") from None
    httpd.secret, httpd.daemon_threads, httpd.hosts = token(), True, hosts()
    return httpd


def serve(also=None):
    """Run the inbox server here. also (a list of host names) replaces the extra hosts and starts it detached."""
    if also is not None:
        names = set_hosts(also)
        if stop():
            for _ in range(50):
                if not running():
                    break
                time.sleep(0.1)
        ensure_server()
        print(f"The inbox runs at http://127.0.0.1:{PORT}" + "".join(f" and https://{h}" for h in names) + ".")
        return
    httpd = server()
    if httpd.hosts:
        print(f"Also open to: {', '.join(httpd.hosts)}", flush=True)
    (FOLDER / "server.pid").write_text(f"{os.getpid()} {__version__}")
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=httpd.shutdown).start())
    try:
        httpd.serve_forever()
    finally:
        (FOLDER / "server.pid").unlink(missing_ok=True)


def running(port=PORT):
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def served_version():
    """The proofreel version of the running inbox server, from its pid file; None when it does not say."""
    try:
        parts = (FOLDER / "server.pid").read_text().split()
    except OSError:
        return None
    return parts[1] if len(parts) > 1 else None


def ensure_server():
    """Start the inbox server, detached, when it does not run. A server of another proofreel version (one that ran
    before an upgrade) is restarted, so the page and the server it talks to are the same version."""
    if running():
        if served_version() == __version__ or not stop():
            return
        for _ in range(50):
            if not running():
                break
            time.sleep(0.1)
    FOLDER.mkdir(parents=True, exist_ok=True)
    with open(FOLDER / "server.log", "a") as log:
        subprocess.Popen([sys.executable, "-m", "proofreel.inbox"], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         start_new_session=True)
    for _ in range(50):
        if running():
            return
        time.sleep(0.1)
    raise Problem(f"The inbox server did not start. See {FOLDER / 'server.log'}.")


def stop():
    """End the inbox server. Returns False when it did not run."""
    pidfile = FOLDER / "server.pid"
    if not pidfile.exists():
        return False
    try:
        os.kill(int(pidfile.read_text().split()[0]), signal.SIGTERM)
    except ProcessLookupError:
        pidfile.unlink()
        return False
    return True


if __name__ == "__main__":
    try:
        serve()
    except Problem as problem:
        sys.exit(f"proofreel: {problem}")
