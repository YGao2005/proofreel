import json
import subprocess
from types import SimpleNamespace

import pytest

from proofreel import Problem, cli, recording, screen


def test_words_that_text_recognition_reads_in_look_alike_letters_are_found(monkeypatch):
    lines = [{"text": "Sign in to Астe", "x": 260, "y": 226, "w": 300, "h": 40}]
    monkeypatch.setattr(screen, "screen_text", lambda _: lines)
    assert screen.find(None, "Sign in to Acme") == lines
    assert screen.find(None, "sign in TO acme") == lines
    assert screen.find(None, "Sign in to Acne") == []


def test_a_match_inside_a_longer_line_points_at_its_own_words(monkeypatch):
    words = [{"text": t, "x": x, "y": 290, "w": w, "h": 24}
             for t, x, w in (("Wrong", 80, 70), ("password.", 156, 110), ("Try", 272, 40), ("again", 316, 66))]
    line = {"text": "Wrong password. Try again", "x": 80, "y": 290, "w": 302, "h": 24, "words": words}
    monkeypatch.setattr(screen, "screen_text", lambda _: [line])
    found = screen.find(None, "Try again")[0]
    assert (found["x"], found["w"]) == (272, 110) and screen.center(found) == (327, 302)
    assert screen.find(None, "Wrong password. Try again")[0] is line
    assert screen.find(None, "word. Tr")[0]["x"] == 156


# A failed read is never an empty screen (#119). Only the edges are faked: the Vision helper and Tesseract, as
# the programs a read starts, and a screen that can only capture. The read itself, the waits and the checks run as
# they do in a recording.

CRASH, NOTHING = "crash", "nothing"
SAVED = {"text": "Saved", "x": 40, "y": 30, "w": 60, "h": 20, "words": [{"text": "Saved", "x": 40, "y": 30, "w": 60, "h": 20}]}
ERROR = {"text": "Error", "x": 40, "y": 80, "w": 60, "h": 20, "words": [{"text": "Error", "x": 40, "y": 80, "w": 60, "h": 20}]}
SIGTRAP = ("Fatal error: Error raised at top level: TextRecognition.CRImageReaderError.e5rtError(\"e5rt_execution_stream"
           "_operation_create_precompiled_compute_operation_with_options call failed\", 13)")


def tsv(lines):
    rows = ["level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"]
    rows += [f"5\t1\t{n}\t1\t1\t1\t{w['x']}\t{w['y']}\t{w['w']}\t{w['h']}\t90\t{w['text']}"
             for n, line in enumerate(lines, 1) for w in line["words"]]
    return "\n".join(rows) + "\n"


class Readers:
    """Vision and Tesseract, each answering one read after another from a list: the lines it reads, or CRASH for a
    read that fails (Vision is killed by SIGTRAP; Tesseract exits 1), or NOTHING for Vision that exits 0 and prints
    nothing. The last answer repeats. Tesseract is not
    installed when its list is None."""
    def __init__(self, vision, tesseract=None):
        self.answers, self.calls = {"vision": list(vision), "tesseract": None if tesseract is None else list(tesseract)}, []

    def which(self, name):
        return f"/usr/bin/{name}" if name == "tesseract" and self.answers["tesseract"] is not None else None

    def run(self, argv, check=False, **_options):
        who = "vision" if argv[0] == "fake-vision" else "tesseract"
        assert argv[0] in ("fake-vision", "tesseract"), argv
        answers = self.answers[who]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        self.calls.append(who)
        if answer == CRASH:
            done = subprocess.CompletedProcess(argv, -5 if who == "vision" else 1, "", SIGTRAP + "\n" if who == "vision" else "")
        elif answer == NOTHING:
            done = subprocess.CompletedProcess(argv, 0, "", "")
        else:
            done = subprocess.CompletedProcess(argv, 0, json.dumps(answer) if who == "vision" else tsv(answer), "")
        if check and done.returncode:
            raise subprocess.CalledProcessError(done.returncode, argv, done.stdout, done.stderr)
        return done


@pytest.fixture
def readers(monkeypatch):
    """Faked text recognition: readers(vision, tesseract) sets what each read gives. A fake clock makes a wait of
    seconds run at once."""
    now = [1000.0]
    monkeypatch.setattr(screen, "time", SimpleNamespace(time=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s)))
    monkeypatch.setattr(screen, "ocr_helper", lambda: ["fake-vision"])

    def install(vision, tesseract=None):
        fake = Readers(vision, tesseract)
        monkeypatch.setattr(screen.shutil, "which", fake.which)
        monkeypatch.setattr(screen.subprocess, "run", fake.run)
        return fake
    return install


