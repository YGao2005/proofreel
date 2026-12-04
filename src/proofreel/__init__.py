"""Record an agent driving a screen, and turn it into a review video and page."""

import hashlib
import os
import shutil
import subprocess
import tempfile
from importlib import resources
from pathlib import Path

__version__ = "1.6.2"

HOME = Path(os.environ.get("PROOFREEL_HOME", Path.home() / ".proofreel"))


class Problem(Exception):
    """A failure that a person or agent can fix. The message says what happened and how to fix it."""


def last_line(text, fallback=""):
    """The last line of what a program printed, or the fallback when it printed nothing."""
    lines = (text or "").strip().splitlines()
    return lines[-1] if lines else fallback


def swift_tool(source, *flags):
    """A Swift file of this package, compiled once on the host. The name holds a hash of the source and the flags,
    so a change builds it again. The build goes to a temporary file first, so parallel runs never see half a binary."""
    text = resources.files(__name__).joinpath(source).read_bytes()
    digest = hashlib.sha256(text + repr(flags).encode()).hexdigest()[:12]
    binary = HOME / "bin" / f"proofreel-{Path(source).stem}-{digest}"
    if binary.exists():
        return binary
    if not shutil.which("swiftc"):
        raise Problem(f"{source} is built with swiftc, so it needs a macOS host with Xcode or the Command Line Tools.")
    binary.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=binary.parent) as temp, \
            resources.as_file(resources.files(__name__).joinpath(source)) as path:
        built = Path(temp) / binary.name
        done = subprocess.run(["swiftc", "-O", *flags, str(path), "-o", str(built)], capture_output=True, text=True)
        if done.returncode:
            said = next((line for line in done.stderr.splitlines() if "error:" in line),
                        last_line(done.stderr, f"swiftc exit {done.returncode}"))
            raise Problem(f"{source} did not compile: {said.strip()}")
        built.replace(binary)
    return binary
