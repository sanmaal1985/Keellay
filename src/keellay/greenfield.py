"""`keellay init` in a new project: lay down the method's default layout from the templates in `method/templates/`.

First it assesses the project (`assessment.py`): it lays the method down when it is sure the project is new, asks for
the owner's confirmation when it finds only weak signs of work already begun, and leaves a project with strong signs
to brownfield, which is not built yet. Everything is checked before the first file is written, so a refusal leaves the
project as it was, and nothing `init` finds is ever deleted or changed.
"""

import datetime
import re
import stat
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from string import Template

from keellay import __version__
from keellay.assessment import Assessment, AssessmentError, assess
from keellay.paths import CONFIG_FILE, DEFAULT_SECTIONS, default_prefix, load_project, skills_folder
from keellay.roles.scaffold import (
    MANIFEST_FILE,
    SUGGESTED_SKILLS,
    ScaffoldError,
    scaffold,
    valid_prefix,
    wanted_roles,
)

AGENTS_FILE = "AGENTS.md"
TEMPLATES = "templates"
WORKFLOW = ".github/workflows/keellay.yml"
# The two documents `init` leaves fill markers in, for the owner to fill first.
CONSTITUTION_FILE = DEFAULT_SECTIONS["constitution"]
PRD_FILE = f"{DEFAULT_SECTIONS['product']}/prd.md"
# CI runs the hook's checks from level standard up (levels.md).
_WORKFLOW_LEVELS = ("standard", "strict")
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


class InitError(Exception):
    """A problem the user can fix: nothing was written."""


class ExistingProject(Exception):
    """A strong sign that work has already begun: the project is brownfield, which `init` does not lay down yet."""

    def __init__(self, assessment: Assessment) -> None:
        strong = [sign.path for sign in assessment.found if sign.strength == "strong"]
        super().__init__(
            f"work in this project has already begun: {', '.join(strong)}. keellay init for an existing project, "
            "which proposes to keep, convert or move what is there, is not built yet. If the owner wants to start "
            "clean instead, remove what was found, with the owner's yes, and run keellay init again. Nothing was "
            "written"
        )
        self.assessment = assessment


class NeedsConfirmation(Exception):
    """Only weak signs: the owner decides whether the method is laid down next to them."""

    def __init__(self, assessment: Assessment) -> None:
        super().__init__(
            f"this project has files that may be notes or an agent's instructions: "
            f"{', '.join(sign.path for sign in assessment.found)}. Ask the owner whether to lay the method down next "
            "to them, which leaves them as they are; on a yes run keellay init --confirmed. Nothing was written"
        )
        self.assessment = assessment


@dataclass(frozen=True)
class Laid:
    """What `init` wrote, the folder of the role skills the next step fills, and the assessment it went on."""

    files: list[str]
    skills: str
    assessment: Assessment
    warnings: list[str]


def init(
    root: Path,
    method: Path,
    level: str,
    skills_arg: str | None,
    confirmed: bool = False,
    in_git: bool = True,
    project_arg: str | None = None,
    prefix_arg: str | None = None,
) -> Laid:
    """Lay the method into the project at `root` and return what was written."""
    skills = skills_folder(skills_arg) if skills_arg is not None else SUGGESTED_SKILLS
    if skills is None:
        raise InitError(f"skills path {skills_arg!r} must be a folder inside the project, relative to its root")
    name, prefix = _name_and_prefix(root, project_arg, prefix_arg)
    templates = method / TEMPLATES
    values = {
        "project": name,
        # Quoted always: a name like `true`, `123` or `Shop #2` would otherwise be read back as another value.
        "project_yaml": _quoted(name),
        "date": datetime.date.today().isoformat(),
        "level": level,
        "skills": skills,
        "skills_toml": _quoted(skills),
        "prefix_toml": _quoted(prefix),
        "project_toml": _quoted(name),
    }
    config_text = _render(templates, "config.toml", values)
    project = load_project(root, config_text, config_given=True)
    skill_folders = [f"{skills}/{item.name(project.roles.prefix)}" for item in wanted_roles([])]

    hook = _hook_path(root) if in_git else None
    try:
        assessment = assess(root, in_git, _layout_paths(level, skill_folders), hook)
    except AssessmentError as error:
        raise InitError(str(error)) from error
    if assessment.confidence == "low":
        raise ExistingProject(assessment)
    if assessment.confidence == "medium" and not confirmed:
        raise NeedsConfirmation(assessment)
    agents = root / AGENTS_FILE
    if agents.exists() and not agents.is_file():
        raise InitError(f"{AGENTS_FILE} is there but is not a file; init writes its line into it. Nothing was written")

    contents = {target: _render(templates, template, values) for target, template in _planned_files(level).items()}
    warnings = []
    if level in _WORKFLOW_LEVELS:
        # GitHub's `${{ }}` and the shell's variables start with `$` too, so only `$version` is replaced here.
        contents[WORKFLOW] = (templates / "keellay.yml").read_text(encoding="utf-8").replace("$version", __version__)
        if not re.fullmatch(r"\d+\.\d+\.\d+", __version__):
            warnings.append(
                f"this Keellay is version {__version__}, which no release tag names, so the workflow in {WORKFLOW} "
                f"installs a tag that may not exist: set it to a released version"
            )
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
    # An AGENTS.md with text is a strong sign, so the one here is missing or empty and gets the line alone.
    (root / AGENTS_FILE).write_bytes((templates / "agents-line.txt").read_bytes())
    files.append(AGENTS_FILE)

    # The hook comes last: once it is there, a commit runs `keellay check`, which needs the constitution and the line.
    if hook is None:
        warnings.append(
            "no git repository here, so no pre-commit hook was installed and nothing checks a commit; after git "
            "init, copy templates/pre-commit from the method (keellay info: method_dir) to .git/hooks/pre-commit"
        )
    else:
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_bytes((templates / "pre-commit").read_bytes())
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        files.append(hook.relative_to(root).as_posix() if hook.is_relative_to(root) else hook.as_posix())
    return Laid(files=sorted(files) + written_skills, skills=skills, assessment=assessment, warnings=warnings)


