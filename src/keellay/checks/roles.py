"""The `roles` check: a project's role skills still say what their contracts say, and their project sections are filled.

Only skills under the `skills` folder of `[roles]` whose front matter names a `keellay-contract` are checked; a skill
of the project's own is left alone. The contracts come from the method the CLI ships, the same ones the scaffold
renders from. Whether a filled section carries another project's names is left to review: it cannot be read from the
files.
"""

import posixpath
import re
from pathlib import Path

from keellay.checks import Finding
from keellay.checks.artifacts import FrontMatterError, parse_front_matter
from keellay.checks.markdown import section, without_code_blocks
from keellay.checks.source import Source
from keellay.method_files import method_dir
from keellay.paths import Project
from keellay.roles.contracts import DESCRIPTION_LIMIT, Contract, method_contracts
from keellay.roles.scaffold import FILL_MARKER, Wanted, references_of

CHECK = "roles"
BODY_LIMIT = 500  # lines; longer content belongs in references/
UPGRADE_HINT = ", or run keellay roles upgrade"  # it restores every fixed part and copied file at once


def check(project: Project, source: Source) -> list[Finding]:
    skills = project.roles.skills
    if skills is None:
        return []
    method = method_dir()[0].resolve()
    _, contracts = method_contracts(method)
    findings: list[Finding] = []
    prefix = posixpath.join(skills, "")
    for path in source.files_under(skills):
        parts = path[len(prefix) :].split("/")
        if len(parts) != 2 or parts[1] != "SKILL.md":
            continue
        findings += _check_skill(project, source, method, contracts, path, parts[0])
    return findings


def _check_skill(
    project: Project, source: Source, method: Path, contracts: dict[str, Contract], path: str, folder: str
) -> list[Finding]:
    text = source.read(path)

    def error(message: str, line: int | None = None) -> Finding:
        return Finding(CHECK, "error", path, line, f"{folder}: {message}")

    try:
        meta, positions = parse_front_matter(text)
    except FrontMatterError as problem:
        # A skill of the project's own is the agent's to check; one that names a contract was written by the scaffold.
        if "keellay-contract" in text:
            return [error(f"the front matter cannot be read: {problem}")]
        return []
    metadata = meta.get("metadata")
    if not isinstance(metadata, dict) or "keellay-contract" not in metadata:
        return []
    raw = text.splitlines()
    contract_file = f"contracts/{metadata.get('keellay-contract')}.md"
    restore = f"restore it from {contract_file} in the method (keellay info: method_dir){UPGRADE_HINT}"

    role = metadata.get("keellay-contract")
    contract = contracts.get(role) if isinstance(role, str) else None
    if contract is None:
        return [error(f"keellay-contract {role!r} is not a contract of the method", positions.get("metadata"))]
    qualifier = metadata.get("keellay-instance")
    item = Wanted(contract.role, qualifier if isinstance(qualifier, str) and qualifier else None)
    findings: list[Finding] = []

    expected_name = item.name(project.roles.prefix)
    name = meta.get("name")
    if name != folder or name != expected_name:
        findings.append(error(f"name {name!r} must be the folder's name and {expected_name!r}", positions.get("name")))
    description = meta.get("description")
    expected_description = contract.description(project.roles.project)
    if not isinstance(description, str) or len(description) > DESCRIPTION_LIMIT:
        findings.append(error(f"description must be text of at most {DESCRIPTION_LIMIT} characters"))
    elif description != expected_description:
        findings.append(
            error(
                f"description must be {project.roles.project!r} project role: followed by the contract's Purpose and "
                "When active, word for word",
                positions.get("description"),
            )
        )

    for title in ("Owns", "Hands off", "Rules"):
        found = section(text, title)
        if found is None:
            findings.append(error(f"the section {title} is missing; {restore}"))
        elif found.text().strip("\n") != contract.sections.get(title, ""):
            findings.append(
                error(f"the section {title} differs from the {contract.role} contract's; {restore}", found.line)
            )
    for row in contract.project_sections:
        found = section(text, row[0])
        if found is None:
            findings.append(error(f"the project section {row[0]} is missing; add it under its heading `## {row[0]}`"))
        elif not any(raw[number - 1].strip() for number, _ in found.body):  # a code example counts as text
            findings.append(
                error(
                    f"the project section {row[0]} is empty; fill it from its evidence, or say in one line why the "
                    "project does not need it",
                    found.line,
                )
            )

    # The scaffold writes a marker at the start of a line; one shown in a code example is not a marker.
    lines = without_code_blocks(text)
    for number, line in enumerate(lines, start=1):
        if line.startswith(FILL_MARKER):
            marked = line[len(FILL_MARKER) :].split("-->")[0].strip()
            findings.append(
                error(
                    f"the section {marked} still holds its fill marker; replace it with what the marker says the "
                    "section holds, from its evidence, asking the owner what it says to ask, by "
                    "procedures/role-generation.md in the method",
                    number,
                )
            )
    body = len(lines) - _front_matter_end(lines) - 1
    if body >= BODY_LIMIT:
        findings.append(
            error(f"the body has {body} lines; keep it under {BODY_LIMIT} and move the rest to references/")
        )

    findings += _check_references(source, method, contract, path, folder, text)
    return findings


