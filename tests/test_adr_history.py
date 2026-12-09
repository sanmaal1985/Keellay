"""Scenarios of REQ-check-021 as tests: an accepted ADR edited in place adds an entry under `## History`, compared with
the merge base of `--base` or, with `--staged`, with HEAD."""

import json
import subprocess
from pathlib import Path

import pytest

from keellay.cli import main
from tests.helpers import add_constitution

ADR = "docs/adr/A0012-x.md"


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, encoding="utf-8")
    return result.stdout


def commit_all(root: Path, message: str) -> None:
    git(root, "add", "-A")
    git(root, "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", message)


def write(root: Path, path: str, text: str | bytes) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        target.write_bytes(text)
    else:
        target.write_text(text, encoding="utf-8", newline="\n")


def adr(
    number: str = "A0012",
    status: str = "accepted",
    decision: str = "Sessions expire after inactivity.",
    history: list[str] | None = None,
    supersedes: str = "",
    superseded_by: str = "",
) -> str:
    text = (
        f"---\nid: {number}\ntitle: X\nstatus: {status}\ndate: 2026-11-21\ndecided-by: owner\n"
        f"supersedes: {supersedes}\nsuperseded-by: {superseded_by}\n---\n\n# {number} X\n\n## Context\n\nC.\n\n"
        f"## Decision\n\n{decision}\n"
    )
    if history is not None:
        text += "\n## History\n\n" + "".join(f"- {entry}\n" for entry in history)
    return text


def run_check(root: Path, capsys, monkeypatch, *args: str):
    monkeypatch.chdir(root)
    code = main(["check", *args])
    return code, json.loads(capsys.readouterr().out)


def adr_findings(out):
    return [finding for finding in out["findings"] if finding["check"] == "adr"]


def set_level(root: Path, level: str) -> None:
    write(root, ".keellay/config.toml", f'level = "{level}"\n')


@pytest.fixture
def project(tmp_path):
    """A project on `main` whose ADR A0012 is accepted, with one History entry, and a branch `feat/x` to edit it on."""
    git(tmp_path, "init", "-q", "-b", "main")
    add_constitution(tmp_path)
    write(tmp_path, ADR, adr(history=["2026-11-21, owner: accepted."]))
    write(
        tmp_path,
        "docs/adr/README.md",
        "# Decisions\n\nIn force:\n\n| ADR | Decision |\n|---|---|\n| [A0012](A0012-x.md) | X |\n",
    )
    commit_all(tmp_path, "chore: start")
    git(tmp_path, "checkout", "-q", "-b", "feat/x")
    return tmp_path


def edit_decision(root: Path, history: list[str], path: str = ADR, number: str = "A0012") -> None:
    write(root, path, adr(number, decision="Sessions expire after a fixed time.", history=history))


# REQ-check-021


def test_accepted_adr_edited_without_a_history_entry(capsys, monkeypatch, project):
    edit_decision(project, ["2026-11-21, owner: accepted."])
    commit_all(project, "docs: edit the decision")
    code, out = run_check(project, capsys, monkeypatch, "--base", "main")
    [finding] = adr_findings(out)
    assert finding["severity"] == "error" and finding["file"] == ADR and "History" in finding["message"]
    assert "main" in finding["message"]
    assert code == 1


def test_edit_with_a_history_entry(capsys, monkeypatch, project):
    edit_decision(project, ["2026-11-21, owner: accepted.", "2026-12-09, owner: a fixed time, since ..."])
    commit_all(project, "docs: edit the decision")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert adr_findings(out) == []


def test_renumbered_adr(capsys, monkeypatch, project):
    git(project, "mv", ADR, "docs/adr/A0112-x.md")
    write(project, "docs/adr/A0112-x.md", adr("A0112", history=["2026-11-21, owner: accepted."]))
    commit_all(project, "docs: renumber")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    [finding] = adr_findings(out)
    assert finding["file"] == "docs/adr/A0112-x.md" and finding["severity"] == "error"


def test_staged_edit_is_compared_with_head(capsys, monkeypatch, project):
    text = adr(history=["2026-11-21, owner: accepted."]).replace("C.\n", "Another context.\n")
    write(project, ADR, text)
    git(project, "add", ADR)
    _, out = run_check(project, capsys, monkeypatch, "--staged")
    [finding] = adr_findings(out)
    assert finding["file"] == ADR and finding["severity"] == "error" and "HEAD" in finding["message"]


def test_severity_by_level(capsys, monkeypatch, project):
    edit_decision(project, ["2026-11-21, owner: accepted."])
    set_level(project, "light")
    commit_all(project, "docs: edit the decision")
    code, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert [finding["severity"] for finding in adr_findings(out)] == ["warning"]
    assert [f for f in out["findings"] if f["severity"] == "error"] == []
    assert code == 0
    set_level(project, "strict")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert [finding["severity"] for finding in adr_findings(out)] == ["error"]


