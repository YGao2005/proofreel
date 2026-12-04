"""Drive a VNC screen as a person does, and read its text. connect() also gives a browser screen (cdp.py).

Coordinates are screen pixels of the VNC framebuffer (on a Retina macOS guest, 2x the points).
"""

import json
import platform
import shutil
import signal
import subprocess
import tempfile
import time
import unicodedata
from pathlib import Path

from vncdotool import api
from vncdotool.client import KEYMAP

from . import Problem, last_line, swift_tool

BROWSER = "cdp://"

SHIFTED = dict(zip('~!@#$%^&*()_+{}|:"<>?', "`1234567890-=[]\\;',./"))
GLIDE, GLIDE_STEPS, GLIDE_SECONDS = (40, 24), 10, 0.15
FRAME_WAITS = (2, 4, 8)


class Keyboard:
    """Holding and tapping a key, from pressing it and releasing it."""

    def hold(self, key, seconds):
        pressed, _ = self.press(key, True)
        time.sleep(seconds)
        released, _ = self.press(key, False)
        return pressed, released

    def tap(self, key, count, press, gap):
        first = None
        for index in range(count):
            if index:
                time.sleep(gap)
            pressed, _ = self.press(key, True)
            first = first or pressed
            time.sleep(press)
            released, _ = self.press(key, False)
        return first, released


