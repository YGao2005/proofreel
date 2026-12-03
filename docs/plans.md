# Plans in the review inbox

An agent can get a feature plan reviewed before it builds the feature. A plan is a statechart: the states that a person
sees, the way through them, one example with real data, and the decisions that the agent needs. The person reviews it in
the same inbox, with the same buttons, as a proof video.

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

The side panel has five tabs: Summary (what the agent understood, and the plan at a glance), Examples, Product (the calls
and the recommended picks), Code (engineering choices and the work packages), and Checks (what must be true, and how it
is proved). A plan has one example by default. Add more only for a second main path. Click a state to see its screen, its
checks, and its ways out. Play an example to walk it on the chart, step by step.

The Review button shows what was built. A plan with no build shows "Nothing is built yet".

## Review a plan

Some decisions are *calls* (`lead` is true): the person must answer them. The other decisions go with the recommended
option unless the person picks another one.

Picks and notes save to the inbox at once. The item keeps them as `answers`, in the documents of the claude.ai version
of the page. The key is `<kind>:<id>`: `decision:<id>` is `{choice, note}`, and `understood`, `example`, `work`,
`requirement`, and `state` are `{note}`. See [Plan format](plan-format.md#answers).

The inbox buttons give the verdict (the page has no Approve button inside the inbox), as for a proof. A press also saves
each note that the person typed and did not save.
Approve needs an answer to each call. Needs work can have no text when the answers say what to change. Undo works as
for a proof.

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

Plans and proofs are items in one list, and a *Plan* badge marks a plan. Later, a proof can name the plan states that
it covers, and the plan's Review button can show the proof's frames.
