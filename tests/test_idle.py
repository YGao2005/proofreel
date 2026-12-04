import json
import os
import signal
import subprocess
import sys
import textwrap
import time

import pytest

from proofreel import Problem, chrome, idle, vm


def running(pattern):
    return subprocess.run(["pgrep", "-f", "--", pattern], capture_output=True).returncode == 0


def gone(pattern, seconds):
    end = time.time() + seconds
    while running(pattern) and time.time() < end:
        time.sleep(0.2)
    return not running(pattern)


@pytest.fixture
def browser(home, chrome_path, monkeypatch):
    monkeypatch.setenv("PROOFREEL_IDLE", "3")
    yield home
    vm.down()


def test_an_idle_browser_ends_with_its_watchdog_and_the_next_command_says_why(browser):
    vm.up("web")
    flag = f"--user-data-dir={chrome.folder(vm.MACHINE)}"
    assert running(flag) and running(f"proofreel.idle {chrome.FOLDER}")
    assert gone(flag, 12) and gone(f"proofreel.idle {chrome.FOLDER}", 5)
    assert not chrome.folder(vm.MACHINE).exists()
    with pytest.raises(Problem, match=r"The browser stopped after 3 s with no proofreel command. Start it again"):
        vm.Run.current()


def test_a_command_within_the_idle_time_keeps_the_browser(browser):
    vm.up("web")
    for _ in range(5):
        time.sleep(1)
        vm.Run.current()
    assert running(f"--user-data-dir={chrome.folder(vm.MACHINE)}")
    vm.down()
    assert gone(f"--user-data-dir={chrome.folder(vm.MACHINE)}", 5) and gone(f"proofreel.idle {chrome.FOLDER}", 5)


def test_a_killed_pytest_leaves_no_chrome(tmp_path, chrome_path):
    (tmp_path / "test_up.py").write_text(textwrap.dedent("""
        import time
        from proofreel import vm

        def test_up():
            vm.up("web")
            time.sleep(60)
    """))
    env = {**os.environ, "PROOFREEL_HOME": str(tmp_path / "home"), "PROOFREEL_IDLE": "3"}
    child = subprocess.Popen([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tmp_path / "test_up.py")],
                             env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    flag = f"--user-data-dir={tmp_path / 'home' / 'chrome' / vm.MACHINE}"
    try:
        end = time.time() + 30
        while not (tmp_path / 'home' / 'pr-run.json').exists() and time.time() < end:
            time.sleep(0.2)
        assert running(flag)
        child.send_signal(signal.SIGKILL)
        assert gone(flag, 15)
    finally:
        child.kill()
        subprocess.run(["pkill", "-KILL", "-f", "--", str(tmp_path / "home")], check=False)


class Clock:
    """A clock that sleep moves, so the watchdog's seconds pass at once."""

    def __init__(self):
        self.now = time.time()

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def watched(home, monkeypatch):
    """A watchdog on a Chrome that is not there: its clock and its pid check are fakes, and quitting Chrome only
    reads what a failure shows (chrome.output) at that moment. Returns (clock, what was shown when Chrome was quit, and whether it was asked to flush). The watchdog deletes the
    profile next, so a flush would be a wait for nothing: it must kill at once.
    Ages start at half seconds, so no check compares two equal times."""
    clock, seen = Clock(), []
    monkeypatch.setattr(idle, "time", clock)
    monkeypatch.setattr(chrome, "quit_chrome", lambda flush=True: seen.append((chrome.output(), flush)))
    chrome.FOLDER.mkdir(parents=True)
    chrome.pidfile().write_text("4242 cdp://127.0.0.1:9")
    chrome.log().write_text("[ERROR:fake] Chrome says hi\n")
    vm.CURRENT.write_text(json.dumps({"screen": "cdp://127.0.0.1:9"}))
    return clock, seen


def age(path, clock, seconds):
    os.utime(path, (clock.now - seconds, clock.now - seconds))


@pytest.mark.parametrize("checks", [[], [True, False]], ids=["Chrome running", "Chrome not seen at the last check"])
def test_a_watchdog_that_ends_a_quiet_browser_says_why_before_it_quits_chrome(watched, monkeypatch, checks):
    """One check that does not see Chrome is not gone: the browser is quiet, and the line and the run record say so."""
    clock, seen = watched
    age(chrome.pidfile(), clock, 12.5)
    chrome.beat().touch()
    age(chrome.beat(), clock, 1.5)
    answers = iter(checks)
    monkeypatch.setattr(idle, "alive", lambda pid: next(answers, True))
    idle.watch(3)
    line = ("proofreel idle watchdog: ended the browser. Quiet: no proofreel command within the idle limit. "
            "Times: pid file 14.5 s old, beat file 3.5 s old, idle limit 3 s, START_SECONDS 30 s.")
    assert chrome.output() == f"[ERROR:fake] Chrome says hi\n{line}"
    assert seen == [(chrome.output(), False)]
    assert json.loads(vm.CURRENT.read_text())["stopped"].startswith("The browser stopped after 3 s with no proofreel command.")


