"""The project's own number prefixes and separator (REQ-paths-006) in every check that reads a number: the scenarios
of REQ-check-003, REQ-check-011 and REQ-check-018 for them, and a whole project written in its own form."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from keellay.cli import main
from tests.helpers import add_constitution

OWN = '[numbers]\nchange = "CH"\nidea = "IDEA"\nadr = "ADR"\nlesson = "LS"\nseparator = "-"\n'


def run_check(root: Path, capsys, monkeypatch, *args: str):
    monkeypatch.chdir(root)
    code = main(["check", *args])
    return code, json.loads(capsys.readouterr().out)


def write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")


def of(out: dict[str, Any], check: str) -> list[dict[str, Any]]:
    return [finding for finding in out["findings"] if finding["check"] == check]


def idea(number: str, change: str = "") -> str:
    return (
        f"---\nid: {number}\ntitle: X\nstatus: planned\nverdict: go\nsource: owner\ndate: 2026-11-21\n"
        f"change: {change}\n---\n\n# {number} X\n\n## Proposal\n\nP.\n\n## Assessment\n\nA.\n\n## Outcome\n\nO.\n"
    )


def change(change_id: str, status: str = "in-progress", decisions: str = "") -> str:
    return (
        f"---\nid: {change_id}\ntitle: T\npath: change\nstatus: {status}\napproved: 2026-11-21\n---\n\n# T\n\n"
        f"## Phases\n\n### 1. One\n\n- Role: developer\n- Depends on: —\n- Done when: it works\n\n"
        f"## Decisions\n\n{decisions}\n"
    )


def adr(number: str, status: str = "accepted", supersedes: str = "", superseded_by: str = "") -> str:
    return (
        f"---\nid: {number}\ntitle: X\nstatus: {status}\ndate: 2026-11-21\ndecided-by: owner\n"
        f"supersedes: {supersedes}\nsuperseded-by: {superseded_by}\n---\n\n# {number} X\n"
    )


def lesson(number: str, occurrences: list[str]) -> str:
    items = "".join(f"- {item}\n" for item in occurrences)
    return (
        f"---\nid: {number}\ntitle: X\nstatus: active\ncount: {len(occurrences)}\nfirst: 2026-03-02\n"
        f"last: 2026-04-15\nmechanism:\n---\n\n# {number} X\n\n## Occurrences\n\n{items}\n## Gap\n\nG.\n\n"
        f"## Rule\n\nR.\n"
    )


@pytest.fixture
def project(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    write(tmp_path, ".keellay/config.toml", OWN)
    return tmp_path


def whole_project(root: Path) -> None:
    """One artifact of every numbered kind, with their indexes, all in the project's own form."""
    add_constitution(root)
    write(root, "docs/changes/CH-0007-export/plan.md", change("CH-0007-export"))
    write(
        root,
        "docs/changes/README.md",
        "# Changes\n\n| ID | Title | Path | Status |\n|---|---|---|---|\n"
        "| [CH-0007](CH-0007-export/plan.md) | T | change | in-progress |\n",
    )
    write(root, "docs/product/ideas/IDEA-0004-export.md", idea("IDEA-0004", "CH-0007-export"))
    write(
        root,
        "docs/product/README.md",
        "# Product\n\nIdeas, open:\n\n| Idea | Title | Status | Verdict | Change |\n|---|---|---|---|---|\n"
        "| [IDEA-0004](ideas/IDEA-0004-export.md) | X | planned | go | CH-0007 |\n\n"
        "Ideas, closed:\n\n| Idea | Title | Status |\n|---|---|---|\n",
    )
    write(root, "docs/adr/ADR-0004-old.md", adr("ADR-0004", "superseded", superseded_by="ADR-0012"))
    write(root, "docs/adr/ADR-0012-new.md", adr("ADR-0012", supersedes="ADR-0004"))
    write(
        root,
        "docs/adr/README.md",
        "# Decisions\n\nIn force:\n\n| ADR | Decision |\n|---|---|\n| [ADR-0012](ADR-0012-new.md) | New |\n\n"
        "Replaced:\n\n| ADR | Replaced by |\n|---|---|\n| [ADR-0004](ADR-0004-old.md) | ADR-0012 |\n",
    )
    write(root, "docs/lessons/LS-0003-backup.md", lesson("LS-0003", ["2026-04-15, CH-0007: a."]))
    write(
        root,
        "docs/lessons/README.md",
        "# Lessons\n\nActive (read before working):\n\n| Lesson | Rule | Count |\n|---|---|---|\n"
        "| [LS-0003](LS-0003-backup.md) | R | 1 |\n\nMechanized:\n\n| Lesson | Mechanism |\n|---|---|\n",
    )


