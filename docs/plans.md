# Plans in the review inbox

An agent can ask for a review of a feature plan before it builds the feature. A plan is a statechart: the states that
a person sees, the flows through them, and the decisions that the agent needs. The person reviews it in the same inbox,
with the same buttons, as a proof video.

## Add a plan

A plan folder holds `machine.json` ([format](plan-format.md)), and can also hold `screens.js` (mock screens) and
`decisions.js` (pictures and details for each option).

```bash
proofreel inbox add <plan folder> --from <name> --on-approve "<next step>"
proofreel inbox wait <id>
```

`inbox add` sees `machine.json` and adds a plan. It copies the three files into the inbox and builds the page there.

## Review a plan

The page shows the chart, the flows, and the decisions. Some decisions are *calls*: their `lead` is true, and the
person must answer them. The other decisions go with the recommended option unless the person picks another one.

Picks and notes save to the inbox server at once. The item keeps them as `answers`, with the same documents as the
claude.ai version of the page: `d-<decision>` is `{choice, note}`, `s-<state>` is `{note}`, and `review` is `{note}`.

Approve, Approve + next, Needs work, and Reject are the buttons of a proof item. A press also saves each note that
the person typed and did not save. Approve needs an answer for each call. Needs work can have no text when the
answers explain it. Undo works as for a proof.

## What the agent reads

| The person presses | The agent reads |
|---|---|
| Approve | `Plan approved: <title>. Calls: d-x = <option>; ... Changed: ... Notes: ... Recommended picks accepted for N others. Then: <on-approve text, or "build it by your repo's rules">.` |
| Approve + next | `Plan approved: <title>. <answers>. Next mission: <text>` |
| Needs work | `Plan needs work: <title>. <text>. <answers>.` |
| Reject | `Plan rejected: <title>. <reason>. Do not build it.` |

A call that the person changed reads `d-x = <option> (recommended: <option>)`.

## How the page saves

The page runs in a sandboxed frame without the inbox token. It sends each pick, note, and unsaved note text to the
inbox page with `postMessage`. The inbox page saves them with its token (`POST /answer`), and sends the unsaved texts
with the decision (`POST /decide`), so a press never loses a note. The same page script saves to the artifact
database on claude.ai, and to the browser when it is a plain file.

## Plans and proofs together

Both are items in one list. A *Plan* badge marks a plan. Later, a proof can name the plan states that it covers, and the
plan page can show the proof's frames in its Built view.
