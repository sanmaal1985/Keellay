"""Scenarios of ~REQ-check-006 and ~REQ-check-008 for links into a neighbouring repository as tests.

The project and its neighbour are folders of one temporary folder, so `../other` is never shared between tests.
"""

import json
import subprocess
from pathlib import Path

import pytest

from keellay.cli import EXIT_CONFIG_ERROR, main
from tests.helpers import add_constitution

LINKS = '[check]\nlinks = ["notes.md"]\n'
CONFIG = LINKS + 'repositories = ["../other"]\n'
LINK = "[delta](../other/docs/changes/C0007-x/delta/check.md)\n"  # from notes.md, listed under links


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A git repository `project` as the current folder; `other` next to it is created by the tests that need it."""
    root = tmp_path / "project"
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    add_constitution(root)
    write(root, ".keellay/config.toml", CONFIG)
    monkeypatch.chdir(root)
    return root


def links(out):
    return [(f["severity"], f["file"], f["message"]) for f in out["findings"] if f["check"] == "links"]


# ~REQ-check-006


def test_broken_link_into_another_repository(capsys, project):
    (project.parent / "other").mkdir()
    write(project, "notes.md", LINK)
    code, out = run(capsys, "check")
    assert code == 1
    assert links(out) == [
        ("error", "notes.md", "link to " + LINK[8:-2] + " points to nothing"),
    ]


MISSING = (
    "warning",
    ".keellay/config.toml",
    "../other is not checked out, so links into it are not checked; clone it there, or remove it from repositories "
    "under [check]",
)


def test_other_repository_not_checked_out(capsys, project):
    write(project, "notes.md", LINK)
    code, out = run(capsys, "check")
    assert code == 0
    assert links(out) == [MISSING]


def test_missing_repository_is_reported_with_no_link_into_it(capsys, project):
    code, out = run(capsys, "check")
    assert (code, links(out)) == (0, [MISSING])


def test_missing_repository_is_reported_with_staged(capsys, project):
    write(project, "notes.md", LINK)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    code, out = run(capsys, "check", "--staged")
    assert (code, links(out)) == (0, [MISSING])


def test_parent_folder_as_the_repository(capsys, project):
    write(project, ".keellay/config.toml", f'{LINKS}repositories = [".."]\n')
    write(project, "notes.md", "[x](../other/missing.md)\n")
    code, out = run(capsys, "check")
    assert code == 1
    assert [f[0] for f in links(out)] == ["error"]


def test_repository_listed_inside_another_is_checked_as_itself(capsys, project):
    # `../other/sub` is missing, so links into it are not checked, though `../other` exists and is listed too.
    (project.parent / "other").mkdir()
    write(project, ".keellay/config.toml", f'{LINKS}repositories = ["../other", "../other/sub"]\n')
    write(project, "notes.md", "[x](../other/sub/missing.md)\n")
    code, out = run(capsys, "check")
    assert code == 0
    assert [f[0] for f in links(out)] == ["warning"]


@pytest.mark.parametrize(
    "target",
    [
        "../other/docs/changes/C0007-x/delta/check.md",
        "../other/docs/changes/C0007-x/delta/",
        "../other/docs/changes/C0007-x/delta/check.md#req-check-006-links",
        "../other",
    ],
)
def test_link_into_another_repository_that_resolves(capsys, project, target):
    write(project.parent / "other", "docs/changes/C0007-x/delta/check.md", "# Delta\n")
    write(project, "notes.md", f"[delta]({target})\n")
    code, out = run(capsys, "check")
    assert (code, links(out)) == (0, [])


def test_link_outside_the_root_into_an_unlisted_folder_is_not_checked(capsys, project):
    (project.parent / "other").mkdir()
    write(project, "notes.md", "[x](../elsewhere/missing.md)\n")
    code, out = run(capsys, "check")
    assert (code, links(out)) == (0, [])


def test_listed_name_is_not_a_prefix_of_another_folder(capsys, project):
    # `../other-two` starts with the text `../other` but is not inside it.
    (project.parent / "other").mkdir()
    write(project, "notes.md", "[x](../other-two/missing.md)\n")
    code, out = run(capsys, "check")
    assert (code, links(out)) == (0, [])


def test_staged_reads_the_other_repository_from_its_working_tree(capsys, project):
    other = project.parent / "other"
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    # In the neighbour's working tree, never staged there: it is not part of this project's commit.
    write(other, "docs/changes/C0007-x/delta/check.md", "# Delta\n")
    write(project, "notes.md", LINK)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    code, out = run(capsys, "check", "--staged")
    assert (code, links(out)) == (0, [])


@pytest.mark.parametrize("repositories", ['["../other/"]', '["..\\\\other"]', '["./../other"]'])
def test_repository_paths_are_normalized(capsys, project, repositories):
    (project.parent / "other").mkdir()
    write(project, ".keellay/config.toml", f"{LINKS}repositories = {repositories}\n")
    write(project, "notes.md", LINK)
    code, out = run(capsys, "check")
    assert code == 1
    assert [f[0] for f in links(out)] == ["error"]


def test_without_repositories_links_outside_the_root_are_not_checked(capsys, project):
    (project.parent / "other").mkdir()
    write(project, ".keellay/config.toml", LINKS)
    write(project, "notes.md", LINK)
    code, out = run(capsys, "check")
    assert (code, links(out)) == (0, [])


# ~REQ-check-008


@pytest.mark.parametrize("value", ['"../other"', "[1]", '[""]', "true"])
def test_repositories_that_are_not_a_list_of_paths(capsys, project, value):
    write(project, ".keellay/config.toml", f"[check]\nrepositories = {value}\n")
    code, out = run(capsys, "check")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert 'such as repositories = ["../specs-repo"]' in out["message"]
    assert "findings" not in out


@pytest.mark.parametrize(
    "value", ['["/x/other"]', '["C:/x/other"]', '["C:\\\\x\\\\other"]', '["vendor/other"]', '["."]']
)
def test_repositories_that_do_not_leave_the_root_by_a_relative_path(capsys, project, value):
    # Links resolve to paths from the root, so such an entry would never match a link: an error, not silence.
    write(project, ".keellay/config.toml", f"[check]\nrepositories = {value}\n")
    code, out = run(capsys, "check")
    assert code == EXIT_CONFIG_ERROR
    assert "leaves it" in out["message"]


def test_bad_links_value_shows_a_valid_form(capsys, project):
    write(project, ".keellay/config.toml", '[check]\nlinks = "docs"\n')
    code, out = run(capsys, "check")
    assert code == EXIT_CONFIG_ERROR
    assert "such as links = [" in out["message"]
