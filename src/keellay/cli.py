"""Command-line entry point. Every command prints one JSON object to stdout, so agents can parse the result.

An agent learns what a command does from its `--help`, so every command's help says what it does, the fields of its
JSON object and its exit codes; `HELP` holds that text and `build_parser` prints it.
"""

import argparse
import json
import sys
import textwrap
from dataclasses import dataclass, field
from typing import Any

from keellay import __version__
from keellay.checks import run_checks
from keellay.checks.source import Source, StagedFiles, WorkingTree, is_git_repository
from keellay.checks.work import read_work
from keellay.greenfield import CONSTITUTION_FILE, PRD_FILE, ExistingProject, InitError, NeedsConfirmation, init
from keellay.inventory import DEFAULT_LEVEL as INVENTORY_LEVEL
from keellay.inventory import inventory, target
from keellay.listing import ListingError
from keellay.method_files import method_dir
from keellay.paths import CONFIG_FILE, DEFAULT_LEVEL, LEVELS, ConfigError, find_root, load_project
from keellay.roles.scaffold import SUGGESTED_SKILLS, ScaffoldError, scaffold
from keellay.roles.upgrade import upgrade

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_CONFIG_ERROR = 2
EXIT_EXISTING_PROJECT = 3
EXIT_NEEDS_CONFIRMATION = 4

EXISTING_PROJECT_NEXT = (
    "run keellay inventory for what the project holds and what the method expects of it, then follow the brownfield "
    "procedure, procedures/brownfield.md in the method (keellay info: method_dir): give each artifact and section a "
    "verdict, show it to the owner and move the project only after the owner's yes"
)
WRONG_ARGUMENT = "a wrong argument: the usage goes to standard error, with no JSON"


@dataclass(frozen=True)
class CommandHelp:
    """What `--help` says about one command: the line in its parent's list, what it does, and, for a command that
    runs, the top-level fields of its JSON object and its exit codes, each with its meaning."""

    summary: str
    description: str
    fields: dict[str, str] = field(default_factory=dict)
    exits: dict[int, str] = field(default_factory=dict)


