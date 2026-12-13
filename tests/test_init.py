"""`keellay init` in a new project: what it lays down, what it refuses, and that the result passes `keellay check`."""

import json
import os
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

from keellay.cli import EXIT_CONFIG_ERROR, EXIT_EXISTING_PROJECT, EXIT_NEEDS_CONFIRMATION, main
from keellay.greenfield import _quoted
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
def test_check_after_init_finds_only_the_fill_markers(capsys, project, level):
    assert main(["init", "--level", level]) == 0
    capsys.readouterr()
    main(["check"])
    findings = json.loads(capsys.readouterr().out)["findings"]
    assert all("fill marker" in finding["message"] for finding in findings), findings
    assert {finding["check"] for finding in findings} == {"roles", "constitution", "prd"}, findings


def test_the_constitution_and_the_prd_carry_fill_markers(capsys, project):
    assert main(["init"]) == 0
    capsys.readouterr()
    constitution = (project / "docs" / "constitution.md").read_text(encoding="utf-8")
    prd = (project / "docs" / "product" / "prd.md").read_text(encoding="utf-8")
    assert "\n## Project\n\n<!-- keellay:fill Project\n" in constitution
    for title in ("Purpose", "Users", "Non-goals", "Areas"):
        assert f"\n## {title}\n\n<!-- keellay:fill {title}\n" in prd, title
    assert "$project" not in constitution + prd


def test_a_project_renamed_after_init_keeps_its_skill_names(capsys, project, monkeypatch):
    assert main(["init"]) == 0
    capsys.readouterr()
    monkeypatch.chdir(project.parent)  # Windows renames no folder that is the current one
    renamed = project.rename(project.parent / "Renamed")
    assert not project.exists()
    monkeypatch.chdir(renamed)
    main(["check"])
    findings = json.loads(capsys.readouterr().out)["findings"]
    assert all("fill marker" in finding["message"] for finding in findings), findings
    _, paths = run(capsys, "paths")
    assert paths["roles"]["prefix"] == "shop"
    assert paths["roles"]["project"] == "Shop"


def test_a_project_name_outside_ascii_is_written_into_the_config_as_it_reads(capsys, tmp_path, monkeypatch):
    root = tmp_path / "Магазин Ё"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root)
    assert main(["init"]) == 0
    capsys.readouterr()
    _, paths = run(capsys, "paths")
    assert paths["roles"] == {**paths["roles"], "prefix": "", "project": "Магазин Ё"}


def test_a_project_name_outside_the_bmp_is_written_into_the_config_as_it_reads(capsys, tmp_path, monkeypatch):
    # JSON would write the emoji as a surrogate pair, which TOML rejects, and init would stop on its own config.
    root = tmp_path / "shop\U0001f600"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root)
    code, out = run(capsys, "init")
    assert code == 0, out
    _, paths = run(capsys, "paths")
    assert paths["roles"]["project"] == "shop\U0001f600"
    assert paths["roles"]["prefix"] == "shop"
    text = (root / "docs" / "constitution.md").read_text(encoding="utf-8")
    assert yaml.load(text.split("---")[1], Loader=yaml.BaseLoader)["project"] == "shop\U0001f600"
    main(["check"])
    findings = json.loads(capsys.readouterr().out)["findings"]
    assert all("fill marker" in finding["message"] for finding in findings), findings


QUOTED = [
    "",
    "Shop #2",
    "it's",
    'say "hi"',
    "back\\slash",
    "tab\there",
    "del\x7f",
    "c1\x85",
    "Магазин",
    "shop\U0001f600",
]


@pytest.mark.parametrize("value", QUOTED)
def test_a_quoted_value_reads_back_the_same_from_toml_and_yaml(value):
    assert tomllib.loads(f"key = {_quoted(value)}\n")["key"] == value
    assert yaml.load(f"key: {_quoted(value)}\n", Loader=yaml.BaseLoader)["key"] == value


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


