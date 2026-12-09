"""The `adr` check: `supersedes` and `superseded-by` name each other, the status agrees with them, and an accepted ADR
edited in place records the edit in its `## History`.

Each link between a new ADR and the one it replaces is written twice, once on each side; a side that is missing is
reported on the ADR that should carry it. Values of the wrong form are the front-matter check's findings.

An accepted ADR stays the decision in force on its topic and is edited in place, so its History is how a reader sees
what changed. The edit is found by comparing the ADR with its earlier state, which only git holds: without a base or a
staged commit there is nothing to compare, and the comparison is left out.
"""

from keellay.checks import Finding
from keellay.checks.artifacts import Artifact, FrontMatter, FrontMatterError, parse_front_matter, section_path
from keellay.checks.markdown import section
from keellay.checks.numbering import Numbering
from keellay.checks.source import Source
from keellay.checks.work import Earlier
from keellay.paths import Project

CHECK = "adr"
# A missing History entry is always a slip, since every edit of the body needs one; a warning would not stop the
# pre-commit hook, which is where a project without CI sees it. A light project is only told.
EDIT_SEVERITY = {"light": "warning", "standard": "error", "strict": "error"}
HISTORY = "History"


def edits(project: Project, artifacts: list[Artifact], source: Source, earlier: Earlier | None) -> list[Finding]:
    folder = section_path(project, "adr")
    if earlier is None or folder is None:
        return []
    adrs = {artifact.file: artifact for artifact in artifacts if artifact.kind == "adr" and artifact.meta is not None}
    findings: list[Finding] = []
    for now, then in sorted(earlier.changed(folder).items()):
        adr = adrs.get(now)
        old_text = earlier.read(then) if adr else None
        if adr is None or old_text is None:
            continue
        try:
            old_meta, _ = parse_front_matter(old_text)
        except FrontMatterError:
            continue  # nothing accepted to compare with; the file now is the front-matter check's
        if old_meta.get("status") != "accepted":
            continue
        new_text = source.read(now)
        if _body(new_text) == _body(old_text) or _entries(new_text) > _entries(old_text):
            continue
        heading = section(new_text, HISTORY)
        findings.append(
            Finding(
                CHECK,
                EDIT_SEVERITY[project.level],
                now,
                heading.line if heading else adr.meta_lines.get("status", 1),
                f"the ADR was `accepted` at {earlier.name} and its body has changed since, with no new entry under "
                f"`## {HISTORY}`; add one: the date, who decided, what changed and why, and the options weighed",
            )
        )
    return findings


def _body(text: str) -> list[str]:
    """The lines after the front matter; line endings do not count, so a checkout with CRLF is no edit."""
    lines = text.splitlines()
    end = next((index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---"), 0)
    return lines[end + 1 :]


def _entries(text: str) -> int:
    history = section(text, HISTORY)
    return len(history.items()) if history else 0


def check(artifacts: list[Artifact], numbering: Numbering) -> list[Finding]:
    adrs: dict[str, Artifact] = {}
    for artifact in artifacts:
        artifact_id = _id(numbering, artifact) if artifact.kind == "adr" else None
        if artifact_id:
            adrs[artifact_id] = artifact
    findings = []
    for adr_id, adr in sorted(adrs.items()):
        for name in ("supersedes", "superseded-by"):
            if adr_id in _ids(numbering, adr.meta, name):
                findings.append(_finding(adr, name, f"`{name}` names {adr_id} itself; it names another ADR"))
    # A link of an ADR to itself is reported above, not as a pair with a missing side.
    replaces = {
        (new, old) for new, adr in adrs.items() for old in _ids(numbering, adr.meta, "supersedes") if old != new
    }
    replaced = {
        (new, old) for old, adr in adrs.items() for new in _ids(numbering, adr.meta, "superseded-by") if new != old
    }
    for new, old in sorted(replaces - replaced):
        if old in adrs:
            findings.append(
                _finding(
                    adrs[old],
                    "superseded-by",
                    f"{new} supersedes {old}, but {old}'s `superseded-by` does not name {new}",
                )
            )
        else:
            findings.append(_finding(adrs[new], "supersedes", f"`supersedes` names {old}, which is not an ADR here"))
    for new, old in sorted(replaced - replaces):
        if new in adrs:
            findings.append(
                _finding(
                    adrs[new],
                    "supersedes",
                    f"{old} is superseded by {new}, but {new}'s `supersedes` does not name {old}",
                )
            )
        else:
            findings.append(
                _finding(adrs[old], "superseded-by", f"`superseded-by` names {new}, which is not an ADR here")
            )
    for adr_id, adr in sorted(adrs.items()):
        status = (adr.meta or {}).get("status")
        superseded_by = _ids(numbering, adr.meta, "superseded-by")
        if status == "superseded" and not superseded_by and not any(old == adr_id for _, old in replaces):
            findings.append(
                _finding(
                    adr, "status", "the ADR is `superseded` and `superseded-by` does not name the ADR that replaced it"
                )
            )
        if superseded_by and status != "superseded":
            findings.append(
                _finding(
                    adr,
                    "status",
                    f"`superseded-by` names {', '.join(superseded_by)} but the status is `{status}`, not `superseded`",
                )
            )
    return findings


def _id(numbering: Numbering, adr: Artifact) -> str | None:
    value = (adr.meta or {}).get("id")
    return value if isinstance(value, str) and numbering.is_number("adr", value) else None


def _ids(numbering: Numbering, meta: FrontMatter | None, name: str) -> list[str]:
    value = (meta or {}).get(name)
    values = value if isinstance(value, list) else [value]
    return [item for item in values if isinstance(item, str) and numbering.is_number("adr", item)]


def _finding(adr: Artifact, field: str, message: str) -> Finding:
    lines = adr.meta_lines
    return Finding(CHECK, "error", adr.file, lines.get(field, lines.get("status", 1)), message)
