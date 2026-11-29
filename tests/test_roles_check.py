"""Scenarios of REQ-check-020, the `roles` check, as tests, on skills written by `keellay roles scaffold`."""

import json
import re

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
    assert "differs from its source" in findings[0]["message"]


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
