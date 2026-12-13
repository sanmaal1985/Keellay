import argparse
import json
import re
import subprocess
from pathlib import Path

import pytest

from keellay import __version__
from keellay.cli import build_parser, main


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def test_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"keellay {__version__}"


def test_info_finds_the_method(capsys):
    code, out = run(capsys, "info")
    assert code == 0
    assert out["status"] == "ok"
    assert out["version"] == __version__
    assert Path(out["method_dir"], "README.md").is_file()


def test_output_is_ascii_with_escapes(capsys, monkeypatch, tmp_path):
    root = tmp_path / "проект-ё"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root)
    main(["paths"])
    line = capsys.readouterr().out
    assert line.isascii() and "\\u0451" in line
    assert "ё" in json.loads(line)["root"]


def help_of(capsys, *words):
    with pytest.raises(SystemExit) as exit_info:
        main([*words, "--help"])
    assert exit_info.value.code == 0
    return capsys.readouterr().out


def test_top_level_help_says_what_commands_share(capsys):
    text = help_of(capsys)
    assert "one JSON object" in text
    assert listed(text, "JSON fields:") == {"command", "status"}
    assert listed(text, "Exit codes:") == {"0", "1", "2", "3", "4"}
    assert "keellay <command> --help" in " ".join(text.split())


