"""How sure `keellay init` is that a project is new: the signs that work in it has already begun, with any agent or
none, and the confidence they give.

A strong sign is an agent's setup, a record of decisions or a path Keellay's layout writes: laying the method down
over it would ignore a process already there, so it is left to brownfield. A weak sign is any other Markdown, which
may be notes or an agent's instructions nobody listed: the owner decides. Code is no sign: a project a generator has
just created is still new to the method.
"""

import os
import posixpath
import subprocess
from dataclasses import dataclass
from pathlib import Path

STRONG = "strong"
WEAK = "weak"

# Files that are an agent's instructions wherever they lie, by lowercase name.
_AGENT_FILES = {
    "claude.md": "instructions for Claude Code",
    "claude.local.md": "instructions for Claude Code",
    "gemini.md": "instructions for Gemini",
    ".cursorrules": "rules for Cursor",
    ".windsurfrules": "rules for Windsurf",
    ".clinerules": "rules for Cline",
}
# Folders at the root that hold an agent's setup.
_AGENT_FOLDERS = {
    ".claude": "Claude Code's settings, skills or commands",
    ".cursor": "Cursor's rules or settings",
    ".windsurf": "Windsurf's rules or settings",
    ".agents": "agent skills",
    ".github/instructions": "instructions for GitHub Copilot",
}
_COPILOT = ".github/copilot-instructions.md"
_DECISION_FOLDERS = {"adr", "decisions"}
# Markdown every repository may have, agents or not.
_COMMON_MARKDOWN = {"readme.md", "changelog.md", "license.md", "contributing.md"}
# Outside git nothing says what is ignored; these hold other projects' files, never this project's work.
_SKIPPED_OUTSIDE_GIT = {".git", "node_modules", ".venv", "venv"}


class AssessmentError(Exception):
    """A file the assessment must read cannot be read; nothing was written."""


@dataclass(frozen=True)
class Sign:
    path: str
    strength: str
    what: str

    def to_json(self) -> dict[str, str]:
        return {"path": self.path, "strength": self.strength, "what": self.what}


@dataclass(frozen=True)
class Assessment:
    confidence: str
    found: list[Sign]


def assess(root: Path, in_git: bool, layout_paths: list[str], hook: Path | None = None) -> Assessment:
    """Rate the confidence that the project at `root` is new, from its files, the paths `init` would write and the
    `pre-commit` hook it would write, which git keeps outside the files it lists."""
    signs: dict[str, Sign] = {}

    def add(sign: Sign) -> None:
        if sign.path not in signs or signs[sign.path].strength == WEAK:
            signs[sign.path] = sign

    if hook is not None and hook.exists():
        shown = hook.relative_to(root).as_posix() if hook.is_relative_to(root) else hook.as_posix()
        add(Sign(shown, STRONG, "a pre-commit hook already there: checks someone set up"))

    # A folder of the layout counts even when empty, which git would not list: `init` would write into it.
    for path in layout_paths:
        if (root / path).exists():
            add(Sign(path, STRONG, "a path Keellay's layout writes"))
    for path in _files(root, in_git):
        sign = _sign_of(root, path, layout_paths)
        if sign is not None:
            add(sign)
    found = sorted(signs.values(), key=lambda sign: (sign.strength != STRONG, sign.path))
    if any(sign.strength == STRONG for sign in found):
        confidence = "low"
    elif found:
        confidence = "medium"
    else:
        confidence = "high"
    return Assessment(confidence, found)


def _sign_of(root: Path, path: str, layout_paths: list[str]) -> Sign | None:
    name = posixpath.basename(path).lower()
    folders = path.split("/")[:-1]
    for layout in layout_paths:
        if path == layout or path.startswith(layout + "/"):
            return Sign(layout, STRONG, "a path Keellay's layout writes")
    for folder, what in _AGENT_FOLDERS.items():
        if path.startswith(folder + "/"):
            return Sign(folder, STRONG, what)
    if path == _COPILOT:
        return Sign(path, STRONG, "instructions for GitHub Copilot")
    if name in _AGENT_FILES:
        return Sign(path, STRONG, _AGENT_FILES[name])
    if name == "agents.md":
        return Sign(path, STRONG, "AGENTS.md with text: instructions for agents") if _has_text(root / path) else None
    if name.endswith(".mdc"):
        return Sign(path, STRONG, "rules for Cursor")
    is_markdown = name.endswith(".md")
    # A record of decisions is Markdown; a code module named `decisions` is not one.
    for depth, folder in enumerate(folders):
        if is_markdown and folder.lower() in _DECISION_FOLDERS:
            return Sign("/".join(folders[: depth + 1]), STRONG, "a folder of decision records")
    if is_markdown and name not in _COMMON_MARKDOWN:
        return Sign(path, WEAK, "Markdown: notes, documents or an agent's instructions")
    return None


def _has_text(path: Path) -> bool:
    try:
        return bool(path.read_bytes().decode("utf-8-sig").strip())
    except FileNotFoundError:
        # git still lists a tracked file deleted from disk; with nothing there, there is no text.
        return False
    except UnicodeDecodeError as error:
        raise AssessmentError(
            f"{path.name} cannot be read as UTF-8 ({error}); save it as UTF-8 and run keellay init again. Nothing "
            "was written"
        ) from error
    except OSError as error:
        raise AssessmentError(f"{path.name} cannot be read ({error}). Nothing was written") from error


def _files(root: Path, in_git: bool) -> list[str]:
    """The project's files, relative to the root with `/`: those git does not ignore, or all but other projects'."""
    if in_git:
        listed = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if listed.returncode != 0:
            raise AssessmentError(f"git could not list the project's files: {listed.stderr.decode(errors='replace')}")
        return [path for path in listed.stdout.decode("utf-8", errors="replace").split("\0") if path]
    files = []
    for folder, subfolders, names in os.walk(root, onerror=_unreadable_folder):
        subfolders[:] = [name for name in subfolders if name not in _SKIPPED_OUTSIDE_GIT]
        base = Path(folder).relative_to(root).as_posix()
        files += [name if base == "." else f"{base}/{name}" for name in names]
    return files


def _unreadable_folder(error: OSError) -> None:
    """A folder that cannot be listed may hold a strong sign, so the project cannot be rated new without it."""
    raise AssessmentError(f"{error.filename} cannot be listed ({error.strerror}). Nothing was written") from error