def test_a_whole_project_in_its_own_form_is_clean(capsys, monkeypatch, project):
    whole_project(project)
    code, out = run_check(project, capsys, monkeypatch)
    assert (code, out["findings"]) == (0, [])


def test_one_file_in_the_default_form_is_reported_alone(capsys, monkeypatch, project):
    whole_project(project)
    write(project, "docs/product/ideas/I0005-other.md", idea("I0005"))
    text = (project / "docs/product/README.md").read_text(encoding="utf-8")
    write(
        project,
        "docs/product/README.md",
        text.replace("| CH-0007 |\n", "| CH-0007 |\n| [I0005](ideas/I0005-other.md) | X | planned | go | |\n"),
    )
    assert "I0005-other.md" in (project / "docs/product/README.md").read_text(encoding="utf-8")
    code, out = run_check(project, capsys, monkeypatch)
    assert code == 1
    assert out["findings"]
    assert {(f["check"], f["file"]) for f in out["findings"]} == {("front-matter", "docs/product/ideas/I0005-other.md")}
    assert all("IDEA-0005" in f["message"] for f in out["findings"])


# REQ-check-003


def test_the_projects_own_prefix_and_separator(capsys, monkeypatch, project):
    write(project, "docs/product/ideas/IDEA-0004-x.md", idea("IDEA-0004"))
    _, out = run_check(project, capsys, monkeypatch)
    assert of(out, "front-matter") == []


def test_the_default_form_where_the_project_set_its_own(capsys, monkeypatch, project):
    write(project, "docs/product/ideas/I0004-x.md", idea("I0004"))
    _, out = run_check(project, capsys, monkeypatch)
    findings = of(out, "front-matter")
    assert findings and all(f["file"] == "docs/product/ideas/I0004-x.md" for f in findings)
    assert any("IDEA-0004" in f["message"] for f in findings)


@pytest.mark.parametrize(
    "path, text, expected",
    [
        ("docs/adr/ADR-0013-x.md", adr("ADR-0013", supersedes="C0004"), "ADR-0004"),
        ("docs/changes/C0007-x/plan.md", change("C0007-x"), "CH-0007"),
        ("docs/lessons/LS0003-x.md", lesson("LS0003", ["a."]), "LS-0003"),
        ("docs/product/ideas/IDEA-0004-x.md", idea("IDEA-0004", "C0007-x"), "CH-0007"),
    ],
)
def test_another_form_names_the_projects_form(capsys, monkeypatch, project, path, text, expected):
    write(project, path, text)
    _, out = run_check(project, capsys, monkeypatch)
    findings = of(out, "front-matter")
    assert findings and any(expected in f["message"] for f in findings)


def test_a_delta_only_folder_in_the_default_form(capsys, monkeypatch, project):
    write(project, "docs/changes/C0007-x/delta/cli.md", "---\ncapability: cli\n---\n\n# Delta: cli\n")
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "front-matter")
    assert "CH-0007-topic" in finding["message"]


def test_one_number_twice_in_the_projects_form(capsys, monkeypatch, project):
    write(project, "docs/product/ideas/IDEA-0004-a.md", idea("IDEA-0004"))
    write(project, "docs/product/ideas/IDEA-0004-b.md", idea("IDEA-0004"))
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "numbers")
    assert "IDEA-0004" in finding["message"]


def test_an_idea_names_a_change_that_does_not_exist(capsys, monkeypatch, project):
    write(project, "docs/changes/CH-0001-y/plan.md", change("CH-0001-y"))
    write(project, "docs/product/ideas/IDEA-0004-x.md", idea("IDEA-0004", "CH-0042-x"))
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "ideas")
    assert "CH-0042-x" in finding["message"]


