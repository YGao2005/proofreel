---
name: proofreel-build
description: "Use after a feature plan is approved (see proofreel-plan) and has a `work` list with contracts: build the packages with parallel coding subagents, integrate them in order, and prove each path with proofreel. Triggers: build the plan, fan out agents, parallel build, implement the approved plan, integrate work packages."
---

# proofreel-build

You are the orchestrator. You do not write feature code. You write the contract, brief agents, check their work, merge it, and prove it. Parallel agents drift apart when they guess. The contract and a tight brief stop the guessing.

## The shape of a run

```
you (main loop)          contract ─► wave 1 ─► merge+test ─► wave 2 ─► merge+test ─► prove
one Workflow per wave              │ pipeline(packages): build ─► review ─► fix │
```

- **You keep the judgment steps:** the contract, contract-change calls, merges, the integration tests, lead calls. They need the whole plan and the history. A script cannot make them.
- **A Workflow runs each wave** ([wave.workflow.js](wave.workflow.js); args: `common` = {plan, design, contract: [paths], contractSha, integration, offLimits: [paths], build: how to build and test here, product, trailer}, and `packages` with id, wt, branch, brief, model). A wave is every package whose `depends` are merged. The script pipelines each package through build → review → fix, with no barrier between packages. Use the Agent tool instead when the wave has one package.
- **Read each wave's result before you start the next.** Do not write one script for the whole build: a contract change in wave 1 changes the briefs of wave 2.

## What runs in parallel, and what does not

| Parallel | Serial (one at a time) |
|---|---|
| Packages with disjoint `owns`, across layers (store, service, state machine, audio, UI) | The contract package. Everything else builds on it |
| A fresh reviewer for each package, while other packages still build | Merges into the integration branch, in `depends` order |
| Test writing from the plan, while code is written (see Tests) | Heavy builds and test runs: take the build lock |
| Docs, proof scenarios, fixtures: give each its own package | Proof runs that start the app or a VM |
| Read-only research for the next wave | Decisions that change what a person sees: they go to the reviewer |

**The build lock.** Agents write code in parallel, but on a small machine only one compiles at a time. Every brief says: run each build or test command as `flock <lockfile> <command>` (macOS has no `flock`: use `lockf -k <lockfile> <command>`). A pure-logic unit test under 10 s may skip the lock.

## 1. Preconditions

Stop and say what is missing if any item is false.

- The lead approved the plan in the review inbox, and the answers the wait printed are in the machine. No `lead` decision is open for this wave's packages: a call that the approval left with no pick (`recommended, not picked`) takes the recommended option; a call that only has a note, in a Needs work verdict, waits, and the others go.
- `proofreel plan check <folder>` passes: every new state, requirement and module has one owner package, no path is in two `owns`, no dependency cycle. Split size L.
- Every table in `data`, every event a surface waits for, and every job has an owner package. The check cannot see these; in the first real run, two had none, and each cost a stopped agent and a re-run.
- Every state that is not `exists`, each of its `actions`, every outside event's producer, and every product decision's pick has an owner package. A state the machine knows but no surface draws, or an event only a debug link sends, is not built. In the first run, five ways in and two rules had no owner, and only the proof and a release build found them, after all merges. Run the same audit against the code before the proof.
- Every `exists` state still matches the code (spot check three).
- Search open PRs and issues for each `owns` path. Work that another person owns is not a package: send them the contract and the part of the plan they need.

## 2. The contract package (you build it, first)

- Types, protocols, the schema and its migration, event names, error kinds, and a fake for every boundary.
- **Tests from the machine.** Export the plan's transitions as a fixture (`from`, `event`, `to`, `guard`). The state machine's table test runs every row. The machine agent then works against a test it did not write. Each edge state's `test` id becomes a named test that is pending.
- Contract tests run against each fake now and against the real part when it merges. A fake that the real part could fail is a lie.
- Merge it to the integration branch `build/<plan-id>` before wave 1.

## 3. Brief each agent

Fill in [brief-template.md](brief-template.md). Give only what the package needs. Quote the contract; do not summarize it. Name the states and edge states with their `test` ids. State "done" as commands. Name the build lock. The worktree comes from the integration branch, never from the default branch.

## 4. The wave workflow

For each package, in one `pipeline()`:

1. **Build** (`isolation: 'worktree'`): the brief. Structured report: status, branch, head, tests, files, notes.
2. **Review** (a fresh agent, read-only): the package's diff, its brief and the contract, not the builder's report. Look for: paths outside `owns`, a changed contract file, a plan state with no code or test, a fake reachable from production, a helper that already exists. Each finding needs a file:line and a case.
3. **Fix** (same worktree, only if the review found something): fix or reject each finding with evidence.

Concurrency: 3 to 5 packages, and never more than the machine holds. A source checkout is small; build output is not. Measure free disk ÷ (build output per worktree) and the load before each wave, and lower the count to fit. Remove each worktree as soon as its branch merges: package builds are the biggest disk cost. Put at most one package that builds the whole stack in a wave. Packages that need no local build (docs, fixtures, pure logic with a fast test) do not count against it. Use a cheaper model for size S and M with clear tests. Cap turns.

## 5. Check and merge (you)

For each finished package:

1. Diff against the integration branch. Every changed path is in `owns`. No contract file changed.
2. Run its tests and the contract tests on the real code yourself. Do not trust "done".
3. Search the other branches for the same helper written twice. Keep one owner.
4. Merge in `depends` order. Run every merged crate's or package's FULL tests after each merge, not a filter: a filtered run hid a broken export test for a wave. Commit integration fixes by path, never `git add -A` (agents leave local symlinks and build files). A red integration branch blocks all merges.
5. If two branches conflict, the `owns` split was wrong. Fix the work list; do not hand-merge quietly.

### Contract change requests

An agent reports `contract-change` with the exact change and why. It never edits the contract.
- An addition that breaks nothing (an optional field, a new fake): you accept it, merge it, and re-brief the running agents.
- A change in what a person sees, a state, a guard, a decision or the data kept goes back to the reviewer. Pause only the packages it touches.
- A change that breaks merged work: stop the fan-out, fix the contract, re-run the contract tests on every merged package.

## 6. Prove

Record the example and each edge state's proof with proofreel on the integration build. Each proof step names the plan states it shows. Write them to `built.json` next to the plan (docs/plan-format.md), then `proofreel plan build <folder>`: Review mode puts each state's real picture beside its plan mock and lists every state no run reached. A state with no frame is not built.

## 7. Look and feel

A green proof says the flow works, not that it looks right. Fan out critique agents by surface (one per 20 to 30 pictures): each opens every picture and its plan mock and lists, for each state, what is off and the component that draws it, plus taste calls for the lead. Send the built plan to the inbox with the taste calls; the lead answers them there. Then one agent for each component group, not for each state: a fix to the component fixes every state it draws. Their proofs refresh `built.json`.

## 8. Clean up

Remove each worktree and package branch after its merge. Delete build output, test VMs and clones. Stop agents that still run. Leave the plan with: packages merged, contract changes, states not reached, open issues. The merge to the default branch waits for the lead.

## Rules

- The contract is the only thing the agents share. If it is not in the contract, it is not agreed.
- One owner for each path. One owner for each decision.
- When in doubt, build less in parallel and more in order.
