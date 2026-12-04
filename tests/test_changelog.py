import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import changelog  # noqa: E402

OLD = "# Changelog\n\n## 1.6.1\n\n- **Fix:** an old fix.\n\n## 1.6.0\n\n- **Plans:** an old feature.\n"


def repo(tmp_path, log=OLD, **fragments):
    (tmp_path / "CHANGELOG.md").write_text(log)
    (tmp_path / "changes").mkdir()
    (tmp_path / "changes" / "README.md").write_text("What a fragment is.\n")
    for name, text in fragments.items():
        (tmp_path / "changes" / f"{name}.md").write_text(text)
    return tmp_path


def left(root):
    return sorted(p.name for p in (root / "changes").iterdir())


def test_release_puts_every_fragment_under_a_new_heading_and_deletes_them(tmp_path):
    root = repo(tmp_path, b="- **Fix:** b.\n", a="- **Fix:** a.\n- **New:** a2.\n")
    assert changelog.main(["release", "1.7.0"], root) == 0
    assert (root / "CHANGELOG.md").read_text() == (
        "# Changelog\n\n## 1.7.0\n\n- **Fix:** a.\n- **New:** a2.\n- **Fix:** b.\n\n" + OLD.split("\n\n", 1)[1])
    assert left(root) == ["README.md"]


def test_release_folds_the_unreleased_section_in_before_the_fragments(tmp_path):
    log = "# Changelog\n\n## Unreleased\n\n- **Fix:** from the old way.\n\n## 1.6.1\n\n- **Fix:** an old fix.\n"
    root = repo(tmp_path, log, a="- **Fix:** from a fragment.\n")
    changelog.release(root, "1.7.0")
    assert (root / "CHANGELOG.md").read_text() == (
        "# Changelog\n\n## 1.7.0\n\n- **Fix:** from the old way.\n- **Fix:** from a fragment.\n\n"
        "## 1.6.1\n\n- **Fix:** an old fix.\n")
    assert left(root) == ["README.md"]


def test_release_of_only_the_unreleased_section_drops_its_heading(tmp_path):
    log = "# Changelog\n\n## Unreleased\n\n- **Fix:** one.\n\n## 1.6.1\n\n- **Fix:** old.\n"
    root = repo(tmp_path, log)
    changelog.release(root, "1.7.0")
    text = (root / "CHANGELOG.md").read_text()
    assert "Unreleased" not in text
    assert text.startswith("# Changelog\n\n## 1.7.0\n\n- **Fix:** one.\n\n## 1.6.1\n")


def test_release_into_a_changelog_with_no_release_yet(tmp_path):
    root = repo(tmp_path, "# Changelog\n", a="- **New:** first.\n")
    changelog.release(root, "0.1.0")
    assert (root / "CHANGELOG.md").read_text() == "# Changelog\n\n## 0.1.0\n\n- **New:** first.\n"


@pytest.mark.parametrize("version", ["1.7", "v1.7.0", "1.7.0-rc1", "next"])
def test_release_refuses_a_version_that_is_not_x_y_z(tmp_path, version):
    root = repo(tmp_path, a="- **Fix:** a.\n")
    with pytest.raises(SystemExit, match="X.Y.Z"):
        changelog.release(root, version)
    assert (root / "CHANGELOG.md").read_text() == OLD
    assert left(root) == ["README.md", "a.md"]


def test_release_refuses_a_version_that_is_already_in_the_changelog(tmp_path):
    root = repo(tmp_path, a="- **Fix:** a.\n")
    with pytest.raises(SystemExit, match="1.6.1 is already"):
        changelog.release(root, "1.6.1")
    assert (root / "CHANGELOG.md").read_text() == OLD
    assert left(root) == ["README.md", "a.md"]


def test_release_with_nothing_to_release_writes_no_empty_heading(tmp_path):
    root = repo(tmp_path)
    with pytest.raises(SystemExit, match="nothing to release"):
        changelog.release(root, "1.7.0")
    assert (root / "CHANGELOG.md").read_text() == OLD


def test_release_refuses_a_changelog_with_no_title(tmp_path):
    root = repo(tmp_path, "## 1.6.1\n\n- **Fix:** old.\n", a="- **Fix:** a.\n")
    with pytest.raises(SystemExit, match="# Changelog"):
        changelog.release(root, "1.7.0")
    assert left(root) == ["README.md", "a.md"]


@pytest.mark.parametrize("text", ["", "\n  \n", "Fixed a thing.\n", "- **Fix:** a.\n\n## 1.9.9\n\n- **Fix:** b.\n"])
def test_a_fragment_that_is_not_a_list_of_bullets_stops_the_release(tmp_path, text):
    root = repo(tmp_path, good="- **Fix:** good.\n", bad=text)
    with pytest.raises(SystemExit, match="changes/bad.md"):
        changelog.release(root, "1.7.0")
    assert (root / "CHANGELOG.md").read_text() == OLD
    assert left(root) == ["README.md", "bad.md", "good.md"]


def test_a_bullet_may_wrap_onto_indented_lines(tmp_path):
    root = repo(tmp_path, a="- **Fix:** a long\n  line that wraps.\n")
    changelog.release(root, "1.7.0")
    assert "- **Fix:** a long\n  line that wraps.\n" in (root / "CHANGELOG.md").read_text()


def test_check_passes_with_fragments_and_no_unreleased_section(tmp_path):
    assert changelog.main(["check"], repo(tmp_path, a="- **Fix:** a.\n")) == 0


def test_check_passes_with_an_unreleased_section_and_no_fragments(tmp_path):
    assert changelog.main(["check"], repo(tmp_path, "# Changelog\n\n## Unreleased\n\n- **Fix:** x.\n")) == 0


def test_check_passes_with_neither(tmp_path):
    assert changelog.main(["check"], repo(tmp_path)) == 0


def test_check_fails_when_both_exist(tmp_path, capsys):
    root = repo(tmp_path, "# Changelog\n\n## Unreleased\n\n- **Fix:** x.\n", a="- **Fix:** a.\n")
    assert changelog.main(["check"], root) == 1
    assert "changelog.py release" in capsys.readouterr().err


def test_check_does_not_count_the_readme_as_a_fragment(tmp_path):
    root = repo(tmp_path, "# Changelog\n\n## Unreleased\n\n- **Fix:** x.\n")
    assert left(root) == ["README.md"]
    assert changelog.main(["check"], root) == 0


def test_check_fails_on_a_fragment_that_release_would_refuse(tmp_path):
    with pytest.raises(SystemExit, match="changes/bad.md"):
        changelog.main(["check"], repo(tmp_path, bad="Not a bullet.\n"))
