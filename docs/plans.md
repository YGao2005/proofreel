# Plans in the review inbox

An agent can get a feature plan reviewed before it builds the feature. A plan is a statechart: the states that a person
sees, the flows through them, and the decisions that the agent needs. The person reviews it in the same inbox, with the
same buttons, as a proof video.

## Add a plan

A plan folder holds `machine.json`, and can hold `screens.js` and `decisions.js` ([Plan format](plan-format.md)).

```bash
proofreel inbox add <plan folder> --from <name> --on-approve "<next step>"
proofreel inbox wait <id>
```

`inbox add` sees `machine.json` and adds a plan. It copies the three files into the inbox and builds the page there.

## Review a plan

Some decisions are *calls* (`lead` is true): the person must answer them. The other decisions go with the recommended
option unless the person picks another one.

Picks and notes save to the inbox at once. The item keeps them as `answers`, in the documents of the claude.ai version
of the page: `d-<decision>` is `{choice, note}`, `s-<state>` is `{note}`, and `review` is `{note}`.

The decision buttons are those of a proof. A press also saves each note that the person typed and did not save.
Approve needs an answer to each call. Needs work can have no text when the answers say what to change. Undo works as
for a proof.

## What the agent reads

| The person presses | The agent reads |
|---|---|
| Approve | `Plan approved: <title>. <answers>. Then: <on-approve text, or "build it by your repo's rules">.` |
| Approve + next | `Plan approved: <title>. <answers>. Next mission: <text>` |
| Needs work | `Plan needs work: <title>. <text>. <answers>.` |
| Reject | `Plan rejected: <title>. <reason>. Do not build it.` |

`<answers>` is, for example, `Calls: d-formats = PDF and CSV; d-keep = No copy (recommended: A copy for 30 days).
Changed: d-button = Download (recommended: Export). Notes: state done (Saved) "Show the file size.". Recommended
picks accepted for 3 others`.

## How the page saves

The page runs in a sandboxed frame with no inbox token. It sends picks, notes, and unsaved note text to the inbox page
with `postMessage`. The inbox page saves them with its token (`POST /answer`), and sends the unsaved text with the
decision (`POST /decide`). The same script saves to the artifact database on claude.ai, and to the browser for a file.

## Plans and proofs together

Plans and proofs are items in one list, and a *Plan* badge marks a plan. Later, a proof can name the plan states that
it covers, and the plan's Built view can show the proof's frames.
