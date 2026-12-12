"""Write the skeleton of a project's role skills from the contracts: `keellay roles scaffold`.

The skeleton holds everything a contract fixes, word for word, and one fill marker per project section; an agent then
fills the sections by the role generation procedure. Nothing is written unless every skill can be written, and a skill
folder that exists is never overwritten: replacing one is an upgrade, not a scaffold.
"""

import hashlib
import json
import posixpath
import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from keellay.checks.markdown import FILL_MARKER, without_code_blocks
from keellay.paths import CONFIG_FILE, Project, skills_folder
from keellay.roles.contracts import CORE_ROLES, DESCRIPTION_LIMIT, Contract, method_contracts

MANIFEST_FILE = Path(".keellay") / "manifest.json"
SKILL_NAME_LIMIT = 64  # the Agent Skills format's limit for `name`
SUGGESTED_SKILLS = ".agents/skills"
# The method's folders a contract's references are looked up in, in this order.
_REFERENCE_FOLDERS = ("formats", ".", "procedures")
_QUALIFIER = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_LINK = re.compile(r"\]\(([^)#\s]+\.md)(#[^)]*)?\)")
_REFERENCE_NAME = re.compile(r"`([\w.-]+\.md)`")


class ScaffoldError(Exception):
    """The scaffold cannot run; the message says what to fix. Nothing has been written."""


@dataclass(frozen=True)
class Wanted:
    role: str  # the core role whose contract is rendered
    qualifier: str | None  # the instance's qualifier, None for a core role

    def name(self, prefix: str) -> str:
        role = self.role if self.qualifier is None else f"{self.role}-{self.qualifier}"
        return f"{prefix}-{role}" if prefix else role


def valid_prefix(prefix: str) -> bool:
    """Whether the skills can be named with `prefix`: lowercase letters and digits joined by hyphens, or empty."""
    return not prefix or _QUALIFIER.fullmatch(prefix) is not None


def wanted_roles(names: list[str]) -> list[Wanted]:
    """The roles to write: the core roles when none are named; a name is a core role or `<core role>-<qualifier>`."""
    if not names:
        return [Wanted(role, None) for role in CORE_ROLES]
    wanted: list[Wanted] = []
    for name in names:
        if name in CORE_ROLES:
            wanted.append(Wanted(name, None))
            continue
        core = next((role for role in CORE_ROLES if name.startswith(role + "-")), None)
        qualifier = name[len(core) + 1 :] if core else ""
        if core is None or not _QUALIFIER.match(qualifier):
            raise ScaffoldError(
                f"unknown role {name!r}: expected a core role ({', '.join(CORE_ROLES)}) or <core role>-<qualifier>, "
                "without the prefix"
            )
        wanted.append(Wanted(core, qualifier))
    return wanted


def scaffold(project: Project, method: Path, names: list[str], skills_arg: str | None) -> list[str]:
    """Write the skills and the manifest, record `--skills` in the config, and return the folders written."""
    skills = _skills_path(project, skills_arg)
    wanted = wanted_roles(names)
    method = method.resolve()
    try:
        _, contracts = method_contracts(method)
    except OSError as error:
        raise ScaffoldError(f"the method's contracts cannot be read: {error}") from error

    prefix = project.roles.prefix
    if not valid_prefix(prefix):
        raise ScaffoldError(
            f"prefix {prefix!r} under [roles] must be lowercase letters and digits joined by hyphens, or empty"
        )
    if (project.root / skills).is_file():
        raise ScaffoldError(f"skills path {skills!r} is a file, not a folder")
    folders = {item: posixpath.join(skills, item.name(prefix)) for item in wanted}
    for item in wanted:
        if len(item.name(prefix)) > SKILL_NAME_LIMIT:
            raise ScaffoldError(f"skill name {item.name(prefix)!r} is longer than {SKILL_NAME_LIMIT} characters")
    existing = [folder for folder in folders.values() if (project.root / folder).exists()]
    if existing:
        raise ScaffoldError(
            f"skill folder already there: {', '.join(existing)}; scaffold never overwrites a skill. Name only the "
            "roles still missing, or bring an existing skill to the current contract with keellay roles upgrade"
        )
    references = {item: references_of(method, contracts[item.role]) for item in wanted}
    rendered = {
        item: render_skill(contracts[item.role], item, prefix, project.roles.project, references[item])
        for item in wanted
    }
    manifest = read_manifest(project.root)
    config_edit = _config_with_skills(project.root, skills) if skills_arg is not None else None

    for item, folder in folders.items():
        contract = contracts[item.role]
        target = project.root / folder
        (target / "references").mkdir(parents=True)
        (target / "SKILL.md").write_text(rendered[item], encoding="utf-8", newline="\n")
        copied: dict[str, dict[str, str]] = {}
        for source in references[item]:
            shutil.copyfile(source, target / "references" / source.name)
            copied[f"references/{source.name}"] = {
                "source": "method/" + source.relative_to(method).as_posix(),
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            }
        manifest.setdefault("skills", {})[folder] = {
            "contract": item.role,
            "contract-version": contract.version,
            "instance": item.qualifier,
            "references": copied,
        }

    manifest_path = project.root / MANIFEST_FILE
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if config_edit is not None:
        config_path = project.root / CONFIG_FILE
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_bytes(config_edit)
    return list(folders.values())


