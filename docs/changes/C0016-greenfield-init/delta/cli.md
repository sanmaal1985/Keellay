---
capability: cli
---

# Delta: cli

## MODIFIED

### REQ-cli-005: Commands not built yet

If `keellay init` runs in a project that already has any of the files it would write, other than `AGENTS.md`, then the
CLI shall write nothing, report status `not_implemented` with a message that names those files and says that `init`
for an existing project is not built yet, and exit with code 3.

Verified by: `tests/test_init.py::test_an_existing_project_reports_not_implemented_and_nothing_is_written`

#### Scenario: an existing project

- GIVEN a project with `docs/adr/`
- WHEN `keellay init` runs
- THEN the output is `{"command": "init", "status": "not_implemented", "message": ...}` and the message names
  `docs/adr`
- AND no file is written, and the exit code is 3
