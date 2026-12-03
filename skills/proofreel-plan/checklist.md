# Edge-case checklist

Walk every section. For each line, write the state, transition or guard that handles it, or "not applicable: <reason>", or "open: <issue>". ★ marks what agents most often miss. "Test" names the cheapest way to prove it; `cond:<name>` is a proofreel condition (`proofreel vm conditions`).

Four questions find most of these: what changes while this runs? What if it happens twice, or at the same time? What if it never ends? What if the app dies right here?

## 1. Audio and other hardware

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | A Bluetooth headset connects: the route goes to call mode, the input rate drops (about 16 kHz), the engine stops | A `reconfiguring` state; debounce bursts of route events; a fixed upstream format, converted in one place | `cond:bluetooth-headset-call-mode`; a fake source that sends a format change |
| ★ | Wireless earbuds switch to another device; input goes silent with no error | A no-input watchdog (no buffers, or all zero, for N s) → `stalled` → wait, fall back, or pause | Turn Bluetooth off mid-run; a fake source that stops |
| ★ | A device is unplugged or powers off | `device lost`: keep what was captured, go on with a fallback or pause with a reason. Never end in silence | Remove a virtual device; fake `deviceGone` |
| | The default input or output changes | A stated policy: follow the default, or pin the chosen device | Switch the default with a script |
| | The hardware format differs from what is sent (rate, channels, bit depth) | One converter owns the wire format | Unit test 8–96 kHz, 1–16 channels |
| | No microphone at all; a 0 Hz or 0-channel format | A start guard → `blocked(no input)`; other sources still work | `cond:no-microphone` |
| | The mic is muted, or its volume is 0 | A `silent` state that the person can see; not an error | Set input volume to 0 |
| ★ | Voice processing (echo cancel) changes the format and ducks other apps | A decision on/off; a reconfigure after enabling | Fake engine test; music in another app |
| | Another app holds the device | `blocked(busy)` with backoff; tell silence from refusal | Run a call app at the same time |
| ★ | Two sources drift apart in time | Host-time stamps and a sequence number on each chunk | Inject a gap into one fake source |
| | Work on the real-time audio thread | Rule: the callback only copies into a bounded queue | Run under CPU load |
| | Camera, display capture or other sensors (if used): same items | Same pattern as audio | Same |

## 2. Network

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | Offline at start | A decision: work offline (local spool, upload later) or block with a reason | `cond:offline` |
| ★ | The connection drops mid-session, or stays half-open | A heartbeat with a deadline → `reconnecting`; capture goes on into the spool | Drop packets without closing; a fake server that stops reading |
| ★ | Resend after reconnect makes doubles or gaps | A sequence id and acks on each chunk; resume from the last ack; the server drops doubles | A fake server that acks only up to k−2 |
| | Slow, lossy or high-latency link; the backlog grows | Queue limits; spool to disk past a limit; a "catching up" state | `cond:slow-network` |
| | Captive portal, proxy, VPN, Wi-Fi ↔ Ethernet switch | Classify the error; reconnect on a path change, same session id | A proxy that redirects; toggle a VPN |
| | Server errors: 5xx, 429 with Retry-After, 401 expiry, close codes | A table: error → retry or not → delay → message. 401 → refresh token | A fake server for each code |
| | Every client reconnects at once | Backoff with jitter, a cap, a retry budget, a `gave up` state with Retry | N clients against a restarting server |
| | Wrong system clock | Monotonic time for durations; a clear error for TLS/token failures | Change the date in a VM |

## 3. Power and the app's life

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | Sleep and wake (idle, lid, menu) | `will sleep`: flush, close files, mark `suspended`. `did wake`: health-check the socket, then resume or end | `pmset sleepnow` |
| ★ | Quit, crash, force quit, OS update restart | A journal written during the session; segmented files; `recovery` at next launch; a quit confirm that waits for the flush | `kill -9` mid-session |
| ★ | App Nap or throttling when no window shows | Hold a power/activity assertion while working; release it on every exit | Hide the app, check timer drift |
| ★ | Fast user switching, screen lock | A stated policy; never show "recording" while input is silent | Second user account in a VM |
| | Low power mode, heat | Drop optional work first; capture last | Fake thermal provider |
| | Login launch | Start idle; never start capture or ask a permission without a person | Login item in a VM |
| | Time zone or clock change mid-session | Store UTC, show local | Change the zone |
| | Memory pressure on long sessions | Drop caches, keep capture | `memory_pressure` |

## 4. Permissions

| | Signal | The plan needs | Test |
|---|---|---|---|
| | First prompt | `needs permission` before start, asked on a person's action; the answer is an event | Reset the grant |
| | Denied | `blocked` with a way to the settings; re-check when the app becomes active | Deny the prompt |
| ★ | Revoked mid-session | `permission lost`: flush and stop with a reason | Turn it off mid-run in a VM |
| ★ | A grant that needs a relaunch | `needs relaunch`; keep the intent so setup resumes; a degraded mode without it | Grant, then check before relaunch |
| ★ | A managed computer that blocks the grant | "Your administrator controls this", not "open settings" | A test profile in a VM |
| | Debug and release builds are different apps to the OS | Test the release build from a clean state | `cond:run-from-dmg`, `cond:quarantined-download` |
| | Recording other people | A consent step or a visible indicator, stated in the plan | Policy review |

