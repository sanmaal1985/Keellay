"""Read the role contracts in `method/contracts/` and the tables of its README, and say where they break the schema.

The scaffold renders skills from what this module reads, and the `roles` check compares a project's skills with it.
The schema problems are checked by Keellay's own tests: projects do not write contracts, so `keellay check` does not
look at them.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from keellay.checks.artifacts import FrontMatterError, parse_front_matter
from keellay.checks.markdown import Section, section, without_code_blocks

SECTIONS = (
    "Purpose",
    "When active",
    "Owns",
    "Hands off",
    "Rules",
    "Project sections",
    "References",
    "Scenarios",
)
KINDS = ("core", "catalogue")
CORE_ROLES = ("product-owner", "architect", "developer", "manager")
DESCRIPTION_LIMIT = 1024
PROJECT_NAME_LIMIT = 30  # the longest project name a contract's description must leave room for

_ROLE_NAME = re.compile(r"^[a-z]+(-[a-z]+)*$")
_RULE = re.compile(r"^(\d+)\.\s+(.*)$")
_MARKER = re.compile(r"^\[(check|instruction)\]\s")
_NAMED_CHECK = re.compile(r"\(`keellay check`(, planned)?: [^)]+\)")
_HAND_OFF_ID = re.compile(r"^H\d+$")
# A From or To cell that speaks of a role in general ("any role", "the phase's role", "the roles of the first wave")
# names every role.
_ANY_ROLE = re.compile(r"\broles?\b")


@dataclass(frozen=True)
class Rule:
    number: int
    marker: str | None  # "check" or "instruction", None when the rule has no marker
    text: str  # the rule's text with its wrapped lines joined


@dataclass(frozen=True)
class Scenario:
    title: str
    steps: tuple[str, ...]


@dataclass
class Contract:
    path: Path
    meta: dict[str, object]
    headings: list[str]  # the `## ` headings in their order
    sections: dict[str, str]  # the text of each `## ` section, as written
    when_active: list[str] = field(default_factory=list)
    owns: list[tuple[str, ...]] = field(default_factory=list)
    hands_off: list[tuple[str, ...]] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    project_sections: list[tuple[str, ...]] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    triggers: list[tuple[str, ...]] = field(default_factory=list)
    scenarios: list[Scenario] = field(default_factory=list)

    @property
    def role(self) -> str:
        return str(self.meta.get("role", ""))

    @property
    def version(self) -> str:
        return str(self.meta.get("version", ""))

    def purpose(self) -> str:
        return _joined(self.sections.get("Purpose", ""))

    def description(self, project: str) -> str:
        """The skill's description: the project, the Purpose, then "Use when: " and the When active items."""
        items = "; ".join(item.removesuffix(".") for item in self.when_active)
        return f"{project} project role: {self.purpose()} Use when: {items}."


@dataclass
class Catalogue:
    """The tables of `method/contracts/README.md` every contract is compared with."""

    responsibilities: list[tuple[str, ...]]  # (artifact or step, does it, owner gate)
    hand_offs: list[tuple[str, ...]]  # (#, event, from, to, answered by)


def method_contracts(method: Path) -> tuple[Catalogue, dict[str, Contract]]:
    """The catalogue and every contract in `<method>/contracts/`, keyed by role."""
    folder = method / "contracts"
    catalogue = read_catalogue((folder / "README.md").read_text(encoding="utf-8"))
    contracts = {}
    for path in sorted(folder.glob("*.md")):
        if path.name != "README.md":
            contract = read_contract(path, path.read_text(encoding="utf-8"))
            contracts[path.stem] = contract
    return catalogue, contracts


def read_catalogue(text: str) -> Catalogue:
    return Catalogue(
        responsibilities=_table(section(text, "Responsibilities")),
        hand_offs=_table(section(text, "Hand-offs")),
    )


def read_contract(path: Path, text: str) -> Contract:
    try:
        meta, _ = parse_front_matter(text)
    except FrontMatterError:
        meta = {}
    lines = without_code_blocks(text)
    headings = [line[3:].strip() for line in lines if line.startswith("## ")]
    sections = {}
    for title in headings:
        found = section(text, title)
        if found is not None:
            sections[title] = found.text().strip("\n")
    contract = Contract(path=path, meta=dict(meta), headings=headings, sections=sections)
    when_active = section(text, "When active")
    contract.when_active = _items(when_active)
    contract.owns = _table(section(text, "Owns"))
    contract.hands_off = _table(section(text, "Hands off"))
    contract.rules = _rules(section(text, "Rules"))
    contract.project_sections = _table(section(text, "Project sections"))
    contract.references = _items(section(text, "References"))
    contract.triggers, contract.scenarios = _scenarios(sections.get("Scenarios", ""))
    return contract


