"""The role contracts and the hand-off table hold the rules of the "Checked by" section of `method/contracts/README.md`.

Each rule is tested twice: the method as it ships passes it, and a copy of the method broken in one place fails it.
"""

import shutil

import pytest

from keellay.method_files import method_dir
from keellay.roles.contracts import CORE_ROLES, contract_problems, hand_off_problems, method_contracts

METHOD = method_dir()[0]


def problems_of(method):
    catalogue, contracts = method_contracts(method)
    found = [problem for contract in contracts.values() for problem in contract_problems(contract, catalogue)]
    return found + hand_off_problems(catalogue, contracts)


def broken_method(tmp_path, file, old, new):
    """A copy of the method's contracts with `old` replaced by `new` once in `file`."""
    method = tmp_path / "method"
    shutil.copytree(METHOD / "contracts", method / "contracts")
    path = method / "contracts" / file
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {file}: the test no longer breaks anything"
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    return method


def test_the_method_holds_every_rule():
    assert problems_of(METHOD) == []


def test_the_four_core_contracts_are_read():
    catalogue, contracts = method_contracts(METHOD)
    assert sorted(contracts) == sorted(CORE_ROLES)
    assert catalogue.responsibilities and catalogue.hand_offs
    architect = contracts["architect"]
    assert architect.rules[1].marker == "check"
    assert [row[0] for row in architect.project_sections] == ["System map", "Checks and tests", "Review focus"]


def test_the_description_is_purpose_and_when_active():
    _, contracts = method_contracts(METHOD)
    description = contracts["manager"].description("Shop")
    assert description.startswith("Shop project role: A dispatcher:")
    assert "Use when: The owner brings a new request or answers an open question; A role hands off" in description
    assert description.endswith(".") and not description.endswith("..")


DEVELOPER_ROW = (
    "| Phases: cut the change into phases with role, depends-on and done-when; questions to architect and product "
    "owner | — |\n"
)
ARCHITECT_TRIGGERS = (
    "| From the manager: draft the change for planned I0004, session expiry | yes |\n"
    "| From the manager: is the export crash a fix or a change? | yes |\n"
    "| From the manager: review how C0007 is cut into phases | yes |\n"
)
NEW_SCENARIO = "\n### Scenario: one more\n\n- GIVEN a thing\n- WHEN it happens\n- THEN the agent acts\n"


