"""Smoke test for a built wheel, run outside the source tree (not collected by pytest):

    uv run --isolated --no-project --with dist/*.whl tests/check_wheel.py

Checks that the installed package starts and carries the method files inside it, that the role skills it
scaffolds from those files are found up to date by its upgrade, and that init lays down a project from its templates.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def keellay(*argv: str, cwd: str | None = None) -> dict[str, object]:
    result = subprocess.run([sys.executable, "-m", "keellay", *argv], capture_output=True, text=True, cwd=cwd)
    output: dict[str, object] = json.loads(result.stdout)
    return output


info = keellay("info")
assert info["status"] == "ok", info
assert info["method_bundled"], f"method files are not bundled in the wheel: {info}"
assert (Path(str(info["method_dir"])) / "README.md").is_file(), f"method README missing: {info}"

with tempfile.TemporaryDirectory() as folder:
    scaffolded = keellay("roles", "scaffold", "--skills", ".agents/skills", cwd=folder)
    assert scaffolded["status"] == "ok", scaffolded
    upgraded = keellay("roles", "upgrade", cwd=folder)
    assert upgraded["status"] == "ok", upgraded
    assert upgraded["skills"] == [], upgraded
    assert isinstance(upgraded["unchanged"], list), upgraded
    assert len(upgraded["unchanged"]) == 4, upgraded

with tempfile.TemporaryDirectory() as folder:
    # The templates init lays down come with the method inside the wheel.
    laid = keellay("init", cwd=folder)
    assert laid["status"] == "ok", laid
    assert (Path(folder) / "docs" / "constitution.md").is_file(), laid

print(f"smoke test passed: keellay {info['version']}, method at {info['method_dir']}")
