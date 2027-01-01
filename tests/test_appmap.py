import json
import subprocess
import threading
import urllib.request

import pytest
from PIL import Image

from proofreel import Problem, appmap, inbox


def button(label, at, **rest):
    return {"label": label, "at": at, **rest}


def screen(id, title, color, buttons, **rest):
    return {"id": id, "title": title, "flow": "home", "image": f"{id}.png", "w": 400, "h": 250, "buttons": buttons, **rest}


def write(folder, commit="abc1234", learn="Learn", **rest):
    folder.mkdir(exist_ok=True)
    for id, color in (("home", "white"), ("learn", "navy"), ("plan", "teal")):
        Image.new("RGB", (400, 250), color).save(folder / f"{id}.png")
    (folder / "idea.html").write_text("<!doctype html><h1>The new Learn page</h1>")
    (folder / "map.json").write_text(json.dumps({
        "id": "nomi", "title": "Nomi", "commit": commit, "recorded": 1_798_700_000,
        "flows": [{"id": "home", "title": "Home and Learn", "start": "home"}],
        "screens": [
            screen("home", "Home", "white", [button("Learn", [10, 10, 80, 30], to="learn"), button("Sign out", [10, 200, 80, 30], why="Not pressed: it ends the session")]),
            screen("learn", learn, "navy", [button("Home", [10, 10, 80, 30], to="home"), button("Plan", [200, 100, 80, 30], to="plan")], **{"from": "home", "press": "Learn"}),
            screen("plan", "Plan", "teal", [], **{"from": "learn", "press": "Plan"})],
        "missing": [{"title": "The iPhone app", "why": "it is not recorded yet"}],
        "proposals": [{"id": "new-learn", "title": "Goals in a space", "about": "A goal lives in its space.", "screens": ["learn"], "page": "idea.html"}],
        **rest}))
    return folder


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "FOLDER", tmp_path / "inbox")
    (tmp_path / "inbox").mkdir()
    return tmp_path


def broken(folder, change):
    path = write(folder) / "map.json"
    found = json.loads(path.read_text())
    change(found)
    path.write_text(json.dumps(found))
    return folder


@pytest.mark.parametrize("change, text", [
    (lambda m: m.pop("commit"), "has no commit"),
    (lambda m: m["screens"][0].update(image="gone.png"), "no such file"),
    (lambda m: m["screens"][0].update(image="../secret.png"), "no such file"),
    (lambda m: m["screens"][0]["buttons"][0].update(to="nowhere"), "no such screen"),
    (lambda m: m["screens"][0]["buttons"][1].pop("why"), "does not say why"),
    (lambda m: m["screens"][1].update(id="home"), "the same id"),
    (lambda m: m["proposals"][0].update(page="gone.html"), "no such file"),
    (lambda m: m.update(id="../x"), "small letters"),
])
def test_a_map_that_would_mislead_is_a_problem(tmp_path, change, text):
    (tmp_path / "secret.png").write_text("outside")
    with pytest.raises(Problem, match=text):
        appmap.load(broken(tmp_path / "map", change))


def test_a_newer_map_replaces_the_one_before_and_says_what_changed(box):
    first = inbox.show_app(write(box / "map"))
    assert first["line"] == "" and first["screens"] == 3
    second = inbox.show_app(write(box / "map", commit="def5678", learn="Learn today"))
    assert second["line"] == "1 changed, 2 same"
    assert [a["commit"] for a in inbox.apps()] == ["def5678"]
    assert '"learn":"changed"' in inbox.Path(second["page"]).read_text()
    assert len([p for p in (box / "inbox" / "apps").iterdir() if p.is_dir()]) == 1
    assert inbox.items() == []


def test_the_map_keeps_its_pictures_when_the_recorder_writes_the_folder_again(box):
    record = inbox.show_app(write(box / "map"))
    (box / "map" / "home.png").write_text("half a picture")
    assert inbox.map_folder() in inbox.Path(record["page"]).parents
    Image.open(inbox.Path(record["page"]).parent / "home.png").verify()