def render_skill(
    contract: Contract,
    item: Wanted,
    prefix: str,
    project: str,
    references: list[Path],
    filled: dict[str, str] | None = None,
    own_references: list[str] | None = None,
) -> str:
    """The skill's `SKILL.md`: front matter, the contract's fixed sections, the fill markers and the References.

    The upgrade passes what the project wrote: `filled`, the text of each project section, replaces that section's
    marker, and `own_references`, the References items that list the project's own files, follow the generated ones.
    """
    filled = filled or {}
    description = contract.description(project)
    if len(description) > DESCRIPTION_LIMIT:
        raise ScaffoldError(
            f"the description of {item.name(prefix)} would be {len(description)} characters, over "
            f"{DESCRIPTION_LIMIT}: set a shorter project under [roles]"
        )
    description = description.replace("\\", "\\\\").replace('"', '\\"')
    metadata = [f"  keellay-contract: {item.role}", f'  keellay-contract-version: "{contract.version}"']
    if item.qualifier is not None:
        metadata.append(f"  keellay-instance: {item.qualifier}")
    parts = [
        f'---\nname: {item.name(prefix)}\ndescription: "{description}"\nmetadata:\n' + "\n".join(metadata) + "\n---\n"
    ]
    for title in ("Owns", "Hands off", "Rules"):
        parts.append(f"## {title}\n\n{contract.sections[title]}\n")
    for row in contract.project_sections:
        title, holds, evidence, ask = row
        marker = f"{FILL_MARKER}{title}\n- Holds: {holds}\n- Evidence: {evidence}\n- Ask the owner: {ask}\n-->"
        parts.append(f"## {title}\n\n{filled.get(title, marker)}\n")
    lines = [*_reference_lines(contract, references), *(own_references or [])]
    parts.append("## References\n\n" + "\n".join(lines) + "\n")
    return "\n".join(parts)


def _reference_lines(contract: Contract, references: list[Path]) -> list[str]:
    """The contract's References with each file named as a link into `references/`, then the files they link to."""
    named: set[str] = set()
    lines: list[str] = []
    for item in contract.references:
        names = _REFERENCE_NAME.findall(item)
        named.update(names)
        lines.append("- " + _REFERENCE_NAME.sub(lambda match: f"[{match[1]}](references/{match[1]})", item))
    linked = [path.name for path in references if path.name not in named]
    if linked:
        links = ", ".join(f"[{name}](references/{name})" for name in linked)
        lines.append(f"- {links} — linked from the references above; read when they point there.")
    return lines


def references_of(method: Path, contract: Contract) -> list[Path]:
    """The method files the contract's References name, and the files those link to, in the order first met."""
    found: list[Path] = []
    pending = [name for item in contract.references for name in _REFERENCE_NAME.findall(item)]
    while pending:
        name = pending.pop(0)
        path = next(
            (method / folder / name for folder in _REFERENCE_FOLDERS if (method / folder / name).is_file()), None
        )
        if path is None:
            raise ScaffoldError(f"{contract.path.name}: reference {name!r} is not a file of the method")
        path = path.resolve()
        if path in found:
            continue
        found.append(path)
        prose = "\n".join(without_code_blocks(path.read_text(encoding="utf-8")))
        for match in _LINK.finditer(prose):
            target = (path.parent / match[1]).resolve()
            if "/" not in match[1] and target.is_file() and target not in found:
                pending.append(match[1])
    return found


