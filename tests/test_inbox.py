import contextlib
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


COMMENTS = [
    {"text": "The Save button is cut off.", "anchor": {"kind": "image", "src": "shots/step-3.png", "x": 412, "y": 88, "w": 1280, "h": 800}},
    {"text": "Too tall.", "anchor": {"kind": "image", "src": "embedded", "heading": "Narrow windows", "selector": "main > img:nth-of-type(2)"}},
    {"text": "Make it\nbigger.", "anchor": {"kind": "element", "label": 'Heading "Pricing"', "heading": "Plans", "selector": "main > h2",
                                          "hash": "#run-2"}},
    {"text": "The toast covers the field.", "anchor": {"kind": "video", "src": "runs/1/session.mp4", "moment": 'run 2 "Sign in" at 0:12.4',
                                                       "x": 640, "y": 300, "w": 1440, "h": 900}},
]


def test_comments_keep_only_the_known_fields_and_wait_for_the_decision(box):
    item = queued(box)
    anchor = {"kind": "image", "src": "shots/a.png", "x": 412.4, "y": 88.6, "w": 1280, "h": 800, "fx": 0.12345, "t": True,
              "label": "x" * 500, "onclick": "alert(1)", "heading": ["not", "text"]}
    # NaN and infinity are dropped: the inbox page reads the item as JSON, which has neither.
    saved = inbox.set_comments(item["id"], [{"text": " Crop it ", "anchor": {**anchor, "t": float("nan"), "fy": float("inf")}, "at": 5},
                                            {"text": "  "}, {"text": "y" * 3000, "anchor": "no", "at": float("nan")}])
    assert "NaN" not in inbox.path_of(item["id"]).read_text()
    assert saved["comments"] == [
        {"n": 1, "text": "Crop it", "at": 5, "anchor": {"kind": "image", "src": "shots/a.png", "label": "x" * 160, "x": 412, "y": 89,
                                                         "w": 1280, "h": 800, "fx": 0.123}},
        {"n": 2, "text": "y" * 2000, "at": saved["comments"][1]["at"], "anchor": {}}]
    with pytest.raises(Problem, match="at most 50"):
        inbox.set_comments(item["id"], [{"text": "a"}] * 51)
    inbox.decide(item["id"], "approve")
    with pytest.raises(Problem, match="Undo it"):
        inbox.set_comments(item["id"], [])
    assert inbox.undo(item["id"])["comments"] == saved["comments"]


def test_the_decision_texts_carry_the_comments_each_on_its_own_line(box):
    block = (f"\n  Comments on {box / 'proof' / 'index.html'} (4):"
             "\n  1. Image shots/step-3.png, point x 412, y 88 of 1280x800: The Save button is cut off."
             '\n  2. Embedded image (under "Narrow windows"; main > img:nth-of-type(2)): Too tall.'
             '\n  3. Heading "Pricing" (under "Plans"; main > h2; page #run-2): Make it bigger.'
             '\n  4. Video runs/1/session.mp4, run 2 "Sign in" at 0:12.4, point x 640, y 300 of 1440x900: The toast covers the field.')

    def decided(verdict, text=""):
        item = queued(box)
        inbox.set_comments(item["id"], COMMENTS)
        return inbox.decide(item["id"], verdict, text)["decision"]["text"]

    tweaks = "Approved: Spaces upload. Make the tweaks in the comments below; no second look is needed."
    assert decided("needs_work") == "Needs work: see the comments." + block
    assert decided("needs_work", "Tighten the layout.") == "Needs work: Tighten the layout." + block
    assert decided("approve") == f"{tweaks} Then: merge it." + block
    assert decided("approve_next", "Add import") == f"{tweaks} Next mission: Add import" + block
    assert decided("reject", "wrong repo") == "Rejected: wrong repo. Close the branch." + block
    with pytest.raises(Problem, match="needs a text"):
        inbox.decide(queued(box)["id"], "needs_work")
    # A review page from before the moment hook gives the video time and the run.
    assert inbox.spot(inbox.clean({"kind": "video", "src": "s.mp4", "t": 12.57, "hash": "#run-2"})) == "Video s.mp4 at 12.6 s (page #run-2)"
    item = queued(box)
    inbox.set_comments(item["id"], COMMENTS)
    with pytest.raises(Problem, match="needs a text"):
        inbox.decide(item["id"], "approve_next")


