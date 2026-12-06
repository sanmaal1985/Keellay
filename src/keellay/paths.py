"""Resolve a project's root, level and artifact sections: the one resolver that checks and other commands use.

Defaults follow `method/layout.md`; a project overrides them in `.keellay/config.toml`.
"""

import posixpath
import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONFIG_FILE = Path(".keellay") / "config.toml"

LEVELS = ("light", "standard", "strict")
DEFAULT_LEVEL = "standard"

# Section name -> default path relative to the root, as in `method/layout.md` (a test keeps the two in step).
DEFAULT_SECTIONS = {
    "constitution": "docs/constitution.md",
    "product": "docs/product",
    "specs": "docs/specs",
    "changes": "docs/changes",
    "adr": "docs/adr",
    "lessons": "docs/lessons",
}


class ConfigError(Exception):
    """The project's config cannot be used; the message names the problem."""


@dataclass(frozen=True)
class Section:
    path: str | None  # relative to the root, with `/`; None when the project has no such section

    def resolve(self, root: Path) -> Path | None:
        return None if self.path is None else root / self.path


@dataclass(frozen=True)
class Roles:
    """The `[roles]` settings: where the role skills go and how they are named."""

    skills: str | None  # relative to the root, with `/`; None until the project sets it
    prefix: str  # may be empty: the skills are then named after the role alone
    project: str  # the project's name as a skill's description opens with it


# Numbered kind -> its default prefix. The prefixes are the project's setting, not the method's; these are what a
# project gets when its config does not set them.
DEFAULT_PREFIXES = {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}
# The separator is empty by default (`C0007`). Letters and digits would run into the prefix and the number; these
# characters, whitespace, control characters and the sequences `..` and `@{` cannot stand in a file name on Windows
# or in a git branch name.
SEPARATOR_REFUSED = set('/\\:*?"<>|~^[')
SEPARATOR_REFUSED_SEQUENCES = ("..", "@{")


@dataclass(frozen=True)
class Numbers:
    """The `[numbers]` settings: the prefix of each numbered kind and the separator before its digits."""

    prefixes: dict[str, str]
    separator: str


@dataclass(frozen=True)
class Project:
    root: Path
    level: str
    sections: dict[str, Section]
    config: dict[str, Any]
    roles: Roles
    numbers: Numbers


def find_root(cwd: Path | None = None) -> Path:
    """The git repository's top-level folder, or the current folder outside git."""
    cwd = Path.cwd() if cwd is None else cwd
    try:
        # Git prints the path in UTF-8 whatever the system code page is, so a folder named in Cyrillic stays intact.
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=cwd,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return cwd.resolve()
    if result.returncode != 0 or not result.stdout.strip():
        return cwd.resolve()
    return Path(result.stdout.strip()).resolve()


def load_project(root: Path | None = None, config_text: str | None = None, config_given: bool = False) -> Project:
    """The project at the root. With `config_given`, the config is `config_text` (None: no config) instead of the
    file on disk, so `check --staged` reads the config that is staged."""
    root = find_root() if root is None else root
    config = _parse_config(config_text) if config_given else _read_config(root)

    level = config.get("level", DEFAULT_LEVEL)
    if level not in LEVELS:
        raise ConfigError(f"{CONFIG_FILE.as_posix()}: unknown level {level!r}; expected one of {', '.join(LEVELS)}")

    mapped = config.get("sections", {})
    if not isinstance(mapped, dict):
        raise ConfigError(f"{CONFIG_FILE.as_posix()}: [sections] must be a table")
    sections = {name: Section(path) for name, path in DEFAULT_SECTIONS.items()}
    for name, value in mapped.items():
        if name not in DEFAULT_SECTIONS:
            raise ConfigError(
                f"{CONFIG_FILE.as_posix()}: unknown section {name!r}; expected one of {', '.join(DEFAULT_SECTIONS)}"
            )
        if value is False:
            sections[name] = Section(None)
        elif isinstance(value, str) and value.strip():
            sections[name] = Section(posixpath.normpath(value.strip().replace("\\", "/")))
        else:
            raise ConfigError(f"{CONFIG_FILE.as_posix()}: section {name!r} must be a path or false, not {value!r}")
    return Project(
        root=root, level=level, sections=sections, config=config, roles=_roles(root, config), numbers=_numbers(config)
    )