@pytest.mark.parametrize(
    ("file", "old", "new", "expected"),
    [
        pytest.param("architect.md", "role: architect", "role: Architect", "role 'Architect'", id="role"),
        pytest.param("architect.md", "role: architect", "role: developer", "role 'developer'", id="role of a file"),
        pytest.param(
            "architect.md", "---\nrole: architect\nkind: core\nversion: 1\n---\n", "", "no front matter", id="none"
        ),
        pytest.param("architect.md", "kind: core", "kind: custom", "kind 'custom'", id="kind"),
        pytest.param("architect.md", "version: 1", "version: one", "version 'one'", id="version"),
        pytest.param("architect.md", "## References", "## Links", "sections must be", id="sections"),
        pytest.param("architect.md", "## Owns", "## Owns\n\n## Notes", "sections must be", id="extra section"),
        pytest.param("developer.md", DEVELOPER_ROW, "", "missing from Owns", id="owns row missing"),
        pytest.param(
            "developer.md",
            DEVELOPER_ROW,
            DEVELOPER_ROW + "| Release notes | — |\n",
            "'Release notes' is not a row",
            id="owns row of no table",
        ),
        pytest.param(
            "architect.md", "1. [instruction] The path", "1. The path", "rule 1 is marked neither", id="rule marker"
        ),
        pytest.param(
            "architect.md", " (`keellay check`: phases)", "", "rule 2 is a [check] rule that names no check", id="check"
        ),
        pytest.param(
            "architect.md",
            "| ADRs, lessons, CODEOWNERS, past review comments |",
            "| |",
            "'Review focus' needs Evidence",
            id="evidence",
        ),
        pytest.param(
            "architect.md",
            "| what the owner counts as high risk |",
            "| |",
            "'Review focus' needs Evidence and Ask the owner",
            id="ask the owner",
        ),
        pytest.param(
            "architect.md", "## Purpose\n\n", "## Purpose\n\n" + "word " * 30, "description of", id="description"
        ),
        pytest.param("developer.md", "## Purpose\n\n", "## Purpose\n\n## Notes\n\n", "Purpose is empty", id="purpose"),
        pytest.param("developer.md", "## Rules\n\n", "## Rules\n\n## Notes\n\n", "no numbered rules", id="no rules"),
        pytest.param(
            "architect.md",
            "| System map | the parts of the system",
            "System map: the parts of the system",
            "Project sections has no rows",
            id="no project sections",
        ),
        pytest.param(
            "architect.md",
            "| From the manager: is the export crash a fix or a change? | yes |",
            "| From the manager: is the export crash a fix or a change? | yse |",
            "must say `yes` or `no — <role>`",
            id="trigger answer",
        ),
        pytest.param("architect.md", ARCHITECT_TRIGGERS, "", "2 triggers that call the role", id="triggers"),
        pytest.param(
            "architect.md",
            "| Fix the typo on the login screen | no — manager |\n",
            "| Fix the typo on the login screen | no — manager |\n| Rename a variable | no — developer |\n",
            "6 near misses",
            id="near misses",
        ),
        pytest.param(
            "architect.md",
            "- AND it asks for the review in a fresh session\n",
            "- AND it asks for the review in a fresh session\n" + NEW_SCENARIO,
            "6 behaviour scenarios",
            id="scenarios",
        ),
        pytest.param(
            "architect.md",
            "- WHEN the agent takes it",
            "- AND the agent takes it",
            "'Scenario: path before plan' needs a WHEN and a THEN",
            id="scenario without when",
        ),
        pytest.param(
            "architect.md",
            "- THEN it proposes one path",
            "- AND it proposes one path",
            "'Scenario: path before plan' needs a WHEN and a THEN",
            id="scenario steps",
        ),
    ],
)
def test_a_broken_contract_fails(tmp_path, file, old, new, expected):
    problems = problems_of(broken_method(tmp_path, file, old, new))
    assert any(expected in problem for problem in problems), problems


H35 = "| H35 | Review passed;"


@pytest.mark.parametrize(
    ("file", "old", "new", "expected"),
    [
        pytest.param("README.md", "| architect | owner | H9 |", "| architect |  | H9 |", "H8: needs", id="no To"),
        pytest.param(
            "README.md",
            "| H9 | Path confirmed, sent back with what to change, or the work dropped |",
            "| H9 | |",
            "H9: needs",
            id="no event",
        ),
        pytest.param("README.md", "| architect | owner | H9 |", "| architect | owner | H99 |", "'H99'", id="answer"),
        pytest.param(
            "architect.md",
            "| H9 | Path confirmed",
            "| H9 | Path approved",
            "architect.md: Hands off must be the rows",
            id="row edited in a contract",
        ),
        pytest.param(
            "manager.md", H35, "| H35x | Review passed;", "manager.md: Hands off must be every row", id="manager"
        ),
        pytest.param(
            "architect.md",
            "hands over a hand-off addressed",
            "hands over work addressed",
            "When active has no item for the hand-offs addressed to architect",
            id="when active",
        ),
    ],
)
def test_a_broken_hand_off_fails(tmp_path, file, old, new, expected):
    problems = problems_of(broken_method(tmp_path, file, old, new))
    assert any(expected in problem for problem in problems), problems


def test_a_row_for_any_role_belongs_to_every_role(tmp_path):
    """H21 comes from "any role" and names no role: a contract that leaves it out of Hands off fails."""
    row = next(
        line
        for line in (METHOD / "contracts" / "developer.md").read_text(encoding="utf-8").splitlines(True)
        if line.startswith("| H21 |")
    )
    problems = problems_of(broken_method(tmp_path, "developer.md", row, ""))
    assert any("developer.md: Hands off must be the rows" in problem for problem in problems), problems
