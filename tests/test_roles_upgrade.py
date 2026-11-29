"""Scenarios of REQ-roles-009 to 012, `keellay roles upgrade`, as tests, on skills the scaffold wrote."""

import json
import re
import shutil

import pytest

import keellay.checks.roles
import keellay.cli
from keellay.cli import EXIT_CONFIG_ERROR, main
from keellay.method_files import method_dir

SHOP = '[roles]\nskills = ".agents/skills"\nprefix = "shop"\nproject = "Shop"\n'
SKILLS = ".agents/skills"
CORE = ("product-owner", "architect", "developer", "manager")
RULE = "The path follows the criteria in `levels.md`"


@pytest.fixture
def method(tmp_path, monkeypatch):
    """A copy of the shipped method that the CLI and the `roles` check read in its place, so a test can change it."""
    copy = tmp_path / "method"
    shutil.copytree(method_dir()[0], copy)
    monkeypatch.setattr(keellay.cli, "method_dir", lambda: (copy, False))
    monkeypatch.setattr(keellay.checks.roles, "method_dir", lambda: (copy, False))
    return copy


@pytest.fixture
def project(tmp_path, monkeypatch, capsys, method):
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


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def files(root):
    """Every file of the project with its bytes, to show that nothing was written."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def skill_text(root, name):
    return (root / SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {path}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    assert path.read_text(encoding="utf-8") != text


def section_of(text, title):
    body = text.split(f"\n## {title}\n", 1)[1]
    return body.split("\n## ", 1)[0]


def roles_findings(capsys):
    main(["check"])
    out = json.loads(capsys.readouterr().out)
    return [finding for finding in out["findings"] if finding["check"] == "roles"]


def changed_files(out):
    return {change["path"]: change for skill in out["skills"] for change in skill["files"]}


def test_preview_after_the_contract_changed(capsys, project):
    skill = project / SKILLS / "shop-architect" / "SKILL.md"
    edit(skill, RULE, "The path follows the levels")
    before = files(project)
    code, out = run(capsys, "roles", "upgrade", "architect")
    assert code == 0
    assert out["status"] == "ok"
    assert out["applied"] is False
    diff = changed_files(out)[f"{SKILLS}/shop-architect/SKILL.md"]["diff"]
    assert "-1. [instruction] The path follows the levels" in diff
    assert f"+1. [instruction] {RULE}" in diff
    assert files(project) == before


def test_nothing_to_upgrade(capsys, project):
    before = files(project)
    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    assert out["skills"] == []
    assert out["unchanged"] == sorted(f"{SKILLS}/shop-{role}" for role in CORE)
    assert files(project) == before


def test_method_changed_preview_then_apply(capsys, project, method):
    edit(method / "contracts" / "architect.md", RULE, "The path follows the levels")
    edit(method / "formats" / "change.md", "# Change", "# Change of a project")
    sections = {
        title: section_of(skill_text(project, "shop-architect"), title)
        for title in ("System map", "Checks and tests", "Review focus")
    }
    before = files(project)

    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    changed = changed_files(out)
    assert set(changed) == {f"{SKILLS}/{name}/references/change.md" for name in [f"shop-{role}" for role in CORE]} | {
        f"{SKILLS}/shop-architect/SKILL.md"
    }, set(changed)
    assert "+1. [instruction] The path follows the levels" in changed[f"{SKILLS}/shop-architect/SKILL.md"]["diff"]
    assert "+# Change of a project" in changed[f"{SKILLS}/shop-architect/references/change.md"]["diff"]
    assert files(project) == before

    code, out = run(capsys, "roles", "upgrade", "--apply")
    assert code == 0
    assert out["applied"] is True
    assert roles_findings(capsys) == []
    text = skill_text(project, "shop-architect")
    for title, body in sections.items():
        assert section_of(text, title) == body
    assert "The path follows the levels" in section_of(text, "Rules")

    code, out = run(capsys, "roles", "upgrade", "--apply")
    assert out["skills"] == []
    assert len(out["unchanged"]) == 4


def test_filled_sections_kept(capsys, project):
    skill = project / SKILLS / "shop-architect" / "SKILL.md"
    edit(skill, RULE, "The path follows the levels")
    edit(skill, "What Review focus holds in this project.", "Review focus:\n\n- one\n- two")
    code, _ = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    text = skill_text(project, "shop-architect")
    assert RULE in section_of(text, "Rules")
    assert section_of(text, "Review focus") == "\nReview focus:\n\n- one\n- two\n"


def test_a_project_section_the_contract_added(capsys, project):
    skill = project / SKILLS / "shop-architect" / "SKILL.md"
    edit(skill, "## Review focus\n\nWhat Review focus holds in this project.\n\n", "")
    code, _ = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert section_of(skill_text(project, "shop-architect"), "Review focus").startswith(
        "\n<!-- keellay:fill Review focus\n"
    )


def test_a_section_the_contract_does_not_have(capsys, project):
    skill = project / SKILLS / "shop-architect" / "SKILL.md"
    edit(skill, "## References\n", "## Old notes\n\nKept for a while.\n\n## References\n")
    code, out = run(capsys, "roles", "upgrade", "architect")
    assert code == 0
    diff = changed_files(out)[f"{SKILLS}/shop-architect/SKILL.md"]["diff"]
    assert "-## Old notes" in diff
    assert "-Kept for a while." in diff


def test_a_reference_of_the_projects_own(capsys, project):
    folder = project / SKILLS / "shop-developer"
    (folder / "references" / "style.md").write_text("Style.\n", encoding="utf-8")
    edit(
        folder / "SKILL.md",
        "## References\n\n",
        "## References\n\n- [style.md](references/style.md) — before writing code.\n  Wrapped under the item.\n",
    )
    edit(folder / "SKILL.md", "Work stays inside the phase's scope", "Work stays near the phase's scope")
    code, _ = run(capsys, "roles", "upgrade", "developer", "--apply")
    assert code == 0
    assert (folder / "references" / "style.md").read_text(encoding="utf-8") == "Style.\n"
    references = section_of(skill_text(project, "shop-developer"), "References")
    assert references.endswith("- [style.md](references/style.md) — before writing code.\n  Wrapped under the item.\n")
    assert roles_findings(capsys) == []


def test_a_reference_the_contract_no_longer_needs(capsys, project):
    folder = project / SKILLS / "shop-architect"
    (folder / "references" / "old.md").write_text("Old.\n", encoding="utf-8")
    edit(folder / "SKILL.md", "## References\n\n", "## References\n\n- [old.md](references/old.md) — once.\n")
    manifest_path = project / ".keellay" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["skills"][f"{SKILLS}/shop-architect"]["references"]["references/old.md"] = {
        "source": "method/formats/old.md",
        "sha256": "0" * 64,
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    code, out = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert changed_files(out)[f"{SKILLS}/shop-architect/references/old.md"]["action"] == "removed"
    assert not (folder / "references" / "old.md").exists()
    assert "old.md" not in skill_text(project, "shop-architect")
    assert roles_findings(capsys) == []


def test_a_skill_without_a_manifest_entry_keeps_its_other_files(capsys, project):
    folder = project / SKILLS / "shop-architect"
    (folder / "references" / "old.md").write_text("Old.\n", encoding="utf-8")
    manifest_path = project / ".keellay" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    del manifest["skills"][f"{SKILLS}/shop-architect"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    code, out = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert out["skills"][0]["manifest"] is True
    assert (folder / "references" / "old.md").exists()
    recorded = json.loads(manifest_path.read_text(encoding="utf-8"))["skills"]
    assert recorded[f"{SKILLS}/shop-architect"]["contract"] == "architect"


def test_manifest_after_upgrade(capsys, project):
    manifest_path = project / ".keellay" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    current = manifest["skills"][f"{SKILLS}/shop-architect"]["contract-version"]
    manifest["skills"][f"{SKILLS}/shop-architect"]["contract-version"] = "0"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    code, out = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert out["skills"] == [{"skill": f"{SKILLS}/shop-architect", "files": [], "manifest": True}]
    entry = json.loads(manifest_path.read_text(encoding="utf-8"))["skills"][f"{SKILLS}/shop-architect"]
    assert entry["contract-version"] == current
    assert entry["references"]["references/change.md"]["source"] == "method/formats/change.md"
    assert len(entry["references"]["references/change.md"]["sha256"]) == 64
    others = json.loads(manifest_path.read_text(encoding="utf-8"))["skills"]
    assert set(others) == {f"{SKILLS}/shop-{role}" for role in CORE}


def test_a_section_left_with_its_marker_keeps_it(capsys, project):
    skill = project / SKILLS / "shop-architect" / "SKILL.md"
    edit(skill, "What Review focus holds in this project.", "<!-- keellay:fill Review focus\n- Holds: x\n-->")
    edit(skill, RULE, "The path follows the levels")
    code, _ = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert section_of(skill_text(project, "shop-architect"), "Review focus") == (
        "\n<!-- keellay:fill Review focus\n- Holds: x\n-->\n"
    )


def test_a_code_example_in_a_section_is_kept(capsys, project):
    skill = project / SKILLS / "shop-architect" / "SKILL.md"
    example = "Run:\n\n```markdown\n## Not a heading\n```\n\nThen check."
    edit(skill, "What Review focus holds in this project.", example)
    edit(skill, RULE, "The path follows the levels")
    code, _ = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert example in skill_text(project, "shop-architect")


def test_an_instance_is_upgraded(capsys, project):
    assert main(["roles", "scaffold", "developer-flutter"]) == 0
    capsys.readouterr()
    code, out = run(capsys, "roles", "upgrade", "developer-flutter")
    assert code == 0
    assert out["unchanged"] == [f"{SKILLS}/shop-developer-flutter"]


def test_skill_not_scaffolded(capsys, project):
    shutil.rmtree(project / SKILLS / "shop-manager")
    before = files(project)
    code, out = run(capsys, "roles", "upgrade", "manager")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "shop-manager" in out["message"]
    assert "keellay roles scaffold manager" in out["message"]
    assert files(project) == before


def test_empty_skills_folder(capsys, project):
    shutil.rmtree(project / SKILLS)
    (project / SKILLS).mkdir()
    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    assert out["skills"] == []
    assert out["unchanged"] == []


def test_a_skill_of_the_projects_own_is_left_alone(capsys, project):
    own = project / SKILLS / "release-notes"
    own.mkdir()
    (own / "SKILL.md").write_text("---\nname: release-notes\ndescription: Notes.\n---\n", encoding="utf-8")
    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    assert f"{SKILLS}/release-notes" not in out["unchanged"]


def corrupt_manifest(root):
    (root / ".keellay" / "manifest.json").write_text("{not json", encoding="utf-8")


def not_utf8(root):
    path = root / SKILLS / "shop-architect" / "SKILL.md"
    path.write_bytes(path.read_bytes().replace(b"Shop project role", b"Shop \xff project role", 1))


def no_contract(root):
    edit(root / SKILLS / "shop-architect" / "SKILL.md", "  keellay-contract: architect\n", "")


def twice(root):
    edit(
        root / SKILLS / "shop-architect" / "SKILL.md",
        "## References\n",
        "## Review focus\n\nAgain.\n\n## References\n",
    )


def broken_front_matter(root):
    edit(root / SKILLS / "shop-architect" / "SKILL.md", "metadata:\n", "metadata: [\n")


def no_skills_path(root):
    (root / ".keellay" / "config.toml").write_text('[roles]\nprefix = "shop"\nproject = "Shop"\n', encoding="utf-8")


def other_prefix(root):
    (root / ".keellay" / "config.toml").write_text(SHOP.replace('"shop"', '"store"'), encoding="utf-8")


@pytest.mark.parametrize(
    ("argv", "breaking", "named"),
    [
        pytest.param(["architect"], corrupt_manifest, "manifest.json", id="manifest"),
        pytest.param(["architect"], not_utf8, "not UTF-8", id="not utf-8"),
        pytest.param(["architect"], no_contract, "no keellay-contract", id="no contract"),
        pytest.param([], twice, "Review focus is there twice", id="section twice"),
        pytest.param(["architect"], broken_front_matter, "front matter cannot be read", id="front matter"),
        pytest.param([], no_skills_path, "no skills path", id="no skills path"),
        pytest.param([], other_prefix, "store-architect", id="other prefix"),
        pytest.param(["tester"], None, "tester", id="unknown role"),
    ],
)
def test_upgrade_refused(capsys, project, argv, breaking, named):
    if breaking is not None:
        breaking(project)
    before = files(project)
    code, out = run(capsys, "roles", "upgrade", *argv, "--apply")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert named in out["message"], out["message"]
    assert files(project) == before


def test_scaffold_over_an_existing_skill_names_the_upgrade(capsys, project):
    code, out = run(capsys, "roles", "scaffold", "manager")
    assert code == EXIT_CONFIG_ERROR
    assert "keellay roles upgrade" in out["message"]


def test_generated_references_line_as_the_scaffold_wrote_it_before(project):
    # Pinned in full: scaffold and upgrade render the same text, so a change to it (once, a garbled dash) passes every
    # comparison between the two and shows only in a project's skills.
    references = section_of(skill_text(project, "shop-architect"), "References")
    assert references.endswith(
        "- [lesson.md](references/lesson.md) — linked from the references above; read when they point there.\n"
    )
    assert references.isascii() is False
    assert all(ord(char) < 0x400 or char == "—" for char in references)


def test_help_lists_roles_upgrade(capsys):
    with pytest.raises(SystemExit):
        main(["roles", "--help"])
    assert "upgrade" in capsys.readouterr().out
