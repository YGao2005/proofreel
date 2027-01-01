# Cleanup adapter

## Test
- One file, from a worktree: `PYTHONPATH=$PWD/src python -m pytest tests/test_screen.py -q`. Why, and the check that the code under test is yours: [AGENTS.md](../AGENTS.md#test).
- The whole suite and the JS checks are CI's job ([test.yml](../.github/workflows/test.yml)). JS only: `node --test tests/js/*.test.js`.
- A test that reaches the `chrome` or `chrome_path` fixture of `tests/conftest.py` starts a real Chrome. Find the files with `grep -lE "\bchrome(_path)?\b[,)]" tests/test_*.py`, and run them one at a time under the heavy lock: `lockf -k ~/.proofreel-heavy.lock env PYTHONPATH=$PWD/src python -m pytest tests/test_web.py -q`.

## Duplicates
- Unused imports and names: `ruff check --select F401,F811,F841 src tools tests`. CI runs it ([test.yml](../.github/workflows/test.yml)). ruff is not a dependency (`pyproject.toml` has no config, the venv has none): use one on PATH.
- Copies of code: `npx --yes jscpd@4.0.5 --min-lines 6 --min-tokens 50 --reporters console src` (Python, JS, CSS; needs network).
- Functions that nothing else names: `for n in $(grep -rhoE "^ *def [A-Za-z][A-Za-z0-9_]+" src | awk '{print $2}' | sort -u); do [ "$(grep -rw "$n" src tests tools | wc -l)" -le 1 ] && echo "$n"; done`. The mitmproxy hooks (`http_connect`, `tls_failed_client`) and the `do_POST` handler are called by name from outside: not dead.
- One fact twice (a literal, a list, a limit, a format): `grep -rn "<literal>" src docs tests tools skills`.

## Owners
Files in `src/proofreel/`. Grep by job before you add a helper.

| Job | Owner |
|---|---|
| Text matching on a screen and OCR reads | `screen.py` |
| A browser screen: clicks, keys, page text over DevTools | `cdp.py` |
| Finding, starting, and stopping Chrome | `chrome.py` |
| The session folder format (`session.json`, `events.jsonl`) | `session.py` |
| One recording at a time: start, stop, the recorder process and its lock | `recording.py` |
| What may go into a session folder or a page (privacy) | `redact.py` |
| When old sessions, inbox pages, VM states, and run VMs go | `cleanup.py` |
| The review page, its run data, and a run's verdict (`verdict`) | `page.py` |
| The review video, its time and camera | `render.py`, `motion.py` |
| The review inbox: queue, decisions, server | `inbox.py` |
| The map of an app as it is now: its format, page, and age | `appmap.py` |
| The open canvas of a plan and of an app map: drag, zoom, moves | `camera.js` |
| A plan's folder and page, and its design gates | `plan.py`, `plan_check.py` |
| Flow files, and many flows in one review | `flow.py`, `suite.py` |
| Saved VM states and the run VM | `vm.py` (backends `tart.py`, `qemu.py`) |
| What differs between guest systems (macOS, Linux, Windows, web) | `guest.py` |
| Finding and running conditions and probes | `plugins.py` |

## Bar
Proofreel is a CLI that records long runs, on a Mac (VMs, headless Chrome) and in CI ([docs/ci.md](../docs/ci.md)). The questions of the skill, here:
- **Disk.** A recording writes frames at the `--fps` rate for as long as it runs, so a session grows with the length of the run (the raw frames go after the render unless `--keep-frames`). Each folder that only grows (sessions, inbox pages, VM states, leaked run VMs) needs its age rule in `cleanup.py`, and a run that ends badly must not leave one behind.
- **Long recordings.** The video stays short however long the run was ([docs/how-it-works.md](../docs/how-it-works.md#the-video)). Ask what a change costs for each frame, and for a run of an hour.
- **Flaky hosts.** A VM boots slowly, a VNC server sends nothing while the screen is still, Chrome dies, a killed proofreel leaves a Chrome or a VM, two agents record at once. Wait for a condition with a limit; a sleep that hides a race is a workaround.
- **A failed read becoming a pass.** An empty OCR read, a screen that did not answer, a missing frame, and a journey with no checks are never `works`. A change that touches a verdict, a check, or `redact.py` needs a test for the failed read.
- **Deleting a person's files.** `cleanup.py` and `vm drop` remove files under `~/.proofreel`. Test them on a temporary home only.

## PR
- Branch: a short name for the job, such as `plan-check-screens` or `approve-open-calls`. Title: the area and what a user sees, such as `Plan page: a side state with no anchor hangs under the main step it comes from`.
- Draft first: `gh pr create --draft --base main`. Ready and merge are the maintainer's.
- Changelog: add `changes/<branch>.md`, never edit `CHANGELOG.md` ([changes/README.md](../changes/README.md)).
- Tests: the failing test first, then the files your change can affect; CI runs the rest.
- Body: what was wrong (a concrete case), the cause, the change, the test and that it failed before, and what is not proven.