# Keyed by the words of the command: () is `keellay` itself, ("roles", "upgrade") is `keellay roles upgrade`.
HELP: dict[tuple[str, ...], CommandHelp] = {
    (): CommandHelp(
        summary="",
        description="Vendor-agnostic spec-driven development framework: the method in Markdown, and this CLI, which "
        "checks a project's artifacts against it and writes the project's role skills.",
        fields={
            "command": "the command's name, as typed: check, roles upgrade",
            "status": "ok, or what went wrong: failed, error, existing_project, needs_confirmation",
        },
        exits={
            EXIT_OK: "done",
            EXIT_FINDINGS: "done, with findings that fail the command",
            EXIT_CONFIG_ERROR: "the command could not run: an error in the config, the project or the arguments; "
            "a wrong argument prints the usage to standard error and no JSON",
            EXIT_EXISTING_PROJECT: "nothing was done: init in a project where work has already begun, which the agent "
            "moves onto the method by the brownfield procedure instead",
            EXIT_NEEDS_CONFIRMATION: "nothing was done: the owner must confirm first, then the command runs again "
            "with the flag its message names",
        },
    ),
    ("init",): CommandHelp(
        summary="Lay the method into a new project: the layout, the constitution, the role skeletons, the checks.",
        description="Lay the method into a new project: .keellay/config.toml with the level, the project's name and "
        "the skills' prefix (--project and --prefix; by default the name is the folder's and the prefix comes from the "
        "name), the sections of the "
        "layout with their indexes, the constitution, the line in AGENTS.md that points to it, the skeletons of the "
        "four core role skills, at levels standard and strict a GitHub Actions workflow, "
        ".github/workflows/keellay.yml, that runs keellay check on every pull request with this version of Keellay, "
        "and, last, a git pre-commit hook "
        "that runs keellay check --staged (keellay must be on the PATH; outside a git repository there is no hook, "
        "and a warning says so).\n\n"
        "First it looks for signs that work in the project has already begun, with any agent or none, and rates its "
        "confidence that the project is new. high, no sign: it lays the method down. medium, only weak signs (other "
        "Markdown): it writes nothing and reports needs_confirmation; ask the owner, and on a yes run it again with "
        "--confirmed, which leaves those files as they are. low, a strong sign (an agent's files or folders, an "
        "AGENTS.md with text, decision records, a path the layout writes): it writes nothing and reports "
        "existing_project: init lays the method down only in a new project, and next names keellay inventory and the "
        "brownfield procedure, procedures/brownfield.md in the method, by which the agent moves the project onto the "
        "method with the owner's yes; the owner may instead remove what was found and run it again. init never "
        "deletes or changes what it finds.\n\n"
        "Then, by the role generation procedure, procedures/role-generation.md in the method (keellay info: "
        "method_dir): fill the constitution and the PRD with the owner where they carry fill markers, fill the role "
        "skills, and ask the owner about version control; run keellay check, and commit.",
        fields={
            "command": "init",
            "status": "ok; needs_confirmation at medium confidence; existing_project at low; error when nothing could "
            "be written",
            "confidence": "high, medium or low: how sure init is that the project is new",
            "found": "the signs of work already begun; each has path, strength (strong or weak) and what",
            "level": "the level laid down: light, standard or strict",
            "files": "the files and skill folders written, relative to the root, the pre-commit hook among them",
            "warnings": "what was left out or may need a hand: the hook outside a git repository; a version of "
            "Keellay with no release tag, which the workflow names",
            "next": "the next steps: at ok, the constitution and the PRD to fill, the role skills in the folder it "
            "names, the question about version control, then keellay check and the commit; at existing_project, "
            "keellay inventory and the brownfield procedure",
            "message": "on error, needs_confirmation or existing_project: what stopped it and what to do",
        },
        exits={
            EXIT_OK: "done",
            EXIT_CONFIG_ERROR: f"the skills path is not valid, --project is blank or not one line, --prefix is not "
            f"a valid prefix, a file the assessment reads cannot be read, git cannot list the files, or a file could "
            f"not be written; or {WRONG_ARGUMENT}",
            EXIT_EXISTING_PROJECT: "low confidence: work has already begun, and the agent moves the project onto the "
            "method by the brownfield procedure, as next says",
            EXIT_NEEDS_CONFIRMATION: "medium confidence: the owner must confirm, then run init --confirmed",
        },
    ),
    ("inventory",): CommandHelp(
        summary="List what an existing project holds, by kind, and what the method expects of it; write nothing.",
        description="List what the project holds that a process lives in, and what the method expects at the "
        "project's level, for moving an existing project onto the method by the brownfield procedure.\n\n"
        "found: one item per file or folder, by kind. agent: an agent's instructions "
        "or settings (CLAUDE.md, an AGENTS.md with text, .cursorrules, .claude, .cursor and the like). skills: an "
        "agent's skills, commands or subagents (.claude/skills, .claude/commands, .claude/agents, .agents/skills). "
        "decisions: a folder named adr or decisions that holds Markdown. sdd: another spec-driven tool's folder "
        "(.specify, openspec, .kiro, .bmad-core, _bmad, _bmad-output, agent-os). hooks: git hooks where git runs "
        "them, .pre-commit-config.yaml, lefthook, .husky. ci: .github/workflows, .circleci, .gitlab-ci.yml and "
        "other pipelines at the root. keellay: a path the method's layout writes. markdown: any other Markdown.\n\n"
        "target: each part of the method's layout at the level (--level, else the config's, else light), at the "
        "path the config gives it: config, constitution, agents-line (AGENTS.md links to the constitution), prd, "
        "ideas-index, specs-index (standard and strict), changes-index, adr-index, lessons-index, roles (the four "
        "core role skills), hook (a pre-commit hook or hook manager that runs keellay check) and ci (standard and "
        "strict: a workflow that runs keellay check). Map a section to a folder the project already has in "
        ".keellay/config.toml and its part counts there. missing: the parts not present.\n\n"
        "It looks through the files git does not ignore, or outside git all but .git, node_modules, .venv and venv; "
        "it reads an AGENTS.md, the hooks and the workflows, for their text, never code, and it never writes. What "
        "the items are worth, and how to move the project, is the agent's to judge with the owner, by "
        "procedures/brownfield.md in the method (keellay info: method_dir); the move is done when nothing is "
        "missing and keellay check passes.",
        fields={
            "command": "inventory",
            "status": "ok or error",
            "root": "the project's root folder",
            "level": "the level the target is for: light, standard or strict",
            "found": "what the project holds, sorted by kind and then by path; each item has path, kind and what",
            "target": "what the method expects at the level; each part has part, path, present and what",
            "missing": "the names of the parts not present, in the order of target",
            "message": "on error: what could not be read, or the level that is not one, and how to fix it",
        },
        exits={
            EXIT_OK: "done",
            EXIT_CONFIG_ERROR: f"git cannot list the files, a file or folder cannot be read, the config is invalid "
            f"or --level names no level; or {WRONG_ARGUMENT}",
        },
    ),
    ("info",): CommandHelp(
        summary="Show the version and where the method files are.",
        description="Report Keellay's version and the folder it reads the method from: the copy inside the "
        "installed package, or the method/ folder of a source checkout. Needs no project.",
        fields={
            "command": "info",
            "status": "ok",
            "version": "the installed version of Keellay",
            "method_dir": "the folder of the method files: formats, contracts, procedures",
            "method_bundled": "true when method_dir is the copy inside the installed package",
        },
        exits={EXIT_OK: "done", EXIT_CONFIG_ERROR: WRONG_ARGUMENT},
    ),
    ("paths",): CommandHelp(
        summary="Show the project's root, level and where each artifact section lives.",
        description="Report the project the current folder belongs to: its root, its level, where each artifact "
        "section lives as .keellay/config.toml maps it, and the role and number settings. Tools and agents find "
        "the sections through this command instead of writing paths of their own.",
        fields={
            "command": "paths",
            "status": "ok or error",
            "root": "the project's root folder",
            "level": "light, standard or strict",
            "sections": "each section by name: its path, relative to the root, and whether it exists",
            "roles": "the role settings: skills, prefix and project",
            "numbers": "the number settings: the prefix of each numbered kind, and the separator",
            "message": "on error: what is wrong in the config, and how to fix it",
        },
        exits={EXIT_OK: "done", EXIT_CONFIG_ERROR: f"the config is invalid; or {WRONG_ARGUMENT}"},
    ),
    ("check",): CommandHelp(
        summary="Check the project's artifacts against their formats, and the branch and commits of the work.",
        description="Check the project's artifacts against their formats: front matter, numbers, indexes, links "
        "and the rules inside each kind of artifact; the role skills against the contracts; and the work the caller "
        "gives: the branch, the commits after --base, and the edits of accepted ADRs since --base. With --staged it "
        "reads the files as staged in git, for a pre-commit hook, and compares the ADRs with HEAD when no --base is "
        "given.",
        fields={
            "command": "check",
            "status": "ok; failed when a finding has severity error; error when the check could not run",
            "findings": "a list; each finding has check, severity (error, warning or advice), file, line (or null) "
            "and message",
            "message": "on error: what stopped the check",
        },
        exits={
            EXIT_OK: "no finding of severity error; warnings and advice may be listed",
            EXIT_FINDINGS: "at least one finding of severity error",
            EXIT_CONFIG_ERROR: f"the config is invalid; --staged or --base outside a git repository; --base names "
            f"no commit; or git failed; or {WRONG_ARGUMENT}",
        },
    ),
    ("roles",): CommandHelp(
        summary="Work with the project's role skills: 'roles scaffold' writes their skeleton from the contracts, "
        "'roles upgrade' brings them to the current contracts.",
        description="Work with the project's role skills, in the folder set as skills under [roles] in "
        ".keellay/config.toml. 'roles scaffold' writes their skeleton from the role contracts; 'roles upgrade' "
        "brings the skills the scaffold wrote to the current contracts. Both print one JSON object whose command is "
        "'roles scaffold' or 'roles upgrade', and exit with 0 when done and with 2 when the config, the roles asked "
        "for or the files stop them. Run keellay roles <subcommand> --help for each.",
    ),
    ("roles", "scaffold"): CommandHelp(
        summary="Write the skeleton of the role skills from the contracts, with fill markers in the project sections.",
        description="Write the skeleton of the role skills from the contracts, with fill markers in their project "
        "sections, and record in .keellay/manifest.json what was copied from which source. A skill folder that is "
        "already there is never overwritten.\n\n"
        "Then fill the markers by the role generation procedure, procedures/role-generation.md in the method "
        "(keellay info: method_dir), and run keellay check.",
        fields={
            "command": "roles scaffold",
            "status": "ok or error",
            "skills": "the skill folders written, relative to the root",
            "message": "on error: what stopped it; nothing is written then, unless a disk or permission failure "
            "came in the middle",
        },
        exits={
            EXIT_OK: "done",
            EXIT_CONFIG_ERROR: f"the config is invalid; no skills path is set and --skills is not given; the skills "
            f"path or the prefix is not valid; a role is unknown; a skill folder is already there; a skill's name or "
            f"description would be too long; or a file could not be written; or {WRONG_ARGUMENT}",
        },
    ),
    ("roles", "upgrade"): CommandHelp(
        summary="Bring the role skills to the current contracts, keeping the text of their project sections; "
        "without --apply, only show the diff.",
        description="Bring the role skills the scaffold wrote to the current contracts and references, keeping the "
        "text of their project sections and rewriting their References section; without --apply, only show what "
        "would change.\n\n"
        "Show the owner the diffs, then run it again with --apply; see procedures/role-generation.md in the method "
        "(keellay info: method_dir).",
        fields={
            "command": "roles upgrade",
            "status": "ok or error",
            "applied": "true when --apply wrote the upgrade, false when it was only shown",
            "skills": "the skills that differ from the current contracts; each has skill (its folder), files (each "
            "with path, action: modified, added or removed, and diff) and manifest_update (true when the manifest "
            "record changes)",
            "unchanged": "the skills already current",
            "message": "when no skill the scaffold wrote is found; on error, what stopped it",
        },
        exits={
            EXIT_OK: "done",
            EXIT_CONFIG_ERROR: f"the config or the manifest is invalid; no skills path is set; a role is unknown or "
            f"names a skill with no folder; a skill's SKILL.md is missing or cannot be read as one the scaffold wrote; "
            f"or a file could not be read or written; or {WRONG_ARGUMENT}",
        },
    ),
}

