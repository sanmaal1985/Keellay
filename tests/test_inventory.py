"""`keellay inventory`: what an existing project holds, by kind, and that it writes nothing."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from keellay.cli import EXIT_CONFIG_ERROR, main


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty git repository named `Shop`, as the current folder."""
    root = tmp_path / "Shop"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def outside_git(tmp_path, monkeypatch):
    """A folder named `Shop` in no git repository, as the current folder."""
    root = tmp_path / "Shop"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    return root


def put(root, path, text=None):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    # A config must parse as TOML; any other file only has to exist.
    default = 'level = "light"\n' if path.endswith(".toml") else "Some text.\n"
    target.write_text(default if text is None else text, encoding="utf-8")


def run(capsys, *argv):
    code = main(["inventory", *argv])
    return code, json.loads(capsys.readouterr().out)


def found(capsys):
    code, out = run(capsys)
    assert code == 0, out
    assert out["status"] == "ok"
    return [(item["path"], item["kind"]) for item in out["found"]]


def snapshot(root):
    """Every file under the root with its bytes, the git index and hooks among them."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}


@pytest.mark.parametrize(
    ("path", "item", "kind"),
    [
        ("AGENTS.md", "AGENTS.md", "agent"),
        ("CLAUDE.md", "CLAUDE.md", "agent"),
        ("app/CLAUDE.local.md", "app/CLAUDE.local.md", "agent"),
        ("GEMINI.md", "GEMINI.md", "agent"),
        (".cursorrules", ".cursorrules", "agent"),
        (".windsurfrules", ".windsurfrules", "agent"),
        (".clinerules", ".clinerules", "agent"),
        (".github/copilot-instructions.md", ".github/copilot-instructions.md", "agent"),
        ("rules/style.mdc", "rules/style.mdc", "agent"),
        (".cursor/rules/style.mdc", ".cursor", "agent"),
        (".windsurf/rules.md", ".windsurf", "agent"),
        (".github/instructions/tests.instructions.md", ".github/instructions", "agent"),
        (".claude/settings.json", ".claude", "agent"),
        (".claude/skills/review/SKILL.md", ".claude/skills", "skills"),
        (".claude/commands/ship.md", ".claude/commands", "skills"),
        (".claude/agents/tester.md", ".claude/agents", "skills"),
        (".agents/skills/review/SKILL.md", ".agents/skills", "skills"),
        ("docs/adr/0001-database.md", "docs/adr", "decisions"),
        ("Decisions/0001-database.md", "Decisions", "decisions"),
        (".specify/memory/constitution.md", ".specify", "sdd"),
        ("openspec/project.md", "openspec", "sdd"),
        (".kiro/steering/product.md", ".kiro", "sdd"),
        (".bmad-core/core-config.yaml", ".bmad-core", "sdd"),
        ("_bmad/config.yaml", "_bmad", "sdd"),
        ("_bmad-output/prd.md", "_bmad-output", "sdd"),
        ("agent-os/product/mission.md", "agent-os", "sdd"),
        (".pre-commit-config.yaml", ".pre-commit-config.yaml", "hooks"),
        ("lefthook.yml", "lefthook.yml", "hooks"),
        ("lefthook.yaml", "lefthook.yaml", "hooks"),
        (".husky/pre-commit", ".husky", "hooks"),
        (".github/workflows/build.yml", ".github/workflows", "ci"),
        (".circleci/config.yml", ".circleci", "ci"),
        (".gitlab-ci.yml", ".gitlab-ci.yml", "ci"),
        ("azure-pipelines.yml", "azure-pipelines.yml", "ci"),
        ("bitbucket-pipelines.yml", "bitbucket-pipelines.yml", "ci"),
        ("Jenkinsfile", "Jenkinsfile", "ci"),
        (".keellay/config.toml", ".keellay", "keellay"),
        ("docs/changes/README.md", "docs/changes", "keellay"),
        ("docs/notes.md", "docs/notes.md", "markdown"),
        ("README.md", "README.md", "markdown"),
    ],
)
def test_each_known_place_is_found_with_its_kind(capsys, project, path, item, kind):
    put(project, path)
    assert found(capsys) == [(item, kind)]


def test_names_are_matched_in_any_case(capsys, project):
    put(project, "Claude.md")
    put(project, ".GitHub/Workflows/build.yml")
    put(project, "OpenSpec/project.md")
    assert found(capsys) == [("Claude.md", "agent"), ("OpenSpec", "sdd"), (".GitHub/Workflows", "ci")]


def test_a_file_inside_a_listed_folder_is_not_listed_again(capsys, project):
    put(project, ".claude/skills/review/SKILL.md")
    put(project, ".claude/skills/review/references/style.md")
    put(project, ".claude/settings.json")
    put(project, ".claude/rules/style.md")
    put(project, "docs/adr/0001-database.md")
    put(project, "docs/adr/README.md")
    assert found(capsys) == [(".claude", "agent"), (".claude/skills", "skills"), ("docs/adr", "decisions")]


def test_another_tool_s_folder_holds_its_own_decisions(capsys, project):
    put(project, "openspec/adr/0001-format.md")
    put(project, "openspec/project.md")
    put(project, ".claude/decisions/0001-model.md")
    assert found(capsys) == [(".claude", "agent"), ("openspec", "sdd")]


def test_the_layout_s_paths_are_matched_in_any_case(capsys, project):
    put(project, "Docs/Changes/README.md")
    assert found(capsys) == [("Docs/Changes", "keellay")]


def test_the_project_s_own_decisions_come_before_the_section_keellay_would_use(capsys, project):
    put(project, "docs/adr/0001-database.md")
    assert found(capsys) == [("docs/adr", "decisions")]


def test_a_section_mapped_in_the_config_is_a_keellay_path(capsys, project):
    put(project, ".keellay/config.toml", '[sections]\nchanges = "plans"\n')
    put(project, "plans/README.md")
    put(project, "docs/changes/old.md")
    assert found(capsys) == [(".keellay", "keellay"), ("plans", "keellay"), ("docs/changes/old.md", "markdown")]


def test_code_is_not_listed(capsys, project):
    put(project, "lib/main.dart")
    put(project, "pubspec.yaml")
    put(project, "src/decisions/rules.py")
    put(project, "openspec.py")
    assert found(capsys) == []


def test_files_git_ignores_are_not_listed(capsys, project):
    put(project, ".gitignore", "build/\n")
    put(project, "build/notes.md")
    put(project, "build/CLAUDE.md")
    assert found(capsys) == []


def test_outside_git_other_projects_files_are_not_listed(capsys, outside_git):
    put(outside_git, "node_modules/some-package/README.md")
    put(outside_git, ".venv/lib/CLAUDE.md")
    put(outside_git, "venv/notes.md")
    put(outside_git, "CLAUDE.md")
    assert found(capsys) == [("CLAUDE.md", "agent")]


def test_an_empty_agents_md_is_not_listed(capsys, project):
    put(project, "AGENTS.md", "  \n")
    assert found(capsys) == []


def test_a_tracked_agents_md_deleted_from_disk_is_not_listed(capsys, project):
    put(project, "AGENTS.md")
    subprocess.run(["git", "add", "AGENTS.md"], cwd=project, check=True)
    (project / "AGENTS.md").unlink()
    assert found(capsys) == []


def test_a_hook_sample_is_not_listed(capsys, project):
    hooks = project / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    (hooks / "pre-commit.sample").write_text("#!/bin/sh\n", encoding="utf-8")
    (hooks / "commit-msg").write_text("#!/bin/sh\n", encoding="utf-8")
    assert [item for item in found(capsys) if item[1] == "hooks"] == [(".git/hooks/commit-msg", "hooks")]


def test_hooks_are_found_where_git_runs_them(capsys, project):
    subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=project, check=True)
    (project / ".git" / "hooks").mkdir(parents=True, exist_ok=True)
    (project / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")
    put(project, ".githooks/pre-push", "#!/bin/sh\n")
    assert found(capsys) == [(".githooks/pre-push", "hooks")]


def test_a_project_with_an_agent_s_setup_and_its_own_decisions(capsys, project):
    for path in [
        "CLAUDE.md",
        ".claude/skills/review/SKILL.md",
        "docs/adr/0001-database.md",
        ".github/workflows/build.yml",
        "docs/notes.md",
        "lib/main.dart",
    ]:
        put(project, path)
    code, out = run(capsys)
    assert code == 0
    assert [(item["path"], item["kind"]) for item in out["found"]] == [
        ("CLAUDE.md", "agent"),
        (".claude/skills", "skills"),
        ("docs/adr", "decisions"),
        (".github/workflows", "ci"),
        ("docs/notes.md", "markdown"),
    ]
    assert all(item["what"] for item in out["found"])


def test_an_empty_project_lists_nothing(capsys, project):
    code, out = run(capsys)
    assert code == 0
    assert out["status"] == "ok"
    assert out["found"] == []


def test_inventory_writes_nothing(capsys, project):
    for path in ["CLAUDE.md", ".claude/settings.json", "docs/adr/0001-database.md", "AGENTS.md"]:
        put(project, path)
    subprocess.run(["git", "add", "CLAUDE.md"], cwd=project, check=True)
    before = snapshot(project)
    assert found(capsys)
    assert snapshot(project) == before


def test_outside_git_inventory_lists_and_writes_nothing(capsys, outside_git):
    put(outside_git, "CLAUDE.md")
    put(outside_git, "docs/adr/0001-database.md")
    before = snapshot(outside_git)
    assert found(capsys) == [("CLAUDE.md", "agent"), ("docs/adr", "decisions")]
    assert snapshot(outside_git) == before


def test_git_that_cannot_list_the_files_is_an_error(capsys, project, monkeypatch):
    real_run = subprocess.run

    def failing_ls_files(args, **kwargs):
        if "ls-files" in args:
            return subprocess.CompletedProcess(args, 128, b"", b"fatal: index file corrupt")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", failing_ls_files)
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "git could not list" in out["message"]


def test_git_that_cannot_tell_where_the_hooks_are_is_an_error(capsys, project, monkeypatch):
    real_run = subprocess.run

    def failing_rev_parse(args, **kwargs):
        if "--git-path" in args:
            return subprocess.CompletedProcess(args, 128, "", "fatal: not a git repository")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", failing_rev_parse)
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert "hooks" in out["message"]


def test_outside_git_a_folder_that_cannot_be_listed_is_an_error(capsys, outside_git, monkeypatch):
    put(outside_git, "locked/notes.md")
    real_scandir = os.scandir

    def locked_scandir(path):
        if Path(path).name == "locked":
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", locked_scandir)
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "locked" in out["message"] and "cannot be listed" in out["message"]


def test_a_hooks_folder_that_cannot_be_listed_is_an_error(capsys, project, monkeypatch):
    (project / ".git" / "hooks").mkdir(parents=True, exist_ok=True)
    real_iterdir = Path.iterdir

    def locked_iterdir(path):
        if path.name == "hooks":
            raise PermissionError(13, "Permission denied", str(path))
        return real_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", locked_iterdir)
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert ".git/hooks" in out["message"] and "cannot be listed" in out["message"]


def test_an_agents_md_that_is_not_utf8_is_an_error(capsys, project):
    (project / "AGENTS.md").write_bytes(b"\xff\xfe\x00not utf-8")
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert "AGENTS.md" in out["message"] and "UTF-8" in out["message"]


def test_an_agents_md_the_disk_refuses_to_read_is_an_error(capsys, project, monkeypatch):
    put(project, "AGENTS.md")
    real_read_bytes = Path.read_bytes

    def refusing_read_bytes(path):
        if path.name == "AGENTS.md":
            raise PermissionError(13, "Permission denied", str(path))
        return real_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", refusing_read_bytes)
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert "AGENTS.md cannot be read" in out["message"]
