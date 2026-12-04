# Change fragments

A pull request does not edit `CHANGELOG.md`: pull requests that all add the same heading at the same line conflict every time. It adds one file here, `changes/<branch name>.md`, and only a release edits `CHANGELOG.md`.

A fragment is one or two bullets in the style of `CHANGELOG.md`, in plain words, saying what a user sees:

```markdown
- **Fix:** a plan page stayed on "Laying out the states…" when a side state had no `anchor`. It now hangs under the main step it comes from.
```

- The file starts with `- `. A bullet may go on in lines that start with spaces. There is no heading and no other text.
- A pull request that changes nothing a user sees (a test, a doc, a tool) adds no fragment.
- This file is not a fragment.

`python tools/changelog.py release X.Y.Z` writes `## X.Y.Z` under `# Changelog`: first the text of a `## Unreleased` section, if there is one, then every fragment in file name order. Then it deletes the fragments. A fragment that is not a list of bullets stops it, and so does a version that is already in the changelog or nothing to release.

`python tools/changelog.py check` exits 1 while `CHANGELOG.md` has a `## Unreleased` section and fragments exist: one release holds both.
