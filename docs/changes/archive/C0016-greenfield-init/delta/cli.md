---
capability: cli
---

# Delta: cli

## MODIFIED

### REQ-cli-005: Commands not built yet

If `keellay init` finds a strong sign that work in the project has already begun (REQ-init-009), then the CLI shall
write nothing, report status `not_implemented` with the signs found and a message that `init` for an existing project
is not built yet and that the owner may instead remove what was found and run `init` again, and exit with code 3.

Verified by: `tests/test_init.py::test_each_strong_sign_rates_the_project_low`

#### Scenario: an existing project

- GIVEN a project with `docs/adr/`
- WHEN `keellay init` runs
- THEN the output has `"command": "init"`, `"status": "not_implemented"` and `"confidence": "low"`, and `found` names
  `docs/adr`
- AND no file is written, and the exit code is 3

### REQ-cli-006: The top-level help says what every command shares

When invoked with `--help` and no command, the CLI shall print, besides the list of commands, that every command
prints one JSON object on one line with the fields `command` and `status`; what each exit code means: 0 done, 1 done
with findings that fail the command, 2 the command could not run (an error in the config, the project or the
arguments; a wrong argument prints the usage to standard error and no JSON), 3 what was asked is not built yet, 4
nothing was done because the owner must confirm first; and that `keellay <command> --help` describes one command.

Verified by: `tests/test_cli.py::test_top_level_help_says_what_commands_share`

#### Scenario: top-level help

- WHEN `keellay --help` runs
- THEN the output names the JSON object with `command` and `status`
- AND it names the exit codes 0, 1, 2, 3 and 4 with their meaning
- AND it names `keellay <command> --help`
- AND the exit code is 0