def contract_problems(contract: Contract, catalogue: Catalogue) -> list[str]:
    """Where one contract breaks the rules under "Contracts" in the "Checked by" section of the README."""
    problems = []
    name = contract.path.name
    meta = contract.meta
    if not meta:
        problems.append(f"{name}: no front matter with role, kind and version")
    elif meta.get("role") != contract.path.stem or not _ROLE_NAME.match(contract.role):
        problems.append(f"{name}: role {meta.get('role')!r} must be the file name, in lowercase words and hyphens")
    if meta.get("kind") not in KINDS:
        problems.append(f"{name}: kind {meta.get('kind')!r} must be one of {', '.join(KINDS)}")
    if not re.fullmatch(r"[1-9]\d*", contract.version):
        problems.append(f"{name}: version {meta.get('version')!r} must be a whole number from 1")
    if tuple(contract.headings) != SECTIONS:
        problems.append(f"{name}: sections must be {', '.join(SECTIONS)}, in this order; found {contract.headings}")

    own = [(row[0], row[2]) for row in catalogue.responsibilities if len(row) == 3 and row[1] == contract.role]
    for row in contract.owns:
        if row not in own:
            problems.append(f"{name}: Owns row {row[0]!r} is not a row of the responsibility table for this role")
    for row in own:
        if row not in contract.owns:
            problems.append(f"{name}: responsibility row {row[0]!r} is missing from Owns")

    if not contract.purpose():
        problems.append(f"{name}: Purpose is empty")
    if not contract.when_active:
        problems.append(f"{name}: When active has no items")
    if not contract.rules:
        problems.append(f"{name}: Rules has no numbered rules")
    if not contract.project_sections:
        problems.append(f"{name}: Project sections has no rows")
    for rule in contract.rules:
        if rule.marker is None:
            problems.append(f"{name}: rule {rule.number} is marked neither [check] nor [instruction]")
        elif rule.marker == "check" and not _NAMED_CHECK.search(rule.text):
            problems.append(f"{name}: rule {rule.number} is a [check] rule that names no check")

    for row in contract.project_sections:
        if len(row) != 4 or not row[2] or not row[3]:
            problems.append(f"{name}: project section {row[0]!r} needs Evidence and Ask the owner")

    longest = contract.description("x" * PROJECT_NAME_LIMIT)
    if len(longest) > DESCRIPTION_LIMIT:
        problems.append(
            f"{name}: Purpose and When active make a description of {len(longest)} characters with a project name "
            f"of {PROJECT_NAME_LIMIT}; at most {DESCRIPTION_LIMIT}"
        )

    calls = [row for row in contract.triggers if len(row) == 2 and row[1] == "yes"]
    misses = [row for row in contract.triggers if len(row) == 2 and re.match(r"no — \S", row[1])]
    for row in contract.triggers:
        if row not in calls and row not in misses:
            problems.append(f"{name}: trigger {row[0]!r} must say `yes` or `no — <role>`")
    for kind, rows in (("triggers that call the role", calls), ("near misses", misses)):
        if not 3 <= len(rows) <= 5:
            problems.append(f"{name}: {len(rows)} {kind}; three to five")
    if not 3 <= len(contract.scenarios) <= 5:
        problems.append(f"{name}: {len(contract.scenarios)} behaviour scenarios; three to five")
    for scenario in contract.scenarios:
        words = {step.split()[0] for step in scenario.steps if step.split()}
        if not {"WHEN", "THEN"} <= words:
            problems.append(f"{name}: scenario {scenario.title!r} needs a WHEN and a THEN")
    return problems