WIDTH = 79  # argparse's own width when it cannot ask the terminal; the help is read by agents more than by people


def _wrap(text: str, first: str = "", rest: str = "") -> list[str]:
    # Never at a hyphen or inside a word: a path or a flag split across two lines could not be copied from the help.
    return textwrap.wrap(
        text, WIDTH, initial_indent=first, subsequent_indent=rest, break_on_hyphens=False, break_long_words=False
    )


def _fill(text: str) -> str:
    return "\n\n".join("\n".join(_wrap(paragraph)) for paragraph in text.split("\n\n"))


def _items(title: str, items: dict[str, str]) -> str:
    """A titled list, one item per line and its meaning wrapped under it, so a reader and a test find each name."""
    lines = [title]
    for name, meaning in items.items():
        lines.extend(_wrap(meaning, f"  {name:<15} ", " " * 18))
    return "\n".join(lines)


def _epilog(words: tuple[str, ...]) -> str | None:
    """The fields and the exit codes of a command, and for `keellay` itself what every command shares."""
    help_ = HELP[words]
    parts = []
    if words == ():
        parts.append(
            _fill(
                "Every command prints one JSON object on one line of standard output, in ASCII, with at least the "
                "fields below; the other fields are the command's own. --help and --version print plain text."
            )
        )
    if help_.fields:
        parts.append(_items("JSON fields:", help_.fields))
    if help_.exits:
        parts.append(_items("Exit codes:", {str(code): meaning for code, meaning in sorted(help_.exits.items())}))
    if words == ():
        parts.append(_fill("Run keellay <command> --help for what a command does, its JSON fields and its exit codes."))
    return "\n\n".join(parts) or None