def test_a_watchdog_that_ends_a_browser_that_never_beat_says_why_before_it_quits_chrome(watched, monkeypatch):
    clock, seen = watched
    age(chrome.pidfile(), clock, 10.5)
    monkeypatch.setattr(idle, "alive", lambda pid: True)
    idle.watch(3)
    line = ("proofreel idle watchdog: ended the browser. Quiet: no beat file, so START_SECONDS and then the idle limit "
            "passed. Times: pid file 33.5 s old, no beat file, idle limit 3 s, START_SECONDS 30 s.")
    assert chrome.output() == f"[ERROR:fake] Chrome says hi\n{line}"
    assert seen == [(chrome.output(), False)]


def test_a_watchdog_that_finds_chrome_gone_says_why_before_it_quits_chrome(watched, monkeypatch):
    clock, seen = watched
    age(chrome.pidfile(), clock, 5)
    chrome.beat().touch()
    age(chrome.beat(), clock, 0)
    monkeypatch.setattr(idle, "alive", lambda pid: False)
    idle.watch(3)
    line = ("proofreel idle watchdog: ended the browser. Gone: Chrome (pid 4242) was not running at 2 checks in a row. "
            "Times: pid file 7.0 s old, beat file 2.0 s old, idle limit 3 s, START_SECONDS 30 s.")
    assert chrome.output() == f"[ERROR:fake] Chrome says hi\n{line}"
    assert seen == [(chrome.output(), False)]
    assert json.loads(vm.CURRENT.read_text())["stopped"] == "The browser closed. Start it again: proofreel vm up web."


def test_a_watchdog_that_leaves_because_the_run_ended_writes_nothing(watched, monkeypatch):
    _, seen = watched
    monkeypatch.setattr(idle, "alive", lambda pid: True)
    monkeypatch.setattr(idle.time, "sleep", lambda seconds: chrome.pidfile().unlink())
    idle.watch(3)
    assert chrome.output() == "[ERROR:fake] Chrome says hi\nThe idle watchdog had not ended the browser." and seen == []


def test_a_watchdog_whose_line_cannot_be_written_still_ends_the_browser(watched, monkeypatch):
    """The line is a diagnostic. A write that fails (a full disk, here a folder in its place) must not stop the
    watchdog before it quits Chrome and removes the profile and the beat file."""
    clock, _ = watched
    quit_calls = []
    monkeypatch.setattr(chrome, "quit_chrome", lambda flush=True: quit_calls.append(flush))
    chrome.idle_log().mkdir()
    (chrome.folder(vm.MACHINE) / "Default").mkdir(parents=True)
    age(chrome.pidfile(), clock, 12.5)
    chrome.beat().touch()
    age(chrome.beat(), clock, 1.5)
    monkeypatch.setattr(idle, "alive", lambda pid: True)
    idle.watch(3)
    assert quit_calls == [False]
    assert not chrome.folder(vm.MACHINE).exists() and not chrome.beat().exists()
    assert json.loads(vm.CURRENT.read_text())["stopped"].startswith("The browser stopped after 3 s with no proofreel command.")


def test_ending_a_chrome_that_the_watchdog_ends_at_the_same_time_is_no_error(home, monkeypatch):
    """The caller of quit_chrome (vm down, a test's teardown) and the watchdog end the same Chrome. The one that
    removes the pid file first must not make the other fail: a CI run ended with FileNotFoundError at teardown."""
    gone = subprocess.Popen(["true"])
    gone.wait()
    chrome.FOLDER.mkdir(parents=True)
    chrome.pidfile().write_text(f"{gone.pid} cdp://127.0.0.1:9")
    chrome.beat().touch()
    monkeypatch.setattr(chrome, "end_helpers", lambda: (chrome.pidfile().unlink(), chrome.beat().unlink()))
    chrome.quit_chrome()
    assert not chrome.pidfile().exists() and not chrome.beat().exists()


def test_a_watchdog_whose_pid_file_goes_while_it_reads_the_times_leaves_without_error(watched, monkeypatch):
    """The pid file can go between the watchdog's check of it and its read of its age (vm down, or a newer run)."""
    _, seen = watched
    monkeypatch.setattr(idle.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(idle, "alive", lambda pid: chrome.pidfile().unlink() or True)
    idle.watch(3)
    assert seen == []
