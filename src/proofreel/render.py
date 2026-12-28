"""Make the review video, thumbnails, and page of a session folder.

A session folder holds:
  session.json   {"title", "about", "meta": {label: value}, "error"}
  events.jsonl   one action per line: {"t": unix time, "kind", "text", "x", "y", "ok", "detail"}
  frames/*.jpg   the screen, in name order
  times.txt      the unix time of each frame, one per line
  screen.txt     "<width> <height>": the pixel space of event x and y (frames may be smaller)
"""

import multiprocessing
import os
import subprocess
from bisect import bisect_left, bisect_right

from PIL import Image, ImageChops, ImageStat

from . import Problem, draw, latency, metrics, page
from .motion import FPS, HOLD, Camera, Clock, Pointer, fit, real_time, spans, video_at
from .session import ACTS, CHIP, RING, VERDICT, Session, path_line

CHANGED = 1.5
INSET = 0.88


def screen_changes(frames, times, start):
    changes, before = [], None
    for path, t in zip(frames, times):
        small = Image.open(path).convert("L").resize((96, 64))
        if before is not None and ImageStat.Stat(ImageChops.difference(small, before)).mean[0] > CHANGED:
            changes.append(t - start)
        before = small
    return changes


def relative(events, start, scale):
    """Times in seconds from the first frame, and positions in frame pixels."""
    out = []
    for e in events:
        e = dict(e, t=e["t"] - start, **({"end": e["end"] - start} if "end" in e else {}))
        for key in ("x", "y", "x2", "y2"):
            if key in e:
                e[key] = e[key] * scale
        out.append(e)
    return out


class Scene:
    """Draws one video frame: the screen in its frame, the pointer, and the click rings. It also moves the camera,
    whose view the page applies as a zoom."""

    def __init__(self, size, out_size, events, framed, nows=None):
        self.events = events
        self.out = out_size
        self.ui = out_size[0] / 1440
        inset = INSET if framed else 1.0
        self.k = inset * min(out_size[0] / size[0], out_size[1] / size[1])
        self.screen = (int(size[0] * self.k) // 2 * 2, int(size[1] * self.k) // 2 * 2)
        self.offset = ((out_size[0] - self.screen[0]) // 2, (out_size[1] - self.screen[1]) // 2)
        self.framed = framed
        if framed:
            radius = int(12 * self.ui)
            box = (*self.offset, self.offset[0] + self.screen[0], self.offset[1] + self.screen[1])
            self.backdrop = draw.backdrop(out_size, box, radius)
            self.mask = draw.rounded_mask(self.screen, radius)
        canvas_events = [self._event_to_canvas(e) for e in events]
        self.pointer = Pointer(canvas_events, out_size)
        self.camera = Camera(canvas_events, self.pointer, out_size)
        self.clicks = [e for e in canvas_events if e["kind"] in RING]
        video = (lambda real: video_at(nows, real)) if nows else (lambda real: real)
        acts = sorted(e["t"] for e in canvas_events if e["kind"] in ACTS)
        self.ring_start = [video(e["t"]) for e in self.clicks]
        self.ring_end = [min([start + HOLD] + [video(t) for t in acts if t > e["t"]][:1])
                         for e, start in zip(self.clicks, self.ring_start)]

    def _event_to_canvas(self, e):
        e = dict(e)
        for kx, ky in (("x", "y"), ("x2", "y2")):
            if kx in e:
                e[kx] = self.offset[0] + e[kx] * self.k
                e[ky] = self.offset[1] + e[ky] * self.k
        return e

    def compose(self, frame):
        screen = frame.resize(self.screen, Image.LANCZOS) if frame.size != self.screen else frame
        if not self.framed:
            return screen.convert("RGBA")
        canvas = self.backdrop.copy()
        canvas.paste(screen, self.offset, self.mask)
        return canvas

    def rings(self, video):
        """The click rings at video time `video`: (x, y, radius, alpha). A ring plays during the hold at its press, on
        the screen that was clicked: it grows fast, then slows. It ends sooner if the next action starts first."""
        out = []
        for e, start, end in zip(self.clicks, self.ring_start, self.ring_end):
            if start <= video < end:
                left = 1 - (video - start) / HOLD
                out.append((e["x"], e["y"], (6 + 30 * (1 - left ** 3)) * self.ui, left))
        return out

    def render(self, canvas, now, video=None):
        """The frame at real time `now` and video time `video` (default: now). Text and zoom are the page's."""
        video = now if video is None else video
        view = canvas.copy()
        for x, y, radius, alpha in self.rings(video):
            sprite, half = draw.ring(radius, alpha, self.ui)
            draw.paste(view, sprite, x - half, y - half)
        pressed = any(0 <= video - start < 0.16 for start in self.ring_start)
        sprite, pad = draw.pointer(round(1.25 * self.ui, 2), pressed)
        x, y = self.pointer.at(now)
        draw.paste(view, sprite, x - pad, y - pad)
        return view.convert("RGB")


def even(n):
    return int(n) // 2 * 2


_worker = {}


def _init(frames, size, out_size, events, framed, nows):
    _worker.update(frames=frames, size=size, scene=Scene(size, out_size, events, framed, nows), cached=(None, None))


def _frame(job):
    index, now, video = job
    scene = _worker["scene"]
    if _worker["cached"][0] != index:
        image = Image.open(_worker["frames"][index]).convert("RGB")
        if image.size != _worker["size"]:
            image = image.resize(_worker["size"])
        _worker["cached"] = (index, scene.compose(image))
    canvas = _worker["cached"][1]
    return scene.render(canvas, now, video).tobytes()


def sounds(folder, events):
    """The events with a sound file, each of which must be there: a video never goes silent without saying so."""
    said = [e for e in events if e.get("sound")]
    if gone := [e["sound"] for e in said if not (folder / e["sound"]).is_file()]:
        raise Problem(f"The sound of this run is not there: {', '.join(gone)}.")
    return said


def add_sound(folder, said, length):
    """Put what the app said into the finished video, each line from its start to its end. This is a pass of its own, so
    the sound never waits in ffmpeg for frames that are still being drawn: ffmpeg 8.0.1 stopped there in CI."""
    silent, path = folder / "silent.mp4", folder / "session.mp4"
    path.replace(silent)
    cut = [f"[{n}:a]atrim=0:{max(0.01, e.get('end', length) - e['t']):.3f},adelay={max(0, round(e['t'] * 1000))}:all=1[a{n}]"
           for n, e in enumerate(said, 1)]
    mix = "".join(f"[a{n}]" for n in range(1, len(said) + 1))
    mix += f"amix=inputs={len(said)}:normalize=0,apad=whole_dur={length:.3f},atrim=0:{length:.3f}[out]"
    done = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), *(part for e in said for part in ("-i", str(folder / e["sound"]))),
         "-filter_complex", ";".join([*cut, mix]), "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "96k",
         "-movflags", "+faststart", str(path)])
    if done.returncode:
        raise Problem("ffmpeg could not add the sound")
    silent.unlink()


