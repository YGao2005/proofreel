"""Old recordings and old inbox pages go away on their own, so they do not fill the disk.

A session (a raw recording in the sessions folder) goes `days` (7) after it last changed. The review folders it was
published to, and the inbox, keep their own copies of its page and video. A session is kept while it records, and
while an inbox item shows its page from it (an item queued before 1.4.1), or
while an item that no agent has picked up yet was queued from it: its comments point the agent at files there.

The page copy of an inbox item goes `inbox_days` (30) after the decision, once the agent has read the decision, or
after a newer run of its flow replaced it. The item stays, with its decision and comments, and says that its page was
cleaned up. An item that waits, or whose decision no agent has read, keeps its page.

A run VM that leaked goes after `RUN_VM_DAYS` (1): a Tart VM named <run>.vm that is stopped, that no run record
names, and that nothing started or wrote to for a day (`tart.leaked`). `vm down` deletes the run VM of a run that
ends well, and the disk guard of another tool leaves every `*.vm` and `pr-*` VM to proofreel. Tart is shared by every
proofreel home but run records are not, so this runs only under the default home (~/.proofreel): under a
PROOFREEL_HOME it would take the VMs that the default home's records name for strays.

A VM state goes `state_days` (7) after its last start or save, when it is a child of another state, no state was made
from it, and no run VM runs from it (`vm.idle`). A root made with `vm base` stays. Before 1.5.0 a start left no
mark, so the age counts from no earlier than the first cleanup that looked at states (the file `states-since`): an
upgrade does not drop a state that was started yesterday but saved a month ago. States go last, each on its own, so
one that Tart cannot delete stops nothing else. Clones share disk blocks, so the space a state frees is measured as
the change in free disk space, not as the size of its files.

`auto` does this at most once a day, when a recording starts or a page is queued. It is on until the person runs
`proofreel clean --auto off`. Its settings live in their own folder, since a run name can take any `<name>.json`
in the proofreel home. It never fails the command that called it, and it writes only to stderr: agents read
stdout.
"""

import json
import shutil
import sys
import time
from pathlib import Path
from typing import NamedTuple

from . import HOME, Problem, inbox, page, recording, tart, vm

SETTINGS = HOME / "cleanup" / "settings.json"
STAMP = HOME / "cleanup" / "last-run"
SINCE = HOME / "cleanup" / "states-since"
DAYS, INBOX_DAYS, STATE_DAYS, RUN_VM_DAYS = 7, 30, 7, 1
DEFAULT_HOME = Path.home() / ".proofreel"


def settings():
    """{"auto", "days", "inbox_days", "state_days"}: what the person set, else on, 7, 30, and 7."""
    try:
        saved = json.loads(SETTINGS.read_text())
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    return {"auto": saved.get("auto") is not False, "days": number(saved.get("days"), DAYS),
            "inbox_days": number(saved.get("inbox_days"), INBOX_DAYS),
            "state_days": number(saved.get("state_days"), STATE_DAYS)}


def number(value, default):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 1 else default


def configure(auto, days=None, inbox_days=None, state_days=None):
    """Turn the automatic cleanup on or off, with new ages when given. Returns the settings."""
    given = {"days": days, "inbox_days": inbox_days, "state_days": state_days}
    for key, value in given.items():
        if value is not None and value < 1:
            raise Problem(f"--{key.replace('_', '-')} takes 1 day or more.")
    now = settings()
    new = {"auto": auto, **{key: now[key] if value is None else value for key, value in given.items()}}
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    page.atomic(SETTINGS, json.dumps(new))
    return new


def describe(s):
    if not s["auto"]:
        return "Automatic cleanup is off. `proofreel clean` still cleans when you run it."
    return (f"Automatic cleanup is on: sessions go after {s['days']:g} days, the page of a sent inbox item "
            f"{s['inbox_days']:g} days after the decision once the agent has read it, and a child VM state after "
            f"{s['state_days']:g} days with no use, and a run VM that leaked after {RUN_VM_DAYS} day. It runs at most "
            "once a day, when a recording starts or a page is queued.")


def size(folder):
    total = 0
    for file in Path(folder).rglob("*"):
        try:
            total += file.lstat().st_size if file.is_file() else 0
        except OSError:
            continue
    return total


class Cleaned(NamedTuple):
    sessions: list
    items: list
    states: list
    run_vms: list
    freed: int


