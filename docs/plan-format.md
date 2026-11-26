# Plan format

A plan folder holds `machine.json`, and can also hold `screens.js` and `decisions.js`. `machine.json` is the one source:
the page, the inbox, and the text that the agent reads all use it. The test plan in
[`tests/fixtures/plan-export`](../tests/fixtures/plan-export) is a small example.

```jsonc
{
  "id": "export", "title": "Export a report",
  "states": [ /* State */ ],
  "transitions": [ /* Transition */ ],
  "main": [ { "id": "report-page" }, { "id": "export-menu", "via": "Export" } ],
  "phases": [ { "label": "Export", "main": ["report-page", "export-menu"] } ],
  "flows": [ /* Flow */ ],
  "decisions": [ /* Decision */ ]
}
```

`main` is the main path, left to right. Each phase groups main-path states; a phase with an empty `main` holds the
states of the region named by `before` (default `setup`).

## State

| Field | Meaning |
|---|---|
| `id`, `label` | A stable id, and the person's name for the state |
| `kind` | `atomic`, `compound` (has children), or `history` |
| `parent` | The compound state that holds it |
| `status` | `exists`, `proposed`, or `new` |
| `sees` | One or two sentences: what the person sees |
| `surfaces` | Where it shows: a window, a panel, the menu bar, an alert |
| `view_of` | The state only shows another state on a second surface |
| `anchor` | The main-path state that a side state hangs under |
| `edge` | A failure or a rare case; folded until the person opens it |
| `notes`, `evidence` | Facts for engineers, and the `file:line` that proves `exists` |

## Transition

`from`, `to`, `event` (the person's words or the signal), `by` (`user`, `system`, or `time`), and `guard` (a condition
in words).

## Flow

`id`, `title`, `why` (what it proves), and `steps` (state ids in order). The person can play a flow.

## Decision

| Field | Meaning |
|---|---|
| `id`, `question` | One question; the id starts with `d-` |
| `options`, `pick` | Two to four options, and the recommended one (its text or its index) |
| `lead` | `true` for a call that the person must answer: privacy, consent, a new kind of stored data, cost, product direction, or a choice that is hard to undo |
| `kind` | `where`, `when`, `rule`, `words`, `data`, `architecture`, `integration`, or `policy` |
| `why`, `ctx` | One line of why the pick is recommended, and the situation in two sentences |
| `state_ids` | The states that the decision changes |

## screens.js and decisions.js

`screens.js` defines `Screens.html(stateId)`, a mock screen for each state, made with the `Kit` helpers. `decisions.js`
defines `DecisionInfo.of(decisionId)`, which can add `ctx` and `opts`: for each option, `sees`, `cost`, `fails`,
`reversible`, `blocks`, and a picture (`shot` or `diagram`). Without these files, the states show no screen, and the
options show their text only.
