import json

import pytest

from proofreel import Problem, changes, inbox


def folder_of(tmp_path, name, steps, shots=None, suite=None):
    """A review folder with one run: steps are (caption, ok or None, check text), in the state Form."""
    folder = tmp_path / name
    (folder / "runs" / "r1" / "shots").mkdir(parents=True, exist_ok=True)
    events, t = [{"t": 0, "kind": "state", "text": "Form"}], 1
    for caption, ok, check in steps:
        events.append({"t": t, "kind": "step", "text": caption})
        if ok is not None:
            shot = f"shots/{t}.jpg"
            (folder / "runs" / "r1" / shot).write_bytes((shots or {}).get(caption, b"same picture"))
            events.append({"t": t + 0.5, "kind": "check", "text": check, "ok": ok, "shot": shot})
        t += 1
    run = {"version": 2, "id": "r1", "title": "Sign up", "verdict": "works", "base": "runs/r1/", "events": events,
           "states": [{"name": "Form", "t": 0, "end": t, "ok": True}], **({"suite": suite} if suite else {})}
    (folder / "runs.json").write_text(json.dumps({"version": 2, "runs": [run]}))
    (folder / "index.html").write_text("<!doctype html><title>Sign up</title>")
    return folder


def test_the_diff_names_added_removed_verdict_facts_and_picture_and_folds_the_rest(tmp_path):
    before = folder_of(tmp_path, "a", [("Open the form", True, "form shows"), ("Type the name", True, "name shows"),
                                       ("Press Save", False, "saved shows"), ("Old step", None, ""), ("Close", True, "closed")])
    after = folder_of(tmp_path, "b", [("Open the form", True, "form shows"), ("Type the name", True, "the name shows"),
                                      ("Press Save", True, "saved shows"), ("New step", None, ""), ("Close", True, "closed")],
                      shots={"Close": b"another picture"})
    diff = changes.between(changes.steps(before), changes.steps(after))
    assert diff["line"] == "1 added, 1 removed, 3 changed, 1 same"
    assert [(c["caption"], c["what"]) for c in diff["changed"]] == [
        ("Type the name", ["facts"]), ("Press Save", ["Fail → Pass"]), ("Close", ["picture"])]
    assert [s["caption"] for s in diff["added"]] == ["New step"] and [s["caption"] for s in diff["removed"]] == ["Old step"]
    assert [s["caption"] for s in diff["same"]] == ["Open the form"]
    assert diff["changed"][1]["link"] == "#run-1&t=2.8" and diff["removed"][0]["link"] is None


def test_a_page_proofreel_did_not_make_gives_its_steps_and_a_caption_change_shows(tmp_path):
    def page(name, steps):
        (tmp_path / name).mkdir()
        (tmp_path / name / "index.html").write_text("<!doctype html>")
        (tmp_path / name / changes.STEPS).write_text(json.dumps({"steps": steps}))
        return tmp_path / name
    before = page("a", [{"key": "upload/drop", "caption": "Drop a file", "ok": None, "picture": "1a2b", "anchor": "upload"}])
    after = page("b", [{"key": "upload/drop", "caption": "Drop a file on the list", "ok": False, "picture": "1a2b",
                        "facts": {"files": 1}, "anchor": "upload"}])
    diff = changes.between(changes.steps(before), changes.steps(after))
    assert diff["changed"] == [{"key": "upload/drop", "caption": "Drop a file on the list", "link": "#upload",
                                "what": ["Not checked → Fail", "caption", "facts"]}]
    assert diff["line"] == "1 changed, 0 same"
    (after / changes.STEPS).write_text(json.dumps({"steps": [{"key": "x", "ok": True}]}))
    with pytest.raises(Problem, match="needs a key, a caption, and ok"):
        changes.steps(after)


def test_a_session_folder_gives_the_steps_of_its_run(tmp_path):
    folder = folder_of(tmp_path, "session", [("Press Save", True, "saved shows")])
    run = json.loads((folder / "runs.json").read_text())["runs"][0]
    (folder / "runs.json").unlink()
    (folder / "run.json").write_text(json.dumps({**run, "base": ""}))
    (folder / "shots").mkdir()
    (folder / "shots" / "1.jpg").write_bytes(b"same picture")
    found = changes.steps(folder)
    assert list(found) == ["Form/press-save"] and found["Form/press-save"]["picture"] and found["Form/press-save"]["ok"] is True


def test_a_page_with_no_steps_compares_to_nothing(tmp_path):
    (tmp_path / "plain").mkdir()
    assert changes.steps(tmp_path / "plain") is None
    assert changes.between(None, {}) is None


def test_the_journeys_of_a_suite_are_matched_by_their_title(tmp_path):
    suite = {"id": "s1", "title": "Checkout"}
    found = changes.steps(folder_of(tmp_path, "a", [("Pay", True, "paid")], suite=suite))
    assert list(found) == ["Sign up: Form/pay"]


def test_a_new_run_of_a_flow_carries_what_changed_since_the_run_before(tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "FOLDER", tmp_path / "inbox")
    monkeypatch.setattr(inbox, "here", lambda: {"repo": "shop", "branch": "main"})
    folder = folder_of(tmp_path, "proof", [("Press Save", False, "saved shows")])
    old = inbox.add(folder, flow="sign-up")
    folder = folder_of(tmp_path, "proof", [("Press Save", True, "saved shows")])
    new = inbox.add(folder, flow="sign-up")
    assert new["changes"]["line"] == "1 changed, 0 same"
    assert new["changes"]["changed"][0]["what"] == ["Fail → Pass"] and new["previous"] == old["id"]
