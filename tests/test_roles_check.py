"""Scenarios of REQ-check-020, the `roles` check, as tests, on skills written by `keellay roles scaffold`."""

import json
import re
import shutil
import subprocess

import pytest

from keellay.cli import main

SHOP = '[roles]\nskills = ".agents/skills"\nprefix = "shop"\nproject = "Shop"\n'
SKILLS = ".agents/skills"


@pytest.fixture
def project(tmp_path, monkeypatch, capsys):
    """A project outside git with the four core skills scaffolded and every fill marker replaced by text."""
    root = tmp_path / "shop"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    (root / ".keellay").mkdir()
    (root / ".keellay" / "config.toml").write_text(SHOP, encoding="utf-8", newline="\n")
    assert main(["roles", "scaffold"]) == 0
    capsys.readouterr()
    for skill in (root / SKILLS).glob("*/SKILL.md"):
        text = re.sub(
            r"<!-- keellay:fill ([^\n]+)\n.*?-->",
            r"What \1 holds in this project.",
            skill.read_text(encoding="utf-8"),
            flags=re.DOTALL,
        )
        skill.write_text(text, encoding="utf-8", newline="\n")
    return root


def roles_findings(capsys):
    main(["check"])
    out = json.loads(capsys.readouterr().out)
    return [finding for finding in out["findings"] if finding["check"] == "roles"]


def edit(root, path, old, new):
    target = root / SKILLS / path
    text = target.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {path}"
    target.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def test_skill_filled(capsys, project):
    assert roles_findings(capsys) == []


def test_fill_marker_left(capsys, project):
    edit(
        project,
        "shop-architect/SKILL.md",
        "What Review focus holds in this project.",
        "<!-- keellay:fill Review focus\n- Holds: x\n-->",
    )
    findings = roles_findings(capsys)
    assert len(findings) == 1
    assert findings[0]["file"] == f"{SKILLS}/shop-architect/SKILL.md"
    assert findings[0]["severity"] == "error"
    assert "Review focus" in findings[0]["message"]


def test_rule_edited_in_the_skill(capsys, project):
    edit(project, "shop-developer/SKILL.md", "Work stays inside the phase's scope", "Work stays near the phase's scope")
    findings = roles_findings(capsys)
    assert [finding["file"] for finding in findings] == [f"{SKILLS}/shop-developer/SKILL.md"]
    assert "Rules" in findings[0]["message"]


def test_a_skill_of_the_projects_own(capsys, project):
    own = project / SKILLS / "release-notes"
    own.mkdir()
    (own / "SKILL.md").write_text(
        "---\nname: release-notes\ndescription: Write release notes.\n---\n\n<!-- keellay:fill x -->\n",
        encoding="utf-8",
    )
    assert roles_findings(capsys) == []


def test_skills_not_set(capsys, project):
    (project / ".keellay" / "config.toml").write_text('[roles]\nprefix = "shop"\n', encoding="utf-8")
    edit(project, "shop-architect/SKILL.md", "What Review focus holds in this project.", "<!-- keellay:fill R -->")
    assert roles_findings(capsys) == []