def run(days, inbox_days, state_days):
    """Clean now. Returns what went: session folders, inbox items whose page went, VM states, run VMs, and the bytes
    freed."""
    queued = inbox.items()
    keep = [i["page"] for i in queued if i.get("page") and not inbox.copy_of(i)]
    keep += [i["source"] for i in queued if i.get("source") and inbox.done(i) is None]
    freed = sum(size(f) for f in recording.old(days, keep=keep))
    sessions = recording.clean(days, keep=keep)
    items = inbox.stale(inbox_days)
    for item in items:
        freed += size(inbox.copy_of(item))
        inbox.drop_page(item)
    SINCE.parent.mkdir(parents=True, exist_ok=True)
    before = shutil.disk_usage(SINCE.parent).free
    states = drop_states(state_days)
    run_vms = drop_run_vms(RUN_VM_DAYS)
    gained = max(shutil.disk_usage(SINCE.parent).free - before, 0) if states or run_vms else 0
    return Cleaned(sessions, items, states, run_vms, freed + gained)


def drop_states(days):
    """Drop the idle child states. Each is checked again just before it goes, since another agent may have started it
    since the list was made; one that fails to go stays, and is named on stderr."""
    SINCE.parent.mkdir(parents=True, exist_ok=True)
    if not SINCE.exists():
        SINCE.touch()
    since = SINCE.stat().st_mtime
    dropped = []
    for name in vm.idle(days, since):
        try:
            if name in vm.idle(days, since):
                vm.drop(name)
                dropped.append(name)
        except Exception as error:  # noqa: BLE001 - one state that Tart cannot delete must not keep the others
            print(f"proofreel: could not delete the VM state {name}: {error}", file=sys.stderr)
    return dropped


def drop_run_vms(days):
    """Delete the run VMs that leaked, each checked again just before it goes. Only under the default home: see the top
    of this file."""
    if HOME.resolve() != DEFAULT_HOME.resolve():
        return []
    deleted = []
    try:
        leaked = tart.leaked(days, vm.run_vms())
        for machine in leaked:
            try:
                if machine in tart.leaked(days, vm.run_vms()):
                    tart.tart("delete", machine)
                    deleted.append(machine)
            except Exception as error:  # noqa: BLE001 - one VM that Tart cannot delete must not keep the others
                print(f"proofreel: could not delete the run VM {machine}: {error}", file=sys.stderr)
    except Exception as error:  # noqa: BLE001 - Tart may not answer: the sessions that went are still reported
        print(f"proofreel: could not list the Tart VMs: {error}", file=sys.stderr)
    return deleted


def report(cleaned):
    sessions, items, states, run_vms, freed = cleaned
    parts = [p for p in (f"{len(sessions)} session{'' if len(sessions) == 1 else 's'}" if sessions else "",
                         f"the pages of {len(items)} sent inbox item{'' if len(items) == 1 else 's'}" if items else "",
                         f"the VM state{'' if len(states) == 1 else 's'} {', '.join(states)}" if states else "",
                         f"the leaked run VM{'' if len(run_vms) == 1 else 's'} {', '.join(run_vms)}" if run_vms else "")
             if p]
    if not parts:
        return "Nothing to clean up."
    said = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    amount = f"{freed / 1e9:.1f} GB" if freed >= 1e9 else f"{freed / 1e6:.0f} MB"
    return f"Cleaned up {said} ({amount})."


def auto():
    """The once-a-day cleanup. Never raises: a full disk or a folder in use must not stop a recording."""
    try:
        s = settings()
        if not s["auto"] or STAMP.exists() and time.time() - STAMP.stat().st_mtime < 86400:
            return
        STAMP.parent.mkdir(parents=True, exist_ok=True)
        STAMP.touch()
        cleaned = run(s["days"], s["inbox_days"], s["state_days"])
        if any(cleaned[:4]):
            print(f"proofreel: {report(cleaned)} Sessions go after {s['days']:g} days, sent inbox pages after "
                  f"{s['inbox_days']:g}, idle child VM states after {s['state_days']:g}, and leaked run VMs after "
                  f"{RUN_VM_DAYS}. `proofreel clean --auto off` keeps them.", file=sys.stderr)
    except Exception as error:  # noqa: BLE001 - the cleanup is a side job of the command that called it
        print(f"proofreel: the automatic cleanup failed: {error}", file=sys.stderr)