def subcommands(parser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def commands(parser, words=()):
    """Every command and subcommand, found by walking the parser, so a command added later is not missed."""
    for name, sub in subcommands(parser).items():
        yield (*words, name), sub
        yield from commands(sub, (*words, name))


def listed(text, title):
    """The names a help lists under a title, one per line; the lines that carry a meaning on are indented deeper."""
    if f"\n{title}\n" not in text:
        return set()
    names = set()
    for line in text.split(f"\n{title}\n", 1)[1].splitlines():
        if not line.strip():
            break
        if match := re.match(r"  (\S+) ", line):
            names.add(match.group(1))
    return names


def help_problems(words, parser, text, runs):
    """What the help of one command lacks, each problem naming the command: a description; for a command with
    subcommands, their names in it; for a command that runs, every top-level JSON key and exit code its runs gave,
    and the exit code 2 of a wrong argument."""
    name = " ".join(("keellay", *words))
    description = (parser.description or "").strip()
    problems = [] if description else [f"{name}: no description"]
    subs = subcommands(parser)
    if subs:
        return problems + [f"{name}: the description does not name {sub}" for sub in subs if sub not in description]
    if not runs:
        problems.append(f"{name}: no run in RUNS, so its JSON fields cannot be compared with its help")
    fields, exits = listed(text, "JSON fields:"), listed(text, "Exit codes:")
    for code, out in runs:
        problems += [f"{name}: JSON field {key} is not in its help" for key in out if key not in fields]
        if str(code) not in exits:
            problems.append(f"{name}: exit code {code} is not in its help")
    if "2" not in exits:
        problems.append(f"{name}: exit code 2 of a wrong argument is not in its help")
    return sorted(set(problems))


BAD_CONFIG = 'level = "extreme"\n'
# A project that keeps none of its sections here, so `check` finds nothing and exits with 0.
NO_SECTIONS = "[sections]\n" + "".join(
    f"{name} = false\n" for name in ("constitution", "product", "specs", "changes", "adr", "lessons")
)
# The runs of each command that runs: the state of a fresh project, then the arguments. Together they give every
# top-level key the command prints and every exit code it returns but 2 for a wrong argument, on its success and on
# its error.
RUNS: dict[tuple[str, ...], list[tuple[str, list[str]]]] = {
    ("info",): [("empty", ["info"])],
    ("inventory",): [("empty", ["inventory"]), ("bad config", ["inventory"])],
    ("paths",): [("empty", ["paths"]), ("bad config", ["paths"])],
    ("check",): [
        ("no sections", ["check"]),
        ("empty", ["check"]),
        ("bad config", ["check"]),
        ("empty", ["check", "--staged"]),
    ],
    ("roles", "scaffold"): [
        ("empty", ["roles", "scaffold", "--skills", "skills"]),
        ("bad config", ["roles", "scaffold"]),
    ],
    ("roles", "upgrade"): [
        ("empty", ["roles", "upgrade"]),
        ("scaffolded", ["roles", "upgrade"]),
        ("bad config", ["roles", "upgrade"]),
    ],
    ("init",): [
        ("empty", ["init"]),
        ("empty", ["init", "--skills", "../outside"]),
        ("no sections", ["init"]),
    ],
}


@pytest.fixture
def run_in(tmp_path, monkeypatch, capsys):
    """Run one command in a fresh project, outside any git repository, in the given state; give its exit code and
    JSON object."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    count = 0

    def run_one(state, argv):
        nonlocal count
        count += 1
        root = tmp_path / f"project{count}"
        root.mkdir()
        monkeypatch.chdir(root)
        if state in ("bad config", "no sections"):
            (root / ".keellay").mkdir()
            config = BAD_CONFIG if state == "bad config" else NO_SECTIONS
            (root / ".keellay" / "config.toml").write_text(config, encoding="utf-8")
        if state == "scaffolded":
            assert main(["roles", "scaffold", "--skills", "skills"]) == 0
            capsys.readouterr()
        code = main(argv)
        return code, json.loads(capsys.readouterr().out)

    return run_one


def test_every_command_describes_itself(capsys, run_in):
    found = list(commands(build_parser()))
    assert {words for words, _ in found} >= {("check",), ("roles",), ("roles", "upgrade"), ("init",)}
    problems = []
    for words, parser in found:
        text = help_of(capsys, *words)
        runs = [run_in(state, argv) for state, argv in RUNS.get(words, [])]
        problems += help_problems(words, parser, text, runs)
    assert problems == []


def test_every_run_gives_the_status_its_state_expects(run_in):
    # The runs above are worth something only if each reaches the output it stands for: an error, findings, an upgrade.
    assert run_in("bad config", ["paths"])[1]["status"] == "error"
    assert run_in("bad config", ["inventory"])[1]["status"] == "error"
    assert run_in("no sections", ["check"]) == (0, {"command": "check", "status": "ok", "findings": []})
    assert run_in("empty", ["check"])[0] == 1
    assert run_in("empty", ["roles", "upgrade"])[1].keys() >= {"message"}
    assert run_in("scaffolded", ["roles", "upgrade"])[1]["unchanged"]
    assert run_in("empty", ["init"])[0] == 0
    assert run_in("empty", ["init", "--skills", "../outside"])[1]["status"] == "error"
    assert run_in("no sections", ["init"])[1]["status"] == "existing_project"


def leaf(description, fields=(), exits=()):
    """A parser of one command whose help lists the given fields and exit codes, as `cli.py` writes them."""
    lines = []
    if fields:
        lines += ["JSON fields:", *(f"  {name:<15} meaning" for name in fields), ""]
    if exits:
        lines += ["Exit codes:", *(f"  {code:<15} meaning" for code in exits)]
    parser = argparse.ArgumentParser(prog="keellay new", description=description, epilog="\n".join(lines))
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    return parser


def test_help_problems_names_a_command_with_no_description():
    parser = leaf("", ["command", "status"], ["0", "2"])
    problems = help_problems(("new",), parser, parser.format_help(), [(0, {"command": "new", "status": "ok"})])
    assert problems == ["keellay new: no description"]


def test_help_problems_names_a_field_and_an_exit_code_the_help_leaves_out():
    parser = leaf("Do something new.", ["command", "status"], ["0"])
    runs = [(0, {"command": "new", "status": "ok"}), (1, {"command": "new", "status": "failed", "extra": []})]
    problems = help_problems(("new",), parser, parser.format_help(), runs)
    assert problems == [
        "keellay new: JSON field extra is not in its help",
        "keellay new: exit code 1 is not in its help",
        "keellay new: exit code 2 of a wrong argument is not in its help",
    ]


def test_help_problems_names_a_command_with_no_run():
    parser = leaf("Do something new.", ["command", "status"], ["0", "2"])
    problems = help_problems(("new",), parser, parser.format_help(), [])
    assert problems == ["keellay new: no run in RUNS, so its JSON fields cannot be compared with its help"]


def test_help_problems_names_a_subcommand_its_group_leaves_out():
    group = argparse.ArgumentParser(prog="keellay team", description="Work with the team: 'team add' adds one.")
    subs = group.add_subparsers()
    subs.add_parser("add", description="Add one.")
    subs.add_parser("remove", description="Remove one.")
    assert help_problems(("team",), group, group.format_help(), []) == [
        "keellay team: the description does not name remove"
    ]


def test_a_help_with_no_lists_names_nothing():
    assert listed("usage: keellay new\n\nDo something new.\n", "JSON fields:") == set()
