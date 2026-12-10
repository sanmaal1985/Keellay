"""`keellay init` in a new project: what it lays down, what it refuses, and that the result passes `keellay check`."""

import json
import subprocess

import pytest
import yaml

from keellay.cli import EXIT_CONFIG_ERROR, EXIT_NOT_IMPLEMENTED, main
from keellay.method_files import method_dir

SECTION_INDEXES = ["docs/product", "docs/specs", "docs/changes", "docs/adr", "docs/lessons"]
CORE_ROLES = ["product-owner", "architect", "developer", "manager"]
AGENTS_LINE = "Before any work, read [docs/constitution.md](docs/constitution.md) and follow it."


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


def all_files(root):
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if ".git" not in path.parts)


def test_init_lays_down_the_layout_for_standard(capsys, project):
    code, out = run(capsys, "init")
    assert code == 0
    assert out["status"] == "ok"
    assert out["level"] == "standard"
    assert 'level = "standard"' in (project / ".keellay" / "config.toml").read_text(encoding="utf-8")
    assert (project / "docs" / "constitution.md").is_file()
    assert (project / "AGENTS.md").is_file()
    for section in SECTION_INDEXES:
        assert (project / section / "README.md").is_file(), section
    for path in out["files"]:
        assert (project / path).exists(), path
    assert {"docs/constitution.md", "AGENTS.md", ".keellay/config.toml", "docs/product/prd.md"} <= set(out["files"])


def test_init_at_level_light_leaves_out_the_specs(capsys, project):
    code, out = run(capsys, "init", "--level", "light")
    assert code == 0
    assert 'level = "light"' in (project / ".keellay" / "config.toml").read_text(encoding="utf-8")
    assert not (project / "docs" / "specs").exists()
    assert not any(path.startswith("docs/specs") for path in out["files"])


@pytest.mark.parametrize("level", ["light", "standard", "strict"])
def test_check_after_init_finds_only_the_fill_markers_of_the_roles(capsys, project, level):
    assert main(["init", "--level", level]) == 0
    capsys.readouterr()
    main(["check"])
    findings = json.loads(capsys.readouterr().out)["findings"]
    assert findings, "the role skeletons still hold their fill markers"
    assert all(finding["check"] == "roles" and "fill marker" in finding["message"] for finding in findings), findings


def test_constitution_has_its_sections_the_three_rules_and_the_project_name(capsys, project):
    assert main(["init"]) == 0
    text = (project / "docs" / "constitution.md").read_text(encoding="utf-8")
    meta = yaml.safe_load(text.split("---")[1])
    assert meta["project"] == "Shop"
    assert "# Constitution: Shop" in text
    for title in ("Project", "Owner", "Read first", "Rules"):
        assert f"\n## {title}\n" in text
    rules = text.split("\n## Rules\n")[1]
    assert "after reading or checking" in rules
    assert "one recommendation" in rules
    assert "end of the message" in rules


def test_a_project_name_yaml_would_cut_is_quoted_in_front_matter(capsys, tmp_path, monkeypatch):
    # Unquoted, ` #` starts a YAML comment and the name would end at `Shop`; a `:` would too, but Windows refuses it.
    root = tmp_path / "Shop #2"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    assert main(["init"]) == 0
    for path, key in (("docs/constitution.md", "project"), ("docs/product/prd.md", "product")):
        text = (root / path).read_text(encoding="utf-8")
        assert yaml.safe_load(text.split("---")[1])[key] == "Shop #2"


def test_agents_md_already_there_keeps_its_own_text(capsys, project):
    (project / "AGENTS.md").write_bytes(b"Run the tests with make test.\r\n")
    code, _ = run(capsys, "init")
    assert code == 0
    text = (project / "AGENTS.md").read_bytes().decode("utf-8")
    assert text.startswith("Run the tests with make test.\r\n")
    assert AGENTS_LINE in text
    assert "\n" not in text.replace("\r\n", "")


def test_empty_agents_md_gets_the_line(capsys, project):
    (project / "AGENTS.md").write_text("", encoding="utf-8")
    assert main(["init"]) == 0
    assert (project / "AGENTS.md").read_text(encoding="utf-8").startswith(AGENTS_LINE)


