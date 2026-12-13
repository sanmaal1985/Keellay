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
- AND `next` names `keellay inventory` and `procedures/brownfield.md` of the method
- AND no file is written, and the exit code is 3

### REQ-cli-006: The top-level help says what every command shares

When invoked with `--help` and no command, the CLI shall print, besides the list of commands, that every command
prints one JSON object on one line with the fields `command` and `status`; what each exit code means: 0 done, 1 done
with findings that fail the command, 2 the command could not run (an error in the config, the project or the
arguments; a wrong argument prints the usage to standard error and no JSON), 3 nothing was done because work in
the project has already begun and the agent moves it onto the method by the brownfield procedure instead, 4
nothing was done because the owner must confirm first; and that `keellay <command> --help` describes one command.

Verified by: `tests/test_cli.py::test_top_level_help_says_what_commands_share`

#### Scenario: top-level help

- WHEN `keellay --help` runs
- THEN the output names the JSON object with `command` and `status`
- AND it names the exit codes 0, 1, 2, 3 and 4 with their meaning
- AND it names `keellay <command> --help`
- AND the exit code is 0
