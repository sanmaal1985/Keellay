"""Scenarios of REQ-check-018, REQ-check-019 and the shallow repository of REQ-check-017 as tests: with git history, a
requirement ID removed from its spec is not used again and a PRD area is not removed."""

import json
import subprocess
from pathlib import Path

import pytest

from keellay.cli import main
from tests.helpers import add_constitution

SPEC = "docs/specs/check.md"
DELTA = "docs/changes/C0042-x/delta/check.md"
PRD = "docs/product/prd.md"


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, encoding="utf-8")
    return result.stdout


def write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")


def commit_all(root: Path, message: str) -> None:
    git(root, "add", "-A")
    git(root, "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", message)


def requirement(req_id: str) -> str:
    return f"### {req_id}: Title\n\nThe CLI shall do it.\n\n#### Scenario: it\n\n- WHEN it runs\n- THEN it works\n\n"


def spec(*ids: str) -> str:
    head = "---\ncapability: check\nprefix: check\n---\n\n# Check\n\n## Requirements\n\n"
    return head + "".join(requirement(req_id) for req_id in ids)


def delta(*added: str) -> str:
    return "---\ncapability: check\n---\n\n# Delta: check\n\n## ADDED\n\n" + "".join(requirement(i) for i in added)


def area(area_id: str, status: str = "planned") -> str:
    return f"### {area_id}: It works\n\n- Outcome: o\n- Measure: m\n- In: a. Out: b.\n- Status: {status}\n\n"


def prd(*areas: str) -> str:
    return "---\nproduct: T\nupdated: 2026-11-28\n---\n\n# PRD\n\n## Areas\n\n" + "".join(areas)


def run_check(root: Path, capsys, monkeypatch, *args: str):
    monkeypatch.chdir(root)
    code = main(["check", *args])
    return code, json.loads(capsys.readouterr().out)


def found(out, check: str):
    return [finding for finding in out["findings"] if finding["check"] == check]


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    add_constitution(root)
    return root


def removed_and_added_again(root: Path) -> None:
    """A spec whose history has REQ-check-003 in one commit and not in a later one."""
    write(root, SPEC, spec("REQ-check-001", "REQ-check-002", "REQ-check-003"))
    commit_all(root, "docs: the spec")
    write(root, SPEC, spec("REQ-check-001", "REQ-check-002"))
    commit_all(root, "docs: REQ-check-003 removed")


# REQ-check-018


def test_removed_id_added_again_in_a_delta(capsys, monkeypatch, project):
    removed_and_added_again(project)
    write(project, DELTA, delta("REQ-check-003"))
    code, out = run_check(project, capsys, monkeypatch)
    [finding] = found(out, "numbers")
    assert code == 1 and finding["severity"] == "error"
    assert finding["file"] == DELTA and "REQ-check-003" in finding["message"]


def test_removed_id_back_in_the_spec(capsys, monkeypatch, project):
    removed_and_added_again(project)
    write(project, SPEC, spec("REQ-check-001", "REQ-check-002", "REQ-check-003"))
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = found(out, "numbers")
    assert finding["file"] == SPEC and "REQ-check-003" in finding["message"]


def test_id_that_was_never_removed(capsys, monkeypatch, project):
    write(project, SPEC, spec("REQ-check-001", "REQ-check-003"))
    commit_all(project, "docs: the spec")
    write(project, SPEC, spec("REQ-check-001", "REQ-check-002", "REQ-check-003"))
    commit_all(project, "docs: REQ-check-002 added")
    write(project, DELTA, delta("REQ-check-004"))
    _, out = run_check(project, capsys, monkeypatch)
    assert found(out, "numbers") == []


def test_staged_spec_is_the_current_one(capsys, monkeypatch, project):
    removed_and_added_again(project)
    write(project, SPEC, spec("REQ-check-001", "REQ-check-002", "REQ-check-003"))
    # Not staged: the commit being made does not bring the ID back.
    _, out = run_check(project, capsys, monkeypatch, "--staged")
    assert found(out, "numbers") == []
    git(project, "add", SPEC)
    _, out = run_check(project, capsys, monkeypatch, "--staged")
    assert len(found(out, "numbers")) == 1


# REQ-check-019


def test_area_deleted_instead_of_dropped(capsys, monkeypatch, project):
    write(project, PRD, prd(area("PRD-checks"), area("PRD-export")))
    commit_all(project, "docs: the PRD")
    write(project, PRD, prd(area("PRD-checks")))
    code, out = run_check(project, capsys, monkeypatch)
    [finding] = found(out, "prd")
    assert code == 1 and finding["severity"] == "error"
    assert finding["file"] == PRD and "PRD-export" in finding["message"]


def test_area_dropped(capsys, monkeypatch, project):
    write(project, PRD, prd(area("PRD-checks"), area("PRD-export")))
    commit_all(project, "docs: the PRD")
    write(project, PRD, prd(area("PRD-checks"), area("PRD-export", "dropped — no demand")))
    commit_all(project, "docs: PRD-export dropped")
    _, out = run_check(project, capsys, monkeypatch)
    assert found(out, "prd") == []


def test_area_deleted_in_a_commit(capsys, monkeypatch, project):
    write(project, PRD, prd(area("PRD-checks"), area("PRD-export")))
    commit_all(project, "docs: the PRD")
    write(project, PRD, prd(area("PRD-checks")))
    commit_all(project, "docs: PRD-export deleted")
    _, out = run_check(project, capsys, monkeypatch)
    assert len(found(out, "prd")) == 1


# REQ-check-017: shallow repository


def test_shallow_repository(capsys, monkeypatch, project, tmp_path):
    removed_and_added_again(project)
    write(project, DELTA, delta("REQ-check-003"))
    write(project, PRD, prd(area("PRD-checks"), area("PRD-export")))
    commit_all(project, "docs: the PRD and a delta")
    write(project, PRD, prd(area("PRD-checks")))
    commit_all(project, "docs: PRD-export deleted")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--depth", "1", project.resolve().as_uri(), str(clone))
    _, out = run_check(clone, capsys, monkeypatch)
    [warning] = found(out, "history")
    assert warning["severity"] == "warning"
    assert "numbers" in warning["message"] and "prd" in warning["message"]
    assert found(out, "numbers") == [] and found(out, "prd") == []


def test_repository_without_commits(capsys, monkeypatch, project):
    write(project, SPEC, spec("REQ-check-001"))
    code, out = run_check(project, capsys, monkeypatch)
    assert code in (0, 1) and out["status"] != "error"
    assert found(out, "numbers") == [] and found(out, "history") == []
