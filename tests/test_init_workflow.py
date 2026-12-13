"""The CI workflow `keellay init` writes: when, what it runs, and the version of Keellay it is pinned to."""

import json
import subprocess

import pytest
import yaml

from keellay import __version__
from keellay.cli import EXIT_EXISTING_PROJECT, main

WORKFLOW = ".github/workflows/keellay.yml"


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty git repository named `Shop`, as the current folder."""
    root = tmp_path / "Shop"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    monkeypatch.chdir(root)
    return root


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def steps_of(root):
    workflow = yaml.safe_load((root / WORKFLOW).read_text(encoding="utf-8"))
    # PyYAML reads the key `on` as True, as YAML 1.1 says.
    triggers = workflow.get("on", workflow.get(True))
    return triggers, workflow["jobs"]["check"]["steps"]


def test_the_version_is_0_1_0():
    assert __version__ == "0.1.0"


@pytest.mark.parametrize("level", ["standard", "strict"])
def test_the_workflow_checks_every_pull_request_with_the_version_that_wrote_it(capsys, project, level):
    code, out = run(capsys, "init", "--level", level)
    assert code == 0
    assert WORKFLOW in out["files"]
    assert out["warnings"] == []
    triggers, steps = steps_of(project)
    assert "pull_request" in triggers
    checkout = next(step for step in steps if step.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["fetch-depth"] == 0, "the whole history, for --base"
    check = next(step for step in steps if "keellay check" in step.get("run", ""))
    assert f'"git+https://github.com/sanmaal1985/Keellay@v{__version__}"' in check["run"]
    assert '--base "origin/$BASE_REF"' in check["run"]
    assert '--branch "$HEAD_REF"' in check["run"]
    assert check["env"] == {"BASE_REF": "${{ github.base_ref }}", "HEAD_REF": "${{ github.head_ref }}"}
    assert "$version" not in (project / WORKFLOW).read_text(encoding="utf-8")


def test_level_light_writes_no_workflow(capsys, project):
    code, out = run(capsys, "init", "--level", "light")
    assert code == 0
    assert not (project / ".github").exists()
    assert WORKFLOW not in out["files"]


@pytest.mark.parametrize("version", ["0.0.0+unknown", "0.1.0.dev1", "0.1"])
def test_a_version_with_no_release_tag_is_named_in_a_warning(capsys, project, monkeypatch, version):
    monkeypatch.setattr("keellay.greenfield.__version__", version)
    code, out = run(capsys, "init")
    assert code == 0
    assert f"@v{version}" in (project / WORKFLOW).read_text(encoding="utf-8")
    assert any(version in warning and WORKFLOW in warning for warning in out["warnings"]), out["warnings"]


def test_a_workflow_already_there_is_a_strong_sign(capsys, project):
    (project / ".github" / "workflows").mkdir(parents=True)
    (project / WORKFLOW).write_text("name: ours\n", encoding="utf-8")
    code, out = run(capsys, "init")
    assert code == EXIT_EXISTING_PROJECT
    assert WORKFLOW in [sign["path"] for sign in out["found"] if sign["strength"] == "strong"]
    assert (project / WORKFLOW).read_text(encoding="utf-8") == "name: ours\n"
