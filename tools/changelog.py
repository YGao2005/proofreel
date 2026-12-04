"""Dev tool, not in the wheel: keep CHANGELOG.md free of merge conflicts. A pull request adds a file in changes/, and only a release edits CHANGELOG.md.

    python tools/changelog.py release X.Y.Z    # fold every fragment and the Unreleased section into "## X.Y.Z"
    python tools/changelog.py check            # exit 1 when CHANGELOG.md has an Unreleased section and changes/ has fragments

changes/README.md says what a fragment is. A fragment that is not a list of bullets, and a file in changes/ that is not a fragment, stop both commands.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.compile(r"\d+\.\d+\.\d+")
UNRELEASED = "## Unreleased"


def stray_line(text):
    """The first line of a fragment that changes/README.md does not allow, or None.

    A bullet starts with '- ', the lines that go on start with a space, and a blank line is only between bullets.
    """
    in_bullet = False
    for line in text.splitlines():
        if not line.strip():
            in_bullet = False
        elif line.startswith("- ") or (line.startswith(" ") and in_bullet):
            in_bullet = True
        else:
            return line
    return None


def fragments(root):
    """The bullets of each file in changes/ (not its README), in file name order, as (path, text).

    Every entry that is not a flat '.md' file stops the run: a fragment that is left out is a release note that is lost. A hidden file (.DS_Store) is not an entry: a branch name cannot start with '.'.
    """
    found = []
    for path in sorted((root / "changes").glob("*")):
        if path.name == "README.md" or path.name.startswith("."):
            continue
        if path.suffix != ".md" or not path.is_file():
            raise SystemExit(f"changes/{path.name} is not a fragment: a fragment is a file directly in changes/ whose name ends in '.md' (a '/' in a branch name becomes '-'). Move it or delete it, see changes/README.md.")
        text = path.read_text().strip()
        if not text:
            raise SystemExit(f"changes/{path.name} is empty: add a bullet or delete the file, see changes/README.md.")
        stray = stray_line(text)
        if stray is not None:
            raise SystemExit(f"changes/{path.name} has a line that is not a bullet ('- ') or a continuation that starts with a space: {stray!r}. Fix it, see changes/README.md.")
        found.append((path, text))
    return found


def sections(text):
    """CHANGELOG.md as its head (up to the first '## ') and its sections, each starting with its '## ' line."""
    head, *rest = re.split(r"(?m)^(?=## )", text)
    return head, rest


def check(root):
    """The problem with the changes, or None."""
    _, rest = sections((root / "CHANGELOG.md").read_text())
    pending = fragments(root)
    if pending and any(s.splitlines()[0].strip() == UNRELEASED for s in rest):
        return (f"CHANGELOG.md has a '{UNRELEASED}' section and changes/ has {len(pending)} fragment(s): "
                "tools/changelog.py release X.Y.Z folds both into one release.")
    return None


def release(root, version):
    """Write '## <version>' under '# Changelog' with the Unreleased section and every fragment, then delete the fragments.

    Return what went in, in words, for the message.
    """
    if not VERSION.fullmatch(version):
        raise SystemExit(f"The version is {version!r}: it must be X.Y.Z, for example 1.7.0.")
    log = root / "CHANGELOG.md"
    head, rest = sections(log.read_text())
    if not re.search(r"(?m)^# Changelog\s*$", head):
        raise SystemExit("CHANGELOG.md has no '# Changelog' title.")
    if any(s.splitlines()[0].strip() == f"## {version}" for s in rest):
        raise SystemExit(f"{version} is already in CHANGELOG.md.")
    pending = fragments(root)
    kept = [s for s in rest if s.splitlines()[0].strip() != UNRELEASED]
    unreleased = [s.partition("\n")[2].strip() for s in rest if s.splitlines()[0].strip() == UNRELEASED]
    unreleased = [b for b in unreleased if b]
    bodies = unreleased + [text for _, text in pending]
    if not bodies:
        raise SystemExit("There is nothing to release: no fragment in changes/ and no text in the Unreleased section.")
    log.write_text((head.rstrip("\n") + f"\n\n## {version}\n\n" + "\n".join(bodies) + "\n\n" + "".join(kept)).rstrip("\n") + "\n")
    for path, _ in pending:
        path.unlink()
    went_in = [f"{len(pending)} fragment(s)"] if pending else []
    if unreleased:
        went_in.append("the Unreleased section")
    return " and ".join(went_in)


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = ap.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="exit 1 when CHANGELOG.md has an Unreleased section and changes/ has fragments")
    commands.add_parser("release", help="fold every fragment and the Unreleased section into a new release").add_argument("version")
    args = ap.parse_args(argv)
    if args.command == "check":
        problem = check(root)
        if problem:
            print(problem, file=sys.stderr)
        return 1 if problem else 0
    print(f"{args.version}: {release(root, args.version)} folded into CHANGELOG.md. Check it, then commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
