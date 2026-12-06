"""Scenarios of the `paths` spec as tests."""

import json
import re
import subprocess
from pathlib import Path

import pytest

from keellay.cli import EXIT_CONFIG_ERROR, main
from keellay.method_files import method_dir
from keellay.paths import DEFAULT_SECTIONS

# A TOML escape is written with its backslash built apart, so no editor or tool turns it into the character.
BACKSLASH = chr(92)


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def git_init(path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(path)], check=True)


def write_config(root: Path, text: str) -> None:
    (root / ".keellay").mkdir(exist_ok=True)
    (root / ".keellay" / "config.toml").write_text(text, encoding="utf-8")


def test_root_is_the_git_top_level_from_a_subfolder(capsys, tmp_path, monkeypatch):
    git_init(tmp_path)
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "docs" / "adr")
    code, out = run(capsys, "paths")
    assert code == 0
    assert Path(out["root"]) == tmp_path.resolve()


def test_root_is_the_current_folder_outside_git(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    code, out = run(capsys, "paths")
    assert code == 0
    assert Path(out["root"]) == tmp_path.resolve()


def test_defaults_without_a_config(capsys, tmp_path, monkeypatch):
    git_init(tmp_path)
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "paths")
    assert code == 0
    assert out["command"] == "paths"
    assert out["status"] == "ok"
    assert out["level"] == "standard"
    assert out["sections"]["adr"] == {"path": "docs/adr", "exists": True}
    assert out["sections"]["lessons"] == {"path": "docs/lessons", "exists": False}
    assert set(out["sections"]) == set(DEFAULT_SECTIONS)


def test_defaults_match_the_layout_in_the_method():
    layout = (method_dir()[0] / "layout.md").read_text(encoding="utf-8")
    for path in DEFAULT_SECTIONS.values():
        parent, name = path.split("/")
        assert re.search(rf"^{parent}/$", layout, re.MULTILINE), parent
        # A file is listed as `name`, a folder as `name/`, indented under its parent in the layout's tree.
        entry = name if "." in name else f"{name}/"
        assert re.search(rf"^  {re.escape(entry)}\s", layout, re.MULTILINE), path


def test_config_overrides_level_and_sections(capsys, tmp_path, monkeypatch):
    git_init(tmp_path)
    write_config(tmp_path, 'level = "light"\n\n[sections]\nspecs = "../other/docs/specs"\nlessons = false\n')
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "paths")
    assert code == 0
    assert out["level"] == "light"
    assert out["sections"]["specs"]["path"] == "../other/docs/specs"
    assert out["sections"]["lessons"] == {"path": None, "exists": False}


@pytest.mark.parametrize(
    "config, named",
    [
        ('level = "medium"\n', "medium"),
        ('[sections]\ntasks = "docs/tasks"\n', "tasks"),
        ("[sections]\nadr = 3\n", "adr"),
        ("[sections]\nadr = true\n", "adr"),
        ("level = \n", "TOML"),
        ('[numbers]\nchange = "X"\nidea = "X"\n', "'X'"),
        ('[numbers]\nadr = "A1"\n', "A1"),
        ('[numbers]\nadr = ""\n', "'adr'"),
        ("[numbers]\nadr = 3\n", "'adr'"),
        ('[numbers]\ntask = "T"\n', "task"),
        ("[numbers]\nadr = true\n", "'adr'"),
        ('[numbers]\nseparator = "/"\n', "'/'"),
        ('[numbers]\nseparator = " "\n', "' '"),
        ('[numbers]\nseparator = "x"\n', "'x'"),
        ('[numbers]\nseparator = "-7"\n', "'-7'"),
        ('[numbers]\nseparator = ".."\n', "'..'"),
        ('[numbers]\nseparator = ":"\n', "':'"),
        ('[numbers]\nseparator = "@{"\n', "'@{'"),
        (f'[numbers]\nseparator = "-{BACKSLASH}u0001"\n', "'-\\x01'"),
        (f'[numbers]\nseparator = "{BACKSLASH}u007f"\n', "'\\x7f'"),
        ("[numbers]\nseparator = 1\n", "separator"),
        ("[numbers]\nseparator = true\n", "separator"),
        ('numbers = "C"\n', "[numbers]"),
    ],
)
def test_invalid_config(capsys, tmp_path, monkeypatch, config, named):
    git_init(tmp_path)
    write_config(tmp_path, config)
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "paths")
    assert code == EXIT_CONFIG_ERROR == 2
    assert out["command"] == "paths"
    assert out["status"] == "error"
    assert named in out["message"]


def test_two_kinds_with_one_prefix_stop_check_too(capsys, tmp_path, monkeypatch):
    git_init(tmp_path)
    write_config(tmp_path, '[numbers]\nchange = "X"\nidea = "X"\n')
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "check")
    assert code == EXIT_CONFIG_ERROR
    assert out["status"] == "error"
    assert "'X'" in out["message"]


def test_numbers_without_a_config(capsys, tmp_path, monkeypatch):
    git_init(tmp_path)
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "paths")
    assert code == 0
    assert out["numbers"] == {"prefixes": {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}, "separator": ""}


@pytest.mark.parametrize(
    "config, prefixes, separator",
    [
        (
            '[numbers]\nidea = "Idea"\nadr = "ADR"\nseparator = "-"\n',
            {"change": "C", "idea": "Idea", "adr": "ADR", "lesson": "L"},
            "-",
        ),
        ("[numbers]\n", {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}, ""),
        (
            '[numbers]\nidea = "Идея"\nseparator = "_"\n',
            {"change": "C", "idea": "Идея", "adr": "A", "lesson": "L"},
            "_",
        ),
        ('[numbers]\nchange = "I"\nidea = "C"\n', {"change": "I", "idea": "C", "adr": "A", "lesson": "L"}, ""),
        ('[numbers]\nseparator = "."\n', {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}, "."),
        ('[numbers]\nseparator = "#"\n', {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}, "#"),
        ('[numbers]\nseparator = ""\n', {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}, ""),
    ],
)
def test_the_projects_own_numbers(capsys, tmp_path, monkeypatch, config, prefixes, separator):
    git_init(tmp_path)
    write_config(tmp_path, config)
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "paths")
    assert code == 0
    assert out["numbers"] == {"prefixes": prefixes, "separator": separator}
