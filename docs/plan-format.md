# Plan format

A plan folder holds `machine.json`, and can also hold `screens.js` and `decisions.js`. `machine.json` is the one source:
the page, the inbox, and the text that the agent reads all use it. The test plan in
[`tests/fixtures/plan-export`](../tests/fixtures/plan-export) is a small example.

`proofreel inbox add` and the page builder refuse a plan that has a missing top-level key, a decision with no valid
pick, a name that is not a state, or no example. The message names the field and the id.

```jsonc
{
  "id": "export", "title": "Export a report", "brand": "Export a report",
  "states": [
    { "id": "export", "label": "Export", "kind": "compound" },
    { "id": "idle", "label": "Report page", "kind": "atomic", "parent": "export", "status": "exists", "surfaces": ["desktop"], "sees": "A report with an Export button." },
    { "id": "export-dialog", "label": "Export dialog", "kind": "atomic", "parent": "export", "status": "new", "surfaces": ["desktop"] },
    { "id": "ready", "label": "Ready?", "kind": "decision", "parent": "export", "from": "export-dialog" },
    { "id": "exporting", "label": "Exporting", "kind": "atomic", "parent": "export", "shape": "process" },
    { "id": "done", "label": "Saved", "kind": "atomic", "parent": "export", "shape": "end" }
  ],
  "transitions": [
    { "from": "idle", "to": "export-dialog", "event": "Cmd-E", "by": "user", "trigger": true },
    { "from": "export-dialog", "to": "exporting", "event": "Save", "by": "user", "via": "ready", "branch": "Yes" },
    { "from": "exporting", "to": "done", "event": "file written", "by": "system" },
    { "from": "export", "to": "idle", "event": "press Esc", "by": "user", "global": true }
  ],
  "main": [ { "id": "idle" }, { "id": "export-dialog", "via": "Cmd-E" }, { "id": "ready", "via": "Save" }, { "id": "exporting", "via": "Yes" }, { "id": "done", "via": "file written" } ],
  "phases": [ { "label": "Export", "main": ["idle", "export-dialog", "ready", "exporting", "done"] } ],
  "decisions": [ { "id": "d-formats", "question": "Which formats?", "options": ["PDF only", "PDF and CSV"], "pick": 1, "lead": true } ],
  "examples": [ { "id": "x-dana", "title": "Dana exports the Q3 report", "who": "Dana Reyes, a finance analyst", "setup": "Friday, 4:50 pm.", "data": { "file": "Q3.pdf" },
                  "steps": [ { "state": "idle", "says": "Dana opens the report." }, { "state": "done", "says": "The file is saved.", "topics": ["d-formats"] } ] } ],
  "understood": [ { "id": "u1", "short": "Export from the report page", "text": "A person can save a report as a file from the page." } ],
  "requirements": [ { "id": "r-menu", "kind": "functional", "text": "The page has an Export button.", "how": "proof", "steps": [], "states": ["idle"] } ],
  "work": [ { "id": "w-writer", "title": "Export writer", "owns": ["src/export/writer.py"], "interface": "def export(report, format) -> Path" } ]
}
```

These top-level keys are required: `id`, `title`, `brand`, `states`, `transitions`, `main`, `phases`, `decisions`,
`examples`, `understood`, `requirements`, and `work`. Optional keys: `review_title` (the tab title; default
`<brand> plan review`), `before` (the id of the region that the first column shows; default `setup`), `surface_labels`
(a map from a surface id to the word on the page), and `system` and `data` (facts for the agent; the page does not
show them).

## The chart

The chart is the user flow. `main` is the main path, left to right. Each entry is a state id, and `via` is the words on
the arrow into it. A main-path decision is a diamond. Side states hang under the main-path state they belong to. A
phase groups main-path states under one label; a phase with an empty `main` holds the region named by `before`.

## State

