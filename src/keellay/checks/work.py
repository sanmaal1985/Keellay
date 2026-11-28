"""The work under check, as the caller gives it: the commits after a base, the branch, and the pull request's text.

`keellay check` reads them from git and from a file, never from a git host, so the same command runs in any CI and in
a local hook. An input that is not given leaves the checks that need it out, without a finding.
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
class Message:
    """The pull request's title and description: the first line of the file and the lines after it."""

    title: str
    description: str


@dataclass(frozen=True)
class Work:
    in_git: bool = False  # the project root is in a git repository that git can read
    base: str | None = None
    commits: tuple[Commit, ...] | None = None  # None when no base was given
    branch: str | None = None
    message: Message | None = None


def read_work(root: Path, in_git: bool, base: str | None, branch: str | None, message_file: str | None) -> Work:
    """Read the inputs; a base that is not a commit, or a message file that cannot be read, is the caller's error."""
    commits = None
    if base is not None:
        if not in_git:
            raise ConfigError("--base needs a git repository")
        commits = _commits(root, base)
    if branch is None and in_git:
        branch = _current_branch(root)
    message = _message(message_file) if message_file is not None else None
    return Work(in_git=in_git, base=base, commits=commits, branch=branch, message=message)


def _commits(root: Path, base: str) -> tuple[Commit, ...]:
    resolved = _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    if resolved is None:
        raise ConfigError(f"--base {base!r} does not resolve to a commit")
    out = _git(root, "log", "-z", f"--format={_LOG_FORMAT}", f"{resolved.strip()}..HEAD")
    if out is None:
        raise ConfigError(f"git log failed for the commits after {base!r}")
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


def _message(path: str) -> Message:
    try:
        text = Path(path).read_bytes().decode("utf-8-sig", errors="replace")
    except OSError as error:
        raise ConfigError(f"--message {path!r} cannot be read: {error.strerror or error}") from error
    title, _, description = text.replace("\r\n", "\n").partition("\n")
    return Message(title=title.strip(), description=description)


def _git(root: Path, *args: str) -> str | None:
    """The output of a git command, or None when it fails or git cannot be run."""
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", check=False
        )
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None
