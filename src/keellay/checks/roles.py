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
from keellay.roles.scaffold import FILL_MARKER, ScaffoldError, Wanted, references_of

CHECK = "roles"
BODY_LIMIT = 500  # lines; longer content belongs in references/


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
    try:
        meta, positions = parse_front_matter(text)
    except FrontMatterError:
        return []  # not a skill Keellay wrote; the Agent Skills format is the agent's to check
    metadata = meta.get("metadata")
    if not isinstance(metadata, dict) or "keellay-contract" not in metadata:
        return []

    def error(message: str, line: int | None = None) -> Finding:
        return Finding(CHECK, "error", path, line, f"{folder}: {message}")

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
            findings.append(error(f"the section {title} is missing"))
        elif found.text().strip("\n") != contract.sections.get(title, ""):
            findings.append(error(f"the section {title} differs from the {contract.role} contract's", found.line))
    for row in contract.project_sections:
        if section(text, row[0]) is None:
            findings.append(error(f"the project section {row[0]} is missing"))

    lines = text.splitlines()
    for number, line in enumerate(lines, start=1):
        if FILL_MARKER in line:
            marked = line.split(FILL_MARKER, 1)[1].split("-->")[0].strip()
            findings.append(error(f"the section {marked} still holds its fill marker", number))
    end = next((index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---"), 0)
    if len(lines) - end - 1 >= BODY_LIMIT:
        findings.append(
            error(f"the body has {len(lines) - end - 1} lines; under {BODY_LIMIT}, the rest in references/")
        )

    findings += _check_references(source, method, contract, path, folder, text)
    return findings


def _check_references(
    source: Source, method: Path, contract: Contract, path: str, folder: str, text: str
) -> list[Finding]:
    try:
        sources = {source_path.name: source_path for source_path in references_of(method, contract)}
    except ScaffoldError:
        sources = {}
    listed_section = section(text, "References")
    listed = listed_section.text() if listed_section is not None else ""
    listed_names = set(re.findall(r"\]\(references/([^)\s#]+)", "\n".join(without_code_blocks(listed))))
    folder_path = posixpath.dirname(path)
    findings = []
    for file in source.files_under(posixpath.join(folder_path, "references")):
        name = file[len(folder_path) + len("/references/") :]
        if name not in listed_names:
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
                    f"{folder}: references/{name} differs from its source in the method; copy it again",
                )
            )
    return findings
