"""Bring a project's role skills to the current contracts: `keellay roles upgrade`.

A skill is rendered again as `keellay roles scaffold` would write it now, with the text the project wrote in each
project section the contract still has, and the References items that list the project's own files. Without `apply`
nothing is written: the result is the diff of every file, which the owner sees first. The manifest is the one record
of which files in `references/` were copied from the method, so only those are removed when no longer needed.
"""

import difflib
import hashlib
import json
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from keellay.checks.artifacts import FrontMatterError, parse_front_matter
from keellay.paths import CONFIG_FILE, Project
from keellay.roles.contracts import Contract, method_contracts
from keellay.roles.scaffold import (
    MANIFEST_FILE,
    ScaffoldError,
    Wanted,
    read_manifest,
    references_of,
    render_skill,
    wanted_roles,
)

_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_HEADING = re.compile(r"^##\s+(.+?)\s*$")
_ITEM = re.compile(r"^[-*+]\s+\S")
_REFERENCE_LINK = re.compile(r"\]\((?:\./)?references/([^)\s#]+)")


class UpgradeError(ScaffoldError):
    """The upgrade cannot run; the message says what to fix. Nothing has been written."""


@dataclass
class FileChange:
    path: str  # relative to the root, with `/`
    action: Literal["modified", "added", "removed"]
    diff: str
    content: bytes | None = None  # what is written; None for a removed file


@dataclass
class SkillUpgrade:
    folder: str  # relative to the root, with `/`
    item: Wanted
    contract: Contract
    references: list[Path]
    changes: list[FileChange] = field(default_factory=list)
    entry: dict[str, Any] = field(default_factory=dict)  # its manifest entry after the upgrade
    manifest_outdated: bool = False  # the manifest records another contract version or other references

    @property
    def changed(self) -> bool:
        return bool(self.changes) or self.manifest_outdated


def upgrade(project: Project, method: Path, names: list[str], apply: bool) -> tuple[list[SkillUpgrade], list[str]]:
    """The upgrades of the skills named, or of every skill the scaffold wrote; written only with `apply`.

    Returns the skills that change, with their files, and the folders of those left unchanged.
    """
    skills = project.roles.skills
    if skills is None:
        raise UpgradeError(f"no skills path: set skills under [roles] in {CONFIG_FILE.as_posix()}")
    method = method.resolve()
    try:
        _, contracts = method_contracts(method)
    except OSError as error:
        raise UpgradeError(f"the method's contracts cannot be read: {error}") from error
    manifest = read_manifest(project.root)
    recorded: dict[str, Any] = manifest.get("skills", {})

    upgrades = [
        _plan(project, method, contracts, folder, recorded.get(folder)) for folder in _folders(project, skills, names)
    ]
    changed = [skill for skill in upgrades if skill.changed]
    unchanged = [skill.folder for skill in upgrades if not skill.changed]
    if apply:
        _write(project.root, changed, manifest)
    return changed, unchanged


def _folders(project: Project, skills: str, names: list[str]) -> list[str]:
    """The skill folders to upgrade: those named, which must exist, or every one whose skill names a contract."""
    root = project.root
    if names:
        names = list(dict.fromkeys(names))  # a role named twice is upgraded once
        folders = []
        for name, item in zip(names, wanted_roles(names), strict=True):
            folder = posixpath.join(skills, item.name(project.roles.prefix))
            if (root / folder).is_dir() and not (root / folder / "SKILL.md").is_file():
                raise UpgradeError(
                    f"{folder} has no SKILL.md: restore it from git, or remove the folder and scaffold it"
                )
            if not (root / folder / "SKILL.md").is_file():
                raise UpgradeError(
                    f"skill {posixpath.basename(folder)!r} is not in {skills}: write it with keellay roles scaffold "
                    f"{name}"
                )
            folders.append(folder)
        return folders
    base = root / skills
    if not base.is_dir():
        return []
    found = []
    for skill in sorted(base.glob("*/SKILL.md")):
        text = skill.read_bytes().decode("utf-8-sig", errors="replace")
        if "keellay-contract" not in text:
            continue
        try:
            meta, _ = parse_front_matter(text)
        except FrontMatterError:
            meta = None  # it names a contract but cannot be read: _plan refuses it with the reason
        metadata = meta.get("metadata") if meta is not None else None
        if meta is not None and not (isinstance(metadata, dict) and "keellay-contract" in metadata):
            continue  # a skill of the project's own that only mentions the word
        found.append(posixpath.join(skills, skill.parent.name))
    return found