def test_superseded_adrs_in_the_projects_form(capsys, monkeypatch, project):
    write(project, "docs/adr/ADR-0004-old.md", adr("ADR-0004", "superseded"))
    write(project, "docs/adr/ADR-0012-new.md", adr("ADR-0012", supersedes="ADR-0004"))
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "adr")
    assert finding["file"] == "docs/adr/ADR-0004-old.md" and "ADR-0012" in finding["message"]


# REQ-check-011


def test_lesson_names_a_change_in_the_projects_form(capsys, monkeypatch, project):
    write(project, "docs/changes/archive/CH-0007-x/plan.md", change("CH-0007-x", "closed", "1. Something else."))
    write(
        project, "docs/lessons/LS-0003-x.md", lesson("LS-0003", ["2026-03-02, CH-0001: a.", "2026-04-15, CH-0007: b."])
    )
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "lessons")
    assert finding["file"] == "docs/lessons/LS-0003-x.md" and "CH-0007" in finding["message"]


def test_lesson_waived_in_the_projects_form(capsys, monkeypatch, project):
    write(project, "docs/changes/archive/CH-0007-x/plan.md", change("CH-0007-x", "closed", "1. LS-0003 waived."))
    write(
        project, "docs/lessons/LS-0003-x.md", lesson("LS-0003", ["2026-03-02, CH-0001: a.", "2026-04-15, CH-0007: b."])
    )
    _, out = run_check(project, capsys, monkeypatch)
    assert of(out, "lessons") == []


def test_a_change_in_the_default_form_is_not_the_projects_change(capsys, monkeypatch, project):
    write(project, "docs/changes/archive/CH-0007-x/plan.md", change("CH-0007-x", "closed", "1. Something else."))
    write(project, "docs/lessons/LS-0003-x.md", lesson("LS-0003", ["2026-03-02, C0001: a.", "2026-04-15, C0007: b."]))
    _, out = run_check(project, capsys, monkeypatch)
    assert of(out, "lessons") == []


# REQ-check-018


def test_branch_names_a_change_in_the_projects_form(capsys, monkeypatch, project):
    write(project, ".keellay/config.toml", f'level = "strict"\n{OWN}')
    write(project, "docs/changes/CH-0041-y/plan.md", change("CH-0041-y"))
    _, out = run_check(project, capsys, monkeypatch, "--branch", "feat/CH-0042-x")
    [finding] = of(out, "branch")
    assert finding["severity"] == "warning" and "CH-0042-x" in finding["message"]


def test_branch_names_a_change_that_exists_in_the_projects_form(capsys, monkeypatch, project):
    write(project, "docs/changes/CH-0042-x/plan.md", change("CH-0042-x"))
    _, out = run_check(project, capsys, monkeypatch, "--branch", "feat/CH-0042-x")
    assert of(out, "branch") == []


# REQ-check-009: an artifact number in a Depends on line is not a phase number


@pytest.mark.parametrize(
    "config, depends",
    [
        (OWN, "1, after CH-0007 and IDEA-0004 close"),
        ('[numbers]\nidea = "提案"\n', "1, after 提案0004"),
    ],
)
def test_an_artifact_number_in_depends_on_is_not_a_phase(capsys, monkeypatch, project, config, depends):
    write(project, ".keellay/config.toml", config)
    plan = change("CH-0001-x").replace(
        "### 1. One\n", "### 1. One\n\n- Role: developer\n- Depends on: —\n- Done when: x\n\n### 2. Two\n", 1
    )
    plan = plan.replace("- Depends on: —\n- Done when: it works", f"- Depends on: {depends}\n- Done when: it works")
    assert f"Depends on: {depends}" in plan
    write(project, "docs/changes/CH-0001-x/plan.md", plan)
    _, out = run_check(project, capsys, monkeypatch)
    assert of(out, "phases") == []


def test_a_phase_that_does_not_exist_is_still_found_next_to_a_number(capsys, monkeypatch, project):
    plan = change("CH-0001-x").replace("- Depends on: —", "- Depends on: 3, after CH-0007")
    assert "after CH-0007" in plan
    write(project, "docs/changes/CH-0001-x/plan.md", plan)
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "phases")
    assert "phase 3" in finding["message"]


# Names that are not numbers, prefixes that start alike, other separators and scripts