def _parser_args(words: tuple[str, ...]) -> dict[str, Any]:
    """The keyword arguments of `add_parser` for a command: its line in the list, and its own help."""
    help_ = HELP[words]
    return {
        "help": help_.summary,
        "description": _fill(help_.description),
        "epilog": _epilog(words),
        "formatter_class": argparse.RawDescriptionHelpFormatter,
    }


def _emit(payload: dict[str, Any]) -> None:
    # ASCII with \u escapes: the console's code page cannot garble or reject a file name, and JSON parsers decode it.
    json.dump(payload, sys.stdout, ensure_ascii=True)
    sys.stdout.write("\n")


def _info() -> int:
    path, bundled = method_dir()
    _emit(
        {"command": "info", "status": "ok", "version": __version__, "method_dir": str(path), "method_bundled": bundled}
    )
    return EXIT_OK


def _paths() -> int:
    try:
        project = load_project()
    except ConfigError as error:
        _emit({"command": "paths", "status": "error", "message": str(error)})
        return EXIT_CONFIG_ERROR
    sections = {}
    for name, section in project.sections.items():
        resolved = section.resolve(project.root)
        sections[name] = {"path": section.path, "exists": resolved is not None and resolved.exists()}
    _emit(
        {
            "command": "paths",
            "status": "ok",
            "root": project.root.as_posix(),
            "level": project.level,
            "sections": sections,
            "roles": {"skills": project.roles.skills, "prefix": project.roles.prefix, "project": project.roles.project},
            "numbers": {"prefixes": project.numbers.prefixes, "separator": project.numbers.separator},
        }
    )
    return EXIT_OK