def _separator_allowed(value: object) -> bool:
    if not isinstance(value, str) or any(sequence in value for sequence in SEPARATOR_REFUSED_SEQUENCES):
        return False
    return not any(
        char.isalnum() or char.isspace() or not char.isprintable() or char in SEPARATOR_REFUSED for char in value
    )


def _numbers(config: dict[str, Any]) -> Numbers:
    settings = config.get("numbers", {})
    if not isinstance(settings, dict):
        raise ConfigError(f"{CONFIG_FILE.as_posix()}: [numbers] must be a table")
    prefixes = dict(DEFAULT_PREFIXES)
    separator = ""
    for key, value in settings.items():
        if key == "separator":
            if not _separator_allowed(value):
                raise ConfigError(
                    f"{CONFIG_FILE.as_posix()}: separator {value!r} under [numbers] must be a string without letters, "
                    "digits, whitespace, control characters, '..', '@{' or any of "
                    f"{' '.join(sorted(SEPARATOR_REFUSED))}"
                )
            separator = value
        elif key not in DEFAULT_PREFIXES:
            raise ConfigError(
                f"{CONFIG_FILE.as_posix()}: unknown key {key!r} under [numbers]; "
                f"expected one of {', '.join([*DEFAULT_PREFIXES, 'separator'])}"
            )
        elif not isinstance(value, str) or not value.isalpha():
            raise ConfigError(
                f"{CONFIG_FILE.as_posix()}: prefix {value!r} of {key!r} under [numbers] must be one or more letters"
            )
        else:
            prefixes[key] = value
    kinds_by_prefix: dict[str, list[str]] = {}
    for kind, prefix in prefixes.items():
        kinds_by_prefix.setdefault(prefix, []).append(kind)
    for prefix, kinds in kinds_by_prefix.items():
        if len(kinds) > 1:
            raise ConfigError(
                f"{CONFIG_FILE.as_posix()}: {' and '.join(kinds)} share the prefix {prefix!r} under [numbers]; "
                "each numbered kind needs its own"
            )
    return Numbers(prefixes=prefixes, separator=separator)


ROLE_SETTINGS = ("skills", "prefix", "project")


def default_prefix(name: str) -> str:
    """The project's name in lowercase words joined by hyphens: `My Shop` gives `my-shop`."""
    return "-".join(re.findall(r"[a-z0-9]+", name.lower()))


def skills_folder(raw: str) -> str | None:
    """The skills path with `/`, relative to the root; None when it is absolute, the root itself or outside it.

    Every command reads the path through here, so a path the scaffold refuses is refused by `paths` and `check` too.
    """
    skills = posixpath.normpath(raw.strip().replace("\\", "/"))
    if posixpath.isabs(skills) or re.match(r"^[A-Za-z]:", skills):
        return None
    if skills in (".", "..") or skills.startswith("../"):
        return None
    return skills


def _roles(root: Path, config: dict[str, Any]) -> Roles:
    settings = config.get("roles", {})
    if not isinstance(settings, dict):
        raise ConfigError(f"{CONFIG_FILE.as_posix()}: [roles] must be a table")
    for key, value in settings.items():
        if key not in ROLE_SETTINGS:
            raise ConfigError(
                f"{CONFIG_FILE.as_posix()}: unknown key {key!r} under [roles]; "
                f"expected one of {', '.join(ROLE_SETTINGS)}"
            )
        if not isinstance(value, str):
            raise ConfigError(f"{CONFIG_FILE.as_posix()}: {key!r} under [roles] must be a string, not {value!r}")
    raw = settings.get("skills", "").strip()
    skills = skills_folder(raw) if raw else None
    if raw and skills is None:
        raise ConfigError(
            f"{CONFIG_FILE.as_posix()}: skills {raw!r} under [roles] must be a folder inside the project, relative to "
            "its root"
        )
    return Roles(
        skills=skills,
        prefix=settings.get("prefix", default_prefix(root.name)).strip(),
        project=settings.get("project", root.name).strip() or root.name,
    )


def _read_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG_FILE
    if not path.is_file():
        return {}
    return _parse_config(path.read_bytes().decode("utf-8-sig", errors="replace"))


def _parse_config(text: str | None) -> dict[str, Any]:
    if text is None:
        return {}
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{CONFIG_FILE.as_posix()}: not valid TOML: {error}") from error
