import json
import os
import stat
import subprocess

import pytest

from proofreel import Problem, cli, conditions, crash, flow, plugins, vm


def write_condition(folder, folder_name="fake-thing", **fields):
    path = folder / folder_name
    path.mkdir()
    manifest = {"name": folder_name, "version": 1, "os": ["macos"], "fakes": "a thing", "applies": "a script", "checks": "a probe",
                "fidelity": "no radio", **fields}
    lines = [f"{k} = {json.dumps(v)}" for k, v in manifest.items() if k != "values"]
    if "values" in fields:
        lines += ["[values]", *(f"{k} = {json.dumps(v)}" for k, v in fields["values"].items())]
    (path / "condition.toml").write_text("\n".join(lines) + "\n")
    for script in ("apply.sh", "check.sh"):
        (path / script).write_text("#!/bin/sh\n")
    return path


def test_every_shipped_condition_has_a_full_manifest():
    names = plugins.known("condition")
    assert {"bluetooth-headset-call-mode", "no-microphone", "offline", "run-from-dmg", "quarantined-download"} <= set(names)
    for name in names:
        info = plugins.manifest("condition", plugins.find("condition", name))
        assert all(info[field] for field in plugins.COMMON + plugins.KINDS["condition"]["fields"])


def test_a_manifest_needs_every_field_its_folder_name_and_each_script(tmp_path):
    with pytest.raises(ValueError, match="fidelity"):
        plugins.manifest("condition", write_condition(tmp_path, "a", fidelity=""))
    with pytest.raises(ValueError, match="must match"):
        plugins.manifest("condition", write_condition(tmp_path, "b", name="other"))
    path = write_condition(tmp_path, "c")
    (path / "check.sh").unlink()
    with pytest.raises(ValueError, match="check.sh"):
        plugins.manifest("condition", path)
    with pytest.raises(ValueError, match="apply.ps1, check.ps1"):
        plugins.manifest("condition", write_condition(tmp_path, "d", os=["macos", "windows"]))
    with pytest.raises(ValueError, match="unknown systems"):
        plugins.manifest("condition", write_condition(tmp_path, "e", os=["beos"]))


def test_a_condition_refuses_a_run_vm_of_another_system():
    with pytest.raises(Problem, match="works on macos, web, and the VM is linux"):
        conditions.record("offline", {}, "linux", recording=False)


def test_values_take_the_default_and_a_value_with_no_default_is_required(tmp_path):
    info = plugins.manifest("condition", write_condition(tmp_path, values={"RATE": "24000", "DMG": ""}))
    assert plugins.resolve(info, {"DMG": "/x.dmg", "OTHER": "1"}) == {"RATE": "24000", "DMG": "/x.dmg"}
    with pytest.raises(Problem, match="DMG"):
        plugins.resolve(info, {})


def test_a_flow_names_its_conditions_and_a_state_must_have_them(tmp_path):
    path = tmp_path / "f.flow"
    path.write_text("# a flow\ncondition offline\nstart x --title 'condition offline'\ncondition no-microphone # why\n")
    assert flow.load(path, {}, parse=lambda words: None).conditions == ["offline", "no-microphone"]
    state = [{"name": "offline", "version": 1}]
    assert conditions.missing(["offline", "no-microphone"], state) == ["no-microphone"]


def test_run_refuses_a_state_without_the_flow_condition(home, tmp_path, monkeypatch):
    (tmp_path / "run.json").write_text(json.dumps({"state": "plain", "conditions": [{"name": "offline", "version": 1}]}))
    ran = []
    monkeypatch.setattr(cli, "command", lambda words: ran.append(words))
    path = tmp_path / "f.flow"
    path.write_text("condition bluetooth-headset-call-mode\nnote hello\n")
    with pytest.raises(Problem, match="needs condition bluetooth-headset-call-mode.*has offline"):
        cli.run_flow(path, {})
    assert ran == []
    path.write_text("condition offline\nnote hello\n")
    cli.run_flow(path, {})
    assert ran == [["note", "hello"]]


IPS_HEADER = {"app_name": "Sample", "timestamp": "2026-11-19 09:02:36.00 +0000", "bundleID": "dev.example.sample",
              "bug_type": "309", "name": "Sample"}