def _inventory(args: argparse.Namespace) -> int:
    command = "inventory"

    def error(message: str) -> int:
        _emit({"command": command, "status": "error", "message": message})
        return EXIT_CONFIG_ERROR

    # Not argparse's choices: a wrong level is the user's to fix, so it gets the JSON error every command gives.
    if args.level is not None and args.level not in LEVELS:
        return error(f"--level {args.level!r} names no level; expected one of {', '.join(LEVELS)}")
    try:
        project = load_project()
        # An existing project usually starts at light (levels.md); a config that names its level is the project's.
        level = args.level or project.config.get("level", INVENTORY_LEVEL)
        in_git = is_git_repository(project.root)
        layout = [CONFIG_FILE.parent.as_posix()]
        layout += [section.path for section in project.sections.values() if section.path is not None]
        if project.roles.skills is not None:
            layout.append(project.roles.skills)
        found = inventory(project.root, in_git, layout)
        parts = target(project, level, in_git)
    except (ConfigError, ListingError) as problem:
        return error(str(problem))
    _emit(
        {
            "command": command,
            "status": "ok",
            "root": project.root.as_posix(),
            "level": level,
            "found": [item.to_json() for item in found],
            "target": [part.to_json() for part in parts],
            "missing": [part.part for part in parts if not part.present],
        }
    )
    return EXIT_OK


def _roles_scaffold(args: argparse.Namespace) -> int:
    command = "roles scaffold"
    try:
        project = load_project()
        written = scaffold(project, method_dir()[0], args.roles, args.skills)
    except (ConfigError, ScaffoldError) as problem:
        _emit({"command": command, "status": "error", "message": str(problem)})
        return EXIT_CONFIG_ERROR
    except OSError as problem:  # everything was checked first; a disk or permission failure is the user's to fix
        _emit({"command": command, "status": "error", "message": f"a file could not be written: {problem}"})
        return EXIT_CONFIG_ERROR
    _emit({"command": command, "status": "ok", "skills": written})
    return EXIT_OK


