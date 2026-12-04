import json
import platform
import shutil
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw, ImageFont

from proofreel import Problem, cli, recording, screen


def line(text, x, y, word_width=40, gap=10, h=20):
    words, at = [], x
    for word in text.split():
        words.append({"text": word, "x": at, "y": y, "w": word_width, "h": h})
        at += word_width + gap
    return {"text": text, "x": x, "y": y, "w": at - gap - x, "h": h, "words": words}


def test_a_match_inside_a_line_gets_the_box_of_its_own_words():
    [match] = screen.matches([line("Drag files here or browse", 100, 100)], "browse")
    assert screen.center(match) == (320, 110)
    [match] = screen.matches([line("Drag files here or browse", 100, 100)], "here or")
    assert (match["x"], match["w"]) == (200, 90)


def test_a_line_with_no_word_boxes_keeps_its_box():
    old = {"text": "Save as", "x": 10, "y": 10, "w": 100, "h": 20}
    assert screen.matches([old], "as") == [{"text": "Save as", "x": 10, "y": 10, "w": 100, "h": 20}]


def test_a_box_keeps_only_the_matches_in_it():
    lines = [line("Import", 100, 50), line("Import", 300, 400)]
    assert [m["y"] for m in screen.matches(lines, "Import")] == [50, 400]
    assert [m["y"] for m in screen.matches(lines, "Import", box=(200, 300, 400, 200))] == [400]


@pytest.mark.skipif(platform.system() != "Darwin" or not shutil.which("swiftc"), reason="Apple Vision only")
def test_vision_gives_each_word_its_own_box(tmp_path):
    image = Image.new("RGB", (1200, 200), "white")
    ImageDraw.Draw(image).text((100, 60), "Drag files here or browse", fill="black",
                               font=ImageFont.load_default(size=36))
    image.save(tmp_path / "t.png")
    [full] = screen.read_text(tmp_path / "t.png")
    [match] = screen.matches([full], "browse")
    assert match["w"] < full["w"] / 3 and match["x"] > full["x"] + full["w"] / 2


@pytest.mark.skipif(platform.system() != "Darwin" or not shutil.which("swiftc"), reason="Apple Vision only")
def test_vision_lines_of_a_paragraph_give_a_click_on_the_first_line_of_a_wrapped_phrase(tmp_path):
    image = Image.new("RGB", (1200, 200), "white")
    for row, text in enumerate(("The model trains for a fixed number of epochs and the learning rate decays on a",
                                "schedule that does not depend on how the loss moves.")):
        ImageDraw.Draw(image).text((80, 60 + row * 40), text, fill="black", font=ImageFont.load_default(size=26))
    image.save(tmp_path / "t.png")
    lines = screen.read_text(tmp_path / "t.png")
    [match] = screen.matches(lines, "decays on a schedule")
    assert len(lines) == 2 and lines[0]["y"] <= screen.center(match)[1] < lines[0]["y"] + lines[0]["h"]


class Client:
    """A VNC client whose server answers the given number of full-frame requests on each connection."""
    def __init__(self, log, answers):
        self.log, self.answers, self.timeout = log, answers, 30
        self.screen = SimpleNamespace(save=lambda path: log.append("saved"))

    def refreshScreen(self, incremental):
        if self.answers <= 0:
            raise TimeoutError("Timeout while waiting for client response")
        self.answers -= 1
        self.log.append("frame")

    def disconnect(self):
        self.log.append("disconnect")


def test_a_still_screen_gets_each_frame_on_a_new_connection(monkeypatch):
    log = []
    monkeypatch.setattr(screen, "FRAME_WAITS", (0.01, 0.01, 0.01))
    monkeypatch.setattr(screen.api, "connect", lambda *a, **k: Client(log, 1))
    with screen.Screen("vnc") as s:
        for _ in range(3):
            s.capture("x.png")
    assert [step for step in log if step != "disconnect"] == ["frame", "saved"] * 3
    assert log.count("disconnect") >= 2


