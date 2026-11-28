"""The `commits` check: the commits of the work after the base.

On a `fix/` branch one commit's body carries the lines Current, Expected and Unchanged: what the defect does, what the
fix makes it do, and what must stay as it is, which the fix's regression tests keep.
"""

import re

from keellay.checks import Finding
from keellay.checks.branch import branch_type
from keellay.checks.work import Work

CHECK = "commits"
FIX_LINES = ("Current", "Expected", "Unchanged")
_FIX_LINE = re.compile(rf"^({'|'.join(FIX_LINES)}):[ \t]*\S", re.MULTILINE)


def fix_lines_in(text: str) -> set[str]:
    """The fix lines the text has, each at the start of a line and followed by text."""
    return {match.group(1) for match in _FIX_LINE.finditer(text)}


def check(work: Work) -> list[Finding]:
    # A branch with no commit after the base has nothing to check yet.
    if not work.commits or branch_type(work.branch) != "fix":
        return []
    found = [fix_lines_in(commit.body) for commit in work.commits]
    if any(len(lines) == len(FIX_LINES) for lines in found):
        return []
    closest = max(found, key=len, default=set())
    missing = ", ".join(line for line in FIX_LINES if line not in closest)
    return [
        Finding(
            CHECK,
            "error",
            ".",
            None,
            f"no commit after `{work.base}` on fix branch `{work.branch}` has the lines Current, Expected and "
            f"Unchanged in its body; missing: {missing}; write each on its own line of one commit's body, as "
            "`Current: <text>` (see the bugfix format)",
        )
    ]
