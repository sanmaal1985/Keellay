"""Command-line entry point. Every command prints one JSON object to stdout, so agents can parse the result."""

import argparse
import json
import sys
from typing import Any

from keellay import __version__
from keellay.checks import run_checks
from keellay.checks.source import Source, StagedFiles, WorkingTree, is_git_repository
from keellay.checks.work import read_work
from keellay.method_files import method_dir
from keellay.paths import CONFIG_FILE, ConfigError, find_root, load_project
from keellay.roles.scaffold import ScaffoldError, scaffold
from keellay.roles.upgrade import upgrade

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_CONFIG_ERROR = 2
EXIT_NOT_IMPLEMENTED = 3

# Commands that exist in the interface but are not built yet, with what each will do.
PLANNED = {
    "init": "Lay the method into a project: greenfield from scratch, brownfield after analysis and the owner's yes.",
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
        work = read_work(project.root, is_git_repository(project.root), args.base, args.branch)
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


def _planned(name: str) -> int:
    _emit({"command": name, "status": "not_implemented", "message": PLANNED[name]})
    return EXIT_NOT_IMPLEMENTED


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="keellay", description="Vendor-agnostic spec-driven development framework.")
    parser.add_argument("--version", action="version", version=f"keellay {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="Show the version and where the method files are.")
    commands.add_parser("paths", help="Show the project's root, level and where each artifact section lives.")
    check = commands.add_parser(
        "check", help="Check the project's artifacts against their formats, and the branch and commits of the work."
    )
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
    roles = commands.add_parser(
        "roles",
        help="Work with the project's role skills: 'roles scaffold' writes their skeleton from the contracts, "
        "'roles upgrade' brings them to the current contracts.",
    )
    roles_commands = roles.add_subparsers(dest="roles_command", required=True)
    scaffold_parser = roles_commands.add_parser(
        "scaffold",
        help="Write the skeleton of the role skills from the contracts, with fill markers in the project sections.",
        epilog="Then fill the markers by the role generation procedure, procedures/role-generation.md in the method "
        "(keellay info: method_dir), and run keellay check.",
    )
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
    upgrade_parser = roles_commands.add_parser(
        "upgrade",
        help="Bring the role skills to the current contracts, keeping the text of their project sections; without "
        "--apply, only show the diff.",
        epilog="Show the owner the diffs, then run it again with --apply; see procedures/role-generation.md in the "
        "method (keellay info: method_dir).",
    )
    upgrade_parser.add_argument(
        "roles",
        nargs="*",
        metavar="ROLE",
        help="Core roles or instances (<core role>-<qualifier>) to upgrade; by default every skill the scaffold wrote.",
    )
    upgrade_parser.add_argument("--apply", action="store_true", help="Write the upgrade instead of only showing it.")
    for name, summary in PLANNED.items():
        commands.add_parser(name, help=f"(not implemented) {summary}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "info":
        return _info()
    if args.command == "paths":
        return _paths()
    if args.command == "check":
        return _check(args)
    if args.command == "roles":
        return _roles_upgrade(args) if args.roles_command == "upgrade" else _roles_scaffold(args)
    return _planned(args.command)