def test_a_decision_is_never_dated_after_the_moment_it_was_made(box, monkeypatch):
    """Rounding to the millisecond must not date it ahead, or `check` right after the press reads nothing."""
    item = queued(box)
    monkeypatch.setattr(inbox.time, "time", lambda: 1000.0007)
    decided = inbox.decide(item["id"], "approve")
    assert decided["decision"]["at"] <= 1000.0007
    assert inbox.delivered(decided)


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


def server_start(box, monkeypatch, served, ours=True):
    up, calls = [True], []
    monkeypatch.setattr(inbox, "running", lambda port=inbox.PORT: up[0])
    monkeypatch.setattr(inbox, "stop", lambda: (calls.append("stop"), up.__setitem__(0, False), ours)[2] if ours else False)
    monkeypatch.setattr(inbox.subprocess, "Popen", lambda *a, **k: (calls.append("start"), up.__setitem__(0, True)))
    inbox.FOLDER.mkdir(parents=True, exist_ok=True)
    (inbox.FOLDER / "server.pid").write_text(served)
    inbox.ensure_server()
    return calls


def test_a_server_of_this_version_stays(box, monkeypatch):
    assert server_start(box, monkeypatch, f"123 {inbox.__version__}") == []


def test_a_server_from_before_an_upgrade_is_restarted_on_the_new_version(box, monkeypatch):
    assert server_start(box, monkeypatch, "123 1.5.0") == ["stop", "start"]
    assert server_start(box, monkeypatch, "123") == ["stop", "start"]


def test_a_server_that_is_not_the_inboxs_own_is_left_alone(box, monkeypatch):
    assert server_start(box, monkeypatch, "123 1.5.0", ours=False) == []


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


def test_the_page_gets_what_still_waits_and_only_the_latest_of_the_rest(box, running, monkeypatch):
    monkeypatch.setattr(inbox, "SHOWN", 2)
    read = [inbox.decide(queued(box)["id"], "approve") for _ in range(4)]
    for age, item in enumerate(read):
        inbox.pick(item)
        inbox.save({**inbox.load(item["id"]), "decision": {**item["decision"], "at": 1000 - age}})
    unread = inbox.decide(queued(box)["id"], "approve")
    inbox.save({**unread, "decision": {**unread["decision"], "at": 1}})
    waits = queued(box)
    shown = {i["id"] for i in json.loads(request(running, "GET", "/items")[1])}
    assert shown == {read[0]["id"], read[1]["id"], unread["id"], waits["id"]}
    assert len(inbox.items()) == 6


def test_an_unchanged_queue_is_not_sent_again(box, running):
    item = queued(box)

    def ask(tag=""):
        with contextlib.closing(http.client.HTTPConnection("127.0.0.1", running.server_port, timeout=5)) as connection:
            connection.request("GET", "/items", headers={"If-None-Match": tag} if tag else {})
            answer = connection.getresponse()
            return answer.status, answer.headers["ETag"], answer.read()
    status, tag, data = ask()
    assert status == 200 and len(json.loads(data)) == 1
    assert ask(tag) == (304, tag, b"")
    inbox.decide(item["id"], "approve")
    status, newer, data = ask(tag)
    assert status == 200 and newer != tag and json.loads(data)[0]["decision"]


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


def test_comments_need_the_token_and_only_the_framed_page_gets_the_comment_script(box, running):
    item = queued(box)
    origin, secret = f"http://127.0.0.1:{running.server_port}", inbox.token()
    body = json.dumps({"id": item["id"], "comments": [{"text": "Bigger", "anchor": {"kind": "element", "label": "Heading"}}]})
    assert request(running, "POST", "/comments", body, Origin=origin)[0] == 403
    assert request(running, "POST", "/comments", body, **{"X-Inbox-Token": secret, "Origin": "http://evil.example"})[0] == 403
    assert not inbox.load(item["id"]).get("comments")
    status, data = request(running, "POST", "/comments", body, **{"X-Inbox-Token": secret, "Origin": origin})
    assert status == 200 and json.loads(data)["comments"][0]["text"] == "Bigger"
    raw = (box / "proof" / "index.html").read_bytes()
    with urllib.request.urlopen(f"{origin}/item/{item['id']}/index.html?comments") as answer:
        page = answer.read()
        assert answer.headers["Content-Security-Policy"] == "sandbox allow-scripts"
    assert page.startswith(raw) and b"proofreel-comments" in page
    assert request(running, "GET", f"/item/{item['id']}/index.html")[1] == raw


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
        assert screen.wait_for(web, "Undo", 5)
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


