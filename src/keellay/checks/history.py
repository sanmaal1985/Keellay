"""Earlier versions of a file, from git: what the checks of IDs that are never reused or removed read.

A project root outside git has no history, and the checks that need it are skipped without a finding. A shallow clone
has only part of it, so those checks would pass without having looked: they are skipped, and one `history` warning
says so.
"""

import subprocess
from pathlib import Path

from keellay.checks import Finding
from keellay.checks.source import decode

CHECK = "history"
# The checks that read history, with what each one looks for, as the warning names them.
HISTORY_CHECKS = ("numbers (requirement IDs not reused)", "prd (area removed)")


class History:
    """The committed versions of the project's files, oldest first."""

    def __init__(self, root: Path):
        self.root = root

    def versions(self, path: str) -> list[str]:
        """The file as each commit that touched it left it; a commit that deleted it is left out."""
        commits = self._git("log", "--reverse", "--format=%H", "--", path).decode("utf-8").split()
        if not commits:
            return []
        # `./` makes the path relative to the project root, as the checks' paths are.
        request = "".join(f"{commit}:./{path}\n" for commit in commits).encode("utf-8")
        out = self._git("cat-file", "--batch", stdin=request)
        versions, offset = [], 0
        for _ in commits:
            header_end = out.index(b"\n", offset)
            header = out[offset:header_end].split()
            offset = header_end + 1
            if len(header) < 3 or header[-1] == b"missing":
                continue
            size = int(header[2])
            versions.append(decode(out[offset : offset + size]))
            offset += size + 1  # the object is followed by a newline
        return versions

    def _git(self, *args: str, stdin: bytes | None = None) -> bytes:
        result = subprocess.run(["git", *args], cwd=self.root, input=stdin, capture_output=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(f"git {args[0]} failed: {result.stderr.decode('utf-8', errors='replace').strip()}")
        return result.stdout


def open_history(root: Path, in_git: bool) -> tuple[History | None, list[Finding]]:
    """The history to check against, or None with the reason as findings: none outside git, a warning when shallow."""
    if not in_git:
        return None, []
    # A repository with no commit yet has no history to check against.
    if _rev_parse(root, "--verify", "--quiet", "HEAD") is None:
        return None, []
    if _rev_parse(root, "--is-shallow-repository") == "true":
        warning = Finding(
            CHECK,
            "warning",
            ".",
            None,
            "the repository is a shallow clone, so the checks that need git history did not run: "
            f"{', '.join(HISTORY_CHECKS)}; fetch the whole history to run them",
        )
        return None, [warning]
    return History(root), []


def _rev_parse(root: Path, *args: str) -> str | None:
    """What `git rev-parse` prints, stripped, or None when it fails."""
    result = subprocess.run(
        ["git", "rev-parse", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", check=False
    )
    return result.stdout.strip() if result.returncode == 0 else None


def removed(versions: list[set[str]]) -> set[str]:
    """The IDs that one version had and a later version did not."""
    gone: set[str] = set()
    seen: set[str] = set()
    for ids in versions:
        gone |= seen - ids
        seen |= ids
    return gone