def test_a_screen_that_never_answers_is_a_problem_not_a_traceback(monkeypatch):
    monkeypatch.setattr(screen, "FRAME_WAITS", (0.01, 0.01, 0.01))
    monkeypatch.setattr(screen.api, "connect", lambda *a, **k: Client([], 0))
    with pytest.raises(Problem, match="sent no frame in 3 tries"):
        with screen.Screen("vnc") as s:
            s.capture("x.png")


def args(*words):
    return cli.parser().parse_args(list(words))


@pytest.fixture
def macos(monkeypatch):
    """A macOS run VM whose AX tree has a dialog title and a button with the same words, over OCR lines of both."""
    tree = [{"role": "AXStaticText", "value": "Import", "x": 400, "y": 100, "box": [300, 80, 200, 40], "visible": True},
            {"role": "AXButton", "title": "Import", "x": 700, "y": 600, "box": [650, 580, 100, 40], "visible": True}]
    monkeypatch.setattr(cli.ax, "elements", lambda run, screen, app=None: tree)
    monkeypatch.setattr(cli, "screen_text", lambda s: [line("Import", 380, 90), line("Import", 680, 590)])
    return SimpleNamespace(guest=SimpleNamespace(ax=True))


def test_click_text_prefers_a_button_in_the_accessibility_tree(macos):
    assert cli.locate(args("click-text", "Import"), None, macos) == [(700, 600)]
    assert cli.locate(args("click-text", "Import", "--role", "AXStaticText"), None, macos) == [(400, 100)]


def test_click_text_uses_the_words_when_the_tree_has_too_few_exact_buttons(macos):
    assert cli.locate(args("click-text", "Import", "--nth", "2"), None, macos) == [(400, 100), (700, 600)]
    assert cli.locate(args("click-text", "Imp", "--timeout", "0"), None, macos) == [(400, 100), (700, 600)]


def test_click_text_without_the_tree_clicks_the_words(macos, monkeypatch):
    def denied(*_a, **_k):
        raise TimeoutError("ssh timed out")

    monkeypatch.setattr(cli.ax, "elements", denied)
    notes = []
    monkeypatch.setattr(cli, "log", lambda kind, text, *_a, **_k: notes.append((kind, text)))
    assert cli.locate(args("click-text", "Import", "--timeout", "0"), None, macos) == [(400, 100), (700, 600)]
    assert notes == [("note", "The accessibility tree could not be read (ssh timed out), so click-text reads the screen.")]
    assert cli.locate(args("click-text", "Import", "--in", "600,500,300,200"), None, None) == [(700, 600)]
    with pytest.raises(Problem, match="--role reads the accessibility tree"):
        cli.locate(args("click-text", "Import", "--role", "AXButton"), None, None)


def test_a_check_scoped_to_an_element_that_is_not_there_fails_and_says_why(tmp_path, monkeypatch, alive):
    session = tmp_path / "s"
    (session / "frames").mkdir(parents=True)
    monkeypatch.setattr(recording, "POINTER", tmp_path / "active.json")
    (tmp_path / "active.json").write_text(json.dumps({"dir": str(session), "pid": 0}))
    monkeypatch.setattr(cli, "screen_text", lambda s: [])
    monkeypatch.setattr(screen, "screen_text", lambda s: [])
    assert cli.run_check(args("check", "no-text", "Error", "--in", "Upload"), None, None) == 1
    event = json.loads((session / "events.jsonl").read_text())
    assert "only a macOS run VM has the accessibility tree" in event["detail"]
    assert cli.run_check(args("check", "no-text", "Error", "--in", "0,0,10,10"), None, None) == 0


# A paragraph of a card that wraps: the phrase "fixed epochs" runs over the line break, the lines at y 100-118 and 124-142.
PARAGRAPH = [line("Training runs at fixed", 100, 100, h=18), line("epochs and more", 100, 124, h=18)]


