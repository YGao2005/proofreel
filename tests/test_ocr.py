import json
import subprocess
from types import SimpleNamespace

import pytest

import proofreel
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

CRASH, NOTHING, KILLED, CANNOT_START = "crash", "nothing", "killed", "cannot start"
SAVED = {"text": "Saved", "x": 40, "y": 30, "w": 60, "h": 20, "words": [{"text": "Saved", "x": 40, "y": 30, "w": 60, "h": 20}]}
ERROR = {"text": "Error", "x": 40, "y": 80, "w": 60, "h": 20, "words": [{"text": "Error", "x": 40, "y": 80, "w": 60, "h": 20}]}
# What Tesseract really read of "Error: could not save your changes" in 10 px type (measured on tesseract 5): the text
# is on the screen, and the read has no "Error" in it.
MISREAD = [{"text": "ner cauld nt save you changes", "x": 11, "y": 12, "w": 136, "h": 28,
            "words": [{"text": text, "x": x, "y": y, "w": w, "h": h} for text, x, y, w, h in (
                ("ner", 11, 23, 18, 7), ("cauld", 35, 12, 21, 28), ("nt", 60, 12, 10, 28), ("save", 74, 12, 20, 28),
                ("you", 95, 12, 13, 28), ("changes", 114, 23, 33, 9))]}]
SIGTRAP = ("Fatal error: Error raised at top level: TextRecognition.CRImageReaderError.e5rtError(\"e5rt_execution_stream"
           "_operation_create_precompiled_compute_operation_with_options call failed\", 13)")
VISION_FAILED = f"Apple Vision failed ({SIGTRAP})"


def tsv(lines):
    rows = ["level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"]
    rows += [f"5\t1\t{n}\t1\t1\t1\t{w['x']}\t{w['y']}\t{w['w']}\t{w['h']}\t90\t{w['text']}"
             for n, line in enumerate(lines, 1) for w in line["words"]]
    return "\n".join(rows) + "\n"


class Readers:
    """Vision and Tesseract, each answering one read after another from a list: the lines it reads, or CRASH for a
    read that fails (Vision is killed by SIGTRAP; Tesseract exits 1), KILLED for a program killed by SIGTRAP that said
    nothing, NOTHING for a program that exits 0 and prints nothing, CANNOT_START for a program the host cannot start.
    The last answer repeats. Tesseract is not installed when its list is None."""
    def __init__(self, vision, tesseract=None):
        self.answers, self.calls = {"vision": list(vision), "tesseract": None if tesseract is None else list(tesseract)}, []

    def which(self, name):
        return f"/usr/bin/{name}" if name == "swiftc" or (name == "tesseract" and self.answers["tesseract"] is not None) else None

    def run(self, argv, check=False, **_options):
        who = "vision" if argv[0] == "fake-vision" else "tesseract"
        assert argv[0] in ("fake-vision", "tesseract"), argv
        answers = self.answers[who]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        self.calls.append(who)
        if answer == CANNOT_START:
            raise PermissionError(13, "Permission denied", argv[0])
        if answer == CRASH:
            done = subprocess.CompletedProcess(argv, -5 if who == "vision" else 1, "", SIGTRAP + "\n" if who == "vision" else "")
        elif answer == KILLED:
            done = subprocess.CompletedProcess(argv, -5, "", "")
        elif answer == NOTHING:
            done = subprocess.CompletedProcess(argv, 0, "", "")
        else:
            done = subprocess.CompletedProcess(argv, 0, json.dumps(answer) if who == "vision" else tsv(answer), "")
        if check and done.returncode:
            raise subprocess.CalledProcessError(done.returncode, argv, done.stdout, done.stderr)
        return done


