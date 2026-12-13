"""What a project holds, as the commands that look at an existing project read it: its files, the folder git runs its
hooks from, and the text of a file they must read.

`init` (through `assessment.py`) and `inventory` read the project the same way, so a file one of them sees the other
sees too. Nothing here writes.
"""

import os
import subprocess
from pathlib import Path

# Outside git nothing says what is ignored; these hold other projects' files, never this project's work.
_SKIPPED_OUTSIDE_GIT = {".git", "node_modules", ".venv", "venv"}


class ListingError(Exception):
    """A file or folder the command must read cannot be read; the message names it, and nothing was written."""


def project_files(root: Path, in_git: bool) -> list[str]:
    """The project's files, relative to the root with `/`: those git does not ignore, or all but other projects'."""
    if in_git:
        listed = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if listed.returncode != 0:
            raise ListingError(
                f"git could not list the project's files: {listed.stderr.decode(errors='replace').strip()}"
            )
        return [path for path in listed.stdout.decode("utf-8", errors="replace").split("\0") if path]
    files = []
    for folder, subfolders, names in os.walk(root, onerror=_unreadable_folder):
        subfolders[:] = [name for name in subfolders if name not in _SKIPPED_OUTSIDE_GIT]
        base = Path(folder).relative_to(root).as_posix()
        files += [name if base == "." else f"{base}/{name}" for name in names]
    return files


def hooks_folder(root: Path) -> Path:
    """The folder git runs the hooks from: `.git/hooks`, a worktree's, or the one `core.hooksPath` names."""
    found = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"], cwd=root, capture_output=True, text=True, check=False
    )
    if found.returncode != 0:
        raise ListingError(f"git could not tell where the hooks go: {found.stderr.strip()}")
    return (root / found.stdout.strip()).resolve()


def shown(path: Path, root: Path) -> str:
    """A path as the output shows it: relative to the root with `/` when inside it, absolute otherwise."""
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()


def read_text(path: Path, root: Path) -> str | None:
    """The file's text, or None when it is not there: git still lists a tracked file deleted from disk."""
    try:
        return path.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        return None
    except UnicodeDecodeError as error:
        raise ListingError(f"{shown(path, root)} cannot be read as UTF-8 ({error}); save it as UTF-8") from error
    except OSError as error:
        raise ListingError(f"{shown(path, root)} cannot be read ({error})") from error


def _unreadable_folder(error: OSError) -> None:
    """A folder that cannot be listed may hold what the command looks for, so the listing cannot go on without it."""
    raise ListingError(f"{error.filename} cannot be listed ({error.strerror})") from error
