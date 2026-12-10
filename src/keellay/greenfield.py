"""`keellay init` in a new project: lay down the method's default layout from the templates in `method/templates/`.

Everything is checked before the first file is written, so a refusal leaves the project as it was. A project that
already has any of these files is brownfield, which is not built yet; `AGENTS.md` is the project's own and only gets
its line.
"""

import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path
from string import Template

from keellay.paths import CONFIG_FILE, DEFAULT_SECTIONS, load_project, skills_folder
from keellay.roles.scaffold import MANIFEST_FILE, SUGGESTED_SKILLS, ScaffoldError, scaffold, wanted_roles

AGENTS_FILE = "AGENTS.md"
TEMPLATES = "templates"
# The sections a level lays down; light has no living specs (levels.md).
_SECTIONS_BY_LEVEL = {
    "light": ("product", "changes", "adr", "lessons"),
    "standard": ("product", "specs", "changes", "adr", "lessons"),
    "strict": ("product", "specs", "changes", "adr", "lessons"),
}
# The files of each section, by their template's name inside the section's template folder.
_SECTION_FILES = {
    "product": ("README.md", "prd.md"),
    "specs": ("README.md",),
    "changes": ("README.md",),
    "adr": ("README.md",),
    "lessons": ("README.md",),
}
_PLAIN_NAME = re.compile(r"^[\w][\w .-]*$")


class InitError(Exception):
    """A problem the user can fix: nothing was written."""


class ExistingProject(Exception):
    """The project already has files `init` would write: it is brownfield, which `init` does not lay down yet."""

    def __init__(self, paths: list[str]) -> None:
        super().__init__(
            f"this project already has {', '.join(paths)}; keellay init for an existing project, which proposes to "
            "keep, convert or move what is there, is not built yet. Nothing was written"
        )
        self.paths = paths


@dataclass(frozen=True)
class Laid:
    """What `init` wrote, and the folder of the role skills the next step fills."""

    files: list[str]
    skills: str


def init(root: Path, method: Path, level: str, skills_arg: str | None) -> Laid:
    """Lay the method into the project at `root` and return what was written."""
    skills = skills_folder(skills_arg) if skills_arg is not None else SUGGESTED_SKILLS
    if skills is None:
        raise InitError(f"skills path {skills_arg!r} must be a folder inside the project, relative to its root")
    templates = method / TEMPLATES
    values = {
        "project": root.name,
        "project_yaml": _yaml_scalar(root.name),
        "date": datetime.date.today().isoformat(),
        "level": level,
        "skills": skills,
    }
    config_text = _render(templates, "config.toml", values)
    project = load_project(root, config_text, config_given=True)
    skill_folders = [f"{skills}/{item.name(project.roles.prefix)}" for item in wanted_roles([])]

    existing = _existing(root, level, skill_folders)
    if existing:
        raise ExistingProject(existing)
    agents_text = _agents_text(root, (templates / "agents-line.txt").read_text(encoding="utf-8"))

    contents = {target: _render(templates, template, values) for target, template in _planned_files(level).items()}
    try:
        # The scaffold checks everything before it writes, so a refusal here still leaves the project untouched.
        written_skills = scaffold(project, method, [], None)
    except ScaffoldError as error:
        raise InitError(f"{error}. Nothing was written") from error

    files = [MANIFEST_FILE.as_posix()]
    for target, text in [(CONFIG_FILE.as_posix(), config_text), *contents.items()]:
        path = root / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        files.append(target)
    (root / AGENTS_FILE).write_text(agents_text, encoding="utf-8", newline="")
    files.append(AGENTS_FILE)
    return Laid(files=sorted(files) + written_skills, skills=skills)


def _planned_files(level: str) -> dict[str, str]:
    """Each file `init` writes from a template, relative to the root, with its template; the config apart."""
    planned = {DEFAULT_SECTIONS["constitution"]: "constitution.md"}
    for section in _SECTIONS_BY_LEVEL[level]:
        for name in _SECTION_FILES[section]:
            planned[f"{DEFAULT_SECTIONS[section]}/{name}"] = f"{section}/{name}"
    return planned


def _existing(root: Path, level: str, skill_folders: list[str]) -> list[str]:
    """What `init` would write that is already there: the config folder, the constitution, a section, a skill.

    Each file `init` writes from a template lies in one of these, so naming the folder names the file too.
    """
    candidates = [
        CONFIG_FILE.parent.as_posix(),
        DEFAULT_SECTIONS["constitution"],
        *(DEFAULT_SECTIONS[section] for section in _SECTIONS_BY_LEVEL[level]),
        *skill_folders,
    ]
    return [path for path in candidates if (root / path).exists()]


def _agents_text(root: Path, line: str) -> str:
    """`AGENTS.md` with Keellay's line added, or the line alone when there is no `AGENTS.md`."""
    path = root / AGENTS_FILE
    if not path.exists():
        return line
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise InitError(
            f"{AGENTS_FILE} cannot be read as UTF-8 ({error}); Keellay adds one line to it and edits nothing else. "
            "Save it as UTF-8 and run keellay init again. Nothing was written"
        ) from error
    if not text.strip():
        return line
    if line.strip() in text:
        return text
    # The project's own text and its line endings stay as they are; the line goes after it, set off by a blank line.
    newline = "\r\n" if "\r\n" in text else "\n"
    if not text.endswith(("\n", "\r")):
        text += newline
    return text + newline + line.replace("\n", newline)


def _render(templates: Path, name: str, values: dict[str, str]) -> str:
    return Template((templates / name).read_text(encoding="utf-8")).substitute(values)


def _yaml_scalar(name: str) -> str:
    # A folder name like `My Shop` is a plain YAML scalar; one with `:` or `#` is written as a quoted string.
    return name if _PLAIN_NAME.match(name) else json.dumps(name)
