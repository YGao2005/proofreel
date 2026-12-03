import json
import os
import time
from pathlib import Path

import pytest

from proofreel import Problem, cleanup, cli, inbox, qemu, recording, tart, vm

DAY = 86400


@pytest.fixture
def place(home, monkeypatch):
    """A fresh home with sessions and an inbox, and the automatic cleanup on."""
    monkeypatch.setattr(inbox, "FOLDER", home / "inbox")
    monkeypatch.setattr(cleanup, "HOME", home)
    monkeypatch.setattr(cleanup, "DEFAULT_HOME", home)
    def no_tart(*args, **_kwargs):
        raise AssertionError(f"A test reached the real Tart: tart {' '.join(args)}")
    monkeypatch.setattr(tart, "tart", no_tart)
    monkeypatch.setattr(tart, "vms", lambda: {})
    cleanup.configure(True)
    return home


def session(home, name, days_old):
    folder = home / "sessions" / name
    folder.mkdir(parents=True)
    (folder / "session.mp4").write_bytes(b"v" * 1000)
    (folder / "index.html").write_text("<h1>Run</h1>")
    then = time.time() - days_old * DAY
    os.utime(folder, (then, then))
    return folder


def sent(home, name, days_ago, picked=True):
    """An item queued from its own folder, decided days_ago, and read by its agent when picked."""
    folder = home / "proofs" / name
    folder.mkdir(parents=True)
    (folder / "index.html").write_text(f"<h1>{name}</h1>")
    (folder / "session.mp4").write_bytes(b"v" * 2000)
    item = inbox.add(folder, name, "agent-1", on_approve="merge it")
    if days_ago is None:
        return item
    item = inbox.decide(item["id"], "needs_work", "Fix the title")
    item = {**item, "decision": {**item["decision"], "at": time.time() - days_ago * DAY},
            **({"picked": {"at": int(time.time())}} if picked else {})}
    inbox.save(item)
    return item


def test_old_sessions_go_but_not_one_that_records_or_that_the_inbox_still_needs(place):
    old, live, shown, fresh, source = (session(place, n, d) for n, d in
                                       (("old", 8), ("live", 8), ("shown", 8), ("fresh", 1), ("source", 8)))
    # Another run name records side by side: its pointer is not this run's.
    (place / "other-session.json").write_text(json.dumps({"dir": str(live), "pid": 0}))
    # An item queued before 1.4.1 shows its page from the session itself, and from no copy of its own.
    inbox.save({"id": "legacy-0001", "title": "Legacy", "page": str(shown / "index.html"), "from": "", "added": 1,
                "decision": {"verdict": "approve", "text": "Approved", "at": time.time() - 40 * DAY}, "picked": {"at": 2}})
    # An item queued straight from a session, which no agent has picked up: its comments point at files there.
    inbox.add(source, "From a session", "agent-1")
    os.utime(source, (time.time() - 8 * DAY,) * 2)
    sessions, items, states, run_vms, freed = cleanup.run(7, 30, 7)
    assert sessions == [old] and items == [] and states == [] and run_vms == [] and freed > 1000
    assert not old.exists() and live.exists() and shown.exists() and fresh.exists() and source.exists()
    assert not inbox.load("legacy-0001").get("cleaned")


def test_a_sent_page_goes_30_days_after_a_decision_that_the_agent_read(place):
    gone = sent(place, "gone", 31)
    unread, recent, waiting = sent(place, "unread", 31, picked=False), sent(place, "recent", 2), sent(place, "waiting", None)
    sessions, items, states, run_vms, freed = cleanup.run(7, 30, 7)
    assert [i["id"] for i in items] == [gone["id"]] and freed >= 2000
    after = inbox.load(gone["id"])
    assert after["cleaned"] and after["decision"] == gone["decision"] and after["title"] == "gone"
    assert not (place / "inbox" / "pages" / gone["id"]).exists()
    # The agent's own folder is not the inbox's: only the inbox's copy went.
    assert (place / "proofs" / "gone" / "index.html").exists()
    for kept in (unread, recent, waiting):
        assert Path(kept["page"]).exists() and not inbox.load(kept["id"]).get("cleaned")
    assert "picked up, page cleaned up  gone" in "\n".join(inbox.listing())
    assert cleanup.run(7, 30, 7) == ([], [], [], [], 0)


