# AGENTS.md

Rules for coding agents. What proofreel does and how to install it: [README.md](README.md). How it works inside: [docs/how-it-works.md](docs/how-it-works.md). Who owns which job: [.claude/cleanup.md](.claude/cleanup.md#owners).

**Accuracy is the product.** A failed read must never become a pass. A check that could not look (no Chrome, a screen that did not answer, an empty read) fails or stops the run; it is never skipped or counted as ok. A journey with no checks is `shown`, never `works`, and the exit code of `proofreel suite` is not the verdict ([docs/ci.md](docs/ci.md)). A test that skips proves nothing.

## How to work

1. **Read first.** Read the doc that owns the area (README, then `docs/`). Each `src/proofreel/*.py` opens with a docstring that says what it owns.
2. **Test first.** Write the test that fails for the bug or the feature, run it and see it fail, then fix.
3. **One owner per job.** Grep by job before you add a helper, a list, or a format. Never write a second copy of a rule: change it where it lives.
4. **Fix the root cause for every caller.** Grep every caller of what you change, and delete what your change makes dead. No workaround and no "for now".
5. **One fact in one place.** A doc links to the doc that owns a fact. It does not copy it.

## Changelog

Never edit `CHANGELOG.md` in a pull request. Add `changes/<branch>.md` with one or two bullets: [changes/README.md](changes/README.md).

## Worktrees

The main checkout can be the maintainer's live editable install, so a branch switch there changes the proofreel that runs. Do not switch, rebase, or edit in it. Work in a worktree off a fresh `origin/main`: fetch first, because `origin/main` is only as new as your last fetch.

```bash
git fetch origin
git worktree add ../proofreel-wt/<branch> -b <branch> origin/main
```

## Test

Setup is in [README.md](README.md#development): do it once, in the checkout that owns the virtualenv. Never run `pip install -e` from another worktree: it points the shared install at that worktree. `python` below is that virtualenv's Python; in a worktree without a `.venv`, use its full path. Run the files your change can affect, from your worktree:

```bash
PYTHONPATH=$PWD/src python -m pytest tests/test_screen.py -q
PYTHONPATH=$PWD/src python -c "import proofreel; print(proofreel.__file__)"   # must be a path inside your worktree
```

A virtualenv made with `pip install -e` imports the checkout it was installed from. In any other worktree it would run that code, and the test would pass or fail for the wrong reason. `PYTHONPATH` puts your `src` first, and the second line proves it.

CI runs the full suite (`pytest -q`) and the JS checks ([test.yml](.github/workflows/test.yml)), so do not run all of it by hand. A test that needs Chrome skips on a machine without one and fails in CI. Tests use a temporary home (the `home` fixture in `tests/conftest.py`); never point one at the real `~/.proofreel`.

## Releases

1. Bump `__version__` in `src/proofreel/__init__.py`.
2. Run `python tools/changelog.py release X.Y.Z` and read the new section of `CHANGELOG.md`.
3. Open that as one pull request titled `X.Y.Z: ...`.
4. After it merges, publish a GitHub release tagged `vX.Y.Z`. [release.yml](.github/workflows/release.yml) publishes to PyPI when a release is published, and refuses a tag that differs from `__version__`. A published version cannot be taken back: publish only when the maintainer asks. Wait for the `test` run on the merge commit first, because the release workflow runs no tests. The command, with the notes saved from the `## X.Y.Z` section of `CHANGELOG.md` (`--target` takes a branch or the full SHA, not a short one):

   ```bash
   gh release create vX.Y.Z --target "$(git rev-parse origin/main)" --title X.Y.Z --notes-file notes.md
   ```
