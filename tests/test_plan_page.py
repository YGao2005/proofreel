import json
from pathlib import Path

from proofreel import plan

FIXTURE = Path(__file__).parent / "fixtures" / "plan-export"


def test_a_side_state_with_no_anchor_hangs_under_the_main_step_it_comes_from(tmp_path, chrome):
    machine = json.loads((FIXTURE / "machine.json").read_text())
    for s in machine["states"]:
        s.pop("anchor", None)
    (tmp_path / "machine.json").write_text(json.dumps(machine))
    (tmp_path / "plan.html").write_text(plan.page(tmp_path))
    tab = chrome.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.goto((tmp_path / "plan.html").as_uri())
    tab.wait_for_selector("#loading", state="detached")
    assert not errors
    x = lambda id: tab.eval_on_selector(f"g.st[data-id='{id}']", "g => g.getBoundingClientRect().x")
    assert abs(x("shortcut") - x("idle")) < abs(x("shortcut") - x("export-menu"))
