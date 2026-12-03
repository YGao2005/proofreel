"""Named VM states, and the run VM that starts from one.

A state is a saved VM: a clean OS, an app installed with no permissions, a user mid-onboarding. `up` clones a state
into a throwaway run VM in seconds (APFS copy on write), so each test starts from the same place. A warm state is
saved while it runs (memory too), so `up` resumes it with the apps already open. A state built by a flow records the
flow, so `build` makes it again when the app changes.

Each state names its backend, `tart` (macOS and Linux guests), `qemu` (Windows 11 ARM and Linux guests), or `chrome`
(a headless browser on the host, see chrome.py), and its guest system (`os`, see guest.py). A backend module has
exists, base, up, save, resume, stop, drop, and host_address. This module keeps the state files, the run record, and
SSH. The run record's `screen` is the address of the screen: `host::port` for VNC, `cdp://host:port` for a browser.

A run VM is headless and isolated from the host: no window, no audio device, no shared clipboard. Nothing it does
shows or plays on the host.
"""

import json
import os
import re
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from . import HOME, Problem, guest

STATES = HOME / "states"
RUN = os.environ.get("PROOFREEL_VM", "pr-run")
CURRENT = HOME / f"{RUN}.json"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}")
MACHINE = f"{RUN}.vm"
WEB = {"name": "web", "backend": "chrome", "os": "web", "user": "", "password": "", "created": "built in",
       "builtin": True}
SSH_OPTS = ["-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
            "-o", "ConnectTimeout=5", "-o", "PubkeyAuthentication=no"]


def check_name(name, what="state"):
    """A state or run name: letters, digits, - and _. A backend names the run VM MACHINE, with a dot, so a run VM
    never has the name of a state."""
    if not NAME.fullmatch(name or ""):
        raise Problem(f"{what.capitalize()} name {name!r}: use letters, digits, - and _, up to 63 characters.")
    return name


