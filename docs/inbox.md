# Review inbox

One local queue for the review pages of all your agents, and the way your decision gets back to the agent that made
the proof.

## How it works

1. The agent queues its page: `proofreel inbox add <review folder> --from <name> --pr N --on-approve "<next step>"`.
   It prints the item id. The first `add` starts the inbox server.
2. The agent runs `proofreel inbox wait <id>`. In Claude Code, run it as a background command: when it exits, it wakes
   the session. Other agents run it in the foreground, or run `proofreel inbox check --here` later.
3. You open http://127.0.0.1:8790, read the page, and press Approve (A), Approve + next (Shift A), Needs work (W), or
   Reject. To point at one part of the page, leave [comments](#comments-on-the-page) first.
4. `wait` prints your decision and exits. The inbox then shows "Picked up by <name>".

The agent reads one of these texts:

| You press | The agent reads |
|---|---|
| Approve | `Approved: <title>. Then: <on-approve text, or "merge by your repo's rules">.` |
| Approve + next | `Approved: <title>. Next mission: <your text>` |
| Needs work | `Needs work: <your notes>` |
| Reject | `Rejected: <your reason>. Close the branch.` |

A plan folder (one with `machine.json`) is a plan item: the person answers its decisions on the page, and
the agent reads them with the decision. See [Plans](plans.md).

## Runs of one flow

An agent that runs the same proof again after each fix gives it a flow key: `proofreel inbox add <folder> --flow
sign-up`. Then the inbox holds one item for each flow, and the page says what changed since the run before.

- The new item replaces the waiting item with the same flow key in the same repo and branch. Another branch is
  another agent's work, so its items stay. The old item leaves the queue and
  gets `superseded_by: <new id>`; its page copy stays, and goes like a page with a read decision (see
  [Cleanup](#cleanup)). The new item gets `previous: <old id>`.
- An item of the flow that has a decision stays as it is. The new item still links it as `previous`, so you see what
  changed since the run you decided on.
- `inbox wait` on a replaced item exits at once with code 3, and prints the id of the newest run of the flow and the
  `wait` command for it. A decision on a replaced item is refused.
- `inbox list` hides replaced items; `inbox list --all` shows them as `superseded by <id>`.
- `inbox supersede <old id> --by <new id>` does the same by hand, for items queued without a flow key. The new item
  takes the old item's flow key when it has none.

The page of an item with a previous run starts with **What changed**: the steps added and removed, the steps whose
verdict (Pass, Fail, Not checked), caption, facts, or picture changed, and a count such as `3 changed, 41 same`. Each
changed step links to its place in the page. The steps that did not change are folded. `inbox add` prints the count
too. Steps are matched by key:

- A review folder gives the steps of its newest run, or of each journey of its newest suite run. A session folder
  gives the steps of its run. A step's key is its
  state and its text, so a step whose text changed shows as one removed and one added. Its facts are the texts of its
  checks and waits, and its picture is compared by the hash of the shot file.
- A page that proofreel did not make gives its steps in `steps.json` next to the page:
  `{"steps": [{"key", "caption", "ok", "facts", "picture", "anchor"}]}`. `key`, `caption`, and `ok` (true, false, or
  null for not checked) are required, and each key is used once. `facts` is any JSON value. `picture` is a hash of the
  step's picture bytes; the inbox compares it as text. `anchor` is the id of the step's element in the page.
- A page with neither says that it has no steps to compare.

## Comments on the page

Press Comment (C) and click any part of the page: a heading, a line of text, a button, a point in a screenshot, or a
moment in the video. Write what should change. Drag across words first to comment on those words. The comment gets a
numbered pin on the page, and you can leave as many as you need. Esc stops comment mode. The count next to Comment
opens the list, where you can edit or delete a comment, or click it to find it on the page.

Comments go to the agent with your decision:

- **Needs work** sends them, with or without other notes. The agent fixes them and queues the page again.
- **Approve** and **Approve + next** send them as tweaks. The agent makes them, then does the next step, with no second
  look.
- **Reject** sends them as reasons.

The agent reads each comment on its own line, under the decision:

```
Needs work: see the comments.
  Comments on /Users/me/proofs/settings/index.html (3):
  1. Image shots/step-3.png, point x 412, y 88 of 1280x800 (under "Step 3: Settings"): The Save button is cut off.
  2. Heading "Pricing" (under "Plans"; main > section:nth-of-type(2) > h2): Make it bigger.
  3. Video runs/sign-in/session.mp4, run 2 "Sign in" at 0:12.4, step 3 "Save the note", state Editor, point x 640, y 300 of 1440x900: The toast covers the field.
```

A point in a picture is in the picture file's own pixels, so the agent can open the file and look at the same spot. A
review page that an older proofreel made names the video time instead of the run, step, and state. Comment mode works
on the item's own page: a page that it shows in a frame of its own is one element, which you can comment on as a whole.

## Undo and history

A decision goes to the agent 10 seconds after you press the button. Until the agent reads it, Undo takes it back and
the item waits again. After the agent reads it, tell the agent the change yourself.

The inbox keeps a copy of each page (up to 500 MB) and every decision. Sent shows the page next to what you sent, so
a later run in the same folder does not change it. The page shows what waits, each decision that no agent has read, and
the last 50 finished items; `proofreel inbox list --all` shows them all.

## Cleanup

Thirty days after a decision that the agent has read, or after a newer run of its flow replaced the item, the inbox
deletes its copy of the page. The item stays, with its decision and comments, and says that the page was cleaned up.
An item that waits, or whose decision no agent has read, keeps its page. Sessions (the raw recordings in
`~/.proofreel/sessions`) go after 7 days; the review folders and the inbox have their own copies. A session that such
an item was queued from stays. A VM
state made from another state goes after 7 days with no start or save, unless a state was made from it or a run VM
runs from it; a state made with `vm base`, and a browser state, stay. A Tart run VM that leaked goes after 1 day (see
[VM states](vm-states.md)).

This runs at most once a day, when a recording starts or a page is queued. `proofreel clean` runs it now.
`proofreel clean --auto off` stops it, and `proofreel clean --auto on --days 14 --inbox-days 60 --state-days 14`
changes the ages.

## From your phone

1. Install Tailscale on the Mac and on the phone, and sign in to the same account.
2. On the Mac, run `tailscale serve --bg 8790`.
3. Run `proofreel inbox serve --also <mac>.<tailnet>.ts.net`, and open the `https://` link on the phone.

The list of waiting items opens first. Tap an item to read it. The decision buttons stay at the bottom of the screen.
`--also` saves the host names and starts the server in the background with them. `--also ""` closes them, and
`proofreel inbox list` shows them. A Cloudflare Tunnel with Cloudflare Access is the other safe option.

## Security

- The server listens on 127.0.0.1 only. It refuses a request with any other host name, unless you added that exact
  name with `--also`.
- A decision needs the token of this install (`~/.proofreel/inbox/token`) and an origin of the server itself, so
  another web page cannot decide for you.
- Each page runs in a sandboxed frame, and the server sends files only from that item's folder.
- For comments, the server adds a small script to the page in the frame. The script only tells the inbox what you
  clicked. It never has the token, so it cannot save a comment or send a decision: the inbox page does that after you
  press the button. A comment keeps only known fields, each one cut to a fixed length.
- Never put the inbox on a public tunnel with no login in front. The page carries its token, so anyone with the link
  can decide.

## Commands

| Command | What it does |
|---|---|
| `inbox add <page or folder> [--title T] [--from NAME] [--pr N] [--on-approve TEXT] [--flow KEY]` | Queue a page, or a plan folder. Prints the item id. `--flow`: see [Runs of one flow](#runs-of-one-flow). |
| `inbox supersede <old id> --by <new id>` | Replace a waiting item with a newer one by hand. |
| `inbox app <map folder>` | Show the app as it is now in the App tab. See [The map of the app](app-map.md). |
| `inbox wait <id> [--timeout S]` | Wait for the decision, print it, and exit (exit 2 on timeout, 3 when a newer run replaced the item). |
| `inbox check [--here]` | Print the decisions that no agent has read (`--here`: this repo and branch). |
| `inbox list [--all]` | Print the items and the open host names (`--all`: also the replaced items). |
| `inbox serve [--also HOST]...` | Run the server. With `--also`, save the host names and start it in the background. |
| `inbox stop` | Stop the server. |
