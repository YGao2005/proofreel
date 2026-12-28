import json
import subprocess

import pytest

from PIL import Image

from proofreel import render
from proofreel.demo import demo
from proofreel.motion import FAST, FPS, HOLD, MOST, WAITING, Camera, Pointer, fit, spans, timeline


def test_timeline_ramps_and_slows_for_actions():
    plan = timeline(spans([], [{"t": 20.0, "kind": "click"}]), 30)
    speeds = [speed for _, speed in plan]
    assert max(speeds) > FAST * 0.9
    assert all(abs(b - a) < FAST * 0.6 for a, b in zip(speeds, speeds[1:]))
    near_click = [speed for now, speed in plan if 18.8 <= now <= 22]
    assert near_click and max(near_click) < 1.05


def clicks(*times):
    return [{"t": float(t), "kind": "click"} for t in times]


def planned(events, end, target):
    return fit(spans([], events), end, target, holds=[e["t"] for e in events])


def held(plan):
    return [now for now, speed in plan if speed == 0]


def test_a_long_stall_plays_fast_but_actions_stay_real_time():
    plan = planned(clicks(5, 905), 910, 30)
    assert 25 < len(plan) / FPS <= 30
    near_click = [speed for now, speed in plan if 904.5 <= now <= 905.5 and speed]
    assert near_click and max(near_click) < 3
    assert len(held(plan)) == 2 * round(HOLD * FPS) and abs(held(plan)[-1] - 905.0) < 1 / FPS


def test_idle_time_speeds_up_only_as_far_as_the_target_needs():
    """60 clicks 9 s apart: every gap is short, so speed never reaches the idle plateau, but a higher idle speed
    still shortens the video."""
    events = clicks(*range(5, 545, 9))
    for target in (150, 180):
        plan = planned(events, 545, target)
        assert target - 6 < len(plan) / FPS <= target, (target, len(plan) / FPS)


def test_busy_time_speeds_up_only_as_far_as_the_target_needs():
    """15 clicks 2 s apart: idle time at MOST is not enough, but busy time at the full 2.5x is far too much (17 s)."""
    plan = planned(clicks(*range(2, 32, 2)), 32, 30)
    assert 28 < len(plan) / FPS <= 30


def test_a_run_that_cannot_fit_plays_its_idle_time_at_the_most():
    events = clicks(*range(5, 545, 9))
    plan = planned(events, 545, 30)
    assert plan == timeline(spans([], events), 545, fast=MOST, base=2.5, holds=[e["t"] for e in events])
    assert len(plan) / FPS > 30


def test_a_wait_event_plays_at_its_own_speed_however_long_it_is():
    """The idle speed-up is for time with no change on the screen; a wait the agent made plays at 3x (or 3 x the busy
    speed when the video is over), so its length stays in the video."""
    events = [{"t": 5.0, "kind": "click"}, {"t": 10.0, "kind": "wait", "end": 610.0}]
    plan = fit(spans([], events), 615, 30, holds=[5.0])
    inside = [speed for now, speed in plan if 100 <= now <= 500]
    assert inside and max(inside) <= WAITING * 2.5 + 0.01
    assert len(plan) / FPS > 60


@pytest.mark.parametrize("events, end", [
    (clicks(2, 10), 14),
    (clicks(*range(5, 42, 7)), 44),
    (clicks(5, 905), 910),
    (clicks(*range(2, 32, 2)), 32),
], ids=["fits at once", "busy time faster fits", "idle time faster fits", "busy and idle time faster"])
def test_click_holds_survive_every_way_fit_plans(events, end):
    plan = planned(events, end, 30)
    assert len(held(plan)) == len(events) * round(HOLD * FPS)


