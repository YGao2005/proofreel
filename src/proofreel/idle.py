"""The idle watchdog of a run browser: `python -m proofreel.idle <chrome folder> <idle seconds> <run record>`.

chrome.boot starts it beside Chrome, in the same session. Every proofreel command that uses the run, and the
recorder while it records, touch the beat file. The watchdog ends the run browser when the beat is older than
the idle time, or when Chrome has died. While Chrome starts there is no beat file, and it gets chrome.START_SECONDS more. It leaves when the run's pid file is gone or names another Chrome (vm down,
or a newer run). It ends only the Chrome of its own profile folder. Before it ends the browser, it writes one line with the
reason and the times it read (chrome.note): a failure of `vm up` shows it with Chrome's own output (chrome.output).
"""

import json
import os
import shutil
import sys
import time
from pathlib import Path

from . import chrome, vm
from .vm import alive

POLL = 1


def stopped(address, message):
    """Mark the run record of this browser, so the next command says why it stopped."""
    if vm.CURRENT.exists():
        record = json.loads(vm.CURRENT.read_text())
        if record.get("screen") == address:
            temp = vm.CURRENT.with_suffix(".tmp")
            temp.write_text(json.dumps({**record, "stopped": message}))
            temp.replace(vm.CURRENT)


def reason(pid, closed, gone, pidfile_age, beat_age, idle):
    """The line for chrome.note: which end it was (Chrome gone, or no command for too long), and the times it read."""
    if closed:
        why = f"Gone: Chrome (pid {pid}) was not running at {gone} checks in a row."
    elif beat_age is None:
        why = "Quiet: no beat file, so START_SECONDS and then the idle limit passed."
    else:
        why = "Quiet: no proofreel command within the idle limit."
    beat = "no beat file" if beat_age is None else f"beat file {beat_age:.1f} s old"
    return (f"proofreel idle watchdog: ended the browser. {why} Times: pid file {pidfile_age:.1f} s old, {beat}, "
            f"idle limit {idle:g} s, START_SECONDS {chrome.START_SECONDS} s.")


def age(path, now):
    """Seconds since the file changed, or None when there is no file (another process removes them: vm down, or the
    caller that ends the same Chrome)."""
    try:
        return now - path.stat().st_mtime
    except FileNotFoundError:
        return None


def watch(idle):
    """Run until the browser ends. The pid file says which Chrome this watchdog guards."""
    mine = chrome.pidfile().read_text()
    pid, address = mine.split()
    gone = 0
    while True:
        time.sleep(POLL)
        try:
            if chrome.pidfile().read_text() != mine:
                return
        except FileNotFoundError:
            return
        gone = 0 if alive(int(pid)) else gone + 1
        now = time.time()
        if (pidfile_age := age(chrome.pidfile(), now)) is None:
            return
        beat_age = age(chrome.beat(), now)
        quiet = pidfile_age - chrome.START_SECONDS if beat_age is None else beat_age
        closed = gone > 1
        if closed or quiet > idle:
            break
    minutes = f"{idle / 60:g} min" if idle >= 60 else f"{idle:g} s"
    stopped(address, "The browser closed. Start it again: proofreel vm up web." if closed else
            f"The browser stopped after {minutes} with no proofreel command. Start it again: proofreel vm up web.")
    chrome.note(reason(pid, closed, gone, pidfile_age, beat_age, idle))
    chrome.quit_chrome(flush=False)  # WHY: the profile goes next, so Chrome has nothing to write.
    shutil.rmtree(chrome.folder(vm.MACHINE), ignore_errors=True)
    chrome.beat().unlink(missing_ok=True)


if __name__ == "__main__":
    chrome.FOLDER = Path(sys.argv[1])
    vm.CURRENT = Path(sys.argv[3])
    watch(float(sys.argv[2]))