def _roles_upgrade(args: argparse.Namespace) -> int:
    command = "roles upgrade"
    try:
        project = load_project()
        changed, unchanged = upgrade(project, method_dir()[0], args.roles, args.apply)
    except (ConfigError, ScaffoldError) as problem:
        _emit({"command": command, "status": "error", "message": str(problem)})
        return EXIT_CONFIG_ERROR
    except OSError as problem:  # everything was read first; a disk or permission failure is the user's to fix
        message = f"a file could not be read or written: {problem}"
        if args.apply:  # the files are written one by one, so some may be
            message += "; some files may already be written: fix the cause and run it again, or restore them from git"
        _emit({"command": command, "status": "error", "message": message})
        return EXIT_CONFIG_ERROR
    _emit(
        {
            "command": command,
            "status": "ok",
            "applied": args.apply,
            "skills": [
                {
                    "skill": skill.folder,
                    "files": [
                        {"path": change.path, "action": change.action, "diff": change.diff} for change in skill.changes
                    ],
                    "manifest_update": skill.manifest_outdated,
                }
                for skill in changed
            ],
            "unchanged": unchanged,
            **(
                {"message": f"no skill the scaffold wrote is in {project.roles.skills}; write them with roles scaffold"}
                if not changed and not unchanged
                else {}
            ),
        }
    )
    return EXIT_OK


def _check(args: argparse.Namespace) -> int:
    def error(message: str) -> int:
        _emit({"command": "check", "status": "error", "message": message})
        return EXIT_CONFIG_ERROR

    source: Source
    try:
        if args.staged:
            root = find_root()
            if not is_git_repository(root):
                return error("--staged needs a git repository")
            source = StagedFiles(root)
            # The staged config decides what the staged files are checked against.
            project = load_project(root, source.read_if_staged(CONFIG_FILE.as_posix()), config_given=True)
        else:
            project = load_project()
            source = WorkingTree(project.root)
        work = read_work(project.root, is_git_repository(project.root), args.base, args.branch, args.staged)
        findings = run_checks(project, source, work)
    except ConfigError as problem:
        return error(str(problem))
    except RuntimeError as problem:  # git failed while reading the index
        return error(str(problem))
    failed = any(finding.severity == "error" for finding in findings)
    _emit(
        {
            "command": "check",
            "status": "failed" if failed else "ok",
            "findings": [finding.to_json() for finding in findings],
        }
    )
    return EXIT_FINDINGS if failed else EXIT_OK