def test_adr_not_yet_accepted_or_front_matter_only(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "main")
    write(project, "docs/adr/A0013-y.md", adr("A0013", status="proposed", supersedes="A0004"))
    write(project, "docs/adr/A0004-z.md", adr("A0004"))
    commit_all(project, "docs: propose A0013")
    git(project, "checkout", "-q", "-B", "feat/x")
    write(project, "docs/adr/A0013-y.md", adr("A0013", status="proposed", supersedes="A0004", decision="Edited."))
    write(project, "docs/adr/A0004-z.md", adr("A0004", status="superseded", superseded_by="A0013"))
    commit_all(project, "docs: edit the proposal")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert adr_findings(out) == []


def test_no_earlier_state_given(capsys, monkeypatch, project):
    edit_decision(project, ["2026-11-21, owner: accepted."])
    _, out = run_check(project, capsys, monkeypatch)
    assert adr_findings(out) == []


# What is not there: a section added or deleted, a file that cannot be read, a deleted ADR, both inputs given


def test_history_section_added_with_one_entry(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "main")
    write(project, "docs/adr/A0004-z.md", adr("A0004"))
    commit_all(project, "docs: an ADR with no History")
    git(project, "checkout", "-q", "-B", "feat/x")
    write(project, "docs/adr/A0004-z.md", adr("A0004", decision="Edited.", history=["2026-12-09, owner: edited."]))
    commit_all(project, "docs: edit it")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert adr_findings(out) == []


def test_history_section_deleted(capsys, monkeypatch, project):
    text = adr()
    assert text != (project / ADR).read_text(encoding="utf-8")
    write(project, ADR, text)
    commit_all(project, "docs: drop the History")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    [finding] = adr_findings(out)
    assert finding["file"] == ADR


def test_earlier_file_that_cannot_be_read(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "main")
    write(project, "docs/adr/A0004-z.md", "no front matter\n")
    write(project, "docs/adr/A0005-z.md", adr("A0005").encode("utf-8") + b"\xff\xfe broken\n")
    commit_all(project, "docs: two unreadable ADRs")
    git(project, "checkout", "-q", "-B", "feat/x")
    write(project, "docs/adr/A0004-z.md", adr("A0004", decision="Edited."))
    write(project, "docs/adr/A0005-z.md", adr("A0005", decision="Edited."))
    commit_all(project, "docs: fix them")
    code, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert code in (0, 1)
    assert adr_findings(out) == []


def test_adr_deleted(capsys, monkeypatch, project):
    git(project, "rm", "-q", ADR)
    commit_all(project, "docs: delete the ADR")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert adr_findings(out) == []


def test_staged_before_the_first_commit(capsys, monkeypatch, tmp_path):
    """With no commit yet there is no earlier state: nothing was accepted before, so nothing is compared."""
    git(tmp_path, "init", "-q", "-b", "main")
    add_constitution(tmp_path)
    write(tmp_path, ADR, adr())
    git(tmp_path, "add", "-A")
    no_head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=tmp_path, capture_output=True)
    assert no_head.returncode != 0
    _, out = run_check(tmp_path, capsys, monkeypatch, "--staged")
    assert adr_findings(out) == []


def test_base_and_staged_compare_with_the_base(capsys, monkeypatch, project):
    edit_decision(project, ["2026-11-21, owner: accepted."])
    commit_all(project, "docs: edit the decision")
    write(project, "AGENTS.md", (project / "AGENTS.md").read_text(encoding="utf-8") + "\n")
    git(project, "add", "AGENTS.md")
    _, out = run_check(project, capsys, monkeypatch, "--staged")
    assert adr_findings(out) == []  # HEAD already holds the edit
    _, out = run_check(project, capsys, monkeypatch, "--staged", "--base", "main")
    [finding] = adr_findings(out)
    assert finding["file"] == ADR and "main" in finding["message"]


def test_base_that_moved_on_after_the_work_started(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "main")
    edit_decision(project, ["2026-11-21, owner: accepted.", "2026-12-09, owner: a fixed time."])
    commit_all(project, "docs: edit on main")
    git(project, "checkout", "-q", "feat/x")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert adr_findings(out) == []


def test_line_endings_alone_are_no_edit(capsys, monkeypatch, project):
    text = (project / ADR).read_text(encoding="utf-8")
    write(project, ADR, text.replace("\n", "\r\n").encode("utf-8"))
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert adr_findings(out) == []
