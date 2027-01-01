# The map of the app as it is now

The **App** tab of the [inbox](inbox.md) shows your app as it is now: every recorded screen on one open canvas, grouped
by flow. Click a screen to open it large. Its buttons work: each one opens the screen that the app opened when the
recorder pressed it. The pictures are the real app, with no backend behind them.

- **Find** dims every screen whose title and buttons do not hold your words.
- **Show buttons** outlines what you can press. A dashed outline is a button that opens no recorded screen. Press it,
  and the page says why.
- **Not shown** lists the parts of the app that the map does not hold.
- A **proposal** is a design that is not in the app. It has its own dashed band, never a place in a flow, and opens
  next to the screen it would change.

## Keep it true

A recorder in the app's own repo writes a map folder. `proofreel inbox app <map folder>` shows it, in place of the map
with the same `id`. Run both after each build of the main branch.

The bar says how old the map is:

| The bar says | Meaning |
|---|---|
| Up to date | No commit on `branch` changed a `watch` path after `commit` |
| 3 changes to the app since | That many commits did. Record it again |
| Can't tell if this is current | git could not say: no `repo` or `branch`, or an unknown commit |

It reads `branch` in the local `repo` and does not fetch. A screen that is new or changed since the map before it has a
label on the canvas.

## map.json

A map folder holds `map.json` and the files it names. `inbox app` refuses a map with a missing picture, a link to a
screen that is not there, or a button that opens nothing and does not say why.

```jsonc
{
  "id": "nomi", "title": "Nomi", "commit": "ce25372ef", "recorded": 1798761600,
  "repo": "/Users/me/nomi", "branch": "origin/main", "watch": ["apps/macos"],
  "flows": [ { "id": "learn", "title": "Learn", "about": "Goals and today's plan", "start": "learn-today" } ],
  "screens": [
    { "id": "learn-today", "title": "Today", "flow": "learn", "image": "learn-today.png", "w": 1100, "h": 720,
      "buttons": [ { "label": "Week", "at": [820, 60, 70, 28], "to": "learn-week" },
                   { "label": "Start, 12 min", "at": [490, 420, 110, 40], "why": "Not pressed: it starts a paid lesson" } ] },
    { "id": "learn-week", "title": "Week", "flow": "learn", "image": "learn-week.png", "w": 1100, "h": 720, "from": "learn-today", "press": "Week" } ],
  "missing": [ { "title": "The iPhone app", "why": "no recorder yet" } ],
  "proposals": [ { "id": "goal-in-space", "title": "A goal in a space", "about": "One sentence.", "screens": ["learn-today"], "page": "goal.html?step=2" } ]
}
```

| Field | Meaning |
|---|---|
| `recorded` | The time in seconds since 1970 |
| `repo`, `branch`, `watch` | Where to look for later changes: a local clone, a ref in it, and the paths that the app is built from |
| `flows[].start` | The screen on the left of the flow |
| `screens[].w`, `h` | The size of the screen in the units of `at`, whatever the size of the picture |
| `screens[].from`, `press` | The screen it was first reached from, and the words on the arrow |
| `screens[].look` | Optional: a hash of how the screen looks, for a picture whose bytes differ on each run |
| `buttons[].at` | Left, top, width, height |
| `buttons[].to` or `why` | The screen it opens, or why it opens none |
| `proposals[].page` | A page in the folder, which runs in a sandboxed frame |