IPS_BODY = {
    "procName": "Sample", "captureTime": "2026-11-19 09:02:35.7347 +0000",
    "exception": {"type": "EXC_CRASH", "signal": "SIGABRT"}, "asi": {"libsystem_c.dylib": ["abort() called"]},
    "faultingThread": 1,
    "usedImages": [{"name": "libsystem_kernel.dylib"}, {"name": "Sample"}, {"name": "AVFAudio"}],
    "threads": [{"frames": [{"imageIndex": 1, "imageOffset": 4096}]},
                {"triggered": True, "frames": [{"imageIndex": 0, "symbol": "__pthread_kill", "symbolLocation": 8},
                                               {"imageIndex": 1, "imageOffset": 65536}]}],
    "lastExceptionBacktrace": [{"imageIndex": 2, "symbol": "AVAudioEngineImpl::InstallTapOnNode", "symbolLocation": 1556},
                               {"imageIndex": 1, "symbol": "Recorder.start()", "symbolLocation": 624}],
}


def ips(header=IPS_HEADER, body=IPS_BODY):
    return json.dumps(header) + "\n" + json.dumps(body, indent=2)


def test_a_crash_report_gives_the_process_exception_and_top_frames():
    report = crash.parse("Sample-2026-11-19-090240.ips", ips())
    assert (report["kind"], report["process"], report["bundle"]) == ("crash", "Sample", "dev.example.sample")
    assert report["time"] == pytest.approx(1795078955.7347)
    lines = report["summary"].splitlines()
    assert lines[:3] == ["Sample: EXC_CRASH (SIGABRT)", "abort() called", "Thread 1 crashed:"]
    assert "  0 libsystem_kernel.dylib  __pthread_kill + 8" in lines
    assert "  1 Sample  0x10000" in lines
    assert "  0 AVFAudio  AVAudioEngineImpl::InstallTapOnNode + 1556" in lines


def test_a_simulated_crash_and_other_report_types_are_not_crashes():
    assert crash.parse("x.ips", ips({**IPS_HEADER, "is_simulated": 1}))["kind"] == "report"
    assert crash.parse("x.ips", ips({**IPS_HEADER, "bug_type": "298"}, {"memoryStatus": {}}))["kind"] == "report"


def test_a_hang_report_gives_the_process_and_duration():
    text = "Date/Time:        2026-11-19 09:02:35.734 +0000\nDuration:         5.12s\nProcess:          Sample [812]\n"
    report = crash.parse("Sample_2026-11-19-090240.hang", text)
    assert (report["kind"], report["process"], report["summary"]) == ("hang", "Sample", "Sample hang, 5.12s")


def test_only_the_app_under_test_fails_the_run_and_a_clean_run_says_so():
    app_crash = crash.parse("a.ips", ips())
    other = {**app_crash, "process": "helperd", "bundle": "com.example.helperd"}
    start, end = 1795078900.0, 1795079000.0
    events = crash.events([app_crash, other], "Sample", start, end)
    assert [(e["kind"], e.get("ok")) for e in events] == [("check", False), ("note", None)]
    assert events[0]["text"] == "Sample did not crash" and events[0]["t"] == pytest.approx(1795078955.7347)
    assert crash.events([other], "Sample", start, end)[-1] == {
        "t": end, "kind": "check", "text": "Sample did not crash or hang", "ok": True,
        "detail": "1 other report(s) in the guest"}
    assert [e["ok"] for e in crash.events([other], None, start, end)] == [False]


def host_step(tmp_path, **values):
    folder = tmp_path / "out"
    folder.mkdir(exist_ok=True)
    source = plugins.find("condition", "keychain-secret")
    done = subprocess.run(["sh", str(source / "host.sh")], cwd=folder, capture_output=True, text=True,
                          env={**os.environ, "OUT": str(folder), "FILE": "", "KEY": "SAMPLE_KEY", **values})
    return done, folder / "secret"


def test_keychain_secret_reads_one_key_of_a_dotenv_file_and_prints_nothing(tmp_path):
    env = tmp_path / ".env"
    env.write_text('OTHER=nope\nSAMPLE_KEY="sk-abc=123"\nSAMPLE_KEY_2=other\n')
    done, secret = host_step(tmp_path, FILE=str(env))
    assert done.returncode == 0 and done.stdout == "" and done.stderr == ""
    assert secret.read_text() == "sk-abc=123\n"
    assert stat.S_IMODE(secret.stat().st_mode) == 0o600


def test_keychain_secret_reads_a_host_environment_variable(tmp_path):
    done, secret = host_step(tmp_path, SAMPLE_KEY="sk-from-env")
    assert done.returncode == 0 and secret.read_text() == "sk-from-env\n"


def test_keychain_secret_stops_when_the_host_has_no_value(tmp_path):
    env = tmp_path / ".env"
    env.write_text("OTHER=1\n")
    done, secret = host_step(tmp_path, FILE=str(env))
    assert done.returncode == 1 and "No value for SAMPLE_KEY" in done.stderr and not secret.exists()
    done, _ = host_step(tmp_path, FILE=str(tmp_path / "missing.env"))
    assert done.returncode == 1 and "No file at" in done.stderr
