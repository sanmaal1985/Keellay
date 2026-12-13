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


def test_a_folder_s_kind_does_not_depend_on_the_order_of_its_files(capsys, project):
    # `.gitkeep` sorts before the ADR and matches only the layout's `docs/adr`.
    put(project, "docs/adr/.gitkeep", "")
    put(project, "docs/adr/0001-database.md")
    put(project, "docs/adr/zz-notes.txt")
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


def test_a_hooks_folder_that_is_not_there_lists_no_hook(capsys, project):
    subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=project, check=True)
    assert not (project / ".githooks").exists()
    code, out = run(capsys)
    assert code == 0, out
    assert out["found"] == []
    assert "hook" in out["missing"]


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


# The target: what the method expects at the level, present or missing.

LIGHT_PARTS = [
    "config",
    "constitution",
    "agents-line",
    "prd",
    "ideas-index",
    "changes-index",
    "adr-index",
    "lessons-index",
    "roles",
    "hook",
]
STANDARD_PARTS = [*LIGHT_PARTS[:5], "specs-index", *LIGHT_PARTS[5:], "ci"]


def parts(out):
    return {part["part"]: part for part in out["target"]}


def test_an_empty_project_misses_every_part_of_level_light(capsys, project):
    code, out = run(capsys)
    assert code == 0
    assert out["level"] == "light"
    assert [part["part"] for part in out["target"]] == LIGHT_PARTS
    assert out["missing"] == LIGHT_PARTS
    assert all(part["present"] is False and part["what"] for part in out["target"])


def test_level_standard_adds_the_specs_index_and_ci(capsys, project):
    code, out = run(capsys, "--level", "standard")
    assert code == 0
    assert out["level"] == "standard"
    assert [part["part"] for part in out["target"]] == STANDARD_PARTS
    assert parts(out)["specs-index"]["path"] == "docs/specs/README.md"
    assert parts(out)["ci"]["path"] is None


def test_the_level_comes_from_the_option_then_the_config_then_light(capsys, project):
    assert run(capsys)[1]["level"] == "light"
    put(project, ".keellay/config.toml", 'level = "strict"\n')
    assert run(capsys)[1]["level"] == "strict"
    assert run(capsys, "--level", "light")[1]["level"] == "light"
    put(project, ".keellay/config.toml", "[sections]\n")
    assert run(capsys)[1]["level"] == "light"


def test_an_existing_project_before_the_move(capsys, project):
    put(project, "CLAUDE.md")
    put(project, "docs/adr/0001-database.md")
    code, out = run(capsys)
    assert code == 0
    assert out["level"] == "light"
    assert out["missing"] == LIGHT_PARTS


def test_a_section_mapped_in_place_is_present(capsys, project):
    put(project, "CLAUDE.md")
    put(project, "decisions/0001-database.md")
    put(project, "decisions/README.md")
    put(project, ".keellay/config.toml", '[sections]\nadr = "decisions"\n')
    code, out = run(capsys)
    assert code == 0
    assert parts(out)["adr-index"] == {
        "part": "adr-index",
        "path": "decisions/README.md",
        "present": True,
        "what": parts(out)["adr-index"]["what"],
    }
    assert "config" not in out["missing"] and "adr-index" not in out["missing"]


def test_a_section_switched_off_has_no_path(capsys, project):
    put(project, ".keellay/config.toml", "[sections]\nlessons = false\n")
    code, out = run(capsys)
    assert code == 0
    assert parts(out)["lessons-index"]["path"] is None
    assert "lessons-index" in out["missing"]


def test_agents_md_without_the_link_misses_the_agents_line(capsys, project):
    put(project, "docs/constitution.md")
    put(project, "AGENTS.md", "Read docs/constitution.md first.\n")
    assert "agents-line" in run(capsys)[1]["missing"]
    put(project, "AGENTS.md", "Before any work, read [docs/constitution.md](docs/constitution.md) and follow it.\n")
    out = run(capsys)[1]
    assert parts(out)["agents-line"]["present"] is True
    assert "constitution" not in out["missing"]