@pytest.fixture
def readers(monkeypatch):
    """Faked text recognition on a Mac with swiftc: readers(vision, tesseract) sets what each read gives. A fake
    clock makes a wait of seconds run at once."""
    now = [1000.0]
    monkeypatch.setattr(screen, "time", SimpleNamespace(time=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s)))
    monkeypatch.setattr(screen.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(screen, "swift_tool", lambda source: "fake-vision")

    def install(vision, tesseract=None):
        fake = Readers(vision, tesseract)
        monkeypatch.setattr(screen.shutil, "which", fake.which)
        monkeypatch.setattr(screen.subprocess, "run", fake.run)
        return fake
    return install


@pytest.fixture(autouse=True)
def no_recording(tmp_path, monkeypatch):
    """No test here reaches the pointer in ~/.proofreel: a check or a wait looks for a recording to log in."""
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


def details(folder, kind="check"):
    return [(e["ok"], e["detail"]) for e in events(folder, kind)]


def test_a_check_that_text_is_gone_does_not_pass_when_every_read_failed(readers, pane, session):
    readers([CRASH])
    for seconds in ("0", "3"):
        assert cli.run_check(said("check", "no-text", "Error", seconds), pane) == 1
    assert [e["ok"] for e in events(session, "check")] == [False, False]
    for event in events(session, "check"):
        assert event["detail"].startswith(f"The check could not run: Text recognition failed: {VISION_FAILED}")
        assert "tesseract is not installed" in event["detail"]


@pytest.mark.parametrize("read", [[], MISREAD])
def test_a_check_that_text_is_gone_does_not_pass_on_a_read_by_tesseract(readers, pane, session, read):
    """Tesseract misses text that Vision reads (small type most of all), so its read cannot show text gone."""
    readers([CRASH], tesseract=[read])
    for seconds in ("0", "3"):
        assert cli.run_check(said("check", "no-text", "Error", seconds), pane) == 1
    assert [e["ok"] for e in events(session, "check")] == [False, False]
    for event in events(session, "check"):
        assert event["detail"].startswith(f"The check could not run: Text recognition failed: {VISION_FAILED}")
        assert 'a read by Tesseract cannot show that "Error" is gone' in event["detail"]
    with pytest.raises(Problem, match="cannot show"):
        screen.wait_for(pane, "Error", 0, present=False)


def test_a_read_by_tesseract_that_finds_the_text_fails_the_check_that_it_is_gone(readers, pane, session):
    readers([CRASH], tesseract=[[ERROR]])
    assert cli.run_check(said("check", "no-text", "Error", "3"), pane) == 1
    [(ok, detail)] = details(session)
    assert not ok and detail.startswith("The screen showed: Error") and "read with Tesseract" in detail


def test_a_check_that_text_is_gone_passes_on_the_read_vision_made_after_a_failed_one(readers, pane, session):
    readers([CRASH, [], []], tesseract=[MISREAD])
    assert cli.run_check(said("check", "no-text", "Error", "3"), pane) == 0
    assert details(session) == [(True, "")]


def test_a_later_outage_is_no_different_from_the_first(readers, pane, session):
    readers([CRASH, [], CRASH], tesseract=[[]])
    assert cli.run_check(said("check", "no-text", "Error", "3"), pane) == 0
    assert cli.run_check(said("check", "no-text", "Error", "3"), pane) == 1
    [first, second] = details(session)
    assert first == (True, "") and not second[0] and "could not run" in second[1]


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


def test_with_vision_failing_tesseract_reads_the_screen_and_the_check_says_so(readers, pane, session):
    fake = readers([CRASH], tesseract=[[], [], [], [SAVED]])
    assert cli.run_check(said("check", "text", "Saved", "5"), pane) == 0
    assert fake.calls.count("tesseract") == 4
    assert details(session) == [(True, f"read with Tesseract (Apple Vision failed: {SIGTRAP})")]
    assert events(session, "note") == []


def test_each_row_that_rests_on_a_read_by_tesseract_says_so_and_no_other_row_does(readers, pane, session):
    readers([CRASH, [SAVED], CRASH], tesseract=[[SAVED]])
    for _ in range(3):
        assert cli.run_check(said("check", "text", "Saved", "0"), pane) == 0
    marked = f"read with Tesseract (Apple Vision failed: {SIGTRAP})"
    assert details(session) == [(True, marked), (True, ""), (True, marked)]


def test_a_wait_for_text_that_tesseract_read_says_so(readers, pane, session):
    readers([CRASH], tesseract=[[], [SAVED]])
    cli.act(said("wait-text", "Saved", "5"), pane, None)
    [(ok, detail)] = details(session, "wait")
    assert ok and detail.startswith("seen after ") and f"read with Tesseract (Apple Vision failed: {SIGTRAP})" in detail


def test_a_failed_read_leaves_no_note_in_the_run_record(readers, pane, session):
    readers([CRASH], tesseract=[[SAVED]])
    assert screen.find(pane, "Saved")
    assert events(session, "note") == []


def test_a_tesseract_that_fails_after_vision_is_a_problem_and_not_a_crash(readers, pane, session):
    readers([CRASH], tesseract=[CRASH])
    with pytest.raises(Problem, match="Text recognition failed") as raised:
        screen.screen_text(pane)
    assert VISION_FAILED in str(raised.value) and "Tesseract failed" in str(raised.value)
    assert cli.run_check(said("check", "no-text", "Error"), pane) == 1
    assert "The check could not run: Text recognition failed" in events(session, "check")[-1]["detail"]


def test_vision_that_prints_nothing_is_a_failed_read(readers, pane):
    readers([NOTHING])
    with pytest.raises(Problem, match="Text recognition failed"):
        screen.screen_text(pane)


@pytest.mark.parametrize("tesseract", [None, [[SAVED]]])
def test_a_vision_helper_that_cannot_start_is_a_failed_read(readers, pane, tesseract):
    readers([CANNOT_START], tesseract=tesseract)
    if tesseract is None:
        with pytest.raises(Problem, match="Text recognition failed: Apple Vision failed .*Permission denied"):
            screen.screen_text(pane)
    else:
        assert screen.find(pane, "Saved")


@pytest.mark.parametrize("tesseract", [None, [[SAVED]]])
@pytest.mark.parametrize("error, says", [(Problem("ocr.swift did not compile: error: cannot find 'x' in scope"), "did not compile"),
                                         (OSError(28, "No space left on device"), "No space left on device")])
def test_a_vision_helper_that_cannot_be_built_is_a_failed_read(readers, pane, monkeypatch, tesseract, error, says):
    """Not a traceback: swiftc fails (Problem), or the folder of the binary cannot be written (OSError)."""
    readers([[]], tesseract=tesseract)

    def broken(source):
        raise error
    monkeypatch.setattr(screen, "swift_tool", broken)
    if tesseract is None:
        with pytest.raises(Problem, match=f"Text recognition failed: Apple Vision failed .*{says}"):
            screen.screen_text(pane)
    else:
        assert screen.find(pane, "Saved")


def test_a_swift_tool_that_does_not_compile_is_a_problem_and_not_a_traceback(tmp_path, monkeypatch):
    monkeypatch.setattr(proofreel, "HOME", tmp_path)
    monkeypatch.setattr(proofreel.shutil, "which", lambda name: "/usr/bin/swiftc")
    swiftc = "ocr.swift:2:14: error: cannot find 'x' in scope\n2 | let y = x\n  |         `- error: cannot find 'x' in scope\n"

    def run(argv, check=False, **_options):
        if check:
            raise subprocess.CalledProcessError(1, argv, "", swiftc)
        return subprocess.CompletedProcess(argv, 1, "", swiftc)
    monkeypatch.setattr(proofreel.subprocess, "run", run)
    with pytest.raises(Problem, match=r"ocr\.swift did not compile: ocr\.swift:2:14: error: cannot find 'x' in scope"):
        proofreel.swift_tool("ocr.swift")


@pytest.mark.parametrize("answer, said_so", [(CANNOT_START, "Permission denied"), (CRASH, "exit 1"), (NOTHING, "no TSV")])
def test_tesseract_that_fails_is_a_problem_on_a_host_without_vision(readers, pane, monkeypatch, answer, said_so):
    readers([[]], tesseract=[answer])
    monkeypatch.setattr(screen.platform, "system", lambda: "Linux")
    with pytest.raises(Problem, match=f"Text recognition failed: Tesseract failed .*{said_so}"):
        screen.screen_text(pane)


def test_tesseract_that_exits_0_and_prints_nothing_is_a_failed_read_after_vision_failed(readers, pane, session):
    readers([CRASH], tesseract=[NOTHING])
    assert cli.run_check(said("check", "no-text", "Error", "0"), pane) == 1
    assert "Tesseract failed" in events(session, "check")[0]["detail"]


def test_a_program_killed_by_a_signal_is_named_by_the_signal(readers, pane):
    readers([KILLED])
    with pytest.raises(Problem, match="Apple Vision failed .killed by SIGTRAP"):
        screen.screen_text(pane)


def test_a_signal_with_no_name_is_still_a_reason(readers, pane, monkeypatch):
    readers([KILLED])
    monkeypatch.setattr(screen.subprocess, "run", lambda argv, **o: subprocess.CompletedProcess(argv, -200, "", ""))
    with pytest.raises(Problem, match="killed by signal 200"):
        screen.screen_text(pane)
