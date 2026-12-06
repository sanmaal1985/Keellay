"""Check `front-matter`: every artifact has the fields its format in `method/formats/` requires, with allowed values,
and the number or name in its front matter matches its file or folder name."""

import datetime
import re
from collections.abc import Callable

from keellay.checks import Finding
from keellay.checks.artifacts import Artifact
from keellay.checks.numbering import Numbering

CHECK = "front-matter"

Rule = Callable[[object], str | None]  # returns what is wrong with the value, or None


def text(value: object) -> str | None:
    return None if isinstance(value, str) and value.strip() else "must not be empty"


def optional(rule: Rule) -> Rule:
    return lambda value: None if value in ("", None) else rule(value)


def one_of(*allowed: str) -> Rule:
    return lambda value: None if value in allowed else f"is {value!r}; expected one of {', '.join(allowed)}"


def date(value: object) -> str | None:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            datetime.date.fromisoformat(value)
            return None
        except ValueError:
            pass
    return f"is {value!r}; expected a date as YYYY-MM-DD"


def number(numbering: Numbering, kind: str) -> Rule:
    """A number of one kind in the project's form (`A0012`, `A10000`, `ADR-0012`)."""

    def rule(value: object) -> str | None:
        return (
            None
            if numbering.is_number(kind, value)
            else f"is {value!r}; expected a number of the form {numbering.example(kind, value)}"
        )

    return rule


def numbers(numbering: Numbering, kind: str) -> Rule:
    """One number of one kind, or a list of them (`supersedes: [A0004, A0007]`)."""

    def rule(value: object) -> str | None:
        values = value if isinstance(value, list) else [value]
        wrong = [item for item in values if not numbering.is_number(kind, item)]
        if values and not wrong:
            return None
        example = numbering.example(kind, wrong[0] if wrong else None)
        return f"is {value!r}; expected a number of the form {example}, or a list of them"

    return rule


def change_id(numbering: Numbering) -> Rule:
    """A change ID: its number and topic, as its folder is named (`C0007-session-expiry`)."""

    def rule(value: object) -> str | None:
        if numbering.is_change_id(value):
            return None
        return f"is {value!r}; expected a change ID of the form {numbering.example('change', value)}-topic"

    return rule


def count(value: object) -> str | None:
    return None if isinstance(value, str) and re.fullmatch(r"\d+", value) else f"is {value!r}; expected a number"


def prd_area(value: object) -> str | None:
    return (
        None
        if isinstance(value, str) and re.fullmatch(r"PRD-[a-z0-9]+(?:-[a-z0-9]+)*", value)
        else f"is {value!r}; expected a PRD area ID such as PRD-limits"
    )


def anything(value: object) -> str | None:
    return None


def schemas(numbering: Numbering) -> dict[str, dict[str, Rule]]:
    """Kind -> field -> rule, with the numbers in the project's form. Every field listed must be present unless it is
    in OMITTABLE; `optional` allows an empty value. A field the format marks optional, or one that is only set later
    ("set when assessed", "set when that change is approved"), may be left out until it has a value."""
    return {
        "change": {
            "id": change_id(numbering),
            "title": text,
            "path": one_of("change", "feature"),
            "status": one_of("draft", "approved", "in-progress", "review", "closed", "dropped"),
            "approved": optional(date),
        },
        "idea": {
            "id": number(numbering, "idea"),
            "title": text,
            "status": one_of("new", "assessed", "planned", "done", "declined"),
            "verdict": optional(one_of("go", "clarify", "stop")),
            "source": one_of("owner", "user", "agent", "retro"),
            "date": date,
            "prd": optional(prd_area),
            "change": optional(change_id(numbering)),
        },
        "adr": {
            "id": number(numbering, "adr"),
            "title": text,
            "status": one_of("proposed", "accepted", "superseded"),
            "date": date,
            "decided-by": text,
            "supersedes": optional(numbers(numbering, "adr")),
            "superseded-by": optional(numbers(numbering, "adr")),
        },
        "lesson": {
            "id": number(numbering, "lesson"),
            "title": text,
            "status": one_of("active", "mechanized", "retired"),
            "count": count,
            "first": date,
            "last": date,
            "mechanism": anything,
        },
        "prd": {"product": text, "updated": date},
        "constitution": {"project": text, "updated": date},
        "spec": {"capability": text, "prefix": text},
        "delta": {"capability": text, "prefix": optional(text)},
    }