def test_roles_are_present_only_when_all_four_skills_are_there(capsys, project):
    put(project, ".keellay/config.toml", '[roles]\nskills = ".agents/skills"\nprefix = "shop"\n')
    for role in ["product-owner", "architect", "developer"]:
        put(project, f".agents/skills/shop-{role}/SKILL.md")
    out = run(capsys)[1]
    assert parts(out)["roles"]["path"] == ".agents/skills"
    assert "roles" in out["missing"]
    put(project, ".agents/skills/shop-manager/SKILL.md")
    assert "roles" not in run(capsys)[1]["missing"]


def test_roles_without_a_skills_folder_have_no_path(capsys, project):
    assert parts(run(capsys)[1])["roles"]["path"] is None


@pytest.mark.parametrize(
    "hook", [".git/hooks/pre-commit", ".pre-commit-config.yaml", "lefthook.yml", ".husky/pre-commit"]
)
def test_a_hook_that_runs_the_check_is_present(capsys, project, hook):
    put(project, hook, "run: keellay check --staged\n")
    hook_part = parts(run(capsys)[1])["hook"]
    assert hook_part["present"] is True
    assert hook_part["path"] == hook


@pytest.mark.parametrize("text", ["", "#!/bin/sh\nnpm test\n"])
def test_a_hook_that_does_not_run_the_check_is_missing(capsys, project, text):
    put(project, ".git/hooks/pre-commit", text)
    put(project, ".pre-commit-config.yaml", text)
    hook_part = parts(run(capsys)[1])["hook"]
    assert hook_part == {"part": "hook", "path": ".git/hooks/pre-commit", "present": False, "what": hook_part["what"]}


def test_outside_git_the_hook_has_no_path(capsys, outside_git):
    assert parts(run(capsys)[1])["hook"]["path"] is None


def test_a_workflow_that_runs_the_check_is_present(capsys, project):
    put(project, ".github/workflows/build.yml", "steps:\n  - run: npm test\n")
    put(project, ".github/workflows/rules.yml", "steps:\n  - run: keellay check\n")
    ci = parts(run(capsys, "--level", "standard")[1])["ci"]
    assert ci["present"] is True and ci["path"] == ".github/workflows/rules.yml"


def test_a_workflow_without_the_check_leaves_ci_missing(capsys, project):
    put(project, ".github/workflows/build.yml", "")
    assert "ci" in run(capsys, "--level", "standard")[1]["missing"]


def test_a_workflows_folder_that_cannot_be_listed_is_an_error(capsys, project, monkeypatch):
    put(project, ".github/workflows/build.yml")
    real_iterdir = Path.iterdir

    def locked_iterdir(path):
        if path.name == "workflows":
            raise PermissionError(13, "Permission denied", str(path))
        return real_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", locked_iterdir)
    code, out = run(capsys, "--level", "standard")
    assert code == EXIT_CONFIG_ERROR
    assert ".github/workflows" in out["message"] and "cannot be listed" in out["message"]


def test_a_section_in_a_neighbouring_repository_counts_there(capsys, project):
    # A project may keep a section in a repository beside it; its part is present when the file is there.
    put(project.parent, "specs-repo/docs/specs/README.md")
    put(project, ".keellay/config.toml", '[sections]\nspecs = "../specs-repo/docs/specs"\n')
    specs = parts(run(capsys, "--level", "standard")[1])["specs-index"]
    assert specs["path"] == "../specs-repo/docs/specs/README.md"
    assert specs["present"] is True


@pytest.mark.parametrize("level", ["light", "standard", "strict"])
def test_a_project_laid_down_by_init_misses_nothing(capsys, project, level):
    assert main(["init", "--level", level]) == 0
    capsys.readouterr()
    code, out = run(capsys)
    assert code == 0
    assert out["level"] == level
    assert out["missing"] == []


def test_a_hook_that_cannot_be_read_is_an_error(capsys, project):
    (project / ".git" / "hooks").mkdir(parents=True, exist_ok=True)
    (project / ".git" / "hooks" / "pre-commit").write_bytes(b"\xff\xfe\x00not utf-8")
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert ".git/hooks/pre-commit" in out["message"] and "UTF-8" in out["message"]


def test_an_invalid_config_is_an_error(capsys, project):
    put(project, ".keellay/config.toml", "level = \n")
    code, out = run(capsys)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert ".keellay/config.toml" in out["message"]


def test_an_unknown_level_is_an_error(capsys, project):
    code, out = run(capsys, "--level", "heavy")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "heavy" in out["message"]
