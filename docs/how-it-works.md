# How it works

## The video

- **The video looks edited, but no one edits it.** A drawn pointer glides to each click on a slight arc. Each click
  presses and sends out a ring. The camera zooms in before each action, pans to the next one when it is near, and
  zooms out when the work moves on. Each step is a caption, and each action and check is a chip. Time with no
  change on the screen plays at up to 8x (faster when the video is over its target, see below), with a smooth ramp in
  and out.
- **The video fits about 30 s.** Busy time plays at up to 2.5x when the session is long, a wait for the screen plays
  at 3x, and a badge shows the speed whenever it is above 1x. If the video is still over its target, time with no
  change plays faster than 8x (up to 96x), so a long stall costs seconds of video. Only time with no change plays that
  fast: a wait for the screen stays at 3x (7.5x in a long session), so a long wait stays in the video, and a run with
  many actions can stay over its target.
- **A run with sound plays at real speed.** When the app speaks, log each line as a `say` event with its sound file.
  The video then has the sound, and it is not sped up, so a person can judge the pace. proofreel does not listen: the
  tool that drives the app gives it the sound files.

## Screens it can record

This includes macOS and Linux VMs in Tart or UTM, QEMU, and Docker desktops with x11vnc.
  Another tool can also make the frames: give proofreel a folder of timestamped screenshots and an event log.

## The session folder

Any tool can write this folder and then run `proofreel render <dir>`. `src/proofreel/session.py` owns the format:

| File | Content |
|---|---|
| `session.json` | `{"version": 2, "title", "about", "meta": {label: value}, "error", "app", "conditions", "os", "run", "started"}` |
| `events.jsonl` | one event on each line: `{"t", "end", "kind", "text", "x", "y", "x2", "y2", "ok", "detail", "sound"}`, in unix seconds. `[t, end]` is when the action affected the screen: a click's press, the first and last key of `type`, `key`, `hold`, and `tap`, a drag's press and release, and a `wait`'s or `check`'s first look and its verdict. `end` is left out when the event has no length. The kinds are `state`, `step`, `note`, `click`, `double`, `right`, `move`, `drag`, `type`, `key`, `hold`, `tap`, `open`, `say`, `wait`, and `check`. `sound` is the sound file of a `say`, a path in the folder; `end` is when the app stopped the line |
| `metrics/<probe>.jsonl` | what each probe printed, one measure on each line, with `a`: the unix time it arrived |
| `metrics/probes.json` | each probe's status (`ok`, `unavailable`, `silent`, `failed`), its note, and how many lines it kept and dropped |
| `reports/` | the crash and hang reports of a macOS run VM |
| `frames/*.jpg` | the screen, in name order |
| `times.txt` | `<request> <arrival>`: when each frame was asked for and when it came, one frame on each line |
| `screen.txt` | `<width> <height>`: the pixel space of the event coordinates (the frames can be smaller) |

A folder that an older proofreel wrote (no `version`) is read as version 2 and never written back. A folder from a
newer proofreel is refused. A session in `~/.proofreel/sessions` is deleted 7 days after it last changed (see
`proofreel clean`): publish a run to keep it. Another tool logs with times: `proofreel event click "Save" --x 10 --y 20 --t <unix s>`.

## Capture, time, camera, drawing

- **Capture** (`capture.py`): the recorder gets full VNC frames as fast as the screen changes (up to 24 a second),
  makes them half size, and saves them as JPEG on two threads. Some VNC servers send nothing while the screen stays
  the same. Apple Virtualization (Tart and UTM macOS guests) is one of these: with a menu or a file dialog open, it
  answers one full-frame request on each connection and then nothing. For these servers, a request that waits 1 s
  reconnects, because a new connection always gets a whole frame. A command that reads the screen does the same: it
  waits 2, 4, then 8 s, and then stops with a problem that says so. A browser screen (`cdp://`, see
  [vm-states](vm-states.md#the-browser-runner)) has no VNC: the recorder takes the Chrome screencast, which sends a
  frame only when the page changes, so the renderer already handles it like a still VNC screen.
- **Time** (`motion.timeline`): the renderer finds the moments when the screen changes (a 96x64 difference) or an
  action occurs. These moments play at 1x, and the time between them plays at up to 8x (up to 96x when the video
  would run past its target). The speed ramps, so the video has no cuts.
- **Camera** (`motion.Camera`): actions that are near in time and space form a group. In a group, the camera zooms
  in once and pans from action to action. A critically damped spring moves the camera, so it never jumps or
  overshoots.
- **Drawing** (`draw.py`): the renderer draws shapes at 4x and then scales them down, because Pillow draws without
  antialiasing. It renders the frames in parallel and sends them to ffmpeg (H.264, CRF 28).