OMITTABLE = {
    "change": {"approved"},
    "idea": {"verdict", "prd", "change"},
    "adr": {"supersedes", "superseded-by"},
    "lesson": {"mechanism"},
    "delta": {"prefix"},
}

# Kind -> the field that must match what the file or folder name says.
NAME_FIELD = {"change": "id", "idea": "id", "adr": "id", "lesson": "id", "spec": "capability", "delta": "capability"}


def check(artifacts: list[Artifact], numbering: Numbering) -> list[Finding]:
    rules = schemas(numbering)
    findings = []
    for artifact in artifacts:
        findings += _check_one(artifact, rules, numbering)
    return findings + _delta_only_folders(artifacts, numbering)


def _delta_only_folders(artifacts: list[Artifact], numbering: Numbering) -> list[Finding]:
    """A change folder that holds only deltas, as in a repository whose plans live in another one, still carries the
    change ID; a folder with a plan is reported through its plan."""
    with_plan = {artifact.folder for artifact in artifacts if artifact.kind == "change"}
    findings, seen = [], set()
    for artifact in artifacts:
        folder = artifact.folder
        if artifact.kind != "delta" or folder is None or folder in with_plan or folder in seen:
            continue
        seen.add(folder)
        name = folder.rsplit("/", 1)[-1]
        if not numbering.is_change_id(name):
            findings.append(
                Finding(
                    CHECK,
                    "error",
                    artifact.file,
                    1,
                    f"delta: its change folder `{name}` must be the change ID, as "
                    f"`{numbering.example('change', name)}-topic`",
                )
            )
    return findings


def _name_has_number(kind: str, name_id: str, numbering: Numbering) -> bool:
    if kind == "change":  # the folder name is the change ID
        return numbering.is_change_id(name_id)
    return numbering.is_number(kind, name_id)


def _check_one(artifact: Artifact, rules: dict[str, dict[str, Rule]], numbering: Numbering) -> list[Finding]:
    def finding(message: str, line: int | None = 1) -> Finding:
        return Finding(CHECK, "error", artifact.file, line, f"{artifact.kind}: {message}")

    if artifact.error is not None:
        return [finding(str(artifact.error), artifact.error.line)]
    meta, lines = artifact.meta or {}, artifact.meta_lines  # read, since there is no error
    findings = []
    for name, rule in rules[artifact.kind].items():
        if name not in meta:
            if name not in OMITTABLE.get(artifact.kind, set()):
                findings.append(finding(f"field `{name}` is missing"))
            continue
        problem = rule(meta[name])
        if problem:
            findings.append(finding(f"`{name}` {problem}", lines.get(name, 1)))
    name_field = NAME_FIELD.get(artifact.kind)
    numbered = artifact.kind in numbering.prefixes
    if name_field is not None:
        if artifact.name_id is None:
            findings.append(
                finding(f"the file name must start with the number, as `{numbering.example(artifact.kind)}-topic.md`")
            )
        elif numbered and not _name_has_number(artifact.kind, artifact.name_id, numbering):
            expected = numbering.example(artifact.kind, artifact.name_id)
            findings.append(
                finding(
                    f"the folder name must be the change ID, as `{expected}-topic`"
                    if artifact.kind == "change"
                    else f"the file name must start with a number of the form {expected}"
                )
            )
        elif name_field in meta and meta[name_field] != artifact.name_id:
            findings.append(
                finding(
                    f"`{name_field}` is {meta[name_field]!r} but the name says {artifact.name_id!r}",
                    lines.get(name_field, 1),
                )
            )
    return findings