def test_camera_view_stays_on_the_screen():
    size = (1440, 900)
    events = [{"t": 1.0, "kind": "click", "x": 5, "y": 5}, {"t": 2.0, "kind": "click", "x": 1435, "y": 895},
              {"t": 2.5, "kind": "type", "text": "x"}]
    camera = Camera(events, Pointer(events, size), size)
    for i in range(24 * 6):
        left, top, w, h = camera.step(i / 24, 1 / 24)
        assert left >= 0 and top >= 0 and left + w <= size[0] + 1e-6 and top + h <= size[1] + 1e-6


def test_pointer_reaches_each_click_on_time():
    events = [{"t": 1.0, "kind": "click", "x": 100, "y": 200}, {"t": 1.3, "kind": "click", "x": 900, "y": 700}]
    pointer = Pointer(events, (1440, 900))
    assert pointer.at(1.0) == (100, 200)
    assert pointer.at(1.3) == (900, 700)


def test_demo_renders_a_page_and_video(tmp_path):
    demo(tmp_path / "demo")
    page = (tmp_path / "demo" / "index.html").read_text()
    assert "\"verdict\": \"works\"" in page and "session.mp4" in page
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json",
                            str(tmp_path / "demo" / "session.mp4")], capture_output=True, text=True, check=True)
    assert 8 < float(json.loads(probe.stdout)["format"]["duration"]) < 16
    measured = json.loads((tmp_path / "demo" / "run.json").read_text())["metrics"]
    kinds = {s["m"]: s["kind"] for s in measured["series"]}
    assert kinds["host/cpu"] == "sample" and kinds["net/acme.test"] == "span" and kinds["app/log"] == "mark"
    assert kinds["input/click"] == "span" and [b["ok"] for b in measured["budgets"]] == [True, True]
    assert "demo-secret" not in json.dumps(measured)


def test_a_long_wait_plays_faster_than_real_time_even_while_the_screen_changes():
    changes = [10 + i * 0.25 for i in range(40)]
    plan = timeline(spans(changes, [{"t": 10.0, "end": 21.0, "kind": "wait"}]), 24)
    during = [speed for now, speed in plan if 12.5 <= now <= 19.5]
    assert min(during) > 2.5


def test_the_page_assets_ship_with_the_package():
    from proofreel import page
    assert "function render()" in page.ASSETS.joinpath("page.js").read_text()
    assert "--accent" in page.ASSETS.joinpath("page.css").read_text()


def test_the_video_is_one_file_and_the_page_gets_the_camera_and_the_chips(tmp_path):
    import json
    from proofreel.demo import demo
    demo(tmp_path / "d")
    run = json.loads((tmp_path / "d" / "run.json").read_text())
    assert not (tmp_path / "d" / "session-wide.mp4").exists() and run["overlay"]
    assert max(view[3] for view in run["camera"]) > 1.2 and all(0 <= v[1] <= 1 and 0 <= v[2] <= 1 for v in run["camera"])
    typed = next(e for e in run["events"] if e["kind"] == "type")
    assert typed["chip"] and typed["dur"] > 1
    assert next(e for e in run["events"] if e["kind"] == "check").get("dur") is None


