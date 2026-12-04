# Plans in the review inbox

An agent can get a feature plan reviewed before it builds the feature. A plan is a statechart: the states that a person
sees, the way through them, one example with real data, and the decisions that the agent needs. The person reviews it in
the same inbox, with the same buttons, as a proof video.

The agent writes the plan with the [proofreel-plan skill](../skills/proofreel-plan/SKILL.md) and its [design rules](../skills/proofreel-plan/design.md), and builds an approved plan with [proofreel-build](../skills/proofreel-build/SKILL.md). `proofreel skill install` copies all three.

## Add a plan

A plan folder holds `machine.json` (the whole plan), and can hold `screens.js` and `decisions.js` ([Plan format](plan-format.md)).

```bash
proofreel inbox add <plan folder> --from <name> --on-approve "<next step>"
proofreel inbox wait <id>
```

`inbox add` sees `machine.json` and adds a plan. It copies the three files into the inbox and builds the page there.

## The page

The canvas is the user flow as a designer draws it, from a Start pill to an End pill:

- Screens are boxes. System steps are boxes with double bars.
- A decision is a diamond. Every branch of it shows as a labeled exit.
- A way in (a start that is not the main path) is a pill above its screen.
- "+N edge cases" folds the failures and rare cases. Click it to open them.
- The ANY TIME band lists the interrupts that work at every step.
- The legend at the bottom left names the shapes.

The side panel has five tabs: Summary (what the agent understood, what it checked beyond the ask, and the plan at a glance), Examples, Product (the calls
and the recommended picks), Code (the plan check, engineering choices, the modules, and the work packages), and Checks (what must be true, and how it
is proved). A plan has one example by default. Add more only for a second main path (three at most). Click a state to see its screen, its
checks, and its ways out. Play an example to walk it on the chart, step by step.

The Review button shows what was built. A plan with no build shows "Nothing is built yet".

## Plan check

`proofreel plan check <folder>` checks the design before a person reads it. It prints one line for each problem,
`<gate>: <id>: <problem>`, then a summary, and exits 1 if there is any problem. The page shows the same result at the top
of the Code tab. `proofreel inbox add` refuses a plan that has a problem, so no plan goes to the inbox until it passes.

| Gate | What it checks |
|---|---|
| format | `machine.json` loads (docs/plan-format.md) |
| coverage | Each state with no children that is not `exists` or `removed` is in a work package (or under a state that is; a decision is covered by the package of its `from` state), each requirement is in a package, each module is in exactly one package, no file is owned twice, and `depends` names real packages with no cycle |
| flow | Two or more guarded exits go through a decision; each decision has two or more exits, each with a branch label; every state can reach an end; there are one to three examples, the first one walks every main state to an end, each has who, setup, data, and a sentence for each step, and each step follows the one before by a transition |
| proof | Each requirement says how it is proved (`proof` has steps or states, `test` has its test), a nonfunctional requirement has a number, and each edge state is in a requirement |
| deep | Each module hides something, no two hide the same thing, and a module with two or more callers has `twice` |
| temporary | No `for now`, `temporary`, `later`, `v1`, `stub`, `hack`, `workaround`, `quick fix`, or `todo` in the work, the modules, or the picked decisions |
| scale | The four asks are all in `scale`, a scale `decision` is a real decision, stored data has growth and retention, and each call has a cost |

## Build the page and add the built proof

`proofreel plan build <folder> [--out FILE]` writes the page of a plan folder (default `<folder>/plan.html`) and prints
the check result. If the folder has a `built.json`, the Review button shows it. `proofreel plan built <session> <folder>`
writes `built.json` and `built/` from a session that `proofreel stop` or `render` already made. Each `proofreel step`
of the session is a step, in the state that the session named with `proofreel state <state id or label>`. Its `ok` is
the checks and waits until the next step or state, and its picture is the last screen of those. `inbox add` copies
`built.json` and `built/` with the plan.

## Review a plan

Some decisions are *calls* (`lead` is true): the page shows them under "Needs your answer" until the person picks an
option (the recommended one counts) or the decision has `answered`. The other decisions go with the recommended option
unless the person picks another one.

Picks and notes save to the inbox at once. The item keeps them as `answers`, in the documents of the claude.ai version
of the page. The key is `<kind>:<id>`: `decision:<id>` is `{choice, note}`, and `understood`, `example`, `work`,
`requirement`, and `state` are `{note}`. See [Plan format](plan-format.md#answers).

The inbox buttons give the verdict (the page has no Approve button inside the inbox), as for a proof. A press also saves
each note that the person typed and did not save.
Approve with a call that has no pick takes the recommended option, and the agent's text says so: `d-x = <option>
(recommended, not picked)`. Needs work can have no text when the answers say what to change. Undo works as for a
proof.

## What the agent reads

| The person presses | The agent reads |
|---|---|
| Approve | `Plan approved: <title>. <answers>. Then: <on-approve text, or "build it by your repo's rules">.` |
| Approve + next | `Plan approved: <title>. <answers>. Next mission: <text>` |
| Needs work | `Plan needs work: <title>. <text>. <answers>.` |
| Reject | `Plan rejected: <title>. <reason>. Do not build it.` |

`<answers>` is, for example, `Calls: d-formats = PDF, CSV and XLSX (recommended: PDF and CSV). Changed: d-button =
Download (recommended: Export). Notes: state done ("Saved") "Show the file size.". Recommended picks accepted for 1
others`. Each note names its kind, id, and a short label, in tab order: understood, example, decision, work, requirement,
state.

## How the page saves

The page runs in a sandboxed frame with no inbox token. It sends picks, notes, and unsaved note text to the inbox page
with `postMessage`. The inbox page saves them with its token (`POST /answer`), and sends the unsaved text with the
decision (`POST /decide`). The same script saves to the artifact database on claude.ai, and to the browser for a file.

## Plans and proofs together

Plans and proofs are items in one list, and a *Plan* badge marks a plan. After the build, `proofreel plan built <session>
<folder>` writes `built.json` from a proof session's state marks, and the plan's Review mode shows each state's frame
next to its plan screen.