@pytest.mark.parametrize(
    ("path", "old", "new", "expected"),
    [
        pytest.param("shop-manager/SKILL.md", "name: shop-manager", "name: shop-boss", "name 'shop-boss'", id="name"),
        pytest.param(
            "shop-manager/SKILL.md",
            "Shop project role: A dispatcher",
            "Shop project role: The dispatcher",
            "description",
            id="description",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "## Hands off\n",
            "## Handoffs\n",
            "the section Hands off is missing",
            id="fixed section",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "## System map\n",
            "## Map\n",
            "the project section System map is missing",
            id="project section",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "## References\n",
            "## References\n\n" + "line\n" * 500,
            "the body has",
            id="body",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "keellay-contract: architect",
            "keellay-contract: tester",
            "'tester' is not a contract",
            id="contract",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "| Design notes of a change (`design.md`) | — |",
            "| Design notes | — |",
            "the section Owns differs from the architect contract's; restore it from contracts/architect.md",
            id="owns",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "| H9 | Path confirmed",
            "| H9 | Path approved",
            "the section Hands off differs",
            id="hands off",
        ),
        pytest.param(
            "shop-manager/SKILL.md",
            "Shop project role: A dispatcher",
            "Shop project role: " + "A dispatcher " * 90,
            "at most 1024",
            id="long description",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "What Review focus holds in this project.",
            "",
            "the project section Review focus is empty; fill it from its evidence, or say in one line why",
            id="section emptied",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "metadata:\n",
            "metadata: [\n",
            "the front matter cannot be read",
            id="broken front matter",
        ),
        pytest.param(
            "shop-architect/SKILL.md",
            "What System map holds in this project.",
            "<!-- keellay:fill System map\n-->",
            "still holds its fill marker; replace it",
            id="marker says what to do",
        ),
    ],
)
def test_a_broken_skill_fails(capsys, project, path, old, new, expected):
    edit(project, path, old, new)
    findings = roles_findings(capsys)
    assert any(expected in finding["message"] for finding in findings), findings


def test_reference_differs_from_its_source(capsys, project):
    edit(project, "shop-architect/references/change.md", "# Change", "# Changes")
    findings = roles_findings(capsys)
    assert [finding["file"] for finding in findings] == [f"{SKILLS}/shop-architect/references/change.md"]
    assert "differs from its source in the method; copy it again from formats/change.md" in findings[0]["message"]


def test_reference_not_listed(capsys, project):
    (project / SKILLS / "shop-architect" / "references" / "notes.md").write_text("Notes.\n", encoding="utf-8")
    findings = roles_findings(capsys)
    assert [finding["file"] for finding in findings] == [f"{SKILLS}/shop-architect/references/notes.md"]
    assert "not listed" in findings[0]["message"]


def test_a_reference_of_the_projects_own_listed(capsys, project):
    (project / SKILLS / "shop-developer" / "references" / "python.md").write_text("Python.\n", encoding="utf-8")
    edit(
        project,
        "shop-developer/SKILL.md",
        "## References\n\n",
        "## References\n\n- [python.md](references/python.md) — before writing Python.\n",
    )
    assert roles_findings(capsys) == []


def test_reference_with_crlf_line_endings(capsys, project):
    target = project / SKILLS / "shop-architect" / "references" / "change.md"
    target.write_bytes(target.read_bytes().replace(b"\n", b"\r\n"))
    assert roles_findings(capsys) == []


def test_name_not_the_one_the_prefix_gives(capsys, project):
    (project / ".keellay" / "config.toml").write_text(SHOP.replace('"shop"', '"store"'), encoding="utf-8")
    findings = roles_findings(capsys)
    assert any("must be the folder's name and 'store-architect'" in finding["message"] for finding in findings)


def test_reference_listed_but_missing(capsys, project):
    (project / SKILLS / "shop-architect" / "references" / "lesson.md").unlink()
    findings = roles_findings(capsys)
    assert [finding["message"] for finding in findings] == [
        "shop-architect: references/lesson.md is listed but missing; copy it again from formats/lesson.md in the "
        "method (keellay info: method_dir), or run keellay roles upgrade"
    ]


def test_a_reference_of_the_projects_own_listed_but_missing(capsys, project):
    edit(
        project,
        "shop-developer/SKILL.md",
        "## References\n\n",
        "## References\n\n- [python.md](references/python.md) — before writing Python.\n",
    )
    findings = roles_findings(capsys)
    assert [finding["message"] for finding in findings] == [
        "shop-developer: references/python.md is listed but missing; restore it"
    ]