@pytest.fixture(autouse=True)
def no_recording(tmp_path, monkeypatch):
    """No test here reaches the pointer in ~/.proofreel: a read that fails looks for a recording to note it in."""
    monkeypatch.setattr(recording, "POINTER", tmp_path / "no-session.json")


@pytest.fixture
def pane():
    """A screen that can capture and nothing else, so its text is read by text recognition."""
    return SimpleNamespace(capture=lambda path: None)


@pytest.fixture
def session(tmp_path, monkeypatch, alive):
    """A recording: its events are in events(session)."""
    folder = tmp_path / "s"
    (folder / "frames").mkdir(parents=True)
    monkeypatch.setattr(recording, "POINTER", tmp_path / "active.json")
    (tmp_path / "active.json").write_text(json.dumps({"dir": str(folder), "pid": 0}))
    return folder


def events(folder, kind):
    path = folder / "events.jsonl"
    return [e for e in map(json.loads, path.read_text().splitlines()) if e["kind"] == kind] if path.exists() else []


def said(*words):
    return cli.parser().parse_args(list(words))


def test_a_check_that_text_is_gone_does_not_pass_when_every_read_failed(readers, pane, session):
    readers([CRASH])
    for seconds in ("0", "3"):
        assert cli.run_check(said("check", "no-text", "Error", seconds), pane) == 1
    assert [e["ok"] for e in events(session, "check")] == [False, False]
    for event in events(session, "check"):
        assert event["detail"].startswith("The check could not run: Text recognition failed: Fatal error")
    [note] = events(session, "note")
    assert "Apple Vision failed" in note["text"] and "tesseract is not installed" in note["text"]


def test_a_wait_for_text_to_go_decides_on_the_read_that_worked(readers, pane, session):
    readers([CRASH, [], []])
    assert cli.run_check(said("check", "no-text", "Error", "3"), pane) == 0
    readers([CRASH, [ERROR]])
    assert cli.run_check(said("check", "no-text", "Error", "3"), pane) == 1
    assert [(e["ok"], e["detail"]) for e in events(session, "check")] == [(True, ""), (False, "The screen showed: Error")]


def test_a_wait_for_text_goes_on_after_a_failed_read(readers, pane, session):
    readers([CRASH, CRASH, [SAVED]])
    assert cli.run_check(said("check", "text", "Saved", "5"), pane) == 0
    assert screen.wait_for(pane, "Saved", 5)[0]["text"] == "Saved"


def test_a_failed_read_is_a_problem_for_every_command_that_reads_the_screen(readers, pane):
    readers([CRASH])
    for words in (("find", "Saved"), ("find",), ("click-text", "Saved", "--if-shown"), ("wait-text", "Saved", "1")):
        with pytest.raises(Problem, match="Text recognition failed"):
            cli.act(said(*words), pane, None)


def test_with_vision_failing_tesseract_reads_the_screen_and_the_run_says_so_once(readers, pane, session):
    fake = readers([CRASH], tesseract=[[], [], [], [SAVED]])
    assert cli.run_check(said("check", "text", "Saved", "5"), pane) == 0
    assert fake.calls.count("tesseract") == 4
    [note] = events(session, "note")
    assert "Apple Vision failed" in note["text"] and "Tesseract" in note["text"]


def test_a_tesseract_that_fails_after_vision_is_a_problem_and_not_a_crash(readers, pane, session):
    readers([CRASH], tesseract=[CRASH])
    with pytest.raises(Problem, match="Text recognition failed"):
        screen.screen_text(pane)
    assert cli.run_check(said("check", "no-text", "Error"), pane) == 1
    assert "The check could not run: Text recognition failed" in events(session, "check")[-1]["detail"]


def test_vision_that_prints_nothing_is_a_failed_read(readers, pane):
    readers([NOTHING])
    with pytest.raises(Problem, match="Text recognition failed"):
        screen.screen_text(pane)


def test_with_no_recording_a_fallback_read_is_noted_nowhere(readers, pane, monkeypatch):
    logged = []
    monkeypatch.setattr(recording, "log", lambda *words, **fields: logged.append(words))
    readers([CRASH], tesseract=[[SAVED]])
    assert screen.find(pane, "Saved") and logged == []