def test_the_cleanup_runs_once_a_day_on_its_own_says_so_on_stderr_and_can_be_turned_off(place, capsys):
    first = session(place, "first", 9)
    cleanup.auto()
    out = capsys.readouterr()
    assert not first.exists() and out.out == ""
    assert "Cleaned up 1 session (0 MB)." in out.err and "proofreel clean --auto off" in out.err
    second = session(place, "second", 9)
    cleanup.auto()
    assert second.exists(), "It ran twice in a day."
    cleanup.STAMP.unlink()
    cleanup.configure(False)
    cleanup.auto()
    assert second.exists() and capsys.readouterr().err == ""


def test_the_cleanup_is_on_with_7_30_and_7_days_until_the_person_changes_it(place):
    cleanup.SETTINGS.unlink()
    assert cleanup.settings() == {"auto": True, "days": 7, "inbox_days": 30, "state_days": 7}
    cleanup.SETTINGS.write_text("not json")
    assert cleanup.settings() == {"auto": True, "days": 7, "inbox_days": 30, "state_days": 7}
    assert cleanup.configure(True, 3) == {"auto": True, "days": 3, "inbox_days": 30, "state_days": 7}
    assert cleanup.configure(False, state_days=2) == {"auto": False, "days": 3, "inbox_days": 30, "state_days": 2}
    with pytest.raises(Problem, match="--inbox-days takes 1 day or more"):
        cleanup.configure(True, inbox_days=0.5)
    with pytest.raises(Problem, match="--state-days takes 1 day or more"):
        cleanup.configure(True, state_days=0)


def test_the_report_names_what_went_and_the_space_it_freed():
    assert cleanup.report(cleanup.Cleaned([Path("s")], [{"id": "i"}], ["onboarded"], ["x.vm"], 2.5e9)) == (
        "Cleaned up 1 session, the pages of 1 sent inbox item, the VM state onboarded and the leaked run VM x.vm "
        "(2.5 GB).")
    assert cleanup.report(cleanup.Cleaned([], [], ["a", "b"], [], 0)) == "Cleaned up the VM states a, b (0 MB)."
    assert cleanup.report(cleanup.Cleaned([], [], [], [], 0)) == "Nothing to clean up."


def test_a_failed_cleanup_never_stops_the_command(place, monkeypatch, capsys):
    def broken(*_args, **_kwargs):
        raise OSError("disk on fire")
    monkeypatch.setattr(recording, "old", broken)
    cleanup.auto()
    assert "the automatic cleanup failed: disk on fire" in capsys.readouterr().err


def test_clean_cleans_now_or_sets_the_automatic_cleanup(place, capsys):
    old, young = session(place, "old", 4), session(place, "young", 2)
    assert cli.command(["clean", "--days", "3"]) is None
    out = capsys.readouterr().out
    assert f"Deleted {old}" in out and "Cleaned up 1 session" in out and not old.exists() and young.exists()
    cli.command(["clean", "--auto", "off"])
    assert "Automatic cleanup is off" in capsys.readouterr().out and not cleanup.settings()["auto"]
    cli.command(["clean", "--auto", "on", "--days", "14", "--inbox-days", "60", "--state-days", "10"])
    assert "sessions go after 14 days" in capsys.readouterr().out
    assert cleanup.settings() == {"auto": True, "days": 14, "inbox_days": 60, "state_days": 10}
    seen_for(30)
    state("base", "/images/debian.qcow2", 30)
    state("onboarded", "base", 3)
    cli.command(["clean", "--state-days", "2"])
    out = capsys.readouterr().out
    assert "Deleted the VM state onboarded" in out and "the VM state onboarded" in out