def test_the_lag_counts_only_changes_to_the_app_and_says_when_it_cannot_look(box):
    repo = box / "repo"
    (repo / "app").mkdir(parents=True)

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(name):
        (repo / name).write_text(name)
        git("add", ".")
        git("commit", "-qm", name)
        return git("rev-parse", "HEAD")

    git("init", "-qb", "main")
    start = commit("app/one")
    commit("notes")
    known = {"repo": str(repo), "branch": "main", "watch": ["app"]}
    assert appmap.lag({"commit": start, **known}) == 0
    commit("app/two")
    assert appmap.count_since(start, str(repo), "main", ["app"]) == 1
    assert appmap.lag({"commit": "0" * 40, **known}) is None
    assert appmap.lag({"commit": start}) is None


@pytest.fixture
def served(box):
    httpd = inbox.server(0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_the_server_gives_the_map_and_only_its_own_files(box, served):
    inbox.show_app(write(box / "map"))
    app = json.loads(urllib.request.urlopen(f"{served}/apps").read())[0]
    assert app["behind"] is None and "page" not in app and "repo" not in app
    page = urllib.request.urlopen(served + app["url"])
    assert page.headers["Content-Security-Policy"] == "sandbox allow-scripts"
    with pytest.raises(urllib.error.HTTPError, match="404"):
        urllib.request.urlopen(f"{served}{app['url'].rsplit('/', 1)[0]}/..%2Fnomi.json")


def test_a_person_walks_the_map_by_its_buttons_and_sees_a_proposal_beside_the_app(box, served, chrome):
    inbox.show_app(write(box / "map"))
    tab = chrome.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.goto(served)
    tab.get_by_role("button", name="Current app").first.click()
    assert tab.locator(".bar").get_by_text("Can't tell if this is current").is_visible()
    page = tab.frame_locator("main iframe")
    page.get_by_role("button", name="Open Home").click()
    page.locator(".spot[aria-label='Learn']").click()
    page.locator(".spot[aria-label='Plan']").click()
    assert page.locator(".viewer h2").inner_text() == "Plan"
    page.get_by_role("button", name="Back", exact=True).click()
    page.locator(".about").get_by_role("button", name="Goals in a space").click()
    assert page.frame_locator(".viewer iframe").get_by_role("heading").inner_text() == "The new Learn page"
    assert page.get_by_text("Proposed, not in the app").last.is_visible()
    tab.keyboard.press("Escape")
    page.get_by_role("button", name="Open Home").click()
    page.locator(".spot[aria-label='Sign out']").click()
    assert "it ends the session" in page.locator(".hint").inner_text()
    tab.wait_for_timeout(2500)
    assert page.locator(".hint").is_visible()
    assert not errors


def test_a_flow_with_many_screens_stays_large_enough_to_see_and_no_card_hides_another(box, served, chrome):
    many = [screen(f"row-{n}", f"Row {n}", "white", [], image="plan.png", **{"from": "home", "press": "Row"}) for n in range(36)]

    def add(found):
        found["screens"] += many
    inbox.show_app(broken(box / "map", add))
    tab = chrome.new_page(viewport={"width": 1440, "height": 900})
    tab.goto(served)
    tab.get_by_role("button", name="Current app").first.click()
    cards = tab.frame_locator("main iframe").locator(".card")
    cards.nth(36).wait_for()
    tab.wait_for_timeout(300)
    boxes = [cards.nth(n).bounding_box() for n in range(cards.count())]
    assert min(b["width"] for b in boxes) > 60
    assert all(b["x"] >= 0 and b["x"] + b["width"] <= 1440 and b["y"] >= 0 and b["y"] + b["height"] <= 900 for b in boxes)
    assert not any(a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"]
                   for n, a in enumerate(boxes) for b in boxes[n + 1:])
