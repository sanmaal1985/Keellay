"""The `phases` check: every phase of an open change's plan says who does it, after what, and when it is done.

A phase is a `###` heading under `## Phases`; its fields are top-level list items (`- Role: developer`). Archived
plans are history and are not checked: the format may have changed since they closed.
"""

import re
from dataclasses import dataclass, field

from keellay.checks import Finding
from keellay.checks.artifacts import Artifact
from keellay.checks.markdown import without_code_blocks
from keellay.checks.numbering import Numbering
from keellay.checks.source import Source

CHECK = "phases"
CORE_ROLES = ("architect", "developer", "product-owner", "manager")
FIELDS = ("Role", "Depends on", "Done when")
_CORE = "|".join(re.escape(role) for role in CORE_ROLES)
_ROLE = re.compile(rf"^(?:{_CORE})(?:-[a-z0-9]+(?:-[a-z0-9]+)*)?$")
_FIELD = re.compile(r"^[-*]\s+(Role|Depends on|Done when)\s*:(.*)$")
_NUMBERED_HEADING = re.compile(r"^###\s+(\d+)\.")
# A phase number stands alone: the digits of an artifact ID such as `C0007` in the same line are not one, and neither
# are the parts of a date (`after the 2026-11-23 sync`), which are taken out first.
_PHASE_NUMBER = re.compile(r"(?<![A-Za-z0-9])\d+(?![A-Za-z0-9])")
_DATE = re.compile(r"(?<![A-Za-z0-9])\d{4}-\d{2}-\d{2}(?![A-Za-z0-9])")


@dataclass
class Phase:
    name: str  # "phase 2", or the heading text when the heading has no number
    number: str | None
    line: int
    fields: dict[str, tuple[str, int]] = field(default_factory=dict)  # field name -> (value, line)


def check(artifacts: list[Artifact], source: Source, numbering: Numbering) -> list[Finding]:
    # The project's numbers are taken out like dates: with a separator (`CH-0007`) or a prefix in another script
    # (`提案0004`), their digits would otherwise stand alone.
    numbers = re.compile(rf"(?<!\w)(?:{'|'.join(numbering.pattern(kind) for kind in numbering.prefixes)})(?!\d)")
    findings = []
    for plan in artifacts:
        if plan.kind != "change" or plan.archived or plan.meta is None:
            continue
        findings += _check_plan(plan, source.read(plan.file), numbers)
    return findings


def _check_plan(plan: Artifact, text: str, artifact_numbers: re.Pattern[str]) -> list[Finding]:
    found = _phases(text)
    if found is None or not found[1]:
        status = (plan.meta or {}).get("status")
        if status and status != "draft":
            if found is None:
                # No section to point at: the status line is what makes the missing phases a finding.
                return [
                    _finding(
                        plan,
                        plan.meta_lines.get("status"),
                        f"the plan is `{status}` and has no `## Phases` "
                        f"section; phases are cut before the owner "
                        f"approves the plan",
                    )
                ]
            return [
                _finding(
                    plan,
                    found[0],
                    f"the plan is `{status}` and has no phase; phases are cut before the owner approves the plan",
                )
            ]
        return []
    phases = found[1]
    numbers = {phase.number for phase in phases if phase.number}
    findings = []
    for phase in phases:
        for name in FIELDS:
            if name not in phase.fields:
                findings.append(_finding(plan, phase.line, f"{phase.name} has no `{name}` line"))
        if "Role" in phase.fields:
            role, line = phase.fields["Role"]
            if not _ROLE.match(role):
                findings.append(
                    _finding(
                        plan,
                        line,
                        f"{phase.name}: unknown role `{role}`; a role is one of "
                        f"{', '.join(CORE_ROLES)} or an instance `<core role>-<qualifier>`",
                    )
                )
        if "Depends on" in phase.fields:
            value, line = phase.fields["Depends on"]
            for number in _PHASE_NUMBER.findall(artifact_numbers.sub(" ", _DATE.sub(" ", value))):
                if number.lstrip("0") not in {n.lstrip("0") for n in numbers}:
                    findings.append(
                        _finding(plan, line, f"{phase.name} depends on phase {number}, which the plan does not have")
                    )
    return findings


def _phases(text: str) -> tuple[int, list[Phase]] | None:
    """The line of `## Phases` and the phases under it, or None when the plan has no such section."""
    lines = without_code_blocks(text)
    start = next((index for index, line in enumerate(lines) if re.match(r"^##\s+Phases\s*$", line)), None)
    if start is None:
        return None
    phases: list[Phase] = []
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if re.match(r"^##\s", line):
            break
        if line.startswith("### "):
            number = _NUMBERED_HEADING.match(line)
            name = f"phase {number.group(1)}" if number else f"phase `{line[4:].strip()}`"
            phases.append(Phase(name, number.group(1) if number else None, index + 1))
            continue
        item = _FIELD.match(line)
        if item and phases:
            value = item.group(2).strip().strip("`").strip()
            phases[-1].fields.setdefault(item.group(1), (value, index + 1))
    return start + 1, phases


def _finding(plan: Artifact, line: int | None, message: str) -> Finding:
    return Finding(CHECK, "error", plan.file, line, message)
