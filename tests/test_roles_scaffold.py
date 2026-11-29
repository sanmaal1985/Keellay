"""Scenarios of the `roles` spec, and the role settings of the `paths` spec, as tests."""

import hashlib
import json

import pytest

from keellay.cli import EXIT_CONFIG_ERROR, main
from keellay.method_files import method_dir
from keellay.roles.contracts import method_contracts

METHOD = method_dir()[0]
CORE = ("product-owner", "architect", "developer", "manager")


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty project outside any git repository, as the current folder."""
    root = tmp_path / "shop"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    return root


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def write_config(root, text):
    (root / ".keellay").mkdir(exist_ok=True)
    (root / ".keellay" / "config.toml").write_text(text, encoding="utf-8", newline="\n")


SHOP = '[roles]\nskills = ".agents/skills"\nprefix = "shop"\nproject = "Shop"\n'


def section_of(text, title):
    """The body of a `## ` section of a Markdown file, up to the next `## ` heading."""
    body = text.split(f"\n## {title}\n", 1)[1]
    return body.split("\n## ", 1)[0].strip("\n")


def test_four_core_roles(capsys, project):
    write_config(project, SHOP)
    code, out = run(capsys, "roles", "scaffold")
    assert code == 0
    assert out["status"] == "ok"
    folders = [f".agents/skills/shop-{role}" for role in CORE]
    assert out["skills"] == folders
    for folder in folders:
        assert (project / folder / "SKILL.md").is_file()


def test_empty_prefix(capsys, project):
    write_config(project, '[roles]\nskills = "skills"\nprefix = ""\n')
    code, out = run(capsys, "roles", "scaffold")
    assert code == 0
    assert out["skills"] == [f"skills/{role}" for role in CORE]
    for role in CORE:
        assert (project / "skills" / role / "SKILL.md").is_file()


@pytest.mark.parametrize("skills", ["../shared/skills", "/abs/skills", "C:/skills", ".", ".."])
def test_skills_outside_the_project(capsys, project, skills):
    code, out = run(capsys, "roles", "scaffold", "--skills", skills)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert skills in out["message"]
    assert list(project.iterdir()) == []


def test_skills_path_that_is_a_file(capsys, project):
    (project / "skills").write_text("", encoding="utf-8")
    code, out = run(capsys, "roles", "scaffold", "--skills", "skills")
    assert code == EXIT_CONFIG_ERROR
    assert "is a file" in out["message"]


@pytest.mark.parametrize(
    ("config", "named"),
    [
        ('[roles]\nskills = "s"\nprefix = "My Shop/x"\n', "My Shop/x"),
        ('[roles]\nskills = "s"\nprefix = "' + "a" * 60 + '"\n', "longer than 64"),
        ('[roles]\nskills = "s"\nproject = "' + "P" * 100 + '"\n', "over 1024"),
    ],
)
def test_settings_that_make_an_invalid_skill(capsys, project, config, named):
    write_config(project, config)
    code, out = run(capsys, "roles", "scaffold")
    assert code == EXIT_CONFIG_ERROR
    assert named in out["message"]
    assert not (project / "s").exists()


def test_line_endings_and_byte_order_mark_kept(capsys, project):
    (project / ".keellay").mkdir()
    config = project / ".keellay" / "config.toml"
    config.write_bytes(b'\xef\xbb\xbf# shop\r\nlevel = "light"\r\n')
    code, _ = run(capsys, "roles", "scaffold", "manager", "--skills", "skills")
    assert code == 0
    assert config.read_bytes() == b'\xef\xbb\xbf# shop\r\nlevel = "light"\r\n\r\n[roles]\r\nskills = "skills"\r\n'


def test_blank_config_gets_only_the_table(capsys, project):
    write_config(project, "\n\n")
    code, _ = run(capsys, "roles", "scaffold", "manager", "--skills", "skills")
    assert code == 0
    assert (project / ".keellay/config.toml").read_text(encoding="utf-8") == '[roles]\nskills = "skills"\n'


def test_architect_skill_from_its_contract(capsys, project):
    write_config(project, SHOP)
    run(capsys, "roles", "scaffold", "architect")
    skill = (project / ".agents/skills/shop-architect/SKILL.md").read_text(encoding="utf-8")
    contract = (METHOD / "contracts" / "architect.md").read_text(encoding="utf-8")
    assert "\nname: shop-architect\n" in skill
    assert '\ndescription: "Shop project role: ' in skill
    _, contracts = method_contracts(METHOD)
    assert contracts["architect"].description("Shop") in skill
    for title in ("Owns", "Hands off", "Rules"):
        assert section_of(skill, title) == section_of(contract, title)
    for title in ("System map", "Checks and tests", "Review focus"):
        assert section_of(skill, title).count("<!-- keellay:fill ") == 1
    references = project / ".agents/skills/shop-architect/references"
    assert (references / "change.md").read_bytes() == (METHOD / "formats" / "change.md").read_bytes()
    assert (references / "levels.md").read_bytes() == (METHOD / "levels.md").read_bytes()
    # lesson.md is not named by the contract, but a reference links to it
    assert (references / "lesson.md").is_file()
    assert "[lesson.md](references/lesson.md)" in section_of(skill, "References")


def test_every_file_in_references_is_listed(capsys, project):
    write_config(project, SHOP)
    run(capsys, "roles", "scaffold")
    for role in CORE:
        folder = project / f".agents/skills/shop-{role}"
        listed = section_of((folder / "SKILL.md").read_text(encoding="utf-8"), "References")
        for path in (folder / "references").iterdir():
            assert f"(references/{path.name})" in listed, (role, path.name)


def test_marker_of_a_project_section(capsys, project):
    write_config(project, SHOP)
    run(capsys, "roles", "scaffold", "architect")
    skill = (project / ".agents/skills/shop-architect/SKILL.md").read_text(encoding="utf-8")
    body = section_of(skill, "Checks and tests")
    assert body.startswith("<!-- keellay:fill Checks and tests\n")
    assert "- Holds: the commands that run tests, linters and checks, and what CI runs" in body
    assert "- Evidence: CI workflows, build files, README" in body
    assert "- Ask the owner: which command is authoritative when several disagree" in body
    assert body.endswith("-->")


def test_an_instance(capsys, project):
    write_config(project, SHOP)
    code, out = run(capsys, "roles", "scaffold", "developer-flutter")
    assert code == 0
    assert out["skills"] == [".agents/skills/shop-developer-flutter"]
    skill = (project / ".agents/skills/shop-developer-flutter/SKILL.md").read_text(encoding="utf-8")
    assert "  keellay-contract: developer\n" in skill
    assert "  keellay-instance: flutter\n" in skill
    contract = (METHOD / "contracts" / "developer.md").read_text(encoding="utf-8")
    assert section_of(skill, "Rules") == section_of(contract, "Rules")
    assert sorted(path.name for path in (project / ".agents/skills").iterdir()) == ["shop-developer-flutter"]


def test_instance_of_a_hyphenated_role(capsys, project):
    write_config(project, SHOP)
    code, _ = run(capsys, "roles", "scaffold", "product-owner-marketing")
    assert code == 0
    skill = (project / ".agents/skills/shop-product-owner-marketing/SKILL.md").read_text(encoding="utf-8")
    assert "  keellay-contract: product-owner\n" in skill
    assert "  keellay-instance: marketing\n" in skill


def test_no_path_anywhere(capsys, project):
    code, out = run(capsys, "roles", "scaffold")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "--skills" in out["message"] and ".agents/skills" in out["message"]
    assert list(project.iterdir()) == []


def test_path_given_once(capsys, project):
    write_config(project, '# Settings of the shop\nlevel = "light"\n')
    code, _ = run(capsys, "roles", "scaffold", "--skills", ".claude/skills")
    assert code == 0
    assert (project / ".claude/skills/shop-manager/SKILL.md").is_file()
    config = (project / ".keellay/config.toml").read_text(encoding="utf-8")
    assert config == '# Settings of the shop\nlevel = "light"\n\n[roles]\nskills = ".claude/skills"\n'


def test_path_given_once_without_a_config(capsys, project):
    code, _ = run(capsys, "roles", "scaffold", "manager", "--skills", ".agents/skills")
    assert code == 0
    assert (project / ".keellay/config.toml").read_text(encoding="utf-8") == '[roles]\nskills = ".agents/skills"\n'


def test_path_replaces_the_one_in_the_roles_table(capsys, project):
    write_config(project, '[roles]\nprefix = "shop"\nskills = "old"  # moved\n\n[check]\nlinks = []\n')
    code, _ = run(capsys, "roles", "scaffold", "manager", "--skills", "new")
    assert code == 0
    config = (project / ".keellay/config.toml").read_text(encoding="utf-8")
    assert config == '[roles]\nprefix = "shop"\nskills = "new"\n\n[check]\nlinks = []\n'


def test_path_added_to_the_roles_table(capsys, project):
    write_config(project, '[roles]\nprefix = "shop"\n\n[check]\nlinks = []\n')
    code, _ = run(capsys, "roles", "scaffold", "manager", "--skills", "skills")
    assert code == 0
    config = (project / ".keellay/config.toml").read_text(encoding="utf-8")
    assert config == '[roles]\nskills = "skills"\nprefix = "shop"\n\n[check]\nlinks = []\n'


def test_roles_written_another_way_is_left_to_the_owner(capsys, project):
    write_config(project, 'roles = { prefix = "shop" }\n')
    code, out = run(capsys, "roles", "scaffold", "--skills", "skills")
    assert code == EXIT_CONFIG_ERROR
    assert "[roles] table" in out["message"]
    assert not (project / "skills").exists()


def test_defaults_from_the_folder_name(capsys, tmp_path, monkeypatch):
    root = tmp_path / "My Shop"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    code, out = run(capsys, "roles", "scaffold", "architect", "--skills", "skills")
    assert code == 0
    assert out["skills"] == ["skills/my-shop-architect"]
    skill = (root / "skills/my-shop-architect/SKILL.md").read_text(encoding="utf-8")
    assert '\ndescription: "My Shop project role: ' in skill


def test_skill_already_there(capsys, project):
    write_config(project, SHOP)
    (project / ".agents/skills/shop-manager").mkdir(parents=True)
    code, out = run(capsys, "roles", "scaffold")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "shop-manager" in out["message"]
    assert sorted(path.name for path in (project / ".agents/skills").iterdir()) == ["shop-manager"]
    assert not (project / ".keellay/manifest.json").exists()


@pytest.mark.parametrize("name", ["tester", "developer-", "developer-Flutter", "owner-marketing"])
def test_unknown_role(capsys, project, name):
    write_config(project, SHOP)
    code, out = run(capsys, "roles", "scaffold", name)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert name in out["message"]
    assert not (project / ".agents").exists()


def test_manifest_after_scaffold(capsys, project):
    write_config(project, SHOP)
    run(capsys, "roles", "scaffold", "architect")
    manifest = json.loads((project / ".keellay/manifest.json").read_text(encoding="utf-8"))
    entry = manifest["skills"][".agents/skills/shop-architect"]
    _, contracts = method_contracts(METHOD)
    assert entry["contract"] == "architect"
    assert entry["contract-version"] == contracts["architect"].version
    assert entry["instance"] is None
    change = entry["references"]["references/change.md"]
    assert change["source"] == "method/formats/change.md"
    assert change["sha256"] == hashlib.sha256((METHOD / "formats" / "change.md").read_bytes()).hexdigest()


def test_manifest_keeps_skills_it_did_not_write(capsys, project):
    write_config(project, SHOP)
    run(capsys, "roles", "scaffold", "architect")
    run(capsys, "roles", "scaffold", "developer-flutter")
    manifest = json.loads((project / ".keellay/manifest.json").read_text(encoding="utf-8"))
    assert sorted(manifest["skills"]) == [".agents/skills/shop-architect", ".agents/skills/shop-developer-flutter"]
    assert manifest["skills"][".agents/skills/shop-developer-flutter"]["instance"] == "flutter"


def test_manifest_not_utf8_is_an_error(capsys, project):
    write_config(project, SHOP)
    (project / ".keellay" / "manifest.json").write_bytes(b'{"skills": {"\xff": {}}}')
    code, out = run(capsys, "roles", "scaffold")
    assert code == 2
    assert "manifest.json is not valid UTF-8 JSON" in out["message"]
    assert not (project / ".agents").exists()


def test_scaffold_help_names_the_procedure(capsys):
    with pytest.raises(SystemExit):
        main(["roles", "scaffold", "--help"])
    # argparse wraps the epilog to the terminal's width, breaking lines at hyphens too
    assert "procedures/role-generation.md" in "".join(capsys.readouterr().out.split())


def test_roles_without_a_config(capsys, project):
    code, out = run(capsys, "paths")
    assert code == 0
    assert out["roles"] == {"skills": None, "prefix": "shop", "project": "shop"}


def test_roles_from_the_config(capsys, project):
    write_config(project, SHOP)
    _, out = run(capsys, "paths")
    assert out["roles"] == {"skills": ".agents/skills", "prefix": "shop", "project": "Shop"}


@pytest.mark.parametrize(
    ("config", "named"),
    [
        ('[roles]\ndir = "skills"\n', "dir"),
        ("[roles]\nprefix = 3\n", "prefix"),
        ('roles = "skills"\n', "[roles]"),
    ],
)
def test_invalid_roles_settings(capsys, project, config, named):
    write_config(project, config)
    code, out = run(capsys, "paths")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert named in out["message"]


@pytest.mark.parametrize("command", ["paths", "check"])
@pytest.mark.parametrize(
    ("toml_value", "named"),
    [
        ('"../shared/skills"', "'../shared/skills'"),
        ('"/abs/skills"', "'/abs/skills'"),
        ('"C:/skills"', "'C:/skills'"),
        ("'C:\\skills'", "'C:\\\\skills'"),  # a TOML literal string; the message shows the value's repr
        ('"."', "'.'"),
        ('".."', "'..'"),
    ],
)
def test_skills_outside_the_project_in_the_config(capsys, project, command, toml_value, named):
    write_config(project, f"[roles]\nskills = {toml_value}\n")
    code, out = run(capsys, command)
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert named in out["message"]


def test_a_bad_skills_in_the_config_stops_the_scaffold_too(capsys, project):
    write_config(project, '[roles]\nskills = "../shared/skills"\n')
    code, out = run(capsys, "roles", "scaffold", "--skills", ".agents/skills")
    assert code == EXIT_CONFIG_ERROR
    assert "'../shared/skills'" in out["message"]
    assert not (project / ".agents").exists()


def test_skills_inside_the_project_in_the_config(capsys, project):
    write_config(project, '[roles]\nskills = "./tools/../.agents\\\\skills"\n')
    code, out = run(capsys, "paths")
    assert code == 0
    assert out["roles"]["skills"] == ".agents/skills"


def test_help_lists_roles_scaffold(capsys):
    with pytest.raises(SystemExit):
        main(["roles", "--help"])
    assert "scaffold" in capsys.readouterr().out
