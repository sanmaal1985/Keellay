"""Scenarios of REQ-roles-009 to 012, `keellay roles upgrade`, as tests, on skills the scaffold wrote."""

import json
import re
import shutil
from pathlib import Path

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

    preview = out
    code, out = run(capsys, "roles", "upgrade", "--apply")
    assert code == 0
    assert out["applied"] is True
    assert out["skills"] == preview["skills"]  # the apply reports the files and diffs the preview showed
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
    assert out["skills"][0]["manifest_update"] is True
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
    assert out["skills"] == [{"skill": f"{SKILLS}/shop-architect", "files": [], "manifest_update": True}]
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


def test_an_instance_with_a_change_keeps_its_instance(capsys, project):
    assert main(["roles", "scaffold", "developer-flutter"]) == 0
    capsys.readouterr()
    skill = project / SKILLS / "shop-developer-flutter" / "SKILL.md"
    edit(skill, "Work stays inside the phase's scope", "Work stays near the phase's scope")
    code, out = run(capsys, "roles", "upgrade", "developer-flutter", "--apply")
    assert code == 0
    assert [entry["skill"] for entry in out["skills"]] == [f"{SKILLS}/shop-developer-flutter"]
    text = skill.read_text(encoding="utf-8")
    assert "  keellay-instance: flutter\n" in text
    assert "Work stays inside the phase's scope" in text
    manifest = json.loads((project / ".keellay" / "manifest.json").read_text(encoding="utf-8"))
    entry = manifest["skills"][f"{SKILLS}/shop-developer-flutter"]
    assert (entry["contract"], entry["instance"]) == ("developer", "flutter")


def test_a_write_that_fails_says_some_files_may_be_written(capsys, project, monkeypatch):
    edit(project / SKILLS / "shop-architect" / "SKILL.md", RULE, "The path follows the levels")

    def disk_full(self, data):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", disk_full)
    code, out = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == EXIT_CONFIG_ERROR
    assert "disk full" in out["message"]
    assert "some files may already be written" in out["message"]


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


def unknown_contract(root):
    edit(root / SKILLS / "shop-architect" / "SKILL.md", "keellay-contract: architect", "keellay-contract: tester")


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
        pytest.param([], unknown_contract, "'tester' is not a contract of the method", id="unknown contract"),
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


def test_a_skill_of_the_projects_own_that_mentions_the_contract_is_left_alone(capsys, project):
    own = project / SKILLS / "release-notes"
    own.mkdir()
    (own / "SKILL.md").write_text(
        "---\nname: release-notes\ndescription: Notes.\n---\n\nNot generated: it has no keellay-contract.\n",
        encoding="utf-8",
    )
    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    assert len(out["unchanged"]) == 4


def test_a_section_of_only_spaces_gets_its_marker_back(capsys, project):
    edit(project / SKILLS / "shop-architect" / "SKILL.md", "What Review focus holds in this project.", "   ")
    code, _ = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert section_of(skill_text(project, "shop-architect"), "Review focus").startswith(
        "\n<!-- keellay:fill Review focus\n"
    )


def test_an_unclosed_code_example_is_refused(capsys, project):
    edit(project / SKILLS / "shop-architect" / "SKILL.md", "What Review focus holds in this project.", "```\ncode")
    before = files(project)
    code, out = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == EXIT_CONFIG_ERROR
    assert "section Review focus is not closed" in out["message"]
    assert files(project) == before


def test_a_tilde_and_a_nested_fence_are_kept(capsys, project):
    example = "~~~~\n```\n## Not a heading\n```\n~~~~"
    edit(project / SKILLS / "shop-architect" / "SKILL.md", "What Review focus holds in this project.", example)
    edit(project / SKILLS / "shop-architect" / "SKILL.md", RULE, "The path follows the levels")
    code, _ = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    text = skill_text(project, "shop-architect")  # section_of would split at the example's heading, so read it whole
    assert f"## Review focus\n\n{example}\n\n## References\n" in text
    assert text.count("## References\n") == 1


def test_a_paragraph_after_an_own_reference_is_not_joined_to_it(capsys, project):
    folder = project / SKILLS / "shop-developer"
    (folder / "references" / "style.md").write_text("Style.\n", encoding="utf-8")
    edit(
        folder / "SKILL.md",
        "## References\n\n",
        "## References\n\n- [style.md](references/style.md) - before writing code.\n\nA note of the project.\n\n",
    )
    code, _ = run(capsys, "roles", "upgrade", "developer", "--apply")
    assert code == 0
    references = section_of(skill_text(project, "shop-developer"), "References")
    assert references.endswith("- [style.md](references/style.md) - before writing code.\n")


def test_a_role_named_twice_is_upgraded_once(capsys, project):
    edit(project / SKILLS / "shop-architect" / "SKILL.md", RULE, "The path follows the levels")
    code, out = run(capsys, "roles", "upgrade", "architect", "architect")
    assert code == 0
    assert [skill["skill"] for skill in out["skills"]] == [f"{SKILLS}/shop-architect"]


def test_a_skill_with_a_byte_order_mark(capsys, project):
    path = project / SKILLS / "shop-architect" / "SKILL.md"
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    code, out = run(capsys, "roles", "upgrade", "architect")
    assert code == 0
    assert out["unchanged"] == [f"{SKILLS}/shop-architect"]


def test_a_skill_with_crlf_line_endings_is_unchanged(capsys, project):
    path = project / SKILLS / "shop-architect" / "SKILL.md"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert b"\r\n" in path.read_bytes()
    code, out = run(capsys, "roles", "upgrade", "architect")
    assert code == 0
    assert out["unchanged"] == [f"{SKILLS}/shop-architect"]


def test_a_folder_without_its_skill_file(capsys, project):
    (project / SKILLS / "shop-manager" / "SKILL.md").unlink()
    code, out = run(capsys, "roles", "upgrade", "manager")
    assert code == EXIT_CONFIG_ERROR
    assert "has no SKILL.md" in out["message"]


def test_a_references_folder_removed_is_written_again(capsys, project):
    shutil.rmtree(project / SKILLS / "shop-architect" / "references")
    assert not (project / SKILLS / "shop-architect" / "references").exists()
    code, out = run(capsys, "roles", "upgrade", "architect", "--apply")
    assert code == 0
    assert {change["action"] for change in out["skills"][0]["files"]} == {"added"}
    assert roles_findings(capsys) == []
    _, out = run(capsys, "roles", "upgrade", "architect")
    assert out["unchanged"] == [f"{SKILLS}/shop-architect"]


def test_no_manifest_at_all(capsys, project):
    (project / ".keellay" / "manifest.json").unlink()
    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    assert len(out["skills"]) == 4
    assert all(skill["manifest_update"] and skill["files"] == [] for skill in out["skills"])
    run(capsys, "roles", "upgrade", "--apply")
    assert (project / ".keellay" / "manifest.json").is_file()


def test_no_skills_found_says_what_to_do(capsys, project):
    shutil.rmtree(project / SKILLS)
    code, out = run(capsys, "roles", "upgrade")
    assert code == 0
    assert "roles scaffold" in out["message"]


def test_a_skill_name_given_with_its_prefix(capsys, project):
    code, out = run(capsys, "roles", "upgrade", "shop-architect")
    assert code == EXIT_CONFIG_ERROR
    assert "without the prefix" in out["message"]


def test_help_lists_roles_upgrade(capsys):
    with pytest.raises(SystemExit):
        main(["roles", "--help"])
    assert "upgrade" in capsys.readouterr().out