def _name_and_prefix(root: Path, project_arg: str | None, prefix_arg: str | None) -> tuple[str, str]:
    """The project's name and the skills' prefix: as given, else the name from the folder and the prefix from the name.

    A name with no Latin letters or digits (`Магазин`) gives no prefix, so the folder's name is tried next: an empty
    prefix is valid, and without this the skills would silently lose it.
    """
    if project_arg is None:
        name = root.name
    else:
        name = project_arg.strip()
        if not name:
            raise InitError(
                "--project must name the project; leave it out to use the folder's name. Nothing was written"
            )
        # A line break would split the titles and the skills' one-line description, which the roles check then fails;
        # Zl and Zp are the line and paragraph separators, which split a line as a control character does.
        if any(unicodedata.category(char) in ("Cc", "Zl", "Zp") for char in name):
            raise InitError(f"--project {name!r} must be one line with no control characters. Nothing was written")
    if prefix_arg is None:
        return name, default_prefix(name) or default_prefix(root.name)
    if not valid_prefix(prefix_arg):
        raise InitError(
            f"--prefix {prefix_arg!r} must be lowercase letters and digits joined by hyphens, or empty. Nothing was "
            "written"
        )
    return name, prefix_arg


def _hook_path(root: Path) -> Path:
    """Where git runs the `pre-commit` hook from: `.git/hooks`, or the folder `core.hooksPath` names."""
    found = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks/pre-commit"], cwd=root, capture_output=True, text=True, check=False
    )
    if found.returncode != 0:
        raise InitError(f"git could not tell where the hooks go: {found.stderr.strip()}. Nothing was written")
    return (root / found.stdout.strip()).resolve()


def _planned_files(level: str) -> dict[str, str]:
    """Each file `init` writes from a template, relative to the root, with its template; the config apart."""
    planned = {DEFAULT_SECTIONS["constitution"]: "constitution.md"}
    for section in _SECTIONS_BY_LEVEL[level]:
        for name in _SECTION_FILES[section]:
            planned[f"{DEFAULT_SECTIONS[section]}/{name}"] = f"{section}/{name}"
    return planned


def _layout_paths(level: str, skill_folders: list[str]) -> list[str]:
    """What `init` writes into: the config folder, the constitution, the sections of the level and the skills.

    Each file `init` writes from a template lies in one of these, so a path already there names the file too.
    """
    return [
        CONFIG_FILE.parent.as_posix(),
        DEFAULT_SECTIONS["constitution"],
        *(DEFAULT_SECTIONS[section] for section in _SECTIONS_BY_LEVEL[level]),
        *skill_folders,
        *([WORKFLOW] if level in _WORKFLOW_LEVELS else []),
    ]


def _quoted(value: str) -> str:
    """`value` as a double-quoted string that reads back the same both as a TOML basic string and in YAML.

    Not `json.dumps`: it writes a character outside the BMP as a surrogate pair, which TOML rejects and YAML reads as
    two characters. Only `"`, `\\` and the control characters (C0, DEL, C1; YAML needs the last escaped) are escaped,
    as `\\uXXXX`, which both read; everything else is written as it is, in UTF-8.
    """
    escaped = []
    for char in value:
        if char in '"\\':
            escaped.append("\\" + char)
        elif ord(char) < 0x20 or 0x7F <= ord(char) <= 0x9F:
            escaped.append(f"\\u{ord(char):04X}")
        else:
            escaped.append(char)
    return '"' + "".join(escaped) + '"'


def _render(templates: Path, name: str, values: dict[str, str]) -> str:
    return Template((templates / name).read_text(encoding="utf-8")).substitute(values)