@pytest.mark.parametrize("name", ["Shop #2", "true", "123", "2026-01-01", "null"])
def test_a_project_name_yaml_would_read_as_another_type_is_quoted(capsys, tmp_path, monkeypatch, name):
    # Unquoted, ` #` would start a comment and `true`, `123`, a date or `null` would be read as another value.
    root = tmp_path / name
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    assert main(["init"]) == 0
    for path, key in (("docs/constitution.md", "project"), ("docs/product/prd.md", "product")):
        text = (root / path).read_text(encoding="utf-8")
        assert yaml.safe_load(text.split("---")[1])[key] == name, path


def test_empty_agents_md_gets_the_line(capsys, project):
    (project / "AGENTS.md").write_text("  \n", encoding="utf-8")
    code, out = run(capsys, "init")
    assert code == 0
    assert out["confidence"] == "high"
    assert (project / "AGENTS.md").read_text(encoding="utf-8").startswith(AGENTS_LINE)


def test_agents_md_that_cannot_be_read_stops_init_before_anything_is_written(capsys, project):
    (project / "AGENTS.md").write_bytes(b"caf\xe9\n")
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "AGENTS.md" in out["message"] and "UTF-8" in out["message"]
    assert all_files(project) == ["AGENTS.md"]


def test_agents_md_that_is_a_folder_stops_init_before_anything_is_written(capsys, project):
    (project / "AGENTS.md").mkdir()
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "AGENTS.md" in out["message"] and "not a file" in out["message"]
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


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """An empty git repository in a folder of the name given, as the current folder."""

    def make(name):
        root = tmp_path / name
        root.mkdir()
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        monkeypatch.chdir(root)
        return root

    return make


def front_matter(path):
    return yaml.load(path.read_text(encoding="utf-8").split("---")[1], Loader=yaml.BaseLoader)


def roles_config(root):
    return tomllib.loads((root / ".keellay" / "config.toml").read_text(encoding="utf-8"))["roles"]


def test_the_project_name_given_is_written_everywhere(capsys, folder):
    root = folder("my-game")
    code, out = run(capsys, "init", "--project", "Night Shop")
    assert code == 0, out
    assert roles_config(root)["project"] == "Night Shop"
    assert roles_config(root)["prefix"] == "night-shop"
    constitution = root / "docs" / "constitution.md"
    prd = root / "docs" / "product" / "prd.md"
    assert front_matter(constitution)["project"] == "Night Shop"
    assert "# Constitution: Night Shop\n" in constitution.read_text(encoding="utf-8")
    assert front_matter(prd)["product"] == "Night Shop"
    assert "\n# Night Shop\n" in prd.read_text(encoding="utf-8")
    for role in CORE_ROLES:
        skill = root / ".agents" / "skills" / f"night-shop-{role}" / "SKILL.md"
        assert front_matter(skill)["description"].startswith("Night Shop project role: "), role
    assert "my-game" not in "".join(path.read_text(encoding="utf-8") for path in (constitution, prd))


def test_a_project_name_with_no_latin_letters_takes_the_prefix_from_the_folder(capsys, folder):
    root = folder("magazin")
    code, out = run(capsys, "init", "--project", "Магазин")
    assert code == 0, out
    assert roles_config(root)["project"] == "Магазин"
    assert roles_config(root)["prefix"] == "magazin"
    assert "# Constitution: Магазин\n" in (root / "docs" / "constitution.md").read_text(encoding="utf-8")
    assert "\n# Магазин\n" in (root / "docs" / "product" / "prd.md").read_text(encoding="utf-8")
    skill = root / ".agents" / "skills" / "magazin-architect" / "SKILL.md"
    assert front_matter(skill)["description"].startswith("Магазин project role: ")
    main(["check"])
    findings = json.loads(capsys.readouterr().out)["findings"]
    assert all("fill marker" in finding["message"] for finding in findings), findings


def test_the_prefix_given_names_the_skills(capsys, folder):
    root = folder("my-game")
    code, out = run(capsys, "init", "--project", "Night Shop", "--prefix", "shop")
    assert code == 0, out
    assert roles_config(root)["prefix"] == "shop"
    assert sorted(path.name for path in (root / ".agents" / "skills").iterdir()) == sorted(
        f"shop-{role}" for role in CORE_ROLES
    )


