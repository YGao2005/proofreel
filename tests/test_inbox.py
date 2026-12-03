import urllib.request
import http.client
import json
import threading
import time
from pathlib import Path

import pytest

from proofreel import Problem, chrome, cli, inbox, screen, vm


@pytest.fixture
def box(tmp_path, monkeypatch):
    """A fresh inbox folder, and a proof page to queue."""
    monkeypatch.setattr(inbox, "FOLDER", tmp_path / "inbox")
    monkeypatch.setattr(inbox, "POLL", 0.02)
    monkeypatch.setattr(inbox, "HOLD", 0)
    (tmp_path / "proof").mkdir()
    (tmp_path / "proof" / "index.html").write_text("<!doctype html><title>Proof</title><h1>The proof page</h1>")
    (tmp_path / "secret.txt").write_text("outside")
    return tmp_path


def queued(box, **fields):
    return inbox.add(box / "proof", "Spaces upload", "agent-95", 7, "merge it", **fields)


def test_an_item_survives_a_round_trip_and_its_id_is_readable(box):
    item = queued(box)
    assert item["id"].startswith("spaces-upload-") and len(item["id"]) == len("spaces-upload-") + 4
    assert inbox.load(item["id"]) == item
    assert (item["from"], item["pr"], item["on_approve"], item["source"]) == ("agent-95", 7, "merge it", str(box / "proof" / "index.html"))
    assert [i["id"] for i in inbox.items()] == [item["id"]]
    assert "waiting" in inbox.listing()[0]


def test_the_item_keeps_its_page_when_a_later_run_writes_the_same_folder(box):
    item = queued(box)
    (box / "proof" / "index.html").write_text("a later run")
    assert "The proof page" in Path(item["page"]).read_text() and Path(item["page"]).is_relative_to(inbox.FOLDER)


def test_a_decision_waits_a_moment_and_can_be_taken_back_until_the_agent_reads_it(box, monkeypatch):
    monkeypatch.setattr(inbox, "HOLD", 0.3)
    item = queued(box)
    inbox.decide(item["id"], "approve")
    assert inbox.wait(item["id"], 0.1) is None and inbox.check() == []
    assert "decision" not in inbox.undo(item["id"])
    inbox.decide(item["id"], "reject", "wrong repo")
    assert inbox.wait(item["id"]) == "Rejected: wrong repo. Close the branch."
    with pytest.raises(Problem, match="read it already"):
        inbox.undo(item["id"])


def test_a_missing_page_and_an_unknown_id_are_problems(box):
    with pytest.raises(Problem, match="not a review folder"):
        inbox.add(box / "nothing")
    with pytest.raises(Problem, match="No inbox item"):
        inbox.load("../x")


def test_wait_returns_the_decision_text_and_marks_it_picked(box):
    item = queued(box)
    threading.Timer(0.1, inbox.decide, [item["id"], "approve"]).start()
    assert inbox.wait(item["id"]) == "Approved: Spaces upload. Then: merge it."
    assert inbox.load(item["id"])["picked"]["at"]
    assert inbox.wait(item["id"], 1) == "Approved: Spaces upload. Then: merge it."


def test_the_decision_texts(box):
    texts = {}
    for verdict, said in (("approve_next", "Add import"), ("needs_work", "Fix the title"), ("reject", "")):
        texts[verdict] = inbox.decide(queued(box)["id"], verdict, said)["decision"]["text"]
    assert texts == {"approve_next": "Approved: Spaces upload. Next mission: Add import",
                     "needs_work": "Needs work: Fix the title", "reject": "Rejected: no reason given. Close the branch."}
    with pytest.raises(Problem, match="needs a text"):
        inbox.decide(queued(box)["id"], "needs_work", " ")


def test_wait_with_a_timeout_exits_2(box, capsys):
    item = queued(box)
    assert cli.command(["inbox", "wait", item["id"], "--timeout", "0.1"]) == 2
    assert "No decision" in capsys.readouterr().err


def test_check_here_takes_only_this_repo_and_branch(box, monkeypatch):
    monkeypatch.setattr(inbox, "here", lambda: {"repo": "app", "branch": "a"})
    mine, other = queued(box), queued(box)
    inbox.save({**other, "branch": "b"})
    for item in (mine, other):
        inbox.decide(item["id"], "approve")
    assert inbox.check(only_here=True) == ["Approved: Spaces upload. Then: merge it."]
    assert not inbox.load(other["id"]).get("picked")
    assert len(inbox.check()) == 1 and inbox.check() == []