def encoder(path, size, crf):
    return subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-tune", "animation",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)


def video(folder, events, frames, times, start, end, framed, width, crf, target):
    """Writes session.mp4. Returns its length, its clock, and the camera: [video s, center x, center y, zoom] about
    10 times a second, with the center as a fraction of the frame, for the page to zoom with."""
    first = Image.open(frames[-1])
    screen_w = first.width / INSET if framed else first.width
    out_w = even(width or min(1920, max(1280, screen_w)))
    out_size = (out_w, even(out_w * first.height / first.width))
    said = sounds(folder, events)
    if said:
        plan = real_time(end)
    else:
        plan = fit(spans(screen_changes(frames, times, start), events), end, target,
                   holds=[e["t"] for e in events if e["kind"] in RING])
    nows = [now for now, _ in plan]
    scene = Scene(first.size, out_size, events, framed, nows)
    real = [t - start for t in times]
    camera = []
    for n, (now, _) in enumerate(plan):
        left, top, w, h = scene.camera.step(now, 1 / FPS)
        if n % 3 == 0:
            view = [round(n / FPS, 2), round((left + w / 2) / out_size[0], 4), round((top + h / 2) / out_size[1], 4),
                    round(out_size[0] / w, 3)]
            if not camera or view[1:] != camera[-1][1:] or n + 3 >= len(plan):
                camera.append(view)
    jobs = [(max(0, bisect_right(real, now) - 1), now, n / FPS) for n, (now, _) in enumerate(plan)]
    ffmpeg = encoder(folder / "session.mp4", out_size, crf)
    workers = max(1, min(8, (os.cpu_count() or 2) - 1))
    with multiprocessing.get_context("spawn").Pool(workers, _init, (frames, first.size, out_size, events, framed,
                                                                   nows)) as pool:
        for frame in pool.imap(_frame, jobs, chunksize=12):
            ffmpeg.stdin.write(frame)
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        raise Problem("ffmpeg failed")
    if said:
        add_sound(folder, said, len(plan) / FPS)
    (folder / "session-wide.mp4").unlink(missing_ok=True)
    poster = Image.open(frames[len(frames) // 2]).convert("RGB")
    poster.thumbnail((1280, 1280))
    poster.save(folder / "poster.jpg", quality=82)
    return len(plan) / FPS, Clock.of(plan), camera


def shots(folder, events, frames, times, start):
    """A picture for each chip: the screen a moment after it, and before the next action starts."""
    out = folder / "shots"
    out.mkdir(exist_ok=True)
    real = [t - start for t in times]
    for n, e in enumerate(events):
        if e["kind"] not in CHIP:
            continue
        after = e.get("end", e["t"]) + (0.2 if e["kind"] in VERDICT else 1.0)
        following = next((later["t"] for later in events[n + 1:] if later["kind"] in ACTS), float("inf"))
        index = max(0, min(len(frames) - 1, bisect_right(real, after) - 1, bisect_left(real, following) - 1))
        image = Image.open(frames[index]).convert("RGB")
        image.thumbnail((640, 640))
        image.save(out / f"{n}.jpg", quality=78)
        e["shot"] = f"shots/{n}.jpg"


def render(folder, framed=True, width=None, crf=20, target=30):
    session = Session(folder)
    folder, info, events = session.folder, session.info, session.events()
    frames, times, arrived = session.frames()
    start = times[0]
    scale = Image.open(frames[-1]).width / (session.screen_width() or Image.open(frames[-1]).width)
    latency.measure(folder, events, frames, times, arrived, scale)
    events = metrics.decide(folder, events)
    rel = relative(events, start, scale)
    end = max(times[-1] - start, max((e.get("end", e["t"]) for e in rel), default=0) + 2.0)
    length, clock, camera = video(folder, rel, frames, times, start, end, framed, width, crf, target)
    shots(folder, rel, frames, times, start)
    found = metrics.load(folder)
    run = page.write(folder, info, rel, length, end, clock, camera, found.page(start, end, clock.video, rel))
    size = (folder / "session.mp4").stat().st_size / 1e6
    return (f"{run['verdict'].capitalize()}. {end:.0f} s of screen in a {length:.0f} s video, {size:.1f} MB. "
            f"Page: {folder / 'index.html'}" + (f"\n{path_line(run['states'])}" if run["states"] else "")
            + "".join(f"\n{line}" for line in found.summary(limit=8)))
