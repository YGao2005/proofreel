import json
import shutil
from pathlib import Path

import pytest

from proofreel import Problem, cli, inbox, plan, plan_check

FIXTURE = Path(__file__).parent / "fixtures" / "plan-export"


def run(*argv):
    with pytest.raises(SystemExit) as done:
        cli.main(list(argv))
    return done.value.code


def folder_with(tmp_path, change):
    shutil.copytree(FIXTURE, tmp_path / "plan")
    path = tmp_path / "plan" / "machine.json"
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))
    return tmp_path / "plan"


def by_id(items, id):
    return next(x for x in items if x["id"] == id)


def unguard(m):
    for t in m["transitions"]:
        t.pop("via", None)


def unlabel(m):
    by_id(m["states"], "ready")
    m["transitions"][4].pop("branch")


def stuck(m):
    m["transitions"] = [t for t in m["transitions"] if t["from"] not in ("failed", "export")]


def skip(m):
    m["examples"][0]["steps"].pop(2)
    m["main"] = [x for x in m["main"] if x["id"] != "export-dialog"]


def four(m):
    m["examples"] = [{**m["examples"][0], "id": f"x{i}"} for i in range(4)]


def shallow(m):
    by_id(m["modules"], "m-names")["hides"] = " "


def leak(m):
    by_id(m["modules"], "m-names")["hides"] = "how each format turns rows into bytes!"


def no_twice(m):
    del by_id(m["modules"], "m-writer")["twice"]


def for_now(m):
    m["work"][0]["title"] = "Export writer, PDF for now"


def unowned(m):
    m["work"][0]["requirements"].remove("r-full")


def cycle(m):
    m["work"].append({"id": "w-b", "title": "B", "owns": ["b.py"], "depends": ["w-writer"], "states": [], "requirements": [], "modules": []})
    m["work"][0]["depends"] = ["w-b"]


def no_number(m):
    by_id(m["requirements"], "r-speed")["text"] = "A big report exports fast."


def no_retention(m):
    del by_id(m["modules"], "m-names")["stores"]["retention"]


def no_ask(m):
    m["scale"] = [s for s in m["scale"] if s["ask"] != "load"]


def no_test(m):
    del by_id(m["requirements"], "r-speed")["test"]


def double_file(m):
    m["work"].append({"id": "w-b", "title": "B", "owns": ["src/export/writer.py"], "states": [], "requirements": [], "modules": []})


def uncovered(m):
    m["work"][0]["states"] = ["idle"]


BROKEN = [
    (unguard, "flow", "two or more exits have a guard"),
    (unlabel, "flow", "every exit of a decision needs a branch label"),
    (stuck, "flow", "no way from this state reaches an end"),
    (skip, "flow", "does not follow step"),
    (four, "flow", "edge cases belong in the decision exits and Checks"),
    (shallow, "deep", "shallow: hides nothing"),
    (leak, "deep", "leak: m-writer and m-names hide the same decision"),
    (no_twice, "deep", "design it twice"),
    (for_now, "temporary", "no temporary work: for now in title"),
    (unowned, "coverage", "no work package proves this requirement"),
    (cycle, "coverage", "depends on itself through a cycle"),
    (double_file, "coverage", "is also owned by w-writer"),
    (uncovered, "coverage", "no work package builds this state"),
    (no_number, "proof", "needs a number"),
    (no_test, "proof", "needs the name or path of its test"),
    (no_retention, "scale", "growth and its retention"),
    (no_ask, "scale", "no item for this ask"),
]


def test_the_fixture_passes_every_gate():
    assert plan_check.check(FIXTURE) == []
    assert plan_check.summary([]) == "Plan check passed."


@pytest.mark.parametrize("change,gate,text", BROKEN, ids=[b[0].__name__ for b in BROKEN])
def test_a_broken_copy_fails_its_gate(tmp_path, change, gate, text):
    found = plan_check.check(folder_with(tmp_path, change))
    assert any(p["gate"] == gate and text in p["problem"] for p in found), found


def test_a_plan_with_screens_the_person_sees_needs_screens_js(tmp_path):
    folder = folder_with(tmp_path, lambda m: None)
    (folder / "screens.js").unlink()
    found = plan_check.check(folder)
    assert [p["gate"] for p in found] == ["screens"], found
    assert "have no mock screen, so the page shows them empty" in found[0]["problem"]


def test_a_plan_that_cannot_load_has_one_format_problem(tmp_path):
    found = plan_check.check(folder_with(tmp_path, lambda m: m.update(examples=[])))
    assert [p["gate"] for p in found] == ["format"] and "has no example" in found[0]["problem"]


def test_the_check_command_prints_a_line_for_each_problem_and_exits_1(tmp_path, capsys):
    assert run("plan", "check", str(FIXTURE)) == 0
    assert capsys.readouterr().out == "Plan check passed.\n"
    assert run("plan", "check", str(folder_with(tmp_path, shallow))) == 1
    assert capsys.readouterr().out == "deep: m-names: shallow: hides nothing\nPlan check: 1 problem in 1 gate.\n"