def test_references_removed(capsys, project):
    skill = project / SKILLS / "shop-architect"
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    (skill / "SKILL.md").write_text(text.split("\n## References\n", 1)[0] + "\n", encoding="utf-8", newline="\n")
    shutil.rmtree(skill / "references")
    assert "## References" not in (skill / "SKILL.md").read_text(encoding="utf-8")
    assert not (skill / "references").exists()
    findings = roles_findings(capsys)
    assert [finding["file"] for finding in findings] == [f"{SKILLS}/shop-architect/SKILL.md"]
    assert "the section References is missing" in findings[0]["message"]


def test_references_section_alone_removed_is_reported_once(capsys, project):
    skill = project / SKILLS / "shop-architect"
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    (skill / "SKILL.md").write_text(text.split("\n## References\n", 1)[0] + "\n", encoding="utf-8", newline="\n")
    assert "## References" not in (skill / "SKILL.md").read_text(encoding="utf-8")
    findings = roles_findings(capsys)
    assert [finding["message"] for finding in findings] == [
        "shop-architect: the section References is missing; list each file of references/ with when to read it, as "
        "`keellay roles scaffold` writes the section, or run keellay roles upgrade"
    ]


def test_references_folder_alone_removed(capsys, project):
    shutil.rmtree(project / SKILLS / "shop-architect" / "references")
    assert not (project / SKILLS / "shop-architect" / "references").exists()
    findings = roles_findings(capsys)
    assert findings
    assert all("is listed but missing" in finding["message"] for finding in findings)


def test_references_section_without_a_file_the_contract_needs(capsys, project):
    skill = project / SKILLS / "shop-architect"
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    edited = re.sub(r"^- \[change\.md\]\(references/change\.md\)[^\n]*\n", "", text, flags=re.MULTILINE)
    assert edited != text
    (skill / "SKILL.md").write_text(edited, encoding="utf-8", newline="\n")
    (skill / "references" / "change.md").unlink()
    findings = roles_findings(capsys)
    assert [finding["message"] for finding in findings] == [
        "shop-architect: the section References does not list references/change.md, which the contract needs; list "
        "it and copy it again from formats/change.md in the method (keellay info: method_dir), or run keellay roles "
        "upgrade"
    ]


def test_references_section_emptied(capsys, project):
    skill = project / SKILLS / "shop-architect"
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    edited = text.split("\n## References\n", 1)[0] + "\n## References\n"
    assert edited != text
    (skill / "SKILL.md").write_text(edited, encoding="utf-8", newline="\n")
    findings = roles_findings(capsys)
    # every copied file is now unlisted; each is reported once, as not listed
    assert findings
    assert all("is not listed under References" in finding["message"] for finding in findings)


def test_marker_in_a_code_example_is_not_a_marker(capsys, project):
    edit(
        project,
        "shop-architect/SKILL.md",
        "What Review focus holds in this project.",
        "Markers look like this:\n\n```\n<!-- keellay:fill Example -->\n```\n\nand `<!-- keellay:fill X -->` inline.",
    )
    assert roles_findings(capsys) == []


def test_an_instance_filled(capsys, project):
    assert main(["roles", "scaffold", "developer-flutter"]) == 0
    capsys.readouterr()
    skill = project / SKILLS / "shop-developer-flutter" / "SKILL.md"
    skill.write_text(
        re.sub(
            r"<!-- keellay:fill ([^\n]+)\n.*?-->",
            r"\1 for Flutter.",
            skill.read_text(encoding="utf-8"),
            flags=re.DOTALL,
        ),
        encoding="utf-8",
        newline="\n",
    )
    assert roles_findings(capsys) == []


def test_a_skill_nested_deeper_is_not_read(capsys, project):
    deep = project / SKILLS / "group" / "inner"
    deep.mkdir(parents=True)
    (deep / "SKILL.md").write_text("---\nname: x\nmetadata:\n  keellay-contract: tester\n---\n", encoding="utf-8")
    assert roles_findings(capsys) == []


def test_staged_skills_in_git(capsys, project):
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    main(["check", "--staged"])
    out = json.loads(capsys.readouterr().out)
    assert [finding for finding in out["findings"] if finding["check"] == "roles"] == []