def test_an_empty_prefix_given_leaves_the_bare_role_names(capsys, folder):
    # Empty is a valid prefix, as in the config: the skills are then named after the role alone.
    root = folder("shop")
    code, out = run(capsys, "init", "--prefix", "")
    assert code == 0, out
    assert roles_config(root)["prefix"] == ""
    assert (root / ".agents" / "skills" / "architect" / "SKILL.md").is_file()


@pytest.mark.parametrize("prefix", ["Not A Prefix", "Shop", "shop-", "-shop", "shop--game", "магазин", "shop\n"])
def test_a_prefix_the_scaffold_refuses_stops_init_before_anything_is_written(capsys, folder, prefix):
    root = folder("shop")
    code, out = run(capsys, "init", f"--prefix={prefix}")  # `=`: argparse would read `-shop` as an option
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "--prefix" in out["message"]
    assert all_files(root) == []


def test_a_name_and_a_folder_with_no_latin_letters_give_skills_with_no_prefix(capsys, folder):
    root = folder("Магазин")
    code, out = run(capsys, "init", "--project", "Город")
    assert code == 0, out
    assert roles_config(root)["prefix"] == ""
    assert (root / ".agents" / "skills" / "architect" / "SKILL.md").is_file()


@pytest.mark.parametrize(
    "name", ["", "   ", "a\nb", "shop\t2", "shop\x7f", "shop" + chr(0x2028) + "two", "shop" + chr(0x2029) + "two"]
)
def test_a_project_name_blank_or_not_one_line_stops_init_before_anything_is_written(capsys, folder, name):
    root = folder("shop")
    code, out = run(capsys, "init", "--project", name)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "--project" in out["message"]
    assert all_files(root) == []


@pytest.mark.parametrize("name", ["true", "Shop #2", 'The "Shop"', "back\\slash", "$project shop"])
def test_a_project_name_given_reads_back_the_same_everywhere(capsys, folder, name):
    # The name goes into TOML, YAML front matter and a Template; none of them may read it as another value.
    root = folder("shop")
    code, out = run(capsys, "init", "--project", name)
    assert code == 0, out
    assert roles_config(root)["project"] == name
    assert front_matter(root / "docs" / "constitution.md")["project"] == name
    assert front_matter(root / "docs" / "product" / "prd.md")["product"] == name
    assert f"# Constitution: {name}\n" in (root / "docs" / "constitution.md").read_text(encoding="utf-8")


def put(root, path, text="Notes.\n"):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def test_an_empty_project_is_rated_high(capsys, project):
    code, out = run(capsys, "init")
    assert code == 0
    assert out["confidence"] == "high"
    assert out["found"] == []


def test_code_and_readme_alone_keep_the_project_high(capsys, project):
    for path in ("README.md", "pubspec.yaml", "lib/main.dart", "CHANGELOG.md", "docs/LICENSE.md"):
        put(project, path)
    code, out = run(capsys, "init")
    assert code == 0, out
    assert out["confidence"] == "high"


# Each strong sign with the path `found` names for it.
STRONG_SIGNS = [
    ("AGENTS.md", "AGENTS.md"),
    ("CLAUDE.md", "CLAUDE.md"),
    ("app/CLAUDE.local.md", "app/CLAUDE.local.md"),
    ("GEMINI.md", "GEMINI.md"),
    (".cursorrules", ".cursorrules"),
    (".windsurfrules", ".windsurfrules"),
    (".clinerules", ".clinerules"),
    (".github/copilot-instructions.md", ".github/copilot-instructions.md"),
    (".claude/skills/review/SKILL.md", ".claude"),
    (".cursor/rules/style.mdc", ".cursor"),
    (".windsurf/rules/style.md", ".windsurf"),
    (".agents/skills/review/SKILL.md", ".agents"),
    (".github/instructions/style.instructions.md", ".github/instructions"),
    ("rules/style.mdc", "rules/style.mdc"),
    ("doc/adr/0001-use-flutter.md", "doc/adr"),
    ("docs/Decisions/use-flutter.md", "docs/Decisions"),
    (".keellay/config.toml", ".keellay"),
    ("docs/constitution.md", "docs/constitution.md"),
    *((f"{section}/README.md", section) for section in SECTION_INDEXES),
]


