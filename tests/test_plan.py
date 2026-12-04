import json
from pathlib import Path

import pytest

from proofreel import Problem, plan

FIXTURE = Path(__file__).parent / "fixtures" / "plan-export"


def machine():
    return json.loads((FIXTURE / "machine.json").read_text())


def broken(tmp_path, change):
    data = machine()
    change(data)
    (tmp_path / "machine.json").write_text(json.dumps(data))
    return tmp_path


def test_the_fixture_loads():
    assert plan.load(FIXTURE)["title"] == "Export a report"


def test_a_plan_with_no_example_is_a_problem(tmp_path):
    with pytest.raises(Problem, match="has no example"):
        plan.load(broken(tmp_path, lambda m: m.update(examples=[])))


def test_an_example_step_that_names_no_state_is_a_problem(tmp_path):
    with pytest.raises(Problem, match="state of example x-dana in .* is 'nowhere', and the plan has no such state"):
        plan.load(broken(tmp_path, lambda m: m["examples"][0]["steps"].append({"state": "nowhere", "says": "x"})))


def test_a_via_that_names_no_decision_is_a_problem(tmp_path):
    with pytest.raises(Problem, match="via of a transition from 'export-dialog' to 'exporting' .* 'idle', and the plan has no such decision"):
        plan.load(broken(tmp_path, lambda m: m["transitions"][4].update(via="idle")))
    with pytest.raises(Problem, match="no such decision state"):
        plan.load(broken(tmp_path, lambda m: m["transitions"][4].update(via="missing")))


def test_a_transition_a_main_step_and_a_requirement_must_name_states(tmp_path):
    with pytest.raises(Problem, match="to of a transition from 'idle' to 'nowhere'"):
        plan.load(broken(tmp_path, lambda m: m["transitions"][0].update(to="nowhere")))
    with pytest.raises(Problem, match="id of a main step .* 'nowhere'"):
        plan.load(broken(tmp_path, lambda m: m["main"].append({"id": "nowhere"})))
    with pytest.raises(Problem, match="state of requirement r-menu .* 'nowhere'"):
        plan.load(broken(tmp_path, lambda m: m["requirements"][0].update(states=["nowhere"])))


def test_a_decision_needs_two_options_and_a_pick_that_is_one_of_them(tmp_path):
    with pytest.raises(Problem, match="needs an id, a question, and two or more options"):
        plan.load(broken(tmp_path, lambda m: m["decisions"][0].update(options=["Only one"])))
    with pytest.raises(Problem, match="pick of decision d-formats"):
        plan.load(broken(tmp_path, lambda m: m["decisions"][0].update(pick="Nothing")))


def test_an_answer_takes_the_fields_of_its_kind_only():
    m = machine()
    for key in ("understood:u1", "scale:sc-job", "module:m-writer", "example:x-dana", "decision:d-button", "work:w-writer", "requirement:r-menu", "state:idle", "review"):
        assert plan.answer(m, {}, key, {"note": "  Fine.  "})[key]["note"] == "Fine."
    assert plan.answer(m, {}, "decision:d-button", {"choice": 1})["decision:d-button"]["choice"] == 1
    assert plan.answer(m, {}, "decision:d-button", {"choice": None})["decision:d-button"]["choice"] is None
    assert plan.answer(m, {}, "review", {"approved": True})["review"]["approved"] is True
    for key, patch in (("understood:u1", {"choice": 0}), ("decision:d-button", {"choice": 2}), ("decision:d-button", {"approved": True}),
                       ("review", {"approved": "yes"}), ("review", {"choice": 0}), ("state:idle", {"note": "x" * (plan.NOTE_MAX + 1)}),
                       ("work:nothing", {"note": "x"}), ("thing:idle", {"note": "x"}), ("idle", {"note": "x"}), ("decision:", {"note": "x"})):
        with pytest.raises(Problem):
            plan.answer(m, {}, key, patch)


def test_told_reports_calls_picks_and_notes_of_every_kind_in_tab_order():
    m, answers = machine(), {}
    for key, patch in (("state:idle", {"note": "S"}), ("review", {"note": "R"}), ("requirement:r-speed", {"note": "Q"}),
                       ("work:w-writer", {"note": "W"}), ("decision:d-eng-writer", {"note": "E"}), ("module:m-writer", {"note": "M"}), ("scale:sc-load", {"note": "L"}), ("decision:d-button", {"choice": 1}),
                       ("decision:d-formats", {"choice": 0}), ("example:x-dana", {"note": "X"}), ("understood:u2", {"note": "U"})):
        answers = plan.answer(m, answers, key, patch)
    assert plan.told(m, answers) == (
        'Calls: d-formats = PDF only (recommended: PDF and CSV). Changed: d-button = Download (recommended: Export). '
        'Notes: understood u2 ("PDF first, CSV with it") "U"; scale sc-load ("At 1M people and 10x the rows: a 100,000-row report writes…") "L"; example x-dana ("Dana exports the Q3 report") "X"; '
        'decision d-eng-writer ("Which code writes the PDF?") "E"; module m-writer ("Write a report to a file in a chosen format") "M"; work w-writer ("Export writer: PDF and CSV") "W"; '
        'requirement r-speed ("A report of 10,000 rows exports in under 5 seconds.") "Q"; state idle ("Report page") "S"; plan "R". Recommended picks accepted for 2 others')


def test_a_call_that_was_settled_before_the_review_is_not_open():
    m = machine()
    assert plan.status(m["decisions"][0], {}) == "open"
    m["decisions"][0]["answered"] = "by the lead on 12-02"
    assert plan.status(m["decisions"][0], {}) == "agreed"


def test_a_pick_of_the_recommended_option_is_an_answer_and_a_call_with_no_pick_says_so():
    m = machine()
    assert plan.status(m["decisions"][0], {"choice": 1}) == "agreed"
    assert plan.told(m, {}).startswith("Calls: d-formats = PDF and CSV (recommended, not picked).")
    assert plan.told(m, plan.answer(m, {}, "decision:d-formats", {"choice": 1})).startswith("Calls: d-formats = PDF and CSV.")


def test_told_shortens_a_long_text_to_60_characters():
    m = machine()
    m["requirements"][0]["text"] = "The report page has an Export button that lists PDF and CSV and nothing else at all."
    said = plan.told(m, plan.answer(m, {}, "requirement:r-menu", {"note": "N"}))
    assert 'requirement r-menu ("The report page has an Export button that lists PDF and CSV…") "N"' in said