def hand_off_problems(catalogue: Catalogue, contracts: dict[str, Contract]) -> list[str]:
    """Where the hand-off table and the contracts' Hands off break the rules under "Hand-offs" in "Checked by"."""
    problems = []
    rows = catalogue.hand_offs
    ids = {row[0] for row in rows if row}
    for row in rows:
        if len(row) != 5 or not _HAND_OFF_ID.match(row[0]) or not all(row[1:4]):
            problems.append(f"hand-off {row[0] if row else '?'}: needs a number, an event, From and To")
            continue
        for answer in (part.strip() for part in row[4].split(",")):
            if answer != "done" and answer not in ids:
                problems.append(f"hand-off {row[0]}: Answered by names {answer!r}, which is not a row")
    for role, contract in sorted(contracts.items()):
        expected = [row for row in rows if len(row) == 5 and (role == "manager" or _involves(row, role))]
        if [tuple(row) for row in contract.hands_off] != expected:
            problems.append(
                f"{contract.path.name}: Hands off must be the rows where {role} is in From or To, word for word"
                if role != "manager"
                else f"{contract.path.name}: Hands off must be every row of the hand-off table, word for word"
            )
        addressed = any(len(row) == 5 and _names(row[3], role) for row in rows)
        if addressed and not any(re.search(r"hand-off|hands off", item) for item in contract.when_active):
            problems.append(f"{contract.path.name}: When active has no item for the hand-offs addressed to {role}")
    return problems


def _involves(row: tuple[str, ...], role: str) -> bool:
    return _names(row[2], role) or _names(row[3], role)


def _names(cell: str, role: str) -> bool:
    return bool(re.search(rf"(?<![\w-]){re.escape(role)}(?![\w-])", cell) or _ANY_ROLE.search(cell))


def _table(found: Section | None) -> list[tuple[str, ...]]:
    """The body rows of the first Markdown table in a section, each as a tuple of stripped cells."""
    if found is None:
        return []
    lines: list[str] = []
    for _, text in found.body:
        if text.startswith("|"):
            lines.append(text)
        elif lines:
            break  # the first table ends at its first line that is not a row
    return [tuple(cell.strip() for cell in _split_row(line)) for line in lines[2:]]  # past header and separator


def _split_row(line: str) -> list[str]:
    """The cells of a table row; a `|` inside backticks belongs to its cell."""
    cells, current, code = [], "", False
    for char in line.strip().strip("|"):
        if char == "`":
            code = not code
        if char == "|" and not code:
            cells.append(current)
            current = ""
        else:
            current += char
    cells.append(current)
    return cells


def _items(found: Section | None) -> list[str]:
    """The top-level list items of a section, each with its wrapped lines joined."""
    if found is None:
        return []
    items: list[str] = []
    for _, text in found.body:
        if re.match(r"^[-*+]\s+\S", text):
            items.append(text[2:].strip())
        elif text.startswith(" ") and text.strip() and items:
            items[-1] += " " + text.strip()
    return items


def _rules(found: Section | None) -> list[Rule]:
    if found is None:
        return []
    numbered: list[tuple[int, str]] = []
    for _, text in found.body:
        match = _RULE.match(text)
        if match:
            numbered.append((int(match.group(1)), match.group(2).strip()))
        elif text.startswith(" ") and text.strip() and numbered:
            number, joined = numbered[-1]
            numbered[-1] = (number, f"{joined} {text.strip()}")
    rules = []
    for number, text in numbered:
        marker = _MARKER.match(text)
        rules.append(Rule(number, marker.group(1) if marker else None, text))
    return rules


def _scenarios(text: str) -> tuple[list[tuple[str, ...]], list[Scenario]]:
    """The trigger rows and the behaviour scenarios of the Scenarios section."""
    scenarios: list[Scenario] = []
    part = ""
    table: list[str] = []
    steps: list[str] = []
    title = ""
    for line in text.splitlines():
        if line.startswith("### "):
            if part == "scenario":
                scenarios.append(Scenario(title, tuple(steps)))
            heading = line[4:].strip()
            part, title, steps = ("triggers" if heading == "Triggers" else "scenario"), heading, []
        elif part == "triggers" and line.startswith("|"):
            table.append(line)
        elif part == "scenario" and re.match(r"^-\s+\S", line):
            steps.append(line[2:].strip())
    if part == "scenario":
        scenarios.append(Scenario(title, tuple(steps)))
    return [tuple(cell.strip() for cell in _split_row(line)) for line in table[2:]], scenarios


def _joined(text: str) -> str:
    return " ".join(line.strip() for line in text.splitlines() if line.strip())
