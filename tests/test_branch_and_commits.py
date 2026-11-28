"""Scenarios of REQ-check-017, REQ-check-020, REQ-check-021 and the git inputs of REQ-check-008 as tests: the commits
after a base, the branch and the message file, the `branch` check and the fix lines of the `commits` check."""

import json
import subprocess
from pathlib import Path

import pytest

from keellay.checks import work
from keellay.checks.work import read_work
from keellay.cli import main
from tests.helpers import add_constitution

FIX_BODY = "Current: the session never ends.\nExpected: it ends after the timeout.\nUnchanged: active sessions stay."


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, encoding="utf-8")
    return result.stdout


def commit(root: Path, message: str) -> None:
    git(root, "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", message)


def write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")


def plan(change_id: str) -> str:
    return f"---\nid: {change_id}\ntitle: T\npath: change\nstatus: draft\n---\n\n# T\n"


def run_check(root: Path, capsys, monkeypatch, *args: str):
    monkeypatch.chdir(root)
    code = main(["check", *args])
    return code, json.loads(capsys.readouterr().out)


def found(out, *checks: str):
    return [finding for finding in out["findings"] if finding["check"] in checks]


@pytest.fixture
def project(tmp_path):
    """A clean project in a git repository on branch `main`, with one commit."""
    git(tmp_path, "init", "-q", "-b", "main")
    add_constitution(tmp_path)
    commit(tmp_path, "chore: start")
    return tmp_path


def set_level(root: Path, level: str) -> None:
    write(root, ".keellay/config.toml", f'level = "{level}"\n')


# REQ-check-017


def test_no_inputs_given(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "fix: end idle sessions\n\nNo lines here.")
    git(project, "checkout", "-q", "--detach")
    _, out = run_check(project, capsys, monkeypatch)
    assert found(out, "branch", "commits", "message") == []


def test_not_a_git_repository(capsys, monkeypatch, tmp_path):
    add_constitution(tmp_path)
    code, out = run_check(tmp_path, capsys, monkeypatch)
    assert code == 0 and out == {"command": "check", "status": "ok", "findings": []}
    code, out = run_check(tmp_path, capsys, monkeypatch, "--branch", "work-in-progress")
    assert code == 0 and out["status"] == "ok"
    # The branch needs no git history, so a branch given by the caller is still checked.
    assert [finding["check"] for finding in out["findings"]] == ["branch"]


def test_current_branch_is_read_from_the_repository(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "work-in-progress")
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = found(out, "branch")
    assert "work-in-progress" in finding["message"]


# REQ-check-008: git inputs


def test_base_that_does_not_exist(capsys, monkeypatch, project):
    code, out = run_check(project, capsys, monkeypatch, "--base", "no-such-ref")
    assert code == 2 and out["status"] == "error" and "no-such-ref" in out["message"]
    assert "findings" not in out


def test_base_outside_git(capsys, monkeypatch, tmp_path):
    add_constitution(tmp_path)
    code, out = run_check(tmp_path, capsys, monkeypatch, "--base", "main")
    assert code == 2 and out["status"] == "error" and "--base" in out["message"]


def test_message_file_that_cannot_be_read(capsys, monkeypatch, project):
    code, out = run_check(project, capsys, monkeypatch, "--message", "no-such-file.txt")
    assert code == 2 and out["status"] == "error" and "no-such-file.txt" in out["message"]


# REQ-check-020


def test_branch_names_a_change_that_does_not_exist(capsys, monkeypatch, project):
    set_level(project, "strict")
    write(project, "docs/changes/C0041-y/plan.md", plan("C0041-y"))
    write(project, "docs/changes/README.md", "# Changes\n\n| ID | Title | Path | Status |\n|---|---|---|---|\n")
    _, out = run_check(project, capsys, monkeypatch, "--branch", "feat/C0042-x")
    [finding] = found(out, "branch")
    assert finding["severity"] == "error" and "C0042-x" in finding["message"]
    assert finding["file"] == "docs/changes"