def test_names_that_do_not_start_with_a_number_are_not_numbers(capsys, monkeypatch, project):
    write(project, ".keellay/config.toml", "")
    write(project, "docs/adr/notes-2026-a.md", adr("X"))
    write(project, "docs/adr/notes-2026-b.md", adr("X"))
    _, out = run_check(project, capsys, monkeypatch)
    assert of(out, "numbers") == []
    messages = [f["message"] for f in of(out, "front-matter") if "file name" in f["message"]]
    assert len(messages) == 2 and all("must start with the number" in message for message in messages)


def test_with_a_separator_letters_before_it_read_as_a_wrong_prefix(capsys, monkeypatch, project):
    # `notes-2026` has the shape of a number when the separator is `-`, as `notes2026` has without one.
    write(project, "docs/adr/notes-2026-a.md", adr("X"))
    _, out = run_check(project, capsys, monkeypatch)
    assert any("ADR-2026" in f["message"] for f in of(out, "front-matter"))


def test_a_change_named_after_an_underscore_in_a_lesson(capsys, monkeypatch, project):
    write(project, ".keellay/config.toml", "")
    write(project, "docs/changes/archive/C0007-x/plan.md", change("C0007-x", "closed", "1. Something else."))
    write(project, "docs/lessons/L0003-x.md", lesson("L0003", ["2026-03-02, C0001: a.", "2026-04-15, see_C0007: b."]))
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "lessons")
    assert "C0007" in finding["message"]


@pytest.mark.parametrize(
    "config, path, number, valid",
    [
        ('[numbers]\nidea = "ID"\nadr = "I"\n', "docs/adr/I0007-x.md", "I0007", True),
        ('[numbers]\nidea = "ID"\nadr = "I"\n', "docs/product/ideas/I0007-x.md", "I0007", False),
        ('[numbers]\nseparator = "."\n', "docs/adr/A.0007-x.md", "A.0007", True),
        ('[numbers]\nseparator = "."\n', "docs/adr/A0007-x.md", "A0007", False),
        ('[numbers]\nadr = "決定"\nseparator = "#"\n', "docs/adr/決定#0007-x.md", "決定#0007", True),
    ],
)
def test_prefixes_and_separators_of_any_form(capsys, monkeypatch, project, config, path, number, valid):
    write(project, ".keellay/config.toml", config)
    text = adr(number) if path.startswith("docs/adr") else idea(number)
    write(project, path, text)
    _, out = run_check(project, capsys, monkeypatch)
    findings = of(out, "front-matter")
    assert (findings == []) is valid, findings


@pytest.mark.parametrize(
    "path, text, expected",
    [
        ("docs/adr/ADR-0013-x.md", adr("ADR-0013").replace("id: ADR-0013\n", "id:\n"), "ADR-0013"),
        ("docs/adr/ADR-0013-x.md", adr("ADR-0013").replace("id: ADR-0013\n", ""), "id"),
        ("docs/product/ideas/IDEA-0005-x.md", idea("IDEA-0005").replace("id: IDEA-0005\n", "id:\n"), "IDEA-0005"),
        ("docs/changes/CH-0008-x/plan.md", change("CH-0008-x").replace("id: CH-0008-x\n", ""), "id"),
    ],
)
def test_an_empty_or_missing_number_in_the_projects_form(capsys, monkeypatch, project, path, text, expected):
    assert text not in (adr("ADR-0013"), idea("IDEA-0005"), change("CH-0008-x"))
    write(project, path, text)
    _, out = run_check(project, capsys, monkeypatch)
    findings = [f for f in of(out, "front-matter") if f["file"] == path]
    assert any(expected in f["message"] for f in findings), findings


def test_a_lesson_number_inside_a_word_is_no_waiver(capsys, monkeypatch, project):
    write(project, ".keellay/config.toml", '[numbers]\nlesson = "教訓"\n')
    write(project, "docs/changes/archive/C0007-x/plan.md", change("C0007-x", "closed", "1. 見教訓0003 waived."))
    write(project, "docs/lessons/教訓0003-x.md", lesson("教訓0003", ["2026-03-02, C0001: a.", "2026-04-15, C0007: b."]))
    _, out = run_check(project, capsys, monkeypatch)
    [finding] = of(out, "lessons")
    assert "C0007" in finding["message"]