@pytest.fixture
def running(box):
    httpd = inbox.server(0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def request(httpd, method, path, body=None, **headers):
    connection = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
    connection.request(method, path, body, headers)
    answer = connection.getresponse()
    data = answer.read()
    connection.close()
    return answer.status, data


def post(httpd, item, verdict="approve", **headers):
    body = json.dumps({"id": item["id"], "verdict": verdict, "text": "go"})
    return request(httpd, "POST", "/decide", body, **headers)


def test_the_server_shows_the_page_the_queue_and_the_item_files(box, running):
    item = queued(box)
    status, page = request(running, "GET", "/")
    assert status == 200 and inbox.token().encode() in page
    status, data = request(running, "GET", "/items")
    assert json.loads(data)[0]["url"] == f"/item/{item['id']}/index.html" and "page" not in json.loads(data)[0]
    assert request(running, "GET", f"/item/{item['id']}/index.html") == (200, (box / "proof" / "index.html").read_bytes())
    assert request(running, "GET", f"/item/{item['id']}/index.html", Range="bytes=0-4") == (206, b"<!doc")
    with urllib.request.urlopen(f"http://127.0.0.1:{running.server_port}/item/{item['id']}/index.html") as answer:
        assert answer.headers["Content-Security-Policy"] == "sandbox allow-scripts"


def test_files_outside_the_item_folder_and_a_foreign_host_are_refused(box, running):
    item = queued(box)
    for path in ("../secret.txt", "../../token", "..%2Fsecret.txt", "%2e%2e/secret.txt", "/etc/passwd"):
        assert request(running, "GET", f"/item/{item['id']}/{path}")[0] == 404
    assert request(running, "GET", "/item/nothing/index.html")[0] == 404
    assert request(running, "GET", "/items", Host="evil.example")[0] == 403


def test_a_decision_needs_the_token_and_the_servers_own_origin(box, running):
    item = queued(box)
    origin = f"http://127.0.0.1:{running.server_port}"
    secret = inbox.token()
    assert post(running, item, **{"Origin": origin})[0] == 403
    assert post(running, item, **{"X-Inbox-Token": "wrong", "Origin": origin})[0] == 403
    assert post(running, item, **{"X-Inbox-Token": secret, "Origin": "http://evil.example"})[0] == 403
    assert post(running, item, **{"X-Inbox-Token": secret})[0] == 403
    assert not inbox.load(item["id"]).get("decision")
    inbox.decide(item["id"], "approve")
    undo = json.dumps({"id": item["id"]})
    assert request(running, "POST", "/undo", undo, **{"X-Inbox-Token": "wrong", "Origin": origin})[0] == 403
    assert request(running, "POST", "/undo", undo, **{"X-Inbox-Token": secret, "Origin": origin})[0] == 200
    assert not inbox.load(item["id"]).get("decision")
    good = {"X-Inbox-Token": secret, "Origin": origin}
    assert post(running, item, **good)[0] == 200
    assert inbox.load(item["id"])["decision"]["verdict"] == "approve"
    assert post(running, item, **good)[0] == 409
    assert (inbox.FOLDER / "token").stat().st_mode & 0o777 == 0o600


def test_an_extra_host_is_accepted_only_when_the_person_opened_it(box):
    def served():
        httpd = inbox.server(0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd

    item, secret, name = queued(box), inbox.token(), "box.example.ts.net"
    closed = served()
    assert request(closed, "GET", "/items", Host=name)[0] == 403
    assert post(closed, item, **{"Host": name, "X-Inbox-Token": secret, "Origin": f"https://{name}"})[0] == 404
    closed.shutdown()
    assert inbox.set_hosts([name, f" {name.upper()} "]) == [name] and inbox.hosts() == [name]
    httpd = served()
    try:
        for host in (name, f"{name}:443", f"{name.upper()}:8790"):
            assert request(httpd, "GET", "/items", Host=host)[0] == 200
        for host in ("", f"x{name}", f"{name}.evil.com", f"evil.com:{name}", f"{name}:abc", f"sub.{name}"):
            assert request(httpd, "GET", "/items", Host=host)[0] == 403
        good = {"Host": name, "X-Inbox-Token": secret}
        assert post(httpd, item, **good, Origin="https://evil.example")[0] == 403
        assert post(httpd, item, **good, Origin=f"https://x{name}")[0] == 403
        assert post(httpd, item, **good, Origin=f"https://{name}.evil.com")[0] == 403
        assert post(httpd, item, **good, Origin=f"https://{name}")[0] == 200
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_extra_hosts_must_be_plain_names_and_an_empty_list_closes_them(box):
    for bad in ("https://box.example", "box.example/x", "*.example.ts.net", "box:8790", "a b"):
        with pytest.raises(Problem, match="plain host name"):
            inbox.set_hosts([bad])
    inbox.set_hosts(["box.example.ts.net"])
    assert inbox.set_hosts([""]) == [] and inbox.hosts() == []


def test_a_taken_port_is_a_problem(running):
    with pytest.raises(Problem, match="in use"):
        inbox.server(running.server_port)


@pytest.fixture
def browser(chrome_path, tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(chrome, "FOLDER", tmp_path_factory.mktemp("chrome"))
        record = chrome.up("web", dict(vm.WEB))
        try:
            yield record
        finally:
            chrome.stop()


def test_the_person_presses_needs_work_and_the_item_has_the_decision(box, running, browser):
    item = queued(box)
    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        assert screen.wait_for(web, "waiting 0m", 10)
        web.click(*screen.center(screen.matches(web.lines(), "Needs work")[0]))
        assert screen.wait_for(web, "What needs work?", 5)
        web.type("Fix the title")
        web.key("command-enter")
        deadline = time.time() + 10
        while not inbox.load(item["id"]).get("decision") and time.time() < deadline:
            time.sleep(0.1)
        assert inbox.load(item["id"])["decision"]["text"] == "Needs work: Fix the title"
        web.click(*screen.center(screen.matches(web.lines(), "Undo")[-1]))
        assert screen.wait_for(web, "waits again", 5)
    assert not inbox.load(item["id"]).get("decision")


def test_a_review_page_in_the_inbox_can_go_full_screen(box, running, browser):
    (box / "full").mkdir()
    (box / "full" / "index.html").write_text(
        '<body style="margin:0"><button style="width:100vw; height:100vh" onclick="document.body.requestFullscreen()">Full</button>')
    inbox.add(box / "full", "Full screen")
    # WHY: the page text reader cannot see into the frame, so the check reads the inbox's own document.
    shown = "document.fullscreenElement ? document.fullscreenElement.tagName : ''"
    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        assert screen.wait_for(web, "waiting 0m", 10)
        web.click(700, 450)
        deadline = time.time() + 5
        while web.call("Runtime.evaluate", expression=shown, returnByValue=True)["result"]["value"] != "IFRAME":
            assert time.time() < deadline, "The review page did not go full screen."
            time.sleep(0.1)


PLAN = Path(__file__).parent / "fixtures" / "plan-export"


def test_a_plan_folder_is_added_as_a_plan_with_its_page_built_for_the_inbox(box):
    item = inbox.add(PLAN, from_="agent-1", on_approve="build it")
    assert (item["kind"], item["title"], item["answers"], item["verdict"]) == ("plan", "Export a report", {}, None)
    kept = Path(item["page"]).parent
    assert sorted(p.name for p in kept.iterdir()) == ["decisions.js", "index.html", "machine.json", "screens.js"]
    built = Path(item["page"]).read_text()
    assert '<meta name="proofreel-store" content="inbox">' in built and '"d-formats"' in built and "/*APP*/" not in built
    assert "plan: Export a report" in inbox.listing()[0]


def test_a_plan_without_a_machine_the_page_can_draw_is_a_problem(box):
    (box / "bad").mkdir()
    (box / "bad" / "machine.json").write_text('{"id": "x", "title": "X"}')
    with pytest.raises(Problem, match="has no brand, states"):
        inbox.add(box / "bad")


def test_an_answer_saves_on_the_item_and_only_for_what_the_plan_has(box):
    item = inbox.add(PLAN)
    inbox.answer(item["id"], "decision:d-formats", {"choice": 2})
    inbox.answer(item["id"], "decision:d-formats", {"note": "  XLSX is the ask.  "})
    doc = inbox.load(item["id"])["answers"]["decision:d-formats"]
    assert (doc["choice"], doc["note"]) == (2, "XLSX is the ask.") and doc["at"] > 0
    for key, patch in (("decision:nothing", {"note": "x"}), ("state:nothing", {"note": "x"}), ("d-formats", {"note": "x"}),
                       ("decision:d-formats", {"choice": 3}), ("decision:d-formats", {"choice": True}),
                       ("state:done", {"choice": 0}), ("review", {"verdict": "approve"})):
        with pytest.raises(Problem):
            inbox.answer(item["id"], key, patch)
    inbox.decide(item["id"], "reject")
    with pytest.raises(Problem, match="Undo it"):
        inbox.answer(item["id"], "state:done", {"note": "late"})
    with pytest.raises(Problem, match="not a plan"):
        inbox.answer(queued(box)["id"], "review", {"note": "x"})


def test_approve_needs_every_call_and_the_agent_reads_the_answers(box):
    item = inbox.add(PLAN, on_approve="build it")
    with pytest.raises(Problem, match="Answer the calls first: Which formats can the person export"):
        inbox.decide(item["id"], "approve")
    inbox.answer(item["id"], "decision:d-formats", {"choice": 2})
    inbox.answer(item["id"], "decision:d-button", {"choice": 1})
    inbox.answer(item["id"], "state:done", {"note": "Show the\nfile size."})
    assert inbox.decide(item["id"], "approve")["decision"]["text"] == (
        "Plan approved: Export a report. Calls: d-formats = PDF, CSV and XLSX (recommended: PDF and CSV). "
        "Changed: d-button = Download (recommended: Export). Notes: state done (\"Saved\") \"Show the file size.\". "
        "Recommended picks accepted for 2 others. Then: build it.")


def test_needs_work_and_reject_on_a_plan(box):
    item = inbox.add(PLAN)
    with pytest.raises(Problem, match="needs a text"):
        inbox.decide(item["id"], "needs_work")
    inbox.answer(item["id"], "decision:d-formats", {"note": "Ask legal first."})
    assert inbox.decide(item["id"], "needs_work")["decision"]["text"] == (
        "Plan needs work: Export a report. Calls: d-formats = no pick. "
        "Notes: decision d-formats (\"Which formats can the person export?\") \"Ask legal first.\". "
        "Recommended picks accepted for 3 others.")
    assert inbox.decide(inbox.add(PLAN)["id"], "reject", "Not now.")["decision"]["text"] == (
        "Plan rejected: Export a report. Not now. Do not build it.")


def test_a_note_that_was_not_saved_goes_with_the_verdict(box, running):
    item = inbox.add(PLAN)
    inbox.answer(item["id"], "decision:d-formats", {"choice": 1})
    body = json.dumps({"id": item["id"], "verdict": "approve",
                       "notes": {"review": "Ship it behind a flag.", "decision:d-button": "Fine."}})
    good = {"X-Inbox-Token": inbox.token(), "Origin": f"http://127.0.0.1:{running.server_port}"}
    assert request(running, "POST", "/decide", body, **good)[0] == 200
    decided = inbox.load(item["id"])
    assert decided["answers"]["review"]["note"] == "Ship it behind a flag."
    assert decided["answers"]["decision:d-button"]["note"] == "Fine."
    assert 'Notes: decision d-button ("What does the button say?") "Fine."; plan "Ship it behind a flag."' in decided["decision"]["text"]
    answer = json.dumps({"id": item["id"], "key": "state:done", "patch": {"note": "x"}})
    assert request(running, "POST", "/answer", answer, **good)[0] == 409
    assert request(running, "POST", "/answer", answer, **{**good, "X-Inbox-Token": "wrong"})[0] == 403


def test_the_plan_page_saves_a_pick_and_a_note_through_the_inbox_and_the_inbox_owns_the_verdict(box, running, chrome):
    item = inbox.add(PLAN)
    tab = chrome.new_page(viewport={"width": 1400, "height": 860})
    errors = []
    tab.on("pageerror", lambda error: errors.append(error.stack))
    tab.goto(f"http://127.0.0.1:{running.server_port}/")
    plan = tab.frame_locator("iframe")
    plan.locator("#loading").wait_for(state="detached")
    assert plan.locator("[data-appr]").count() == 0 and "No comment means fine." in plan.locator("#sfoot").inner_text()
    plan.locator('#tabs [data-tab="product"]').click()
    plan.locator('[data-k="decision:d-formats"] .ih').click()
    plan.locator('[data-k="decision:d-formats"] [data-pick="2"]').click()
    deadline = time.time() + 5
    while (inbox.load(item["id"])["answers"].get("decision:d-formats") or {}).get("choice") != 2:
        assert time.time() < deadline, "The pick did not reach the inbox."
        time.sleep(0.05)
    plan.locator('textarea[data-note="decision:d-formats"]').fill("Keep the menu short.")
    tab.click("button[aria-label='Approve']")
    tab.wait_for_selector(".toast")
    decided = inbox.load(item["id"])
    assert decided["answers"]["decision:d-formats"]["note"] == "Keep the menu short."
    assert decided["decision"]["text"].startswith("Plan approved: Export a report. Calls: d-formats = PDF, CSV and XLSX")
    assert errors == []
    tab.close()