@pytest.mark.parametrize(("path", "named"), STRONG_SIGNS)
def test_each_strong_sign_rates_the_project_low(capsys, project, path, named):
    put(project, path)
    before = all_files(project)
    code, out = run(capsys, "init", "--confirmed")
    assert code == EXIT_EXISTING_PROJECT
    assert out["command"] == "init"
    assert out["status"] == "existing_project"
    assert out["confidence"] == "low"
    assert {"path": named, "strength": "strong"}.items() <= next(
        sign for sign in out["found"] if sign["path"] == named
    ).items()
    assert named in out["message"]
    assert all_files(project) == before


def test_an_existing_project_is_pointed_to_the_inventory(capsys, project):
    put(project, "docs/adr/0001-database.md")
    code, out = run(capsys, "init")
    assert code == EXIT_EXISTING_PROJECT
    assert out["status"] == "existing_project"
    assert "keellay inventory" in out["next"]
    assert "procedures/brownfield.md" in out["next"]
    # The procedure `next` names ships with the method the CLI reads.
    assert (method_dir()[0] / "procedures" / "brownfield.md").is_file()
    assert all_files(project) == ["docs", "docs/adr", "docs/adr/0001-database.md"]


def test_an_empty_folder_of_the_layout_is_a_strong_sign(capsys, project):
    # git lists no empty folder, but init would write into it.
    (project / "docs" / "adr").mkdir(parents=True)
    code, out = run(capsys, "init")
    assert code == EXIT_EXISTING_PROJECT
    assert [sign["path"] for sign in out["found"]] == ["docs/adr"]


def test_other_markdown_rates_the_project_medium(capsys, project):
    put(project, "docs/notes.md")
    put(project, "README.md")
    code, out = run(capsys, "init")
    assert code == EXIT_NEEDS_CONFIRMATION
    assert out["confidence"] == "medium"
    assert out["found"] == [{"path": "docs/notes.md", "strength": "weak", "what": out["found"][0]["what"]}]


def test_weak_signs_ask_for_confirmation_and_nothing_is_written(capsys, project):
    put(project, "docs/notes.md")
    code, out = run(capsys, "init")
    assert code == EXIT_NEEDS_CONFIRMATION
    assert out["status"] == "needs_confirmation"
    assert "--confirmed" in out["message"]
    assert all_files(project) == ["docs", "docs/notes.md"]


def test_confirmed_lays_down_next_to_weak_signs(capsys, project):
    put(project, "docs/notes.md", "Our notes.\n")
    code, out = run(capsys, "init", "--confirmed")
    assert code == 0
    assert out["status"] == "ok"
    assert out["confidence"] == "medium"
    assert (project / "docs" / "notes.md").read_text(encoding="utf-8") == "Our notes.\n"
    assert (project / "docs" / "constitution.md").is_file()


def test_confirmed_does_not_pass_a_strong_sign(capsys, project):
    put(project, "docs/notes.md")
    put(project, "CLAUDE.md")
    code, out = run(capsys, "init", "--confirmed")
    assert code == EXIT_EXISTING_PROJECT
    assert out["confidence"] == "low"
    assert {sign["path"]: sign["strength"] for sign in out["found"]} == {"CLAUDE.md": "strong", "docs/notes.md": "weak"}


def test_a_code_folder_named_decisions_is_no_sign(capsys, project):
    put(project, "src/decisions/engine.py", "RULES = []\n")
    code, out = run(capsys, "init")
    assert code == 0, out
    assert out["confidence"] == "high"


def test_a_tracked_agents_md_deleted_from_disk_is_no_sign(capsys, project):
    put(project, "AGENTS.md", "Old instructions.\n")
    subprocess.run(["git", "add", "AGENTS.md"], cwd=project, check=True)
    (project / "AGENTS.md").unlink()
    code, out = run(capsys, "init")
    assert code == 0, out
    assert out["confidence"] == "high"