@pytest.fixture
def paragraph(monkeypatch):
    monkeypatch.setattr(cli, "screen_text", lambda s: PARAGRAPH)
    monkeypatch.setattr(screen, "screen_text", lambda s: PARAGRAPH)


def test_check_text_finds_a_phrase_that_wraps_onto_two_lines(paragraph):
    """Refs #67: check text goes through the same matcher as click-text, so words on adjacent lines pass."""
    ok, label, detail = cli.check(args("check", "text", "fixed epochs", "0"), None, None)
    assert (ok, label, detail) == (True, '"fixed epochs" is on the screen', "")
    assert cli.check(args("check", "no-text", "fixed epochs", "0"), None, None)[0] is False
    assert cli.check(args("check", "text", "epochs fixed", "0"), None, None)[0] is False


def test_a_phrase_that_wraps_is_clicked_on_its_first_line(paragraph):
    assert cli.locate(args("click-text", "fixed epochs", "--timeout", "0"), None, None) == [(270, 109)]
    assert cli.locate(args("click-text", "Training runs at fixed epochs", "--timeout", "0"), None, None) == [(195, 109)]


def test_a_wrapped_phrase_is_cut_to_its_first_line_and_keeps_its_words(paragraph):
    [match] = screen.find(None, "fixed epochs")
    assert (match["text"], match["x"], match["y"], match["w"], match["h"]) == ("fixed epochs", 250, 100, 40, 18)
    [whole] = screen.find(None, "Training runs at fixed epochs and more")
    assert (whole["text"], whole["x"], whole["y"], whole["w"], whole["h"]) == (
        "Training runs at fixed epochs and more", 100, 100, 190, 18)


def test_a_check_in_the_box_of_the_first_line_finds_a_wrapped_phrase(paragraph):
    assert cli.check(args("check", "text", "fixed epochs", "0", "--in", "0,90,800,30"), None, None)[0] is True
    assert cli.check(args("check", "text", "fixed epochs", "0", "--in", "0,120,800,30"), None, None)[0] is False


def test_a_phrase_on_one_line_is_found_once_though_a_line_is_next_to_it(paragraph):
    assert [(m["x"], m["y"]) for m in screen.find(None, "fixed")] == [(250, 100)]
    assert [(m["x"], m["y"]) for m in screen.find(None, "epochs")] == [(100, 124)]
    stacked = [line("Import", 100, 50, h=18), line("Export", 100, 74, h=18)]
    assert [m["y"] for m in screen.matches(stacked, "Import")] == [50]
    assert [m["y"] for m in screen.matches(stacked, "Export")] == [74]
    assert [m["text"] for m in screen.matches(stacked, "Import Export")] == ["Import Export"]


def test_a_phrase_that_wraps_is_found_though_the_same_phrase_is_alone_on_the_second_line(monkeypatch):
    lines = [line("go to the next", 100, 100, h=18), line("step. The next step is", 100, 124, h=18)]
    assert [(m["x"], m["y"], m["w"]) for m in screen.matches(lines, "next step")] == [(200, 124, 90), (250, 100, 40)]
    monkeypatch.setattr(cli, "screen_text", lambda s: lines)
    assert cli.locate(args("click-text", "next step", "--nth", "2", "--timeout", "0"), None, None)[1] == (270, 109)


def test_a_phrase_on_one_line_is_found_once_though_the_box_of_the_line_is_not_the_box_of_its_words():
    """Apple Vision boxes a line a little taller than the words in it, so the boxes of two matches cannot tell them apart."""
    lines = [{**line("Save changes", 100, 100, h=18), "y": 99, "h": 20}, line("Cancel", 100, 124, h=18)]
    assert [m["y"] for m in screen.matches(lines, "Save changes")] == [99]
    assert [m["y"] for m in screen.matches(lines, "Cancel")] == [124]