@pytest.mark.parametrize("folder", ["docs/changes/C0042-x", "docs/changes/archive/C0042-x"])
def test_branch_names_an_open_or_archived_change(capsys, monkeypatch, project, folder):
    set_level(project, "strict")
    write(project, f"{folder}/plan.md", plan("C0042-x"))
    _, out = run_check(project, capsys, monkeypatch, "--branch", "feat/C0042-x")
    assert found(out, "branch") == []


@pytest.mark.parametrize(("level", "severity"), [("light", "advice"), ("standard", "warning"), ("strict", "error")])
def test_severity_by_level(capsys, monkeypatch, project, level, severity):
    set_level(project, level)
    _, out = run_check(project, capsys, monkeypatch, "--branch", "work-in-progress")
    [finding] = found(out, "branch")
    assert finding["severity"] == severity and "work-in-progress" in finding["message"]


@pytest.mark.parametrize("branch", ["ci/ci-ok", "main", "master", "docs/0007-old-number-form"])
def test_branch_without_a_change(capsys, monkeypatch, project, branch):
    set_level(project, "strict")
    write(project, "docs/changes/C0041-y/plan.md", plan("C0041-y"))
    _, out = run_check(project, capsys, monkeypatch, "--branch", branch)
    assert found(out, "branch") == []


@pytest.mark.parametrize("branch", ["feature/C0042-x", "feat/C0042", "feat/Some-Topic", "feat/"])
def test_branch_of_another_shape(capsys, monkeypatch, project, branch):
    _, out = run_check(project, capsys, monkeypatch, "--branch", branch)
    [finding] = found(out, "branch")
    assert finding["severity"] == "warning"


def test_plans_in_another_repository(capsys, monkeypatch, project):
    set_level(project, "strict")
    write(project, "docs/changes/C0041-y/delta/check.md", "---\ncapability: check\n---\n\n# Delta: check\n")
    _, out = run_check(project, capsys, monkeypatch, "--branch", "feat/C0042-x")
    assert found(out, "branch") == []


def test_changes_section_outside_the_root(capsys, monkeypatch, project):
    set_level(project, "strict")
    write(project, ".keellay/config.toml", 'level = "strict"\n\n[sections]\nchanges = "../plans/changes"\n')
    _, out = run_check(project, capsys, monkeypatch, "--branch", "feat/C0042-x")
    assert found(out, "branch") == []


# REQ-check-021


def test_fix_without_the_lines(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "fix: end idle sessions\n\nCurrent: the session never ends.\nExpected: it ends after the timeout.")
    code, out = run_check(project, capsys, monkeypatch, "--base", "main")
    [finding] = found(out, "commits")
    assert code == 1 and finding["severity"] == "error"
    assert "Unchanged" in finding["message"] and "Current" not in finding["message"].split("missing:")[1]


def test_fix_with_the_lines(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "test: a failing test for idle sessions")
    commit(project, f"fix: end idle sessions\n\n{FIX_BODY}")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert found(out, "commits") == []


def test_fix_lines_spread_over_commits_are_not_enough(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "fix: part one\n\nCurrent: the session never ends.\nExpected: it ends after the timeout.")
    commit(project, "fix: part two\n\nUnchanged: active sessions stay.")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert len(found(out, "commits")) == 1


def test_a_fix_line_needs_text(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "fix: end idle sessions\n\nCurrent: the session never ends.\nExpected: it ends.\nUnchanged:")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    [finding] = found(out, "commits")
    assert "Unchanged" in finding["message"]


def test_fix_lines_only_on_a_fix_branch(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "feat/C0042-x")
    commit(project, "feat: something new")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert found(out, "commits") == []


def test_branch_given_overrides_the_checked_out_one(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "feat/C0042-x")
    commit(project, "fix: end idle sessions")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main", "--branch", "fix/session-expiry")
    assert len(found(out, "commits")) == 1


# The inputs with --staged


def test_inputs_work_with_staged(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "fix: end idle sessions")
    code, out = run_check(project, capsys, monkeypatch, "--staged", "--base", "main")
    assert code == 1 and len(found(out, "commits")) == 1