def test_git_that_cannot_list_the_files_stops_init_before_anything_is_written(capsys, project, monkeypatch):
    real_run = subprocess.run

    def failing_ls_files(args, **kwargs):
        if "ls-files" in args:
            return subprocess.CompletedProcess(args, 128, b"", b"fatal: index file corrupt")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", failing_ls_files)
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "git could not list" in out["message"]
    assert all_files(project) == []


def test_files_git_ignores_are_not_signs(capsys, project):
    put(project, ".gitignore", "notes/\n")
    put(project, "notes/todo.md")
    code, out = run(capsys, "init")
    assert code == 0, out
    assert out["confidence"] == "high"


def test_outside_git_other_projects_files_are_not_signs(capsys, tmp_path, monkeypatch):
    root = tmp_path / "Shop"
    root.mkdir()
    put(root, "node_modules/some-package/CLAUDE.md")
    put(root, ".venv/lib/notes.md")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    code, out = run(capsys, "init")
    assert code == 0, out
    assert out["confidence"] == "high"


def test_outside_git_a_strong_sign_is_found(capsys, tmp_path, monkeypatch):
    root = tmp_path / "Shop"
    root.mkdir()
    put(root, "CLAUDE.md")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    code, out = run(capsys, "init")
    assert code == EXIT_EXISTING_PROJECT
    assert out["found"][0]["path"] == "CLAUDE.md"


def test_init_names_the_next_step(capsys, project):
    code, out = run(capsys, "init", "--skills", "my-skills")
    assert code == 0
    for named in ("procedures/role-generation.md", "my-skills", "docs/constitution.md", "docs/product/prd.md"):
        assert named in out["next"], named
    assert "version control" in out["next"]
    # In this order: the documents the roles are filled from, the roles, then version control and the commit.
    order = [out["next"].index(named) for named in ("docs/constitution.md", "my-skills", "version control", "commit")]
    assert order == sorted(order), out["next"]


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


def test_outside_git_a_folder_that_cannot_be_listed_stops_init_before_anything_is_written(
    capsys, tmp_path, monkeypatch
):
    root = tmp_path / "Shop"
    root.mkdir()
    put(root, "locked/notes.txt")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(root)
    real_scandir = os.scandir

    def locked_scandir(path):
        if Path(path).name == "locked":
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", locked_scandir)
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "locked" in out["message"] and "cannot be listed" in out["message"]
    monkeypatch.setattr(os, "scandir", real_scandir)
    assert all_files(root) == ["locked", "locked/notes.txt"]


def test_agents_md_the_disk_refuses_to_read_stops_init_before_anything_is_written(capsys, project, monkeypatch):
    (project / "AGENTS.md").write_text("", encoding="utf-8")
    real_read_bytes = Path.read_bytes

    def refusing_read_bytes(path):
        if path.name == "AGENTS.md":
            raise PermissionError(13, "Permission denied", str(path))
        return real_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", refusing_read_bytes)
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert "AGENTS.md cannot be read" in out["message"]
    assert all_files(project) == ["AGENTS.md"]


def test_git_that_cannot_tell_where_the_hooks_go_stops_init_before_anything_is_written(capsys, project, monkeypatch):
    real_run = subprocess.run

    def failing_rev_parse(args, **kwargs):
        if "--git-path" in args:
            return subprocess.CompletedProcess(args, 128, "", "fatal: not a git repository")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", failing_rev_parse)
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert "git could not tell where the hooks go" in out["message"]
    assert all_files(project) == []


def test_a_write_that_fails_midway_is_reported_as_an_error(capsys, project, monkeypatch):
    real_write_text = Path.write_text
    written: list[Path] = []

    def failing_second_write(path, *args, **kwargs):
        if written:
            raise OSError(28, "No space left on device", str(path))
        written.append(path)
        return real_write_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", failing_second_write)
    code, out = run(capsys, "init")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "some files may already be written" in out["message"]
    assert written, "one file was written before the failure"