def test_the_page_embeds_the_checks_and_the_built_proof(tmp_path):
    folder = folder_with(tmp_path, shallow)
    steps = [{"key": "idle/open", "caption": "The report opens", "ok": True, "states": ["idle"]},
             {"key": "done/saved", "caption": "The file is saved", "ok": False, "states": ["done"], "img": "built/a.jpg", "note": "No name"}]
    (folder / "built.json").write_text(json.dumps({"steps": steps}))
    page = plan.page(folder)
    assert '"problem":"shallow: hides nothing"' in page and '"key":"done/saved"' in page
    assert '<script type="application/json" id="built">null' in plan.page(FIXTURE)
    (folder / "built.json").write_text('{"steps": [{"key": "x"}]}')
    with pytest.raises(Problem, match="not a built proof"):
        plan.page(folder)


def test_plan_build_writes_the_page_and_prints_the_summary(tmp_path, capsys):
    folder = folder_with(tmp_path, lambda m: None)
    assert run("plan", "build", str(folder)) == 0
    assert "Plan check passed.\nWrote " in capsys.readouterr().out
    assert "Export a report" in (folder / "plan.html").read_text()
    out = tmp_path / "other.html"
    run("plan", "build", str(folder), "--out", str(out))
    assert out.is_file()


def test_inbox_add_copies_the_built_proof_and_its_pictures(tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "FOLDER", tmp_path / "inbox")
    folder = folder_with(tmp_path, lambda m: None)
    (folder / "built").mkdir()
    (folder / "built" / "a.jpg").write_bytes(b"jpg")
    (folder / "built.json").write_text(json.dumps({"steps": [{"key": "k", "caption": "c", "ok": None, "states": ["idle"], "img": "built/a.jpg"}]}))
    item = inbox.add(folder)
    kept = Path(item["page"]).parent
    assert (kept / "built" / "a.jpg").read_bytes() == b"jpg" and (kept / "built.json").is_file()
    assert '"img":"built/a.jpg"' in Path(item["page"]).read_text()


def session(tmp_path, names):
    folder = tmp_path / "session"
    (folder / "shots").mkdir(parents=True)
    (folder / "shots" / "3.jpg").write_bytes(b"jpg")
    events = [{"t": 0, "kind": "state", "text": names[0]}, {"t": 1, "kind": "step", "text": "Open the report"},
              {"t": 2, "kind": "check", "text": "title shows", "ok": True, "shot": "shots/3.jpg"},
              {"t": 3, "kind": "state", "text": names[1]}, {"t": 4, "kind": "step", "text": "Press Export"},
              {"t": 5, "kind": "check", "text": "menu shows", "ok": False}]
    states = [{"name": names[0], "t": 0, "end": 3, "ok": True}, {"name": names[1], "t": 3, "end": 6, "ok": False}]
    (folder / "run.json").write_text(json.dumps({"events": events, "states": states}))
    return folder


def test_plan_built_writes_built_json_from_a_rendered_session(tmp_path):
    folder = folder_with(tmp_path, lambda m: None)
    assert plan.record(session(tmp_path, ["idle", "Export menu"]), folder) == 2
    steps = json.loads((folder / "built.json").read_text())["steps"]
    assert [(s["key"], s["ok"], s["states"]) for s in steps] == [("idle/open-the-report", True, ["idle"]), ("export-menu/press-export", False, ["export-menu"])]
    assert steps[0]["img"] == "built/idle-open-the-report.jpg" and (folder / steps[0]["img"]).read_bytes() == b"jpg" and "img" not in steps[1]
    assert plan.built(folder)["steps"] == steps


def test_plan_built_refuses_a_state_that_the_plan_does_not_have(tmp_path):
    with pytest.raises(Problem, match="'Nowhere', and the plan has no such state"):
        plan.record(session(tmp_path, ["idle", "Nowhere"]), folder_with(tmp_path, lambda m: None))


def test_a_compound_state_and_a_decision_need_no_package_of_their_own(tmp_path):
    def narrow(m):
        m["work"][0]["states"] = ["idle", "export-menu", "export-dialog", "exporting", "done", "shortcut", "failed"]
    assert plan_check.check(folder_with(tmp_path, narrow)) == []

    def drop(m):
        m["work"][0]["states"] = ["idle", "export-menu", "exporting", "done", "shortcut", "failed"]
    found = plan_check.check(folder_with(tmp_path / "b", drop))
    assert [(p["id"], p["gate"]) for p in found] == [("export-dialog", "coverage"), ("ready", "coverage")]


def test_before_exempts_a_region_of_settings_and_without_it_nothing_is_exempt(tmp_path):
    def settings(m):
        m["states"].append({"id": "prefs", "label": "Settings", "kind": "atomic", "status": "exists", "parent": "setup"})
        m["states"].append({"id": "setup", "label": "Setup", "kind": "compound", "status": "exists"})
    assert any(p["id"] == "prefs" and "reaches an end" in p["problem"] for p in plan_check.check(folder_with(tmp_path, settings)))

    def exempt(m):
        settings(m)
        m["before"] = "setup"
    assert plan_check.check(folder_with(tmp_path / "b", exempt)) == []


def test_inbox_add_refuses_a_plan_that_fails_the_check(tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "FOLDER", tmp_path / "inbox")
    folder = folder_with(tmp_path, shallow)
    with pytest.raises(Problem, match=r"The plan check found 1 problem; run `proofreel plan check .*plan`"):
        inbox.add(folder)
    assert inbox.items() == []
