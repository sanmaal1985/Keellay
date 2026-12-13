---
capability: cli
---

# Delta: cli

## MODIFIED

### REQ-cli-005: `init` in a project where work has begun

If `keellay init` finds a strong sign that work in the project has already begun (REQ-init-009), then the CLI shall
write nothing, report status `existing_project` with the signs found, a message that `init` lays the method down only
in a new project and that the owner may instead remove what was found and run `init` again, and `next`, which names
`keellay inventory` and the brownfield procedure, and exit with code 3.

Verified by: `tests/test_init.py::test_each_strong_sign_rates_the_project_low`,
`tests/test_init.py::test_an_existing_project_is_pointed_to_the_inventory`

#### Scenario: an existing project

- GIVEN a project with `docs/adr/`
- WHEN `keellay init` runs
- THEN the output has `"command": "init"`, `"status": "existing_project"` and `"confidence": "low"`, and `found`
  names `docs/adr`
- AND `next` names `keellay inventory` and `method/procedures/brownfield.md`
- AND no file is written, and the exit code is 3