def _front_matter_end(lines: list[str]) -> int:
    """The index of the line that closes the front matter; the skill's front matter has been read, so it exists."""
    return next((index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---"), 0)


def _check_references(
    source: Source, method: Path, contract: Contract, path: str, folder: str, text: str
) -> list[Finding]:
    # The method is the one this CLI ships; its contracts' references were checked by Keellay's tests.
    sources = {source_path.name: source_path for source_path in references_of(method, contract)}
    listed_section = section(text, "References")
    listed = listed_section.text() if listed_section is not None else ""
    listed_names = set(re.findall(r"\]\((?:\./)?references/([^)\s#]+)", "\n".join(without_code_blocks(listed))))
    folder_path = posixpath.dirname(path)

    def copy_again(name: str) -> str:
        method_file = sources.get(name)
        if method_file is None:  # a reference of the project's own has no source in the method
            return "restore it"
        source_file = method_file.relative_to(method).as_posix()
        return f"copy it again from {source_file} in the method (keellay info: method_dir){UPGRADE_HINT}"

    findings = []
    restore_section = (
        "list each file of references/ with when to read it, as `keellay roles scaffold` writes the section"
        + UPGRADE_HINT
    )
    # The contract is what the section is compared with, so a skill that lost both the section and references/ is
    # still reported. A contract with no references needs no section; every shipped contract has some.
    if listed_section is None and sources:
        findings.append(
            Finding(CHECK, "error", path, None, f"{folder}: the section References is missing; {restore_section}")
        )
    elif listed_section is not None:
        for name in sorted(set(sources) - listed_names):
            if not source.is_file(posixpath.join(folder_path, "references", name)):  # else: reported as not listed
                findings.append(
                    Finding(
                        CHECK,
                        "error",
                        path,
                        listed_section.line,
                        f"{folder}: the section References does not list references/{name}, which the contract "
                        f"needs; list it and {copy_again(name)}",
                    )
                )
    for name in sorted(listed_names):
        if not source.is_file(posixpath.join(folder_path, "references", name)):
            line = listed_section.line if listed_section is not None else None
            findings.append(
                Finding(
                    CHECK, "error", path, line, f"{folder}: references/{name} is listed but missing; {copy_again(name)}"
                )
            )
    for file in source.files_under(posixpath.join(folder_path, "references")):
        name = file[len(folder_path) + len("/references/") :]
        if name not in listed_names and listed_section is not None:  # a missing section is reported once, above
            findings.append(
                Finding(CHECK, "error", file, None, f"{folder}: references/{name} is not listed under References")
            )
        method_file = sources.get(name)
        # Compared by text with LF line endings: a checkout may turn LF into CRLF, which changes no content.
        copied = source.read(file).replace("\r\n", "\n")
        if method_file is not None and copied != method_file.read_text(encoding="utf-8-sig").replace("\r\n", "\n"):
            findings.append(
                Finding(
                    CHECK,
                    "error",
                    file,
                    None,
                    f"{folder}: references/{name} differs from its source in the method; {copy_again(name)}",
                )
            )
    return findings