def _init(args: argparse.Namespace) -> int:
    command = "init"
    try:
        root = find_root()
        laid = init(
            root,
            method_dir()[0],
            args.level,
            args.skills,
            args.confirmed,
            is_git_repository(root),
            project_arg=args.project,
            prefix_arg=args.prefix,
        )
    except (ExistingProject, NeedsConfirmation) as refused:
        low = isinstance(refused, ExistingProject)
        _emit(
            {
                "command": command,
                "status": "existing_project" if low else "needs_confirmation",
                "confidence": refused.assessment.confidence,
                "found": [sign.to_json() for sign in refused.assessment.found],
                "message": str(refused),
                **({"next": EXISTING_PROJECT_NEXT} if low else {}),
            }
        )
        return EXIT_EXISTING_PROJECT if low else EXIT_NEEDS_CONFIRMATION
    except (ConfigError, InitError) as problem:
        _emit({"command": command, "status": "error", "message": str(problem)})
        return EXIT_CONFIG_ERROR
    except OSError as problem:  # everything was checked first; a disk or permission failure is the user's to fix
        message = f"a file could not be written: {problem}; some files may already be written"
        _emit({"command": command, "status": "error", "message": message})
        return EXIT_CONFIG_ERROR
    _emit(
        {
            "command": command,
            "status": "ok",
            "confidence": laid.assessment.confidence,
            "found": [sign.to_json() for sign in laid.assessment.found],
            "level": args.level,
            "files": laid.files,
            "warnings": laid.warnings,
            "next": "by the role generation procedure, procedures/role-generation.md in the method (keellay info: "
            f"method_dir): fill the constitution, {CONSTITUTION_FILE}, and the PRD, {PRD_FILE}, with the owner "
            f"where they carry fill markers; fill the role skills in {laid.skills}; ask the owner about version "
            "control, as the procedure's section Version control says; then run keellay check and commit",
        }
    )
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    top = _parser_args(())
    del top["help"]
    parser = argparse.ArgumentParser(prog="keellay", **top)
    parser.add_argument("--version", action="version", version=f"keellay {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    init_parser = commands.add_parser("init", **_parser_args(("init",)))
    init_parser.add_argument(
        "--level",
        choices=LEVELS,
        default=DEFAULT_LEVEL,
        help=f"The project's level: {', '.join(LEVELS)}; by default {DEFAULT_LEVEL}.",
    )
    init_parser.add_argument(
        "--skills",
        metavar="PATH",
        help=f"The folder the role skills go to, relative to the project root; by default {SUGGESTED_SKILLS}.",
    )
    init_parser.add_argument(
        "--confirmed",
        action="store_true",
        help="The owner has confirmed laying the method down next to the weak signs found; changes nothing when a "
        "strong sign is found.",
    )
    init_parser.add_argument(
        "--project",
        metavar="NAME",
        help="The project's name, written into the config, the role skills, the constitution and the PRD; by default "
        "the name of the project root folder.",
    )
    init_parser.add_argument(
        "--prefix",
        metavar="PREFIX",
        help="The prefix of the role skills' names, lowercase letters and digits joined by hyphens, or empty for "
        "skills named after the role alone; by default taken from the project's name, or from the folder's when the "
        "name has no Latin letters or digits.",
    )
    inventory_parser = commands.add_parser("inventory", **_parser_args(("inventory",)))
    inventory_parser.add_argument(
        "--level",
        metavar="LEVEL",
        help=f"The level to measure the project against: {', '.join(LEVELS)}; by default the config's, else "
        f"{INVENTORY_LEVEL}, where an existing project usually starts.",
    )
    commands.add_parser("info", **_parser_args(("info",)))
    commands.add_parser("paths", **_parser_args(("paths",)))
    check = commands.add_parser("check", **_parser_args(("check",)))
    check.add_argument("--staged", action="store_true", help="Check the files as staged in git, for a pre-commit hook.")
    check.add_argument(
        "--base",
        metavar="REF",
        help="Check the commits reachable from HEAD and not from this ref: on a fix/ branch, one of them carries the "
        "Current, Expected and Unchanged lines.",
    )
    check.add_argument(
        "--branch",
        metavar="NAME",
        help="The branch of the work, checked for the form <type>/<change ID> or <type>/<topic> and for its change; "
        "by default the checked-out branch.",
    )
    roles = commands.add_parser("roles", **_parser_args(("roles",)))
    roles_commands = roles.add_subparsers(dest="roles_command", required=True)
    scaffold_parser = roles_commands.add_parser("scaffold", **_parser_args(("roles", "scaffold")))
    scaffold_parser.add_argument(
        "roles",
        nargs="*",
        metavar="ROLE",
        help="Core roles or instances (<core role>-<qualifier>) to write; by default the four core roles.",
    )
    scaffold_parser.add_argument(
        "--skills",
        metavar="PATH",
        help="The folder the skills go to, relative to the project root, recorded as skills under [roles] in "
        ".keellay/config.toml; for example .agents/skills.",
    )
    upgrade_parser = roles_commands.add_parser("upgrade", **_parser_args(("roles", "upgrade")))
    upgrade_parser.add_argument(
        "roles",
        nargs="*",
        metavar="ROLE",
        help="Core roles or instances (<core role>-<qualifier>) to upgrade; by default every skill the scaffold wrote.",
    )
    upgrade_parser.add_argument("--apply", action="store_true", help="Write the upgrade instead of only showing it.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "info":
        return _info()
    if args.command == "inventory":
        return _inventory(args)
    if args.command == "paths":
        return _paths()
    if args.command == "check":
        return _check(args)
    if args.command == "roles":
        return _roles_upgrade(args) if args.roles_command == "upgrade" else _roles_scaffold(args)
    return _init(args)
