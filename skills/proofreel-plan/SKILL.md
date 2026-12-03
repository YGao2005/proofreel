---
name: proofreel-plan
description: "Use before you build a new feature, or change a flow a person sees or a public interface: find how the app works today, take the ask to the version that holds at 1M users, draw the whole user flow as a designer would (screens, decision diamonds with every exit, ways in, system steps, ends), walk one real example through it, design the modules and work packages, pass `proofreel plan check`, and send the plan to the review inbox. Bug fixes and copy changes skip this and go straight to a proof. Triggers: plan a feature, user flow, state machine, spec before build, edge cases, what can go wrong, design review, does this scale."
---

# proofreel-plan

A plan is the whole user flow of a feature, drawn the way a senior UI/UX designer draws it, on top of a statechart that tests can run. The lead reviews it in one sitting in the review inbox and answers only the calls that are theirs. A careful plan costs less than one rebuild: do not save effort here. The design rules are in [design.md](design.md); the file format is in [plan-format.md](https://github.com/YGao2005/proofreel/blob/main/docs/plan-format.md).

**When.** A new feature, or a change to a flow a person sees or to a public interface (an API, a CLI, a file format, a protocol). A bug fix or a copy change does not need a plan.

## 1. Find out how it works today

Do this before you draw anything. Never write the plan from memory.

- Read the code that owns each surface the feature touches (windows, panels, menus, shortcuts, services, tables). For each real state and each click, note the file and line.
- Run the app and look; a short proofreel flow records each screen. A screen you saw beats code you read.
- Each click that changes the screen is a state. Do not merge steps to make the chart shorter.
- Mark a state `exists` only with evidence (file:line or a recorded frame); the rest is `proposed` (in a design) or `new` (this plan adds it). If you cannot find a thing, write "not found".
- Search the issue tracker and the git log for past failures in this area (`gh issue list --state all --search "<words>"`). Each one needs a state, a guard or a test in the plan.

## 2. Take the ask further

Answer the four questions of [design.md → Take the ask further](design.md#2-take-the-ask-further) and write each answer as a `scale` item: the general job, the next callers, the numbers at 1M users, and what the ask implies. Plan that version, not the literal ask. An item that adds a feature or a cost for each user is also a lead call.

## 3. Draw the user flow

Write `machine.json` (one file holds the whole plan). The page draws it with the shapes of standard user-flow kits:

| On the page | In the machine |
|---|---|
| Start and End pills | the first `main` state; states with `shape: "end"` or `final` |
| Screen card | a state the person sees, with `surfaces` and `sees` |
| System step (double side bars) | `shape: "process"`: the app works and the person waits |
| Decision diamond | a state with `kind: "decision"`, `from` (the state it follows) and a question as `label`; each way out is a transition with `via` (the decision) and `branch` (the label: Yes, No, Signed out…) |
| Way in (green pill) | a transition with `trigger: true` |
| "+N edge cases" | states with `edge: true`; they fold away until the reviewer opens them |
| ANY TIME band | transitions with `global: true`: quit, sleep, crash, out of quota |
| A second surface of the same state | `view_of` that state |

- `main` is the happy path, left to right, in the person's words, with decision diamonds on it where the system decides. Each arrow has a short label (`via`).
- Every state with two or more guarded exits gets a decision. Every exit of a decision has a branch label, and the page shows each exit under its diamond.
- Every state reaches an end. A state with no way out is a trap.
- Group states by phase; a state hangs under the main step it comes from (`anchor` to move it).

## 4. Pass the edge-case gate

Walk [checklist.md](checklist.md) and the catalog for each platform the feature runs on ([catalog/](catalog/)). For each item, write the state, transition or guard that handles it, or "not applicable" and why. The plan is not ready until:

1. Every outside signal (device, network, power, permission, display, account, quota) is an event with a handler.
2. The table of (state × event) has no empty cell: act, ignore or queue.
3. Every state that waits has a timeout and a place to go after it.
4. Every resource (engine, socket, file, timer, permission request) has an owner state and a teardown on every exit: stop, error, sleep, quit, crash.
5. What the person makes never depends on the network, a second permission or a window staying open.
6. Every state the person sees has a screen-reader label, a keyboard path and a path with no motion.
7. Every edge state is in a requirement with a named test or proof.

## 5. Walk one example

Write one `example`: a real person (a name, a role, a place, a time) walking the main path from Start to an End, one step per state, with real names, times and numbers in each step and in its `data` (the mock screens show them). `topics` on a step bring in the decisions and requirements that matter at that step. Add a second example only for another main path that the first cannot show; three at most. Edge cases live in the decision exits and the checks, not in examples. Each step must follow a real transition; if it cannot, the machine is missing an arrow.

## 6. Design the modules and the work

- **Modules** (design.md sections 3–5): for each module, its `job` in one sentence, its `interface`, what it `hides`, its `owner` (`existing`, preferred, or `new` with `why`), `callers` and `next_callers`, `twice` (two interface shapes and the one kept) when it has two or more callers, `stores` (what, growth, retention) and `calls` (to what, cost).
- **Requirements**: what the feature must do, each with `how` it is proved (`proof` with steps or states, `test` with the test's name, or `you`). A nonfunctional requirement has a number.
- **Work packages**: each owns files (`owns`), `states`, `requirements` and `modules`, with `interface`, `tests`, `depends` and `size`. Nothing is owned twice; nothing new is owned by no one.

## 7. Write the decisions

A decision is a choice where a good team could pick differently.

- **Engineering: decide and show.** Pick with design.md and name the rules (`rules: ["R2", "R5"]`). Show two to four real options with the fields in design.md section 8. The lead reads these to learn the design and can flip one.
- **Lead calls: ask.** Taste, the person's experience, company or domain calls (design.md section 9). Give the situation in two sentences, two to four options, each with the smallest picture of what changes (a screen, a table diff, a 3–6 box diagram, before/after words), and your pick with one line of why. Push back when you disagree with the request.
- One question for each decision. During the build, each call the builder makes is added as a decision too; nothing is decided off the page.

## 8. Check and send

1. `proofreel plan check <folder>` until it passes. Fix the plan, not the check.
2. `proofreel inbox add <folder> --title "<feature>" --from <your session> --on-approve "<what you build after Approve>"` prints an item id. Then run `proofreel inbox wait <id>` in the background.
3. The wait ends with the lead's verdict and their answers as text. Approve: build it ([proofreel-build](../proofreel-build/SKILL.md)). Needs work: change the machine, check again, add it again, and say what changed. Rejected: stop.
4. After the build, export the proof run as `built.json` next to the plan. `proofreel plan build <folder>` then shows, in Review mode, the frame of each state and every state no run reached.

## Rules

- Accuracy first: one invented `exists` is worse than ten states marked `proposed`.
- If the app reacts to it, it is an event in the machine; do not hide work in a callback.
- No temporary work in the plan: no "for now", "later", "v1", stub or TODO (design.md R7).
- Short, plain text. Long reasons go in a decision's details.
