"""The `pre-commit` hook `keellay init` writes: where it goes, that a commit runs it, and what happens without git."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from keellay.cli import EXIT_NOT_IMPLEMENTED, main
from keellay.roles.scaffold import FILL_MARKER

IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty git repository named `Shop`, as the current folder."""
    root = tmp_path / "Shop"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root)
    return root


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def commit_everything(root):
    """`git add` and `git commit` with the `keellay` of this environment first on the PATH, as a user would have it."""
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, env=env)
    return subprocess.run(
        ["git", *IDENTITY, "commit", "-q", "-m", "Lay the method down"],
        cwd=root,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_init_writes_the_hook_after_the_rest(capsys, project):
    code, out = run(capsys, "init")
    assert code == 0
    hook = project / ".git" / "hooks" / "pre-commit"
    assert hook.is_file()
    assert "keellay check --staged" in hook.read_text(encoding="utf-8")
    assert ".git/hooks/pre-commit" in out["files"]
    assert out["warnings"] == []
    if os.name != "nt":
        assert os.access(hook, os.X_OK)


def test_a_commit_with_the_role_skeletons_not_filled_is_stopped(capsys, project):
    assert main(["init"]) == 0
    capsys.readouterr()
    result = commit_everything(project)
    assert result.returncode != 0, result
    output = result.stdout + result.stderr
    assert "fill marker" in output and '"check": "roles"' in output, output
    assert subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, capture_output=True).returncode != 0


def test_a_commit_with_the_role_skills_filled_goes_through(capsys, project):
    assert main(["init"]) == 0
    capsys.readouterr()
    for skill in (project / ".agents" / "skills").glob("*/SKILL.md"):
        lines = skill.read_text(encoding="utf-8").split("\n")
        filled = ["Filled for this project." if line.startswith(FILL_MARKER) else line for line in lines]
        assert filled != lines, f"{skill} held no fill marker to replace"
        skill.write_text("\n".join(filled), encoding="utf-8", newline="\n")
    result = commit_everything(project)
    assert result.returncode == 0, result.stdout + result.stderr
    assert subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, capture_output=True).returncode == 0


def test_the_hook_goes_where_core_hooks_path_points(capsys, project):
    subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=project, check=True)
    code, out = run(capsys, "init")
    assert code == 0, out
    assert (project / ".githooks" / "pre-commit").is_file()
    assert not (project / ".git" / "hooks" / "pre-commit").exists()
    assert ".githooks/pre-commit" in out["files"]


def test_a_hook_already_there_is_a_strong_sign(capsys, project):
    hook = project / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nmake lint\n", encoding="utf-8")
    code, out = run(capsys, "init", "--confirmed")
    assert code == EXIT_NOT_IMPLEMENTED
    assert out["confidence"] == "low"
    assert [sign["path"] for sign in out["found"]] == [".git/hooks/pre-commit"]
    assert hook.read_text(encoding="utf-8") == "#!/bin/sh\nmake lint\n"
    assert not (project / ".keellay").exists()


def test_outside_git_everything_but_the_hook_is_written_with_a_warning(capsys, tmp_path, monkeypatch):
    root = tmp_path / "Shop"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    code, out = run(capsys, "init")
    assert code == 0
    assert out["status"] == "ok"
    assert (root / "docs" / "constitution.md").is_file()
    assert (root / ".keellay" / "config.toml").is_file()
    assert not (root / ".git").exists()
    assert not any("pre-commit" in path for path in out["files"])
    assert len(out["warnings"]) == 1 and "hook" in out["warnings"][0]