def test_approve_with_a_call_left_open_takes_the_recommended_pick_and_says_so(box):
    item = inbox.add(PLAN, on_approve="build it")
    assert inbox.decide(item["id"], "approve")["decision"]["text"] == (
        "Plan approved: Export a report. Calls: d-formats = PDF and CSV (recommended, not picked). "
        "Recommended picks accepted for 3 others. Then: build it.")


def test_approve_tells_the_agent_the_answers(box):
    item = inbox.add(PLAN, on_approve="build it")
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
        "Plan needs work: Export a report. Calls: d-formats = PDF and CSV (recommended, not picked). "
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
    tab.wait_for_function("id => JSON.stringify(drafts[id] || {}).includes('Keep the menu short.')", arg=item["id"])
    tab.click("button[aria-label='Approve']")
    tab.wait_for_selector(".toast")
    decided = inbox.load(item["id"])
    assert decided["answers"]["decision:d-formats"]["note"] == "Keep the menu short."
    assert decided["decision"]["text"].startswith("Plan approved: Export a report. Calls: d-formats = PDF, CSV and XLSX")
    assert errors == []
    tab.close()


def test_the_plan_page_counts_a_pick_of_the_recommended_option_and_approve_works_with_a_call_open(box, running, chrome):
    item = inbox.add(PLAN)
    tab = chrome.new_page(viewport={"width": 1400, "height": 860})
    tab.goto(f"http://127.0.0.1:{running.server_port}/")
    plan = tab.frame_locator("iframe")
    plan.locator("#loading").wait_for(state="detached")
    plan.locator('#tabs [data-tab="product"]').click()
    row = plan.locator('[data-k="decision:d-formats"]')

    def choice(want):
        deadline = time.time() + 5
        while (inbox.load(item["id"])["answers"].get("decision:d-formats") or {}).get("choice") != want:
            assert time.time() < deadline, f"The inbox has no choice {want}."
            time.sleep(0.05)

    asking = lambda: "needs your answer" in plan.locator("#sbody").inner_text().lower()
    assert asking() and plan.locator('#tabs [data-tab="product"] .tn').inner_text() == "1"
    row.locator(".ih").click()
    row.locator('[data-pick="1"]').click()
    choice(1)
    assert not asking() and plan.locator('#tabs [data-tab="product"] .tn').count() == 0
    row.locator('[data-pick="1"]').click()
    choice(None)
    assert asking()
    tab.click("button[aria-label='Approve']")
    tab.wait_for_selector(".toast")
    assert inbox.load(item["id"])["decision"]["text"].startswith("Plan approved: Export a report. Calls: d-formats = PDF and CSV (recommended, not picked)")
    tab.close()


def test_a_queue_longer_than_the_screen_scrolls_and_keeps_each_row_whole(box, running, browser):
    for _ in range(20):
        queued(box)
    rows = "JSON.stringify([...document.querySelectorAll('.queue .row')].map(r => Math.round(r.getBoundingClientRect().height)))"
    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        assert screen.wait_for(web, "waiting 0m", 10)
        web.key("[")
        assert screen.wait_for(web, "agent-95", 5)
        heights = json.loads(web.call("Runtime.evaluate", expression=rows, returnByValue=True)["result"]["value"])
    # WHY: the queue is a flex column, and rows that could shrink were squeezed to one cut line when the list was longer than the screen.
    assert len(heights) == 20 and min(heights) == max(heights) >= 50, heights


def test_the_queue_is_drawn_again_only_when_an_item_changed(box, running, browser):
    queued(box)
    rows = "document.querySelectorAll('.queue .row').length"
    marked = "document.querySelectorAll('.queue .row[data-mark]').length"
    read = lambda js: web.call("Runtime.evaluate", expression=js, returnByValue=True)["result"].get("value")
    polls = "performance.getEntriesByType('resource').filter(e => e.name.endsWith('/items')).length"

    def until(js, want):
        deadline = time.time() + 10
        while read(js) < want:
            assert time.time() < deadline, js
            time.sleep(0.1)

    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        until(rows, 1)
        read("document.querySelector('.queue .row').dataset.mark = '1'")
        until(polls, read(polls) + 2)
        assert read(marked) == 1
        queued(box)
        until(rows, 2)
        assert read(marked) == 0