def test_a_step_picture_never_shows_the_next_action(tmp_path):
    frames, times = [], []
    for n in range(30):
        path = tmp_path / f"{n}.jpg"
        Image.new("RGB", (64, 40), (n * 8, 0, 0)).save(path)
        frames.append(path)
        times.append(100 + n / 10)
    events = [{"t": 0.5, "end": 0.62, "kind": "type", "text": "type a"},
              {"t": 0.63, "end": 0.73, "kind": "check", "text": "a is on the screen", "ok": True},
              {"t": 0.95, "kind": "click", "text": "click b", "x": 1, "y": 1}]
    render.shots(tmp_path, events, frames, times, 100)
    assert [Image.open(tmp_path / e["shot"]).getpixel((5, 5))[0] // 8 for e in events] == [9, 9, 19]


def test_a_click_ring_shows_at_the_press_and_ends_before_the_next_action():
    from proofreel.render import Scene
    events = [{"t": 1.0, "kind": "click", "text": "click Email", "x": 100, "y": 100},
              {"t": 1.2, "end": 1.5, "kind": "type", "text": "type sam"},
              {"t": 3.0, "kind": "click", "text": "click Sign in", "x": 100, "y": 200}]
    scene = Scene((1440, 900), (1440, 900), events, False)
    radius, alpha = scene.rings(1.0 + 1 / 30)[0][2:]
    assert radius >= 10 and alpha > 0.85
    assert scene.rings(1.19) and not scene.rings(1.2)
    assert scene.rings(3.25) and not scene.rings(3.3)


def test_a_click_holds_the_screen_from_before_its_press_while_its_ring_plays():
    from proofreel.motion import Clock
    from proofreel.render import Scene
    plan = timeline(([(0.0, 3.0)], [], []), 3.0, holds=[1.0])
    held = [n for n, (now, speed) in enumerate(plan) if speed == 0]
    assert len(held) == round(HOLD * FPS) and len({plan[n][0] for n in held}) == 1
    assert plan[held[0]][0] == pytest.approx(1.0, abs=1 / FPS)
    assert all(a[0] <= b[0] for a, b in zip(plan, plan[1:]))
    clock = Clock.of(plan)
    assert len(clock.knots) <= 5
    assert clock.real(held[0] / FPS) == pytest.approx(1.0, abs=0.02)
    assert clock.real(held[-1] / FPS) == pytest.approx(1.0, abs=0.02)
    events = [{"t": 1.0, "kind": "click", "text": "click Sign in", "x": 100, "y": 100}]
    scene = Scene((1440, 900), (1440, 900), events, False, [now for now, _ in plan])
    assert all(scene.rings(n / FPS) for n in held[1:])
    assert clock.video(1.0) == pytest.approx(held[0] / FPS, abs=1.5 / FPS)
    assert clock.video(1.0004) == pytest.approx(held[0] / FPS, abs=1.5 / FPS)


def talk(folder, *lines, seconds=30):
    """A session of a still screen where the app says each line: (start, end, length of the sound file)."""
    (folder / "frames").mkdir(parents=True)
    Image.new("RGB", (160, 100), "white").save(folder / "frames" / "000000.jpg")
    Image.new("RGB", (160, 100), "white").save(folder / "frames" / "000001.jpg")
    (folder / "times.txt").write_text(f"1000 1000\n{1000 + seconds} {1000 + seconds}\n")
    (folder / "session.json").write_text(json.dumps({"version": 2, "title": "Talk"}))
    session = render.Session(folder)
    for n, (start, end, length) in enumerate(lines):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:r=24000", "-t", str(length),
                        str(folder / f"{n}.wav")], check=True)
        session.log("say", f"Line {n}", 1000 + start, 1000 + end, sound=f"{n}.wav")
    return folder


def loudness(video, start, length=0.5):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(length), "-i", str(video), "-vn",
                          "-ac", "1", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    samples = memoryview(raw).cast("h")
    return max(map(abs, samples), default=0)


def test_a_run_with_sound_plays_at_real_speed_with_each_line_where_it_was_said(tmp_path):
    folder = talk(tmp_path / "talk", (2, 4, 2), (20, 21, 5))
    render.render(folder, width=320)
    run = json.loads((folder / "run.json").read_text())
    assert run["sound"] is True
    assert abs(run["length"] - run["real"]) < 0.1 and run["real"] >= 30
    video = folder / "session.mp4"
    assert loudness(video, 0.5) < 100 < 1000 < loudness(video, 2.5)
    assert loudness(video, 10) < 100 < 1000 < loudness(video, 20.3)
    assert loudness(video, 22) < 100, "a line that was cut off stops when it was cut off"


def test_a_run_whose_sound_file_is_gone_is_a_problem_and_never_a_silent_video(tmp_path):
    folder = talk(tmp_path / "talk", (2, 4, 2))
    (folder / "0.wav").unlink()
    with pytest.raises(render.Problem, match="0.wav"):
        render.render(folder, width=320)