## 5. Displays and windows

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | An external display with no notch | A layout per screen kind | External or virtual display |
| ★ | Two or more displays | A policy: follow the cursor, the active app, or pinned | Two displays |
| ★ | A display is added, removed or rearranged mid-session | Recompute placement from scratch; clamp to a visible screen | Unplug a display |
| | Full screen apps, Spaces, Stage Manager | A stated show/hide/compact policy per case | Full-screen another app |
| | The status item is hidden by a full menu bar | A second way to stop, not only the menu bar | Fill the menu bar |
| | The window closes while work goes on | The session does not belong to a window; reopening shows it | Close and reopen |
| | Light/dark, contrast, transparency | Style variants | `cond:dark` |

## 6. Accessibility and language

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | Screen reader | A label and an announcement for each state change, errors first | VoiceOver |
| ★ | Keyboard only | A key path for every action; Esc closes | Full Keyboard Access, no mouse |
| | Reduce motion | No state depends on an animation finishing | Turn it on |
| | Larger text, zoom | No fixed-height text containers | 200 % zoom |
| | Color-only status | Shape or text with the color | Grayscale |
| | Long strings, right-to-left, plurals | Copy and layout review per state | Pseudo-languages |
| | 12/24 h, locale dates | Format at display time | Change the region |
| | Narrow screens (web or phone) | A layout per width | `cond:phone` |

## 7. Data and storage

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | Disk full | A free-space check at start and during work; a low-space warning; stop safely and keep what is written | A small disk image |
| ★ | Very long sessions (hours) | Segmented files, rolling windows, incremental processing, a stated maximum with warnings | An accelerated soak test with a fake clock |
| ★ | An older or newer version opens the data | A schema version, a backup before migrate, resumable migration, refuse newer data | Fixtures from each release |
| | A file or database is corrupt after a crash | Atomic writes; `recovering(corrupt)`; never delete the original | Truncate a file |
| | Two copies of the app, or debug and release share a folder | A single-instance guard and a data-folder lock | Open two copies |
| | Synced folders (cloud drives) | Keep work files in a local, non-synced folder | Point the folder at a cloud drive |
| | Delete must delete everything | A `deleting` flow with a confirmed end; local and server copies | Delete, then scan |
| | Odd names, missing folders, ejected volumes | Sanitize in one place; volume loss = blocked | Eject a volume |

## 8. Timing and concurrency

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | Double click on start or stop | `starting` and `stopping` states that reject or merge repeats | Two fast clicks |
| ★ | An action during a transition (stop while starting, quit while stopping) | The full (state × event) table | A table-driven test over every pair |
| ★ | Two triggers at once (shortcut and button, two windows) | One serial event queue owns the machine | Fire both within 10 ms |
| | A wait with no end | A timeout table: state, timeout, where it goes | Fakes that never answer |
| | A late callback from an old session | A session id on every callback; drop stale ones | Start, stop, start fast with slow fakes |
| | Events arrive in an unexpected order | Settle delays with a bounded count | Shuffle events in the harness |
| | Work on the main thread freezes the UI | I/O off the main thread; the UI only draws state | A slow-disk fake |

## 9. Cost, limits and outside services

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | The quota runs out mid-session | Keep the work locally; warn at 80 % and 95 %; check before start | A fake server that says "quota" after N min |
| | A paid API fails (5xx, 429, timeout, refusal, bad output) | Its own small machine: retry, fallback, `failed` that keeps the input; validate output before storing | A fake provider for each failure |
| | A stuck loop keeps billing | A maximum duration, a silence policy, a retry budget, a kill switch | Fake a stuck stream |
| | Token expiry or a plan change mid-session | `refreshing`; on failure keep local work | Expire the token at minute N |
| | A slow job outlives the window or a sleep | A persisted job that resumes | Sleep during the job |
| | Secrets or private content in logs | A rule, checked in review | Grep the logs |

## 10. Also

| | Signal | The plan needs | Test |
|---|---|---|---|
| ★ | A failure in the field that nobody can see | Log each transition (from, event, to, reason) with a session id | Read the log of a failed run |
| | An app update during work | Defer the install while working | Update mid-session |
| | First run vs upgrade vs reinstall | Separate start states | A fresh VM state |
| | A remote flag changes mid-session | Read flags once at session start | Flip the flag |
| | No seams for fakes | Inject the clock, network, devices and permissions at the edge | Run the machine headless |
| | Cancel and discard | End states (`done`, `discarded`, `failed`) that say what data stays | Discard, then scan |
| | Web: hidden tab throttled, offline events, many tabs, bfcache | Page lifecycle events are inputs to the machine | DevTools lifecycle and offline |

Sources: Hendrickson, Lyndsay and Emery, Test Heuristics Cheat Sheet; Bach, Heuristic Test Strategy Model (SFDPOT); Apple AVAudioEngine, Network framework, power and accessibility docs and forums; AWS, "Exponential backoff and jitter".