def test_a_sent_item_whose_page_is_cleaned_up_while_it_is_open_says_so(box, running, browser):
    item = inbox.decide(queued(box)["id"], "approve")
    inbox.pick(item)
    pane = "(document.querySelector('.main iframe') ? 'frame ' : '') + document.querySelector('.main').innerText"

    def until(want):
        deadline = time.time() + 10
        while want not in (seen := web.call("Runtime.evaluate", expression=pane, returnByValue=True)["result"]["value"]):
            assert time.time() < deadline, seen
            time.sleep(0.1)
        return seen

    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        assert screen.wait_for(web, "Review inbox", 10)
        # WHY: the text reader does not see the whole queue at every window size, so the clicks go through the page.
        web.call("Runtime.evaluate", expression="document.querySelector('[data-view=sent]').click(); document.querySelector('.queue .row').click()")
        until("frame")
        inbox.drop_page(inbox.load(item["id"]))
        assert not until("This page was cleaned up").startswith("frame")
    assert not (inbox.FOLDER / "pages" / item["id"]).exists() and inbox.load(item["id"])["decision"] == item["decision"]


def test_the_person_comments_on_a_point_of_a_screenshot_and_it_goes_with_needs_work(box, running, browser):
    from PIL import Image
    (box / "shots").mkdir()
    Image.new("RGB", (800, 400), "#88aacc").save(box / "shots" / "shot.png")
    (box / "shots" / "index.html").write_text(
        '<!doctype html><body style="margin:0"><h1 style="margin:0; height:60px">Settings</h1>'
        '<img src="shot.png" alt="The settings" style="display:block; width:400px; height:200px">')
    item = inbox.add(box / "shots", "Settings shots", "agent-7")
    frame = "JSON.stringify(document.querySelector('iframe').getBoundingClientRect())"

    def until(done, what):
        deadline = time.time() + 10
        while not done():
            assert time.time() < deadline, what
            time.sleep(0.1)

    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        assert screen.wait_for(web, "waiting 0m", 10)
        web.key("c")
        # WHY: the hint lets clicks through to the page, so the text reader (which hit-tests each word) cannot see it.
        hint = "!document.querySelector('.note-hint').hidden"
        until(lambda: web.call("Runtime.evaluate", expression=hint, returnByValue=True)["result"]["value"], "C did not start comment mode.")
        at = json.loads(web.call("Runtime.evaluate", expression=frame, returnByValue=True)["result"]["value"])
        # The image is 400x200 at y 60 in the frame and 800x400 in its file: the point (100, 50) on it is (200, 100).
        web.click(at["left"] + 100, at["top"] + 110)
        assert screen.wait_for(web, "Image shot.png", 5)
        web.type("Crop to the dialog")
        web.key("command-enter")
        until(lambda: inbox.load(item["id"]).get("comments"), "The comment was not saved.")
        web.key("escape")
        web.key("w")
        assert screen.wait_for(web, "With 1 comment", 5)
        web.key("command-enter")
        until(lambda: inbox.load(item["id"]).get("decision"), "The decision was not sent.")
    assert inbox.load(item["id"])["decision"]["text"] == (
        f"Needs work: see the comments.\n  Comments on {box / 'shots' / 'index.html'} (1):"
        '\n  1. Image shot.png, point x 200, y 100 of 800x400 (alt "The settings"; under "Settings"): Crop to the dialog')


@pytest.fixture
def repo(monkeypatch):
    """The repo that `add` sees: a test sets place["repo"] to queue from another one."""
    place = {"repo": "shop", "branch": "main"}
    monkeypatch.setattr(inbox, "here", lambda: dict(place))
    return place


def run_of(box, flow="sign-up", **fields):
    return inbox.add(box / "proof", "Sign up", "agent-1", None, "", flow, **fields)


def test_a_new_run_of_a_flow_replaces_the_waiting_one_and_keeps_its_files(box, repo):
    old = run_of(box)
    new = run_of(box)
    replaced = inbox.load(old["id"])
    assert replaced["superseded_by"] == new["id"] and new["previous"] == old["id"]
    assert Path(replaced["page"]).is_file()
    assert "changes" not in inbox.public(replaced) and inbox.public(replaced)["superseded_by"] == new["id"]
    assert [line.split()[0] for line in inbox.listing()] == [new["id"]]
    assert f"{old['id']}  superseded by {new['id']}" in inbox.listing(replaced=True)[0]
    with pytest.raises(Problem, match=f"replaced by {new['id']}"):
        inbox.decide(old["id"], "approve")


