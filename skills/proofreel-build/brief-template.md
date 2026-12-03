# Subagent brief template

Fill every `{{placeholder}}`. Delete nothing. If a field is empty, write "none". Send this as the whole prompt.

---

You build one package of a larger feature. Other agents build the other packages at the same time. You cannot see their work. The contract below is the only thing you share with them.

## Goal
Package `{{package_id}}`: {{one-sentence goal}}.
Plan: {{plan_id}}. Size: {{S|M|L}}.

## Where you work
- Worktree: `{{worktree_path}}`
- Branch: `{{build/<plan-id>/<package-id>}}` (from `{{build/<plan-id>}}`, which has the contract at `{{contract_sha}}`)
- Commit only on this branch. Do not push to any other branch. Do not merge.

## Interface you must provide
{{interface: quote the exact types, signatures, event names, schema from the contract. Name the files.}}

## Contract you may use (read only)
{{list of contract files and fakes this package depends on, with paths}}

## Behavior you must handle
{{states and edge states from the plan for this package, each with its `test` id and one line: what must happen}}

## Files you own (the only files you may edit)
{{owns paths}}

## Files you must not touch
- The contract files above.
- Every path not listed in "Files you own". This includes shared config, lock files and docs.
- Other packages: {{list package ids and their paths}}.
If you need a change in one of these, stop and report `contract-change` (see below).

## Done means
All of these pass, run from your worktree:
```
{{test commands, from the `tests` field}}
{{contract test command, run against your real code}}
```
Also: no changed path outside "Files you own".

## Rules
- Do not guess a missing detail. If the contract is silent, stop and report.
- Use the fakes only in your own tests. Your code must work with the real parts that match the contract.
- Do not add features, helpers or files that the brief does not name.
- Keep output short. Write long logs to a file and grep them.
- Do not run commands that kill processes you did not start.
- Limit: {{max turns}} turns. {{one heavy build at a time note}}

## Report (your last message, exactly this form)
```
STATUS: done | blocked | contract-change
BRANCH: <branch>, HEAD <sha>
TESTS: <command> -> pass/fail (last lines)
FILES: <changed files>
NOTES: <one to five lines>
```
- `blocked`: say what stops you and what you tried.
- `contract-change`: give the exact change you need and why. Do not edit the contract. Do not build on a guess while you wait.