class Screen(Keyboard):
    def __init__(self, server, password=None, keys=None):
        """keys: key names that this screen's VNC server needs as other names (see guest.py)."""
        self.server, self.password, self.keys = server, password, keys or {}
        self.fresh = False

    def __enter__(self):
        self.connect()
        return self

    def connect(self):
        self.client = api.connect(self.server, password=self.password or None, timeout=30)

    def __exit__(self, *_):
        self.client.disconnect()

    def approach(self, x, y, rest):
        """Glide in from a little way off in small steps, then rest, as a hand does. A pointer that jumps into a small
        target can miss its hover: AppKit tracking areas (SwiftUI onHover) see no mouse-entered."""
        x0, y0 = max(0, x - GLIDE[0]), max(0, y - GLIDE[1])
        for i in range(1, GLIDE_STEPS + 1):
            self.client.mouseMove(x0 + (x - x0) * i // GLIDE_STEPS, y0 + (y - y0) * i // GLIDE_STEPS)
            time.sleep(GLIDE_SECONDS / GLIDE_STEPS)
        arrived = time.time()
        time.sleep(rest)
        return arrived

    def move(self, x, y):
        return self.approach(x, y, rest=0.3), None

    def click(self, x, y, button=1, count=1):
        """Approach the target, press, then rest: some apps need hover before a click, and keys sent at once after a
        click that moves the focus can be lost (Chromium on Linux drops the first one)."""
        self.approach(x, y, rest=0.15)
        pressed = time.time()
        for _ in range(count):
            self.client.mousePress(button)
        released = time.time()
        time.sleep(0.2)
        return pressed, released

    def drag(self, x1, y1, x2, y2, steps=12):
        self.client.mouseMove(x1, y1)
        self.client.mouseDown(1)
        pressed = time.time()
        time.sleep(0.2)
        for i in range(1, steps + 1):
            self.client.mouseMove(x1 + (x2 - x1) * i // steps, y1 + (y2 - y1) * i // steps)
            time.sleep(0.03)
        time.sleep(0.2)
        self.client.mouseUp(1)
        return pressed, time.time()

    def type(self, text, delay=0.04):
        first = last = time.time()
        for index, char in enumerate(text):
            if char == " ":
                key = "space"
            elif char == "\n":
                key = "enter"
            elif char.isupper():
                key = f"shift-{char}"
            elif char in SHIFTED:
                key = f"shift-{SHIFTED[char]}"
            else:
                key = char
            last = time.time()
            first = last if index == 0 else first
            self.client.keyPress(key)
            time.sleep(delay)
        return first, last

    def name(self, keys):
        """A key or a combo such as command-a, in the names that this screen's VNC server needs."""
        parts = [self.keys.get(part, part) for part in keys.split("-")] if keys != "-" else ["-"]
        if unknown := [part for part in parts if len(part) != 1 and part not in KEYMAP]:
            names = sorted(k for k in KEYMAP if len(k) > 1 and not k.startswith("k") and not k[1:].isdigit() or
                           k in [f"f{n}" for n in range(1, 13)])
            raise Problem(f"Unknown key {unknown[0]!r}. Use a letter, a symbol, or one of: {', '.join(names)}.")
        return "-".join(parts)

    def key(self, *keys):
        names = [self.name(key) for key in keys]
        first = last = time.time()
        for index, name in enumerate(names):
            last = time.time()
            first = last if index == 0 else first
            self.client.keyPress(name)
            time.sleep(0.05)
        return first, last

    def press(self, key, down):
        name = self.name(key)
        at = time.time()
        (self.client.keyDown if down else self.client.keyUp)(name)
        return at, None

    def size(self):
        """The framebuffer size in pixels. pause(0) waits for the connection, which sets it."""
        self.client.pause(0)
        return self.client.protocol.width, self.client.protocol.height

    def capture(self, path):
        """A full frame. Apple Virtualization's VNC server (Tart and UTM macOS guests) answers a full-frame request
        on a connection only once while the screen stays still, as it does with a menu or a file dialog open. A new
        connection always gets a frame, so after a request that gets nothing, each capture uses a new connection."""
        error = None
        for wait in FRAME_WAITS:
            try:
                if self.fresh or error:
                    self.reconnect()
                self.client.timeout = wait
                self.client.refreshScreen(incremental=False)
                break
            except Exception as problem:
                self.fresh, error = True, problem
                time.sleep(wait / 4)
        else:
            raise Problem(f"The VNC screen {self.server} sent no frame in {len(FRAME_WAITS)} tries ({error!r}). "
                          f"Check that the VM runs (proofreel vm up <state>), then run the step again.")
        self.client.timeout = 30
        self.client.screen.save(str(path))

    def reconnect(self):
        """Drop the connection, with any late answer on it, and open a new one."""
        try:
            self.client.disconnect()
        except Exception:
            pass
        self.connect()


class Fallback(list):
    """The lines Tesseract read after Apple Vision failed to read the screen (#119), and why Vision failed. Tesseract
    misses text that Vision reads (small type most of all), so these lines can show that text is on the screen and
    never that it is gone (see wait_for)."""

    def __init__(self, lines, why):
        super().__init__(lines)
        self.why = why


def read_by(found):
    """What a check or wait row says when its verdict rests on a read by Tesseract after Vision failed, else ''."""
    return f"read with Tesseract (Apple Vision failed: {found.why})" if isinstance(found, Fallback) else ""


def read_text(png):
    """The text lines in a screenshot: [{text, x, y, w, h, words: [{text, x, y, w, h}]}] in pixels, top to bottom.
    A read that fails raises Problem: no lines means the screen has no text, never that the read failed. Apple Vision
    reads on macOS (compiled once), else Tesseract does; a read that Vision fails goes to Tesseract as a Fallback."""
    if platform.system() == "Darwin" and shutil.which("swiftc"):
        lines = _vision(png)
    elif shutil.which("tesseract"):
        lines = _tesseract(png)
    else:
        raise Problem("Text recognition needs macOS (swiftc) or tesseract on PATH.")
    lines.sort(key=lambda line: (line["y"], line["x"]))
    return lines


def _vision(png):
    """The lines Apple Vision reads. Vision fails now and then on a busy host (#119: with the Neural Engine rebuilding
    its model cache, every read failed for minutes). A read it fails goes to Tesseract when that is installed, else it
    is a Problem, which a wait counts as not seen yet."""
    try:
        out, why = _ran([str(swift_tool("ocr.swift")), str(png)])
    except (Problem, OSError) as error:  # WHY: swift_tool raises when ocr.swift does not compile, or its folder cannot be written.
        out, why = "", str(error)[:200]
    if not why:
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            why = "it printed no lines"
    tried = f"Apple Vision failed ({why})"
    if not shutil.which("tesseract"):
        raise _failed(tried, "tesseract is not installed to read the screen instead")
    return Fallback(_tesseract(png, tried), why)


def _tesseract(png, *earlier):
    """The lines Tesseract reads. earlier says what failed before it, for the Problem when it fails too."""
    out, why = _ran(["tesseract", str(png), "-", "tsv"])
    if not why and not out.startswith("level\t"):
        why = "it printed no TSV"
    if why:
        raise _failed(*earlier, f"Tesseract failed ({why})")
    lines = {}
    for row in out.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12 or not cols[11].strip():
            continue
        key = tuple(cols[2:5])
        x, y, w, h = (int(v) for v in cols[6:10])
        line = lines.setdefault(key, {"text": "", "x": x, "y": y, "r": x + w, "b": y + h, "words": []})
        line["text"] = (line["text"] + " " + cols[11]).strip()
        line["words"].append({"text": cols[11], "x": x, "y": y, "w": w, "h": h})
        line["r"], line["b"] = max(line["r"], x + w), max(line["b"], y + h)
        line["y"] = min(line["y"], y)
    return [{"text": v["text"], "x": v["x"], "y": v["y"], "w": v["r"] - v["x"], "h": v["b"] - v["y"], "words": v["words"]}
            for v in lines.values()]


def _ran(argv):
    """(stdout, why) of a text recognition program. why says how it failed, and is '' when it ran and exited 0."""
    try:
        done = subprocess.run(argv, capture_output=True, text=True)
    except OSError as error:
        return "", str(error)[:200]
    if done.returncode == 0:
        return done.stdout, ""
    if said := last_line(done.stderr):
        return done.stdout, said[:200]
    if done.returncode > 0:
        return done.stdout, f"exit {done.returncode}"
    try:
        killer = signal.Signals(-done.returncode).name
    except ValueError:
        killer = f"signal {-done.returncode}"
    return done.stdout, f"killed by {killer}"


def _failed(*causes):
    """The Problem for a read that failed. Each cause says what one program did."""
    return Problem(f"Text recognition failed: {'; '.join(causes)}.")


def is_browser(address):
    """True for the address of a browser screen (cdp://host:port), False for a VNC server (host::port)."""
    return address.startswith(BROWSER)


def connect(address, password=None, keys=None):
    """The screen at an address: a browser (cdp://host:port) or a VNC server (host::port)."""
    if is_browser(address):
        from .cdp import WebScreen
        return WebScreen(address, password, keys)
    return Screen(address, password, keys)


def screen_text(screen):
    """The text lines on the screen now. A browser screen reads them from the page; any other is read by OCR."""
    if hasattr(screen, "lines"):
        return screen.lines()
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "screen.png"
        screen.capture(png)
        return read_text(png)


def wrapped(lines):
    """The lines, plus each line joined with the line under it, so a phrase that wraps can be found. A joined line
    has the box of its first line, and its "parts" are the two lines."""
    joined = []
    for line, below in zip(lines, lines[1:]):
        if 0 < below["y"] - line["y"] < 2 * line["h"] and abs(below["x"] - line["x"]) < 3 * line["h"]:
            joined.append({**line, "text": f"{line['text']} {below['text']}",
                           "words": line.get("words", []) + below.get("words", []), "parts": (line, below)})
    return lines + joined


# WHY: Apple Vision can read Latin words as Cyrillic or Greek letters that look the same ("Acme" as "Асте"), even with
# English as its only language (a lower-case "т" for "m"). Matching folds both sides, so the look of the text decides.
LOOKALIKE = str.maketrans("аВсеЕһіјКМНорРСТтхуАΑΒΕΗΙΚΜΝΟΡΤΧΥΖνοτ", "aBceEhijKMHopPCTmxyAABEHIKMNOPTXYZvot")


def fold(text):
    return unicodedata.normalize("NFKC", text).translate(LOOKALIKE).lower().strip()


def inside(point, box):
    return box[0] <= point[0] < box[0] + box[2] and box[1] <= point[1] < box[1] + box[3]


def matches(lines, text, box=None):
    """Lines that are the text, then lines that contain it, cut to the words that hold it. Case and look-alike
    letters are ignored. A phrase may wrap onto a second line: its match is on the first line. A line joined with the
    one under it (see wrapped) matches only a phrase that runs over the break between the two lines, and a phrase
    inside one line is the match of that line. box (x, y, w, h) keeps the matches in it."""
    lines = wrapped(lines)
    want = fold(text)
    exact = [line for line in lines if fold(line["text"]) == want]
    found = exact + [narrowed(line, want) for line in lines if want in fold(line["text"]) and line not in exact
                     and ("parts" not in line or wraps(line, want))]
    return [match for match in found if box is None or inside(center(match), box)]


def wraps(joined, want):
    """True when the first place the text is in a joined line (see wrapped) runs over the break between its lines."""
    first, below = (fold(part["text"]) for part in joined["parts"])
    start = f"{first} {below}".find(want)
    return 0 <= start < len(first) < start + len(want)


def narrowed(line, want):
    """The line cut to the words that hold the text, so a click on "Try again" in "Wrong password. Try again"
    lands on the button. A phrase that wraps keeps its words as text, and its box is the words on its first line, so a
    click lands on text and not between the lines. A line with no word boxes stays whole."""
    words, starts, at = line.get("words") or [], [], 0
    for word in words:
        starts.append(at)
        at += len(fold(word["text"])) + 1
    start = " ".join(fold(word["text"]) for word in words).find(want)
    hit = [w for w, s in zip(words, starts) if start >= 0 and s < start + len(want) and s + len(fold(w["text"])) > start]
    if not hit:
        return line
    first = line["parts"][0].get("words", []) if "parts" in line else hit
    cut = [w for w in hit if w in first] or hit
    x, y = min(w["x"] for w in cut), min(w["y"] for w in cut)
    return {**line, "text": " ".join(w["text"] for w in hit), "x": x, "y": y,
            "w": max(w["x"] + w["w"] for w in cut) - x, "h": max(w["y"] + w["h"] for w in cut) - y}


def find(screen, text, within=None):
    """matches() on the screen now. within() gives the box to look in, or raises Problem when it has none. The matches
    of a read by Tesseract after Vision failed are a Fallback, empty or not."""
    lines = screen_text(screen)
    found = matches(lines, text, within() if within else None)
    return Fallback(found, lines.why) if isinstance(lines, Fallback) else found


def poll(look, seconds, present=True):
    """Call look() until it finds something (or nothing, when present is False) or the seconds pass. A Problem from
    look() counts as nothing found until the end, when it is raised: a box that is not there is not a pass."""
    end = time.time() + seconds
    while True:
        missing = None
        try:
            found = look()
        except Problem as problem:
            found, missing = [], problem
        if bool(found) == present and not missing or time.time() > end:
            if missing:
                raise missing
            return found
        time.sleep(0.8)


def wait_for(screen, text, seconds, present=True, within=None):
    """find() until the text shows (or, with present False, is gone) or the seconds pass. A read by Tesseract after
    Vision failed cannot show text gone, so with present False it counts as a read that failed."""
    def look():
        found = find(screen, text, within)
        if not present and not found and isinstance(found, Fallback):
            raise _failed(f"Apple Vision failed ({found.why})", f'a read by Tesseract cannot show that "{text}" is gone'
                          + ("" if seconds else " (give it seconds, to wait for Vision)"))
        return found
    return poll(look, seconds, present)


def center(line):
    return line["x"] + line["w"] // 2, line["y"] + line["h"] // 2