| Field | Meaning |
|---|---|
| `id`, `label` | A stable id, and the person's name for the state |
| `kind` | `atomic`, `compound` (has children), `history`, or `decision` |
| `from` | For `decision`: the state after which the diamond comes |
| `parent` | The compound state that holds it |
| `shape` | `process` for a system step (a box with double bars), or `end` for the last screen (an End pill follows it) |
| `status` | `exists`, `proposed`, or `new` |
| `sees` | One or two sentences: what the person sees |
| `surfaces` | Where it shows: `desktop`, `menubar`, `alert`, `settings`, `system`, or any word that `surface_labels` names |
| `anchor` | The main-path state whose column holds a side state |
| `view_of` | The state only shows another state on a second surface |
| `edge` | A failure or a rare case; the page folds it into "+N edge cases" until the person opens it |
| `notes`, `evidence` | Facts for engineers, and the `file:line` that proves `exists` |

## Transition

| Field | Meaning |
|---|---|
| `from`, `to` | State ids |
| `event` | The person's words or the signal |
| `by` | `user`, `system`, or `time` |
| `via`, `branch` | The id of a decision state, and the label of this exit. Every branch of a decision shows as a labeled exit |
| `trigger` | `true` for a way in: a start that is not the main path (it shows as a pill) |
| `global` | `true` for an interrupt that works at any time (it shows in the ANY TIME band) |
| `guard` | A condition in words |
| `status` | `exists`, `proposed`, or `new` |

## Decision

| Field | Meaning |
|---|---|
| `id`, `question` | One question |
| `options`, `pick` | Two or more options, and the recommended one (its text or its index) |
| `lead` | `true` for a call that the person must answer: privacy, consent, a new kind of stored data, cost, product direction, or a choice that is hard to undo |
| `why`, `ctx` | One line of why the pick is recommended, and the situation in two sentences |
| `state_ids` | The states that the decision changes |
| `answered` | Words that say when and how the person decided it already |

A decision whose id starts with `d-eng-` is an engineering choice. It shows in the Code tab, not the Product tab.

## Example

A plan needs at least one example: a named person with real data who goes through the flow. Use one example. Add a
second one only for a second main path.

| Field | Meaning |
|---|---|
| `id`, `title`, `who`, `setup` | A stable id, a title, who the person is, and the day and place |
| `why` | What the example proves |
| `data` | Values that the mock screens show (`Screens.html(stateId, data)`) |
| `steps` | `{state, says, data, topics}` in order. `state` is a state id. `says` is one sentence. `data` adds to or changes the example's data. `topics` are ids of decisions or requirements that the step brings in |

## understood, requirements, work

- `understood`: `{id, short, text}`. The lines that the person reads first, and can mark as wrong.
- `requirements`: `{id, kind, text, how, steps, states}`. `kind` is `functional` or `nonfunctional`. `how` is `proof` (a
  hidden copy of the app runs it), `test` (a unit or load test), or `you` (the person looks). `steps` are the proof
  steps that cover it. `states` are the states it is about.
- `work`: `{id, title, owns, interface, ...}`. One work package is one pull request. `owns` lists files, `interface`
  is the signature, and the optional fields are `size`, `depends` (ids of other packages), `notes`, `tests`, and `states`.

## Answers

The person's answers are documents with the key `<kind>:<id>`. `kind` is `understood`, `example`, `decision`, `work`,
`requirement`, or `state`. Each takes `note` (text, up to 4000 characters). A `decision` also takes `choice` (an option
index, or `null` for the recommended one). The key `review` takes `note` and `approved` (`true` or `false`, for a
page outside the inbox).

## screens.js and decisions.js

`screens.js` defines `Screens.html(stateId, data)`, a mock screen for each state, made with the `Kit` helpers.
`decisions.js` defines `DecisionInfo.of(decisionId)`, which can add `ctx` and `opts`: for each option, `sees`, `cost`,
and a picture (`shot`). Without these files, the states show an empty screen, and the options show their text only.