def _plan(project: Project, method: Path, contracts: dict[str, Contract], folder: str, entry: Any) -> SkillUpgrade:
    root = project.root
    path = f"{folder}/SKILL.md"
    try:
        old = (root / path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise UpgradeError(f"{path} is not UTF-8: {error}") from error
    try:
        meta, _ = parse_front_matter(old)
    except FrontMatterError as error:
        raise UpgradeError(f"{path}: the front matter cannot be read: {error}") from error
    metadata = meta.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    role = metadata.get("keellay-contract")
    if not isinstance(role, str):
        raise UpgradeError(f"{path} has no keellay-contract under metadata: it is not a skill the scaffold wrote")
    contract = contracts.get(role)
    if contract is None:
        raise UpgradeError(f"{path}: keellay-contract {role!r} is not a contract of the method")
    qualifier = metadata.get("keellay-instance")
    item = Wanted(role, qualifier if isinstance(qualifier, str) and qualifier else None)
    name = item.name(project.roles.prefix)
    if posixpath.basename(folder) != name:
        raise UpgradeError(
            f"{folder}: its contract and the prefix under [roles] name the skill {name!r}; rename the folder or set "
            "the prefix it was written with"
        )

    sections, unclosed = _sections(old)
    if unclosed is not None:
        raise UpgradeError(
            f"{path}: a code example in the section {unclosed} is not closed, so the headings after it cannot be "
            "told apart; close its fence"
        )
    titles = [row[0] for row in contract.project_sections]
    for title in titles:
        if sum(1 for heading, _ in sections if heading == title) > 1:
            raise UpgradeError(f"{path}: the project section {title} is there twice; keep one")
    # A section of only blank space gets its fill marker back, as an empty one does.
    filled = {heading: body for heading, body in sections if heading in titles and body.strip()}

    references = references_of(method, contract)
    needed = {source.name for source in references}
    copied = set()
    if isinstance(entry, dict) and isinstance(entry.get("references"), dict):
        copied = {key.removeprefix("references/") for key in entry["references"]}
    folder_path = root / folder / "references"
    present = sorted(file.name for file in folder_path.iterdir() if file.is_file()) if folder_path.is_dir() else []
    # Any other file is the project's own and is left as it is.
    removed = [file for file in present if file in copied and file not in needed]

    references_body = next((body for heading, body in sections if heading == "References"), "")
    own_lines = _own_reference_items(references_body, needed | copied)
    new = render_skill(contract, item, project.roles.prefix, project.roles.project, references, filled, own_lines)

    skill = SkillUpgrade(folder, item, contract, references)
    _compare(skill, path, old, new.encode("utf-8"))
    for source in references:
        target = f"{folder}/references/{source.name}"
        content = source.read_bytes()
        if (root / target).is_file():
            _compare(skill, target, _text(root / target), content)
        else:
            skill.changes.append(FileChange(target, "added", _diff(target, "", content), content))
    for file in removed:
        target = f"{folder}/references/{file}"
        skill.changes.append(FileChange(target, "removed", _diff(target, _text(root / target), b"")))
    skill.entry = _entry(method, skill)
    skill.manifest_outdated = entry != skill.entry
    return skill


def _entry(method: Path, skill: SkillUpgrade) -> dict[str, Any]:
    """The manifest entry of the skill as the scaffold records it (REQ-roles-008)."""
    return {
        "contract": skill.item.role,
        "contract-version": skill.contract.version,
        "instance": skill.item.qualifier,
        "references": {
            f"references/{source.name}": {
                "source": "method/" + source.relative_to(method).as_posix(),
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            }
            for source in skill.references
        },
    }


def _compare(skill: SkillUpgrade, path: str, old: str, new: bytes) -> None:
    # Compared with LF line endings: a checkout may turn LF into CRLF, which changes no content.
    if old.replace("\r\n", "\n") != new.decode("utf-8").replace("\r\n", "\n"):
        skill.changes.append(FileChange(path, "modified", _diff(path, old, new), new))


def _diff(path: str, old: str, new: bytes) -> str:
    before = old.replace("\r\n", "\n").splitlines(keepends=True)
    after = new.decode("utf-8").replace("\r\n", "\n").splitlines(keepends=True)
    return "".join(difflib.unified_diff(before, after, fromfile=f"a/{path}", tofile=f"b/{path}"))


def _text(path: Path) -> str:
    return path.read_bytes().decode("utf-8-sig", errors="replace")


def _sections(text: str) -> tuple[list[tuple[str, str]], str | None]:
    """Each `## ` section of the skill outside code examples: its heading and its text as written, trimmed of blank
    lines at both ends; a code example inside a section is part of its text. Also the heading of the section whose
    code example is never closed, or None."""
    sections: list[tuple[str, list[str]]] = []
    fence: str | None = None
    for line in text.replace("\r\n", "\n").split("\n"):
        opening = _FENCE.match(line)
        if fence is None and not opening:
            heading = _HEADING.match(line)
            if heading:
                sections.append((heading[1], []))
                continue
        if fence is not None:
            if opening and opening[1][0] == fence[0] and len(opening[1]) >= len(fence):
                fence = None
        elif opening:
            fence = opening[1]
        if sections:
            sections[-1][1].append(line)
    unclosed = (sections[-1][0] if sections else "") if fence is not None else None
    return [(heading, "\n".join(lines).strip("\n")) for heading, lines in sections], unclosed


def _own_reference_items(body: str, generated: set[str]) -> list[str]:
    """The References items that list only files of the project's own, each with the lines wrapped under it; a
    blank line ends an item, so a paragraph after it is not taken for part of it."""
    items: list[list[str]] = []
    open_item = False
    for line in body.split("\n"):
        if _ITEM.match(line):
            items.append([line])
            open_item = True
        elif not line.strip():
            open_item = False
        elif open_item:
            items[-1].append(line)
    kept = []
    for item in items:
        names = _REFERENCE_LINK.findall("\n".join(item))
        if names and not any(name in generated for name in names):
            kept.extend(item)
    return kept


def _write(root: Path, changed: list[SkillUpgrade], manifest: dict[str, Any]) -> None:
    for skill in changed:
        for change in skill.changes:
            target = root / change.path
            if change.content is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(change.content)
        manifest.setdefault("skills", {})[skill.folder] = skill.entry
    if changed:
        path = root / MANIFEST_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
