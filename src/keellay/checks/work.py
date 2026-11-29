"""The work under check, as the caller gives it: the commits after a base, and the branch.

`keellay check` reads them from git, never from a git host, so the same command runs in any CI and in a local hook.
An input that is not given leaves the checks that need it out, without a finding.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from keellay.paths import ConfigError

# The fields of one commit in `git log` output; with `-z` each is ended by NUL, which no commit message can hold.
_LOG_FORMAT = "%h%x00%s%x00%b"
_FIELDS = 3


@dataclass(frozen=True)
class Commit:
    short: str  # abbreviated hash, as a finding names the commit
    subject: str
    body: str


@dataclass(frozen=True)
class Work:
    base: str | None = None
    commits: tuple[Commit, ...] | None = None  # None when no base was given
    branch: str | None = None


def read_work(root: Path, in_git: bool, base: str | None, branch: str | None) -> Work:
    """Read the inputs; a base that is not a commit is the caller's error."""
    commits = None
    if base is not None:
        if not in_git:
            raise ConfigError("--base needs a git repository")
        commits = _commits(root, base)
    if branch is None and in_git:
        branch = _current_branch(root)
    return Work(base=base, commits=commits, branch=branch)


def _commits(root: Path, base: str) -> tuple[Commit, ...]:
    resolved = _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    if resolved is None:
        raise ConfigError(
            f"--base {base!r} does not resolve to a commit; if it is a remote branch, fetch it first, as "
            "`git fetch origin main` does for `origin/main`"
        )
    out = _git(root, "log", "-z", f"--format={_LOG_FORMAT}", f"{resolved.strip()}..HEAD")
    if out is None:
        raise ConfigError(f"git log failed for the commits after {base!r}; run `git log {base}..HEAD` to see why")
    fields = out.split("\0")
    if fields and fields[-1] == "":
        fields.pop()  # the NUL after the last commit
    if len(fields) % _FIELDS:
        raise ConfigError(f"git log gave output that cannot be read for the commits after {base!r}")
    commits: list[Commit] = []
    for start in range(0, len(fields), _FIELDS):
        short, subject, body = fields[start : start + _FIELDS]
        commits.append(Commit(short=short.strip("\n"), subject=subject, body=body))
    return tuple(commits)


def _current_branch(root: Path) -> str | None:
    """The checked-out branch; None when HEAD is detached, as in a CI checkout of a pull request."""
    out = _git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if out is None:
        return None
    return out.strip() or None


def _git(root: Path, *args: str) -> str | None:
    """The output of a git command, or None when it fails or git cannot be run."""
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", check=False
        )
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None