def test_a_decided_run_of_a_flow_stays_and_the_new_run_links_it(box, repo):
    old = run_of(box)
    inbox.decide(old["id"], "needs_work", "Fix the title")
    new = run_of(box)
    assert "superseded_by" not in inbox.load(old["id"]) and inbox.load(old["id"])["decision"]["verdict"] == "needs_work"
    assert new["previous"] == old["id"] and not new.get("decision")
    assert [line.split()[0] for line in inbox.listing()] == [old["id"], new["id"]]


def test_the_same_flow_in_two_repos_and_items_without_a_flow_do_not_collide(box, repo):
    mine = run_of(box)
    repo["repo"] = "blog"
    other = run_of(box)
    plain = [queued(box), queued(box)]
    assert "previous" not in other and not any(inbox.load(i["id"]).get("superseded_by") for i in [mine, other, *plain])
    assert "previous" not in plain[1]


def test_the_same_flow_on_another_branch_is_another_agents_work_and_stays(box, repo):
    mine = run_of(box)
    repo["branch"] = "fix-title"
    other = run_of(box)
    assert "previous" not in other and "superseded_by" not in inbox.load(mine["id"])


def test_wait_on_a_replaced_item_names_the_newest_run_at_once(box, repo, capsys):
    first = run_of(box)
    run_of(box)
    newest = run_of(box)
    started = time.time()
    with pytest.raises(inbox.Replaced, match=f"replaced by {newest['id']}.*proofreel inbox wait {newest['id']}"):
        inbox.wait(first["id"], 5)
    assert cli.command(["inbox", "wait", first["id"], "--timeout", "5"]) == 3
    assert time.time() - started < 1
    assert f"proofreel inbox wait {newest['id']}" in capsys.readouterr().out


def test_supersede_by_hand_links_two_items_queued_without_a_flow(box, capsys):
    old, new = queued(box), queued(box)
    assert cli.command(["inbox", "supersede", old["id"], "--by", new["id"]]) is None
    assert f"{old['id']} is replaced by {new['id']}" in capsys.readouterr().out
    assert inbox.load(old["id"])["superseded_by"] == new["id"] and inbox.load(new["id"])["previous"] == old["id"]
    with pytest.raises(Problem, match="already"):
        inbox.supersede(old["id"], new["id"])
    with pytest.raises(Problem, match="cannot replace itself"):
        inbox.supersede(new["id"], new["id"])
    decided = queued(box)
    inbox.decide(decided["id"], "approve")
    with pytest.raises(Problem, match="has a decision"):
        inbox.supersede(decided["id"], new["id"])


def test_a_replaced_items_page_is_cleaned_up_like_a_read_decision(box, repo):
    old = run_of(box)
    run_of(box)
    inbox.save({**inbox.load(old["id"]), "superseded_at": time.time() - 31 * 86400})
    assert [i["id"] for i in inbox.stale(30)] == [old["id"]]


def test_the_inbox_shows_only_the_newest_run_of_a_flow_and_what_changed_with_links_into_the_page(box, repo, running, browser):
    def proof(caption):
        (box / "proof" / "steps.json").write_text(json.dumps({"steps": [
            {"key": "form/open", "caption": "Open the form", "ok": True, "anchor": "open"},
            {"key": "form/save", "caption": caption, "ok": True, "anchor": "save"}]}))
        return run_of(box)
    proof("Press Save")
    new = proof("Press Save once")
    read = lambda js: web.call("Runtime.evaluate", expression=js, returnByValue=True)["result"].get("value")
    with screen.connect(browser["screen"]) as web:
        web.open(f"http://127.0.0.1:{running.server_port}/")
        assert screen.wait_for(web, "What changed", 10)
        assert read("document.querySelector('[data-view=waiting] .n').textContent") == "1"
        assert f"since {new['previous']}: 1 changed, 1 same" in read("document.querySelector('.changes summary').innerText")
        read("document.querySelector('.changes a').click()")
        assert read("document.querySelector('.main iframe').src").endswith("?comments#save")
        assert read("document.querySelector('.changes details').open") is False