def _skills_path(project: Project, skills_arg: str | None) -> str:
    raw = skills_arg if skills_arg is not None else project.roles.skills
    if not raw or not raw.strip():
        raise ScaffoldError(
            f"no skills path: give --skills <path>, for example --skills {SUGGESTED_SKILLS}, or set skills under "
            f"[roles] in {CONFIG_FILE.as_posix()}"
        )
    skills = skills_folder(raw)
    if skills is None:
        raise ScaffoldError(f"skills path {raw.strip()!r} must be a folder inside the project, relative to its root")
    return skills


def read_manifest(root: Path) -> dict[str, Any]:
    path = root / MANIFEST_FILE
    if not path.is_file():
        return {}
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ScaffoldError(
            f"{MANIFEST_FILE.as_posix()} is not valid UTF-8 JSON: {error}; fix it from git, or remove it and run "
            "keellay roles upgrade --apply to write it again (the record of copied files it held is then lost)"
        ) from error
    except OSError as error:
        raise ScaffoldError(f"{MANIFEST_FILE.as_posix()} cannot be read: {error}") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("skills", {}), dict):
        raise ScaffoldError(f"{MANIFEST_FILE.as_posix()} must be an object with a `skills` object")
    return manifest


_ROLES_HEADER = re.compile(r"^\s*\[\s*roles\s*\]\s*(#.*)?$")
_TABLE_HEADER = re.compile(r"^\s*\[")
_SKILLS_LINE = re.compile(r"^\s*skills\s*=")


def _config_with_skills(root: Path, skills: str) -> bytes | None:
    """The config with `skills` set under `[roles]`, the rest of the file as it was; None when already set.

    The standard library only reads TOML, so the edit is made on the text: a `[roles]` table is appended, or the
    `skills` line inside the existing one is added or replaced. Other forms of `roles` stop the scaffold, and the
    edited text is parsed again to confirm it says what was meant. The file's line endings and byte order mark are
    kept.
    """
    path = root / CONFIG_FILE
    raw = path.read_bytes() if path.is_file() else b""
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    try:
        text = raw[len(bom) :].decode("utf-8")
    except UnicodeDecodeError as error:
        raise ScaffoldError(f"{CONFIG_FILE.as_posix()}: not UTF-8: {error}") from error
    newline = "\r\n" if "\r\n" in text else "\n"
    if not text.strip():
        text = ""
    try:
        config = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ScaffoldError(f"{CONFIG_FILE.as_posix()}: not valid TOML: {error}") from error
    if isinstance(config.get("roles"), dict) and config["roles"].get("skills") == skills:
        return None
    value = f"skills = {json.dumps(skills, ensure_ascii=False)}"
    lines = text.splitlines()
    header = next((index for index, line in enumerate(lines) if _ROLES_HEADER.match(line)), None)
    if header is None:
        if "roles" in config:
            raise ScaffoldError(
                f"{CONFIG_FILE.as_posix()}: roles is not written as a [roles] table; set skills = "
                f"{json.dumps(skills)} in it by hand"
            )
        edited = [*lines, *([""] if lines and lines[-1].strip() else []), "[roles]", value]
    else:
        end = next((index for index in range(header + 1, len(lines)) if _TABLE_HEADER.match(lines[index])), len(lines))
        line = next((index for index in range(header + 1, end) if _SKILLS_LINE.match(lines[index])), None)
        edited = list(lines)
        if line is None:
            edited.insert(header + 1, value)
        else:
            edited[line] = value
    result = newline.join(edited) + newline
    try:
        check = tomllib.loads(result)
    except tomllib.TOMLDecodeError as error:
        raise ScaffoldError(f"{CONFIG_FILE.as_posix()}: setting skills would break the file: {error}") from error
    if check.get("roles", {}).get("skills") != skills:
        raise ScaffoldError(f"{CONFIG_FILE.as_posix()}: skills could not be set under [roles]; set it by hand")
    return bom + result.encode("utf-8")
