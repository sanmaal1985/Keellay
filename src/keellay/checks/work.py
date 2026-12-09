"""The work under check, as the caller gives it: the commits after a base, the branch, and the earlier state of the
files.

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
class Earlier:
    """The commit the files are compared with: where the work started from the base, or HEAD for a staged commit.

    The files now are the index when `staged`, else the working tree, as the checks' `Source` reads them.
    """

    root: Path
    name: str  # as the caller knows it, for messages: the base given, or `HEAD`
    commit: str
    staged: bool

    def changed(self, folder: str) -> dict[str, str]:
        """Every file under the folder (from the root) that changed since the commit and still exists, by its path now,
        with its path then; a file git finds renamed is listed under its new path. Empty when git cannot say."""
        args = ["diff", "--cached"] if self.staged else ["diff"]
        out = _git(self.root, *args, "--relative", "--name-status", "-z", "-M", self.commit, "--", folder)
        if out is None:
            return {}
        fields = out.split("\0")
        changed: dict[str, str] = {}
        index = 0
        while index < len(fields) and fields[index]:
            status = fields[index]
            if status[0] in "RC":  # a rename or copy names the old path, then the new one
                if index + 2 >= len(fields):
                    break
                then, now = fields[index + 1], fields[index + 2]
                if status[0] == "R":
                    changed[now] = then
                index += 3
                continue
            if index + 1 >= len(fields):
                break
            if status[0] in "MT":  # an added file has no earlier state, a deleted one no state now
                changed[fields[index + 1]] = fields[index + 1]
            index += 2
        return changed

    def read(self, path: str) -> str | None:
        """The file at the commit, or None when it is not there or is not UTF-8: then there is nothing to compare."""
        try:
            result = subprocess.run(
                ["git", "cat-file", "blob", f"{self.commit}:./{path}"], cwd=self.root, capture_output=True, check=False
            )
        except OSError:
            return None
        if result.returncode != 0:
            return None
        try:
            return result.stdout.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None


@dataclass(frozen=True)
class Work:
    base: str | None = None
    commits: tuple[Commit, ...] | None = None  # None when no base was given
    branch: str | None = None
    earlier: Earlier | None = None  # None when neither a base nor a staged commit is given


def read_work(root: Path, in_git: bool, base: str | None, branch: str | None, staged: bool = False) -> Work:
    """Read the inputs; a base that is not a commit is the caller's error."""
    commits = None
    earlier = None
    if base is not None:
        if not in_git:
            raise ConfigError("--base needs a git repository")
        resolved = _resolve(root, base)
        commits = _commits(root, base, resolved)
        # The merge base, not the base's tip: what the base gained after the work started is not the work's edit.
        start = _git(root, "merge-base", resolved, "HEAD")
        earlier = Earlier(root, base, start.strip() if start else resolved, staged)
    elif staged and in_git:
        head = _git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
        if head is not None:  # no commit yet: nothing was accepted before
            earlier = Earlier(root, "HEAD", head.strip(), staged)
    if branch is None and in_git:
        branch = _current_branch(root)
    return Work(base=base, commits=commits, branch=branch, earlier=earlier)


def _resolve(root: Path, base: str) -> str:
    resolved = _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    if resolved is None:
        raise ConfigError(
            f"--base {base!r} does not resolve to a commit; if it is a remote branch, fetch it first, as "
            "`git fetch origin main` does for `origin/main`"
        )
    return resolved.strip()


def _commits(root: Path, base: str, resolved: str) -> tuple[Commit, ...]:
    out = _git(root, "log", "-z", f"--format={_LOG_FORMAT}", f"{resolved}..HEAD")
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