def test_starting_a_recording_and_queueing_a_page_run_the_cleanup(place, monkeypatch, capsys):
    ran = []
    monkeypatch.setattr(cleanup, "auto", lambda: ran.append(1))
    monkeypatch.setattr(inbox, "ensure_server", lambda: None)
    monkeypatch.setattr(cli, "target", lambda a: ("cdp://127.0.0.1:1", None, None))
    monkeypatch.setattr(recording, "start", lambda *a, **k: place / "sessions" / "new")
    cli.start(cli.parse(["start", "new"]))
    assert ran == [1]
    folder = place / "proofs" / "p"
    folder.mkdir(parents=True)
    (folder / "index.html").write_text("<h1>P</h1>")
    cli.command(["inbox", "add", str(folder)])
    assert ran == [1, 1]


def seen_for(days):
    """The cleanup has looked at states for `days`: a start was marked all that time."""
    cleanup.SINCE.parent.mkdir(parents=True, exist_ok=True)
    cleanup.SINCE.touch()
    then = time.time() - days * DAY
    os.utime(cleanup.SINCE, (then, then))


def state(name, parent, days_idle, backend="qemu"):
    """A state in the test's home (QEMU and browser folders are there), last started or saved days_idle ago."""
    vm.write_state(name, parent=parent, backend=backend, os="linux", user="u", password="p", warm=False)
    folder = (qemu.folder if backend == "qemu" else vm.backend(backend).folder)(name)
    folder.mkdir(parents=True)
    (folder / "disk.qcow2").write_bytes(b"d" * 1000)
    then = time.time() - days_idle * DAY
    os.utime(vm.STATES / f"{name}.json", (then, then))
    return folder


def test_an_idle_child_state_goes_but_not_a_root_a_parent_one_in_use_one_started_lately_or_a_browser(place):
    seen_for(30)
    state("base", "/images/debian.qcow2", 30)
    state("installed", "base", 30)
    gone = state("onboarded", "installed", 30)
    state("signed-in", "base", 30)
    state("fresh", "base", 30)
    browser = state("signed-in-browser", "web", 30, backend="chrome")
    # Another run name runs a VM from signed-in, and an agent just started fresh.
    (place / "other-run.json").write_text(json.dumps({"state": "signed-in", "backend": "qemu", "os": "linux"}))
    vm.used("fresh")
    states = cleanup.run(7, 30, 7).states
    assert states == ["onboarded"] and not gone.exists() and browser.exists()
    assert {p.stem for p in vm.STATES.glob("*.json")} == {"base", "installed", "signed-in", "fresh",
                                                          "signed-in-browser"}
    # A chain that nobody uses goes from its end: installed has no child now.
    assert cleanup.run(7, 30, 7)[2] == ["installed"]
    assert cleanup.run(7, 30, 7)[2] == []


def test_states_go_only_once_the_cleanup_has_seen_starts_for_the_whole_age(place):
    """Before 1.5.0 a start left no mark: a state saved a month ago may have been started yesterday."""
    state("base", "/images/debian.qcow2", 30)
    state("old", "base", 30)
    assert cleanup.run(7, 30, 7)[2] == [] and cleanup.SINCE.exists()
    first = cleanup.SINCE.stat().st_mtime
    assert cleanup.run(7, 30, 7)[2] == [] and cleanup.SINCE.stat().st_mtime == first
    seen_for(8)
    assert cleanup.run(7, 30, 7)[2] == ["old"]


def test_a_state_that_fails_to_go_stays_and_the_others_still_go(place, monkeypatch, capsys):
    seen_for(30)
    state("base", "/images/debian.qcow2", 30)
    stuck, gone = state("a", "base", 30), state("b", "base", 30)
    drop = qemu.drop
    def busy(name):
        if name == "a":
            raise OSError("busy")
        drop(name)
    monkeypatch.setattr(qemu, "drop", busy)
    assert cleanup.run(7, 30, 7)[2] == ["b"] and stuck.exists() and not gone.exists()
    assert "could not delete the VM state a: busy" in capsys.readouterr().err


