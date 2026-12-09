"""Project checks run by `keellay check` from git hooks and CI; agent hooks call the same command.

Each check reads the project through a `Source`, so the same code checks the working tree or the files staged for a
commit, and returns findings; the command reports them as one JSON object.
"""

import posixpath
from dataclasses import asdict, dataclass
from typing import Any

from keellay.checks.source import Source
from keellay.checks.work import Work
from keellay.paths import CONFIG_FILE, ConfigError, Project

SEVERITIES = ("error", "warning", "advice")


@dataclass(frozen=True)
class Finding:
    check: str
    severity: str
    file: str
    line: int | None
    message: str

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def check_settings(project: Project) -> dict[str, list[str]]:
    """The `[check]` table of the config, validated; a bad value is a config error, not a finding."""
    settings = project.config.get("check", {})
    if not isinstance(settings, dict):
        raise ConfigError(f"{CONFIG_FILE.as_posix()}: [check] must be a table")
    links = _paths(settings, "links", '["docs/architecture.md"]')
    repositories = _paths(settings, "repositories", '["../specs-repo"]')
    for repository in repositories:
        # A link is resolved to a path from the root, so an absolute path or one inside the root would never be
        # matched as a neighbour: say so instead of checking nothing.
        if _is_absolute(repository) or not (repository == ".." or repository.startswith("../")):
            raise ConfigError(
                f"{CONFIG_FILE.as_posix()}: repositories under [check] holds {repository!r}; each must be a path from "
                'the project root that leaves it, such as repositories = ["../specs-repo"]'
            )
    return {
        # Paths are relative to the root, so a leading `/` means the root too.
        "links": [path.lstrip("/") or "." for path in links],
        # Neighbouring repositories lie outside the root, so their paths keep their leading `..`.
        "repositories": repositories,
    }


def _is_absolute(path: str) -> bool:
    return path.startswith("/") or (len(path) > 1 and path[1] == ":")  # `C:/x` on Windows


def _paths(settings: dict[str, Any], key: str, example: str) -> list[str]:
    """A list of paths under `[check]`, as normalized POSIX paths; anything else is a config error."""
    paths = settings.get(key, [])
    if not isinstance(paths, list) or not all(isinstance(path, str) and path.strip() for path in paths):
        raise ConfigError(
            f"{CONFIG_FILE.as_posix()}: {key} under [check] must be a list of paths, such as {key} = {example}, "
            f"not {paths!r}"
        )
    return [posixpath.normpath(path.strip().replace("\\", "/")) for path in paths]


def run_checks(project: Project, source: Source, work: Work | None = None) -> list[Finding]:
    # Imported here: each check module imports `Finding` from this package.
    from keellay.checks import (
        adr,
        artifacts,
        branch,
        commits,
        constitution,
        deltas,
        front_matter,
        ideas,
        indexes,
        lessons,
        links,
        numbers,
        phases,
        prd,
        requirements,
        roles,
    )
    from keellay.checks.numbering import Numbering

    work = work or Work()
    settings = check_settings(project)
    found = artifacts.find(project, source)
    findings: list[Finding] = []
    numbering = Numbering.of(project)
    findings += front_matter.check(found, numbering)
    findings += numbers.check(found, source, numbering)
    findings += indexes.check(project, source, found)
    findings += links.check(project, source, settings)
    findings += phases.check(found, source, numbering)
    findings += ideas.check(project, found, source)
    findings += lessons.check(found, source, numbering)
    findings += adr.check(found, numbering)
    findings += adr.edits(project, found, source, work.earlier)
    findings += prd.check(project, found, source)
    findings += constitution.check(project, source)
    findings += deltas.check(project, found, source)
    findings += requirements.check(project, found, source)
    findings += branch.check(project, found, work.branch)
    findings += commits.check(work)
    findings += roles.check(project, source)
    return sorted(findings, key=lambda f: (f.file, f.line or 0, f.check, f.message))