def test_message_file_is_read(capsys, monkeypatch, project, tmp_path_factory):
    message = tmp_path_factory.mktemp("message") / "pr.txt"
    message.write_text("feat: a title\n\nA description.\n", encoding="utf-8")
    code, out = run_check(project, capsys, monkeypatch, "--message", str(message))
    assert code == 0 and out["status"] == "ok"


def test_staged_with_branch_and_message(capsys, monkeypatch, project, tmp_path_factory):
    message = tmp_path_factory.mktemp("message") / "pr.txt"
    message.write_text("feat: a title\n", encoding="utf-8")
    code, out = run_check(
        project, capsys, monkeypatch, "--staged", "--branch", "work-in-progress", "--message", str(message)
    )
    [finding] = found(out, "branch")
    assert code == 0 and "work-in-progress" in finding["message"]


# Where git cannot run, or a history is unusual


def test_without_git_installed(capsys, monkeypatch, tmp_path):
    add_constitution(tmp_path)

    def no_git(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", no_git)
    code, out = run_check(tmp_path, capsys, monkeypatch)
    assert code == 0 and out == {"command": "check", "status": "ok", "findings": []}
    code, out = run_check(tmp_path, capsys, monkeypatch, "--base", "main")
    assert code == 2 and "--base" in out["message"]


def test_fix_branch_with_no_commit_after_the_base(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    _, out = run_check(project, capsys, monkeypatch, "--base", "HEAD")
    assert found(out, "commits") == []


def commit_from_file(root: Path, message: str, newline: str = "\n") -> None:
    path = root.parent / f"{root.name}-message.txt"
    path.write_text(message, encoding="utf-8", newline=newline)
    git(
        root,
        "-c",
        "user.name=T",
        "-c",
        "user.email=t@example.invalid",
        "commit",
        "-q",
        "--allow-empty",
        "-F",
        str(path),
    )


def test_log_that_does_not_split_into_whole_commits(capsys, monkeypatch, project):
    def broken_git(root, *args):
        return "0123abc\n" if args[0] == "rev-parse" else "a\0b\0"

    monkeypatch.setattr(work, "_git", broken_git)
    code, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert code == 2 and out["status"] == "error" and "git log" in out["message"]


@pytest.mark.parametrize("odd", ["\x1e", "\x1f", "\x1e\x1f"])
def test_control_characters_in_a_message(project, odd):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit_from_file(project, f"fix: odd {odd} subject\n\nCurrent: {odd} the session never ends.\n")
    commit_from_file(project, f"fix: end idle sessions\n\n{FIX_BODY}\n")
    work = read_work(project, True, "main", None, None)
    assert work.commits is not None
    assert [commit.subject for commit in work.commits] == ["fix: end idle sessions", f"fix: odd {odd} subject"]
    assert odd in work.commits[1].body


def test_crlf_body(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit_from_file(project, f"fix: end idle sessions\n\n{FIX_BODY}\n", newline="\r\n")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert found(out, "commits") == []


def test_branch_given_with_a_detached_head(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    commit(project, "fix: end idle sessions")
    git(project, "checkout", "-q", "--detach")
    _, out = run_check(project, capsys, monkeypatch, "--base", "main", "--branch", "fix/session-expiry")
    assert len(found(out, "commits")) == 1


def test_merge_commit_in_the_range(capsys, monkeypatch, project):
    git(project, "checkout", "-q", "-b", "fix/session-expiry")
    git(project, "checkout", "-q", "-b", "side")
    commit(project, "test: a failing test for idle sessions")
    git(project, "checkout", "-q", "fix/session-expiry")
    message = f"fix: merge the side branch\n\n{FIX_BODY}"
    git(
        project,
        "-c",
        "user.name=T",
        "-c",
        "user.email=t@example.invalid",
        "merge",
        "-q",
        "--no-ff",
        "-m",
        message,
        "side",
    )
    _, out = run_check(project, capsys, monkeypatch, "--base", "main")
    assert found(out, "commits") == []