def test_agents_md_that_already_has_the_line_gets_it_once(capsys, project, method_line):
    text = "Own text.\n\n" + method_line
    (project / "AGENTS.md").write_text(text, encoding="utf-8")
    assert main(["init"]) == 0
    assert (project / "AGENTS.md").read_text(encoding="utf-8") == text


@pytest.fixture
def method_line():
    return (method_dir()[0] / "templates" / "agents-line.txt").read_text(encoding="utf-8")


def test_agents_md_not_utf8_stops_init_before_anything_is_written(capsys, project):
    (project / "AGENTS.md").write_bytes(b"caf\xe9\n")
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "AGENTS.md" in out["message"] and "UTF-8" in out["message"]
    assert all_files(project) == ["AGENTS.md"]


def test_skills_go_to_the_folder_given(capsys, project):
    code, _ = run(capsys, "init", "--skills", ".claude/skills")
    assert code == 0
    for role in CORE_ROLES:
        assert (project / ".claude" / "skills" / f"shop-{role}" / "SKILL.md").is_file(), role
    assert 'skills = ".claude/skills"' in (project / ".keellay" / "config.toml").read_text(encoding="utf-8")
    assert not (project / ".agents").exists()


def test_skills_go_to_agents_skills_by_default(capsys, project):
    assert main(["init"]) == 0
    for role in CORE_ROLES:
        assert (project / ".agents" / "skills" / f"shop-{role}" / "SKILL.md").is_file(), role


def test_a_skills_path_outside_the_project_stops_init_before_anything_is_written(capsys, project):
    code, out = run(capsys, "init", "--skills", "../skills")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "../skills" in out["message"]
    assert all_files(project) == []


def test_a_folder_name_with_no_letters_or_digits_gives_skills_with_no_prefix(capsys, tmp_path, monkeypatch):
    # The prefix of the skill names comes from the folder name; a name that gives none leaves the bare role names.
    root = tmp_path / "--"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    code, out = run(capsys, "init")
    assert code == 0, out
    assert (root / ".agents" / "skills" / "architect" / "SKILL.md").is_file()


@pytest.mark.parametrize(
    "existing",
    [".keellay", "docs/constitution.md", *SECTION_INDEXES, ".agents/skills/shop-architect"],
)
def test_an_existing_project_reports_not_implemented_and_nothing_is_written(capsys, project, existing):
    path = project / existing
    if existing.endswith(".md"):
        path.parent.mkdir(parents=True)
        path.write_text("# Ours\n", encoding="utf-8")
    else:
        path.mkdir(parents=True)
    before = all_files(project)
    assert before, "the project must hold the path before init runs"
    code, out = run(capsys, "init")
    assert code == EXIT_NOT_IMPLEMENTED
    assert out["command"] == "init"
    assert out["status"] == "not_implemented"
    assert existing in out["message"]
    assert all_files(project) == before


def test_init_names_the_next_step(capsys, project):
    code, out = run(capsys, "init", "--skills", "skills")
    assert code == 0
    assert "procedures/role-generation.md" in out["next"]
    assert "skills" in out["next"]


def test_every_laid_down_index_and_the_config_say_what_they_are_for(capsys, project):
    assert main(["init"]) == 0
    config = (project / ".keellay" / "config.toml").read_text(encoding="utf-8")
    assert config.startswith("# "), "the config opens with a comment that says what it is for"
    for path in [
        *(f"{section}/README.md" for section in SECTION_INDEXES),
        "docs/constitution.md",
        "docs/product/prd.md",
    ]:
        text = (project / path).read_text(encoding="utf-8")
        body = text.split("---", 2)[2] if text.startswith("---") else text
        paragraphs = [part.strip() for part in body.split("\n\n") if part.strip()]
        assert paragraphs[0].startswith("# "), path
        purpose = paragraphs[1]
        # The first paragraph after the title is a sentence, not the first list or table of the file.
        assert not purpose.startswith(("|", "-", "#", "1.")), f"{path} opens with no line on what it is for"
        assert purpose.endswith("."), (path, purpose)
