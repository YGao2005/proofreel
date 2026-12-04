# Changelog

## 1.7.0

One CLI form is gone (`suite --each-condition plain,phone,dark`: repeat the flag instead), and a value that a condition or probe does not have now stops the run. The rest are fixes. This release also carries 1.6.2, which was never published.

- **Fix:** `vm down` (and the end of a run) failed with `FileNotFoundError` on the pid file of the browser when the idle watchdog ended the same browser at the same moment, and the watchdog itself stopped with the same error when `vm down` removed the pid file while it read it. Whichever comes second now has nothing left to do, and no error.
- **Fix:** a Chrome that stayed up and never opened its DevTools port (the first start on a fresh CI runner, issues #103 and #116) failed `vm up web` after 30 s. It is now killed at 15 s and started once more, with 30 s, and the log keeps what both starts printed. A start that fails twice says so, and a Chrome that ends with a code is not started again. A Chrome that never answered is killed at once, not asked to close for 15 s first.
- **Fix:** `click-text` clicked between two lines when the text it looked for wrapped onto a second line. It now clicks on the first line, and `find` prints that point. `--in` looks at the first line too.
- **Fix:** a phrase on one line, next to another line, showed twice in `find`, so `click-text "Import" --nth 2` clicked the same place again. It shows once. A phrase that wraps over a line break still counts when the same words also stand alone on the second line.
- **Fix:** `suite --each-condition` could not take a condition with values, such as `slow-network:latency=500ms,rate=1mbit`: it split the text on every comma, and the suite then looked for a condition named with the whole text. Repeat the flag, one condition each time: `--each-condition plain --each-condition phone`. A condition may now have values, and a journey that made no recording gets a run id that is safe in a path and a URL, and no other journey has the same one (two journeys with names such as `a (phone)` and `a-phone` no longer replace each other on the page).
- **Changed:** the list form `--each-condition plain,phone,dark` (in 1.3.0 to 1.6.1) is gone: one grammar is clearer than two, and a comma now belongs to the values of a condition. It stops with a message that says to repeat the flag. A value that a condition or probe does not have, such as `slow-network:latnecy=500ms`, now stops the run (in `--each-condition`, `start --condition`, `--probe` and a flow line); it was dropped, and the run kept the default under a name that said otherwise.
- **Fix:** the idle watchdog ends a browser at once. It asked the browser to close and wrote its cookies first, and then deleted the profile, so on a slow machine a browser stayed up for 15 s or more after the idle limit.
- **Fix:** when `proofreel vm up web` lost its browser while it started ("The browser at cdp://... stopped answering"), the error did not say why. It now ends with what Chrome printed, and, if the idle watchdog ended the browser, the reason (no command for too long, or Chrome gone) with the times it read.
- **Fix:** one failed Apple Vision read no longer ends the run. When Vision fails (the Neural Engine rebuilding its cache on a busy Mac), proofreel reads that screen with Tesseract if it is installed, and a check or wait that rests on that read says so in its detail. Without Tesseract the read is an error, and a wait reads again.
- **Fix:** `check no-text` no longer passes on a screen that Tesseract read after Vision failed. Tesseract misses small text, so it cannot show that text is gone: on a Mac the check passes only on a read by Vision, and fails with "could not run" when it has none in the seconds the check was given. A Vision helper that cannot start, build, or be written to disk is now a failed read, not a traceback. The summary of a run (`Screen text by step`) no longer says a word went from the screen when the read was Tesseract after Vision failed, nor that a word appeared right after such a read: the step says which list it leaves out and why.
- **Fix:** a long stretch with no change on the screen no longer makes a long video. A 19-minute run with 10 minutes of no change (the guest waited on a prompt) rendered to 190 s, because that time played at 8x at most. When the video is over its target, that time now plays faster (up to 96x) until the video fits. Actions play at their own speed (up to 2.5x in a long session), and a wait for the screen still plays at 3x (up to 7.5x in a long session), so a long wait stays in the video.
- **Fix:** A `slow-network` run on the web no longer lists jitter and loss in the run's header, and a run on macOS no longer lists jitter. DevTools shapes latency and rate only, and dummynet has no jitter, so the header now names only what the run applies; a run in a Linux VM still lists all its values.
- **Fix:** A flow line or `start --condition` that gives a value the system leaves out, such as `slow-network:loss=20%` on the web, is now refused with a message. Before, it was accepted and did nothing.

## 1.6.2

- **Fix:** a plan in the inbox could not be approved when the person took the recommended pick on each call: Approve said "Answer the calls first". The page saved the recommended pick as no answer, and a decision with `answered` counted as open. The page now saves the index of the picked option, moves a picked call out of "Needs your answer", and counts the badge down. A second press on the pick takes it back.
- **Approve with a call left open:** it takes the recommended option, and the agent's text says `d-x = <option> (recommended, not picked)`. A call with only a note is told the same way.
- **Fix:** a plan page stayed on "Laying out the states…" when a side state had no `anchor` and its parent held the whole flow: the layout threw "No column for …". Such a state now hangs under the main step it comes from (the nearest main state or decision before it), as the design rules say. If the layout fails for another reason, the page says why instead of waiting.
- **Plan check:** a plan with a state the person sees and no `screens.js` now fails the new `screens` gate. Before, the page drew every such state as an empty card, and a reviewer read the plan as broken.

## 1.6.1

- **Fix:** after an upgrade, the inbox server that still ran the old version kept serving it: on a 1.5.0 server, every plan pick read "Not saved". `inbox add` now restarts a server of another version.

## 1.6.0

Plan a feature before it is built: the plan is the user flow as a designer draws it, checked by design gates, and
reviewed in the inbox.

- **Plans in the inbox:** `proofreel inbox add <plan folder>` queues a feature plan (a statechart in `machine.json`) next to the proofs. The person answers the plan's calls and writes notes on the page; they save to the inbox at once. Approve, Approve + next, Needs work, and Reject work as for a proof, and the agent reads the calls, the changed picks, and the notes. A note that the person typed and did not save goes with the decision. See docs/plans.md.
- **Plan page and one file:** the plan page shows the user flow as a designer draws it (screens, system steps, decision diamonds with every branch, way-in pills, "+N edge cases", an ANY TIME band) and has the tabs Summary, Examples, Product, Code, and Checks. `machine.json` is now the whole plan: it holds the understood lines, the requirements, and the examples (`flows` are gone), and `proofreel inbox add` refuses a plan that names a state that does not exist, has no example, or has a `via` that is not a decision. Answers are saved as `<kind>:<id>`, and the notes in the agent's text name their kind, id, and label. In the inbox, the inbox buttons give the verdict and the page has no Approve button. See docs/plan-format.md.
- **Plan gates:** `proofreel plan check <folder>` checks a plan before a person reads it (coverage, flow, proof, depth, temporary work, scale) and prints one line for each problem; the Code tab shows the result. A plan can list what it checked beyond the ask (`scale`) and its `modules`, and the Summary and Code tabs show them for comment. `inbox add` refuses a plan that fails the check. `proofreel plan build` writes the page, and `built.json` (from `proofreel plan built <session> <folder>`) fills the Review button with what was built. See docs/plans.md.
- **Plan and build skills:** `proofreel skill install` now copies three skills: `proofreel` (prove a change), `proofreel-plan` (plan a feature: how it works today, the ask taken to the version that holds at 1M users, the user flow, one real example, modules and work, `plan check`, the inbox), and `proofreel-build` (build an approved plan with parallel agents, one wave at a time). `proofreel-plan/design.md` holds the design rules the check enforces: deep modules and red flags from *A Philosophy of Software Design*, *Clean Code*, the patterns that pay, and no temporary work. The Claude Code plugin gets them too.

## 1.5.0

Comment on any part of a page in the review inbox, as in a claude.ai Artifact. Old recordings, old inbox pages, VM states,
and run VMs that nobody uses now go away on their own.

- **Comments:** press Comment (C) in the inbox and click a heading, a line of text, a button, a point in a screenshot, or a moment in the video, then write what to change. Drag across words to comment on those words. Each comment gets a numbered pin that stays on its element when the page scrolls, the review page switches runs, or the video zooms. The list next to Comment edits and deletes them. Comments are saved on the item, so a reload or another device keeps them, and Undo of a decision gives them back.
- **What the agent reads:** comments come with the decision, one per line under it. Each line names the part of the page: a short label, the heading above it, and a CSS selector; for a picture, its file and the point in the file's own pixels; for the video of a review page, the run, the time, the step, and the state. Needs work can now be sent with comments only. Approve with comments tells the agent to make the tweaks, then do the next step with no second look.
- **Any page:** comments work on every page in the inbox, not only on review pages: plans, pages of screenshots, single-file pages with embedded pictures. The server adds a small script to the page that it shows in the frame. The page on disk, and a page fetched without `?comments`, stay byte for byte the same. The script never has the token.
- **Cleanup:** once a day, when a recording starts or a page is queued, proofreel deletes sessions older than 7 days
  and the inbox's copy of a sent page 30 days after a decision that the agent has read. The item stays in Sent with
  its decision and comments. A session is kept while an inbox item from before 1.4.1 shows its page from it, or an
  item that no agent has picked up was queued from it.
- **VM cleanup:** a VM state made from another state goes after 7 days with no `vm up`, `vm save`, or `vm down` from
  it (`vm up` and `vm down` now mark the time), unless a state was made from it or a run VM of any run name runs from
  it. A root made with `vm base`, and a browser state, stay. Starts were not marked before, so no state goes in the
  first 7 days after the upgrade. A Tart run VM that leaked (named `<run>.vm`, stopped, named by no run record, and
  not started or written to for 1 day) is deleted too, under the default proofreel home only: Tart is shared by every
  home, and the run records are not. `proofreel clean --auto off` stops all of this; `--auto on --days N --inbox-days
  N --state-days N` sets the ages; `proofreel clean` runs it now. A note on stderr says what went, never stdout.
- **Fixes:** on a phone, the page in an item filled only the top 150 px of the screen. In a queue longer than the screen, the rows were squeezed to one cut line each.

## 1.4.1

The review inbox works from a phone, and its list shows when each item came.

- **Times:** each queue item shows the clock time it was added ("1:36 PM", or "Sat 1:36 PM" on another day), and decided items show the time of the decision. The top bar of an open item shows how long it waits ("waiting 1h 11m"). The second line of an item is the agent and PR ("agent-1 · #12"), so items added in the same minute are easy to tell apart.
- **Phone layout:** under 700 px wide, the queue is a full-width screen. Tap an item to read its page, and use "Queue" to go back. The decision buttons and the notes box stay fixed at the bottom.
- **Undo and history:** a decision goes to the agent 10 s after the press, and Undo takes it back until the agent reads it. Each item keeps a copy of its page, and Sent shows that page with the decision, so you can look at it again later.
- **Full screen:** the Full screen button of a review page works inside the inbox. On an iPhone, it opens the video in the system player.
- **Private tunnels:** `proofreel inbox serve --also box.example.ts.net` makes the server accept that exact host name (and `https://` or `http://` origins from it), for example behind `tailscale serve --bg 8790`. The names are saved, and the server restarts in the background with them. The default is unchanged: only 127.0.0.1 and localhost. No wildcards, and no suffix matching. `inbox list` and `serve` print the open names.

## 1.4.0

One review inbox for every agent, and truer timing in macOS VM recordings.

- **Review inbox:** `proofreel inbox add <review folder>` queues a review page in one local inbox (http://127.0.0.1:8790), and `proofreel inbox wait <id>` blocks until the person presses Approve, Approve + next mission, Needs work, or Reject, then prints the decision. Tested end to end with Claude Code (background wait) and Codex (foreground wait). In Claude Code a background `wait` wakes the session when it exits. `inbox check --here` reads decisions later; `inbox list`, `serve`, and `stop` manage the queue. The server listens on 127.0.0.1 only, and a decision needs a per-install token. See the README.
- **Fix (macOS VMs):** a frame is timed by when it arrived. Apple's VNC server holds a frame request until the screen changes, so a frame timed by its request showed the screen after a click before the click: the video showed the next screen at the click, and latency read the click's own change as background motion ("no change on the screen in 2 s").
- **Fix:** a click that changes nothing near it (a sidebar item that changes the main pane) is looked for on the whole screen before it reads "no change on the screen".

## 1.3.0

Proof in every pull request, cheaper proofs, and steadier browser runs.

- **GitHub Action:** `uses: YGao2005/proofreel@v1` replays saved flows on each pull request, with no model and no tokens, and `YGao2005/proofreel/publish@v1` puts the review page on GitHub Pages and keeps one comment on the pull request up to date: the verdict of each journey, a picture, and a link. The run and the publishing are separate jobs, so the pull request's code never runs with write access. A journey with no checks shows as "no checks", never as a pass. See docs/ci.md.
- **Cheaper proofs:** the skill writes the whole flow and runs it with one `suite` command; the run prints a summary (each failed check with what the screen showed, and the words that appeared and went in each step), so an agent reads text, not frames. `proofreel help` is a short, task-ordered help (`help all` for every command). `suite` and `publish` print one line; the Artifact data goes to `artifact.json`. Claude Code's plugin has a `proof-runner` agent (Sonnet) that writes checks from the request, not from the code. A short proof went from 14 turns to 5 in a measured Claude Code run. `tools/agent_cost.py` measures it.
- **Clicks in the video:** each click holds the screen it clicked for 0.3 s while its ring plays, so the ring is on the control that was clicked, not on the page that came after.
- **Flaky journeys:** `suite --repeat N` runs each flow N times; a journey whose results differ is flaky, and not a pass.
- **Variants on the web:** conditions `phone`, `dark`, `slow-network`, and `offline` work in the browser runner, and `suite --each-condition plain,phone,dark` runs each flow once for each.
- **Unique data:** `${RUN}` in a flow is a new id each run, so a note saved by an earlier run cannot make a check pass.
- **Provenance:** a check that another tool reported (`event check`) is marked "reported", and each run records its git commit and a hash of its flow.
- **Steadier browser runs:** recordings set reduced motion (`--full-motion` turns it off) and a light color scheme; `open` waits for the first paint.
- **No browser left behind:** a browser that `vm up web` started ends itself after 30 min with no proofreel command (`PROOFREEL_IDLE`). The test suite fails when a test leaves Chrome running.
- When Chrome does not start, the error says whether it ended (with its exit code) or did not answer, and nothing of it is left running.

## 1.2.2

- **Fix (browser runner):** clicks and keys no longer read "no change on the screen in 2 s" when the action before them (a page load, a focus ring) changed the same pixels less than 0.6 s earlier. An input's settle time stops at the next action.
- **Fix:** a step picture shows the screen before the next action starts. In a fast flow, it showed later actions.

## 1.2.1

- The skill says to check the result where the app shows it, not the field you typed into, and to end with `proofreel vm down` so no browser or VM is left running. Both came from a real Codex run.
- The example review page moves to GitHub Pages: https://ygao2005.github.io/proofreel/example/ (recorded on the browser runner).
- The Network tab's empty-state text fits web runs.

## 1.2.0

Any agent, any runner: a web app records in a headless Chrome with no VM, and the skill works in Codex, Antigravity, Cursor, and Claude Code.

- **Any agent:** the skill no longer names Claude in its main path (the Artifact steps are a note for Claude Code), `pip install` ships it, and `proofreel skill install [--to DIR]` copies it to `~/.agents/skills` for Codex, Antigravity, and Cursor.
- **Browser runner:** a web app records in a headless, muted Chrome on the host, with no VM. `vm up web` starts it (no `vm image` or `vm base`), `vm save` keeps the profile (cookies, storage) as a state, and `vm drop` and `vm down` clean up. Flows, checks, the recording, and the page are the same as in a VM. Text comes from the page (`find`, `click-text`, `wait-text`, `check text`, `--in`), not from OCR. The run record's `vnc` and `vnc_password` are now `screen` and `screen_password`.
- New `open <url>` command for every run VM: the browser tab of `web`, `browse` in Linux, `open` in macOS, `start` in Windows. A `web` run has no shell: `vm sh`, `check sh`, and `check running` say to use `check cmd`.
- `websocket-client` is now a dependency, not only the `browser` extra.
- **Fix:** a recording with no probes no longer ends with a traceback in `recorder.log`.
- **Fix:** a `count` or `failed` budget with no data in its window now fails ("No net/* data in the run"), as the docs say. Before, `net/* failed --below 1` passed when the network probe was not installed, so a run with failed requests could pass.
- Tracks start folded on every run, also when a budget failed; the Budget failed chip still shows on the folded row. Opened, they stay open while you switch runs.
- In Flow, a click on a state that this run did not visit opens a run that did, at that state (a run where it failed first, else the newest). The "In other runs" buttons also go to the state.

## 1.1.0

- **Review page redesign:** a Pass, Fail, or No checks verdict by the title, with a cause line that jumps to the first failure (a click on a failed request opens Network); Approve and Needs work beside the title; one type and colour system (IBM Plex); a redrawn Flow with its details under it; Tracks with a time axis that lines up with the scrub bar; a Network waterfall; one Stats table that writes each budget as a sentence; keyboard keys (Space, arrows, J, K, N, Esc) and a `#run-N&t=SECONDS` link. Budgets count apart from screen checks.
- QEMU guests are 1440x900 after a plain `pip install`: the edk2 firmware that takes any screen size ships in the package (1.6 MB packed, BSD-2-Clause-Patent). Its build script moves to `src/proofreel/firmware/`.

## 1.0.0

The first release. proofreel records a coding agent driving an app in a VM and turns the run into a review video and a review page (a claude.ai artifact).

- **Record:** `start`, `stop`, and flows of steps, states, waits, and checks. Click by words, by the macOS accessibility tree, or by coordinates; real modifier keys in macOS guests.
- **Review page:** the video with the checks on its scrub bar; the user flow as a state machine of every run (Flow), or each state's steps and times (Steps); Tracks for the metrics, closed until you open them or a budget fails; Journeys, Stats, and Network tabs; Ask about this moment; reviews.
- **VM states:** macOS and Linux through Tart, Windows 11 ARM and Linux through QEMU. Save a state, warm or cold, and start each run from it.
- **Suites:** many journeys, each from a clean state, on one page.
- **Conditions:** `slow-network`, `offline`, `no-microphone`, `bluetooth-headset-call-mode`, `quarantined-download`, `run-from-dmg`.
- **Probes and budgets:** `host-load`, `processes`, `network`, `browser`, and input latency from the frames; `check metric` fails a run on a budget; `stats` prints a summary.
- **Crash and hang reports** from macOS guests.
- **`proofreel vm image`** makes the `linux` state from nothing: it downloads Debian (SHA-512 checked), installs Xfce and Chromium, and saves the state.
- **Claude Code plugin:** `/plugin marketplace add YGao2005/proofreel`, then `/plugin install proofreel@proofreel`.
- **Docs:** the README is the front page, with a tour video of the review page; the reference is in docs/. `tools/readme_media.py` makes the tour again from a review folder.
- **`proofreel --version`.**
- **License:** MIT (was PolyForm Noncommercial 1.0.0).
