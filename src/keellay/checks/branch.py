"""The `branch` check: a branch is named `<type>/<change ID>` or `<type>/<topic>`, and the change it names exists.

The severity follows the level, since a light project may not keep changes for all its work, but stays a warning at
level strict while the pattern cannot be configured. A `changes` section that holds no change plan keeps its plans in
another repository, as one outside the root does, so a change ID is not looked up there: its changes may have a folder
only when they have a delta.
"""

import re

from keellay.checks import Finding
from keellay.checks.artifacts import Artifact, section_path
from keellay.checks.numbering import TOPIC, Numbering
from keellay.paths import Project

CHECK = "branch"
TYPES = ("feat", "fix", "docs", "ci", "chore", "refactor", "test")
DEFAULT_BRANCHES = ("main", "master")
# Never an error while the pattern is fixed: a project that names its branches otherwise would be stopped on every
# commit at level strict, with no way to say what its pattern is.
SEVERITY = {"light": "advice", "standard": "warning", "strict": "warning"}
_BRANCH = re.compile(rf"^({'|'.join(TYPES)})/(.+)$")
_TOPIC = re.compile(rf"^{TOPIC}$")


def branch_type(branch: str | None) -> str | None:
    """`fix` for `fix/session-expiry`; None for a branch that does not start with a known type."""
    match = _BRANCH.match(branch or "")
    return match.group(1) if match else None


def check(project: Project, artifacts: list[Artifact], branch: str | None) -> list[Finding]:
    if branch is None or branch in DEFAULT_BRANCHES:
        return []
    severity = SEVERITY[project.level]
    match = _BRANCH.match(branch)
    rest = match.group(2) if match else ""
    is_change = Numbering.of(project).is_change_id(rest)
    if not (is_change or _TOPIC.match(rest)):
        return [
            Finding(
                CHECK,
                severity,
                ".",
                None,
                f"branch `{branch}` is neither `<type>/<change ID>` nor `<type>/<topic>` with a type of "
                f"{', '.join(TYPES)}; rename it, for example with `git branch -m feat/<topic>`",
            )
        ]
    plans = {artifact.name_id for artifact in artifacts if artifact.kind == "change"}
    changes = section_path(project, "changes")
    if is_change and plans and changes and rest not in plans:
        return [
            Finding(
                CHECK,
                severity,
                changes,
                None,
                f"branch `{branch}` names change `{rest}`, which has no plan, open or archived; rename the branch "
                "after the change it serves, or to `<type>/<topic>` for work without a change",
            )
        ]
    return []
