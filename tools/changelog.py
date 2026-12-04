"""Dev tool, not in the wheel: keep CHANGELOG.md free of merge conflicts. A pull request adds a file in changes/, and only a release edits CHANGELOG.md.

    python tools/changelog.py release X.Y.Z    # fold every fragment and the Unreleased section into "## X.Y.Z"
    python tools/changelog.py check            # exit 1 when CHANGELOG.md has an Unreleased section and changes/ has fragments

changes/README.md says what a fragment is. A fragment that is not a list of bullets stops both commands.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.compile(r"\d+\.\d+\.\d+")
UNRELEASED = "## Unreleased"


def fragments(root):
    """The bullets of each file in changes/ (not its README), in file name order, as (name, text)."""
    found = []
    for path in sorted((root / "changes").glob("*.md")):
        if path.name == "README.md":
            continue
        text = path.read_text().strip()
        if not text.startswith("- ") or re.search(r"(?m)^#", text):
            raise SystemExit(f"changes/{path.name} is not a list of bullets that starts with '- ' and has no heading: fix it, see changes/README.md.")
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
    """Write '## <version>' under '# Changelog' with the Unreleased section and every fragment, then delete the fragments."""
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
    bodies = [s.split("\n", 1)[1].strip() for s in rest if s.splitlines()[0].strip() == UNRELEASED]
    bodies = [b for b in bodies if b] + [text for _, text in pending]
    if not bodies:
        raise SystemExit("There is nothing to release: no fragment in changes/ and no text in the Unreleased section.")
    log.write_text((head.rstrip("\n") + f"\n\n## {version}\n\n" + "\n".join(bodies) + "\n\n" + "".join(kept)).rstrip("\n") + "\n")
    for path, _ in pending:
        path.unlink()
    return len(pending)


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
    count = release(root, args.version)
    print(f"{args.version}: {count} fragment(s) and the Unreleased section are in CHANGELOG.md. Check it, then commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