def machines(monkeypatch, tmp_path, found):
    """Tart with the given VMs {name: (state, running, hours since Accessed, hours since the disk was written)}. A
    delete is recorded, not run."""
    monkeypatch.setenv("TART_HOME", str(tmp_path / "tart"))
    monkeypatch.setattr(tart.shutil, "which", lambda name: "/usr/local/bin/tart")
    deleted, listing = [], {}
    for name, (state, running, accessed, written) in found.items():
        listing[name] = {"Name": name, "Source": "local", "State": state, "Running": running,
                         **({"Accessed": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - accessed * 3600))}
                            if accessed is not None else {})}
        (tart.folder(name)).mkdir(parents=True)
        (tart.folder(name) / "disk.img").write_bytes(b"d")
        os.utime(tart.folder(name) / "disk.img", (time.time() - written * 3600,) * 2)
    monkeypatch.setattr(tart, "vms", lambda: listing)
    monkeypatch.setattr(tart, "tart", lambda *args, **_: deleted.append(args))
    return deleted


def test_a_run_vm_that_leaked_goes_after_a_day_but_not_one_that_runs_is_named_or_was_used(place, monkeypatch, tmp_path):
    deleted = machines(monkeypatch, tmp_path, {
        "leaked.vm": ("stopped", False, 30, 30),
        "also-leaked.vm": ("stopped", False, 26, 48),
        "running.vm": ("running", True, 30, 30),
        "suspended.vm": ("suspended", False, 30, 30),
        "named.vm": ("stopped", False, 30, 30),
        "started-lately.vm": ("stopped", False, 3, 30),
        "written-lately.vm": ("stopped", False, 30, 2),
        "no-time.vm": ("stopped", False, None, 30),
        "pr-vscode-ready": ("stopped", False, 300, 300),
        "nomi-golden-26": ("stopped", False, 300, 300),
        "bad name.vm": ("stopped", False, 300, 300)})
    # A run that is not running now still names its VM, until its next `vm up` deletes it.
    (place / "pr-run.json").write_text(json.dumps({"vm": "named.vm", "state": "x", "backend": "tart"}))
    result = cleanup.run(7, 30, 7)
    assert result.run_vms == ["also-leaked.vm", "leaked.vm"]
    assert deleted == [("delete", "also-leaked.vm"), ("delete", "leaked.vm")]
    assert "the leaked run VMs also-leaked.vm, leaked.vm" in cleanup.report(result)


def test_run_vms_are_cleaned_only_under_the_default_home(place, monkeypatch, tmp_path):
    """Tart is shared by every home, run records are not: under another home, the VMs that the default home's records
    name would look like strays."""
    deleted = machines(monkeypatch, tmp_path, {"leaked.vm": ("stopped", False, 30, 30)})
    monkeypatch.setattr(cleanup, "DEFAULT_HOME", tmp_path / "somewhere-else")
    assert cleanup.run(7, 30, 7).run_vms == [] and deleted == []


def test_a_tart_that_does_not_answer_keeps_the_report_of_what_else_went(place, monkeypatch, tmp_path, capsys):
    machines(monkeypatch, tmp_path, {})
    def broken():
        raise OSError("tart list failed")
    monkeypatch.setattr(tart, "vms", broken)
    old = session(place, "old", 9)
    result = cleanup.run(7, 30, 7)
    assert result.sessions == [old] and result.run_vms == []
    assert "could not list the Tart VMs: tart list failed" in capsys.readouterr().err


def test_without_tart_there_is_no_run_vm_to_clean_and_no_complaint(place, monkeypatch, capsys):
    monkeypatch.setattr(tart.shutil, "which", lambda name: None)
    assert cleanup.run(7, 30, 7).run_vms == [] and capsys.readouterr().err == ""