class Run(dict):
    """The run VM: the record its backend made, plus state, backend, os, user, password, conditions, and an id that
    is new at each boot. Load it once and pass it on."""

    @classmethod
    def load(cls):
        if not CURRENT.exists():
            raise Problem("No run VM. Start one: proofreel vm up <state>.")
        return cls(json.loads(CURRENT.read_text()))

    @classmethod
    def current(cls):
        """The run VM, for a command that uses it. A browser that its watchdog stopped is a problem. The command
        counts as activity (the beat file), so an idle browser is not stopped under it."""
        run = cls.load()
        if run.get("stopped"):
            raise Problem(run["stopped"])
        if run.get("beat"):
            Path(run["beat"]).touch()
        return run

    @property
    def guest(self):
        return guest.of(self)

    @property
    def target(self):
        self.guest.need_shell()
        return f"{self['user']}@{self['ip']}"

    @property
    def _socket(self):
        return Path(tempfile.gettempdir()) / f"proofreel-{self['id'][:12]}"

    def _options(self, port_flag):
        return [*SSH_OPTS, "-o", f"ControlPath={self._socket}",
                *([port_flag, str(self["port"])] if self.get("port") else [])]

    def _shared(self):
        """One SSH connection for each boot, opened once and shared by every later command."""
        if not self._socket.exists():
            subprocess.run(["ssh", *self._options("-p"), "-o", "ControlMaster=yes", "-o", "ControlPersist=600", "-fN",
                            self.target], env=askpass(self["password"]), stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)

    def argv(self, command, tty=False):
        """The ssh command line for a guest command. With tty, the guest command ends when the connection does."""
        self._shared()
        return ["ssh", *self._options("-p"), "-o", "ControlMaster=no", *(["-tt"] if tty else []), self.target, command]

    def ssh(self, command, check=True, capture=True, timeout=None):
        return subprocess.run(self.argv(command), env=askpass(self["password"]), check=check, text=True,
                              capture_output=capture, stdin=subprocess.DEVNULL, timeout=timeout)

    def _scp(self, source, target):
        self._shared()
        subprocess.run(["scp", *self._options("-P"), "-o", "ControlMaster=no", "-q", "-r", source, target],
                       env=askpass(self["password"]), check=True, stdin=subprocess.DEVNULL)

    def forward(self, guest_port):
        """(host port, ssh process): while the process runs, 127.0.0.1:<host port> reaches 127.0.0.1:<guest_port>
        in the guest. It has its own connection, so the forward ends with the process. A guest with no shell has
        its own way (see guest.py)."""
        if not self.guest.shell:
            return self.guest.forward(self, guest_port)
        port = free_port()
        process = subprocess.Popen(
            ["ssh", *SSH_OPTS, *(["-p", str(self["port"])] if self.get("port") else []), "-N",
             "-o", "ExitOnForwardFailure=yes", "-L", f"127.0.0.1:{port}:127.0.0.1:{guest_port}", self.target],
            env=askpass(self["password"]), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        return port, process

    @property
    def host_address(self):
        """(the address a host server binds, the host's address as the guest sees it, the guest's address as that
        server sees it), so a host server can serve this run VM and refuse everyone else."""
        return backend(self["backend"]).host_address(self)

    def upload(self, host, guest_path):
        self._scp(host, f"{self.target}:{guest_path}")

    def download(self, guest_path, host):
        self._scp(f"{self.target}:{guest_path}", host)

    def close(self):
        if self.guest.shell:
            subprocess.run(["ssh", *self._options("-p"), "-O", "exit", self.target], capture_output=True,
                           check=False)


def sandboxed():
    """True when this process runs in a macOS sandbox (sandbox_check with no operation)."""
    if os.uname().sysname != "Darwin":
        return False
    import ctypes
    return ctypes.CDLL("/usr/lib/libSystem.dylib").sandbox_check(os.getpid(), None, 0) == 1


def free_port(first=0, host="127.0.0.1"):
    for port in range(first, first + 100) if first else [0]:
        with socket.socket() as s:
            try:
                s.bind((host, port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise Problem(f"No free port on {host}.")


def alive(pid):
    """True while the process runs. A child that ended and was not waited for counts as ended."""
    try:
        if os.waitpid(pid, os.WNOHANG)[0]:
            return False
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def backend(name):
    from . import chrome, qemu, tart
    return {"tart": tart, "qemu": qemu, "chrome": chrome}[name]


def state_info(name):
    path = STATES / f"{name}.json"
    if not path.exists() and name == WEB["name"]:
        return dict(WEB)
    if not path.exists():
        raise Problem(f"No state {name!r}. See: proofreel vm states.")
    info = json.loads(path.read_text())
    if missing := [key for key in ("backend", "os") if key not in info]:
        raise Problem(f"State {name} does not say its {' or '.join(missing)}. Add them to {path}, for example "
                 f'"backend": "tart", "os": "macos".')
    return info


def write_state(name, **info):
    STATES.mkdir(parents=True, exist_ok=True)
    (STATES / f"{name}.json").write_text(json.dumps({"name": name, "created": time.strftime("%Y-%m-%d %H:%M"), **info},
                                                   indent=2))


def wait(test, seconds, error):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if result := test():
                return result
        except subprocess.TimeoutExpired:
            pass
        time.sleep(2)
    raise Problem(error)


def askpass(password):
    """The environment that gives ssh the guest password. The password stays in this environment, never on disk, so
    run VMs with different passwords can work at the same time."""
    script = HOME / "askpass.sh"
    if not script.exists():
        HOME.mkdir(parents=True, exist_ok=True)
        script.write_text('#!/bin/sh\nprintf "%s\\n" "$PROOFREEL_GUEST_PASSWORD"\n')
        script.chmod(0o700)
    return {**os.environ, "SSH_ASKPASS": str(script), "SSH_ASKPASS_REQUIRE": "force", "DISPLAY": ":0",
            "PROOFREEL_GUEST_PASSWORD": password}


def start(info, name, fields, desktop=True):
    """Record the run VM that a backend booted, then wait for SSH, and for the desktop if the guest has one. A guest
    with no shell (a browser) is ready when the backend returns."""
    run = Run({**fields, "id": uuid.uuid4().hex, "state": name, "backend": info["backend"], "os": info["os"],
               "user": info["user"], "password": info["password"], "conditions": info.get("conditions", [])})
    CURRENT.write_text(json.dumps(run))
    if not run.guest.shell:
        return run
    wait(lambda: run.ssh("exit 0", check=False, timeout=10).returncode == 0, 240, "SSH in the VM did not start.")
    if desktop and run.guest.desktop:
        wait(lambda: run.ssh(run.guest.desktop, check=False, timeout=10).returncode == 0, 180,
             f"The {run['os']} desktop did not start in the VM.")
    return run


def base(name, image, kind, system, user, password):
    """Make a state from an image: for tart an OCI image or a local VM, for qemu a disk file."""
    check_name(name)
    if backend(kind).exists(name):
        raise Problem(f"State {name!r} exists. Drop it first: proofreel vm drop {name}.")
    guest.of({"os": system})
    backend(kind).base(name, image)
    write_state(name, parent=str(image), backend=kind, os=system, user=user, password=password, warm=False)
    print(f"State {name} made from {image}.")


def up(name, display=None, memory=None, cpu=None, warmable=False):
    """Start a run VM from a state."""
    check_name(RUN, "run")
    info = state_info(name)
    used(name)
    down()
    HOME.mkdir(parents=True, exist_ok=True)
    run = start(info, name, backend(info["backend"]).up(name, info, display, memory, cpu, warmable))
    where = f", ip {run['ip']}{':' + str(run['port']) if run.get('port') else ''}" if run.get("ip") else ""
    print(f"{RUN} is up from {name}{' (warm)' if info.get('warm') else ''}: screen {run['screen']}{where}.")
    from . import conditions
    for record in info.get("conditions", []):
        conditions.check(run, record)
    return run


def save(name, warm=False, note="", flow=None, values=None, conditions=None):
    """Save the run VM as a state, then keep it running. Warm keeps memory: apps stay open. The state keeps the
    conditions of the state the run VM came from, and the ones given."""
    check_name(name)
    if name == WEB["name"]:
        raise Problem(f"{name} is the built-in browser state. Save under another name.")
    from . import plugins, recording
    if recording.current():
        raise Problem("A session is recording. Stop it first: proofreel stop.")
    run = Run.current()
    if warm and run["backend"] == "tart" and sandboxed():
        raise Problem("A warm save inside a sandbox makes a memory file that Tart cannot restore later (\"permission "
                      "denied\"). Run vm save --warm outside the sandbox.")
    for line in plugins.failed(plugins.undo(run)):
        print(line)
    kind = run["backend"]
    parent = state_info(name).get("parent") if run["state"] == name else run["state"]
    kept = {c["name"]: c for c in [*run["conditions"], *(conditions or [])]}
    if not warm:
        run.guest.before_save(run)
    machine = backend(kind).save(name, run, warm)
    write_state(name, parent=parent, backend=kind, os=run["os"], user=run["user"], password=run["password"], warm=warm,
                note=note, flow=flow, values=values or {}, conditions=list(kept.values()),
                **({"machine": machine} if machine else {}))
    try:
        start(state_info(name), name, backend(kind).resume(name, run, warm))
    except Problem as error:
        if not warm:
            raise
        drop(name)
        raise Problem(f"The warm state {name} did not restore, so it was deleted: {error}") from None
    print(f"Saved state {name}{' (warm)' if warm else ''}. The VM {RUN} still runs from it; proofreel vm down stops it.")


def down():
    """Stop the run VM. A recording on it stops first, with the reason, so its video and page are kept."""
    from . import recording
    if recording.unstopped():
        recording.stop(error="The run VM was stopped (vm down) during the recording.")
    if CURRENT.exists():
        run = Run.load()
        if run.get("state"):
            used(run["state"])
        run.close()
        if run.get("pid"):
            subprocess.run(["kill", str(run["pid"])], capture_output=True)
    CURRENT.unlink(missing_ok=True)
    for kind in ("tart", "qemu", "chrome"):
        backend(kind).stop()


def drop(name):
    """Delete a state. A state with no file (a build that stopped half way) is deleted from every backend."""
    path = STATES / f"{name}.json"
    for kind in [state_info(name)["backend"]] if path.exists() else ["tart", "qemu"]:
        backend(kind).drop(name)
    path.unlink(missing_ok=True)


def used(name):
    """Count a start, and the stop of a run VM, as a use of its state: the cleanup drops a child state that nobody used
    for a week, and a run VM can stay up longer than that. The file time of the state is its last use. The built-in
    browser state has no file, and none is made for it."""
    try:
        os.utime(STATES / f"{name}.json")
    except OSError:
        pass


def records():
    """The run records of every run name: agents run VMs side by side, each with its record <run>.json in the
    proofreel home. It names the run VM (`vm`) and its state (`state`)."""
    for path in HOME.glob("*.json"):
        try:
            run = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(run, dict):
            yield run


def in_use():
    """The states that a run VM runs from, of any run name."""
    return {run["state"] for run in records() if isinstance(run.get("state"), str)}


def run_vms():
    """The names of the run VMs that a run record names, running or not."""
    return {run["vm"] for run in records() if isinstance(run.get("vm"), str)}


def idle(days, since=0):
    """The child states that nobody used for `days` (at least 1), counted from no earlier than `since` (when the
    cleanup began to see starts): the states the cleanup drops. These stay: a root (made with `vm base`, since making
    it again is slow or needs the image), a state that another state was made from, a state that a run VM runs from,
    and a browser state (a small profile, whose sign-ins may need a person). So a chain that nobody uses goes from its
    end, one state each time the cleanup runs."""
    cutoff = time.time() - max(days, 1) * 86400
    if since >= cutoff or not STATES.exists():
        return []
    infos = {}
    for path in STATES.glob("*.json"):
        try:
            infos[path.stem] = (json.loads(path.read_text()), path.stat().st_mtime)
        except (OSError, ValueError):
            continue
    parents = {info.get("parent") for info, _ in infos.values() if isinstance(info, dict)}
    running = in_use()
    return sorted(name for name, (info, last) in infos.items() if isinstance(info, dict) and last < cutoff
                  and info.get("parent") in infos and info.get("parent") != name and name not in parents
                  and name not in running and info.get("backend") != "chrome")


def states():
    """The states as a tree: each under the state it was made from."""
    infos = {p.stem: json.loads(p.read_text()) for p in sorted(STATES.glob("*.json"))} if STATES.exists() else {}
    if any(info.get("parent") == WEB["name"] for info in infos.values()):
        infos = {WEB["name"]: WEB, **infos}
    def loops(name):
        seen, step = set(), infos[name].get("parent")
        while step in infos and step not in seen:
            seen.add(step)
            step = infos[step].get("parent")
        return name in seen

    children = {}
    for name, info in infos.items():
        children.setdefault(info.get("parent") if info.get("parent") in infos and not loops(name) else None,
                            []).append(name)

    def show(name, depth):
        info = infos[name]
        tags = [t for t in ("warm" if info.get("warm") else "", f"flow {info['flow']}" if info.get("flow") else "",
                            ", ".join(c["name"] for c in info.get("conditions", [])),
                            info.get("os", "")) if t]
        print(f"{'  ' * depth}{name}  {info['created']}{'  [' + ', '.join(tags) + ']' if tags else ''}"
              f"{'  ' + info['note'] if info.get('note') else ''}")
        for child in children.get(name, []):
            show(child, depth + 1)

    for root in children.get(None, []):
        show(root, 0)
