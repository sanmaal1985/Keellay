---
capability: cli
---

# Delta: cli

## ADDED

### REQ-cli-006: The top-level help says what every command shares

When invoked with `--help` and no command, the CLI shall print, besides the list of commands, that every command
prints one JSON object on one line with the fields `command` and `status`; what each exit code means: 0 done, 1 done
with findings that fail the command, 2 the command could not run (an error in the config, the project or the
arguments; a wrong argument prints the usage to standard error and no JSON), 3 the command is not built yet; and that
`keellay <command> --help` describes one command.

Verified by: `tests/test_cli.py::test_top_level_help_says_what_commands_share`

#### Scenario: top-level help

- WHEN `keellay --help` runs
- THEN the output names the JSON object with `command` and `status`
- AND it names the exit codes 0, 1, 2 and 3 with their meaning
- AND it names `keellay <command> --help`
- AND the exit code is 0

### REQ-cli-007: Every command describes itself in its help

When invoked with `--help` after a command or a subcommand, the CLI shall print what the command does, the fields of
the JSON object it prints with their meaning, and the exit codes it can return. A command with subcommands describes
what they share and names them.

Verified by: `tests/test_cli.py::test_every_command_describes_itself`,
`tests/test_cli.py::test_help_problems_names_a_command_with_no_description`,
`tests/test_cli.py::test_help_problems_names_a_field_and_an_exit_code_the_help_leaves_out`

#### Scenario: every command

- WHEN `keellay <command> --help` runs for every command and subcommand the CLI has, those not built yet included
- THEN the output has a description of the command
- AND it names every field the command's JSON object can carry, at its top level
- AND it names every exit code the command can return
- AND the exit code is 0

#### Scenario: a command added without a description

- GIVEN a command or subcommand added to the CLI with no description in its help, or with a JSON field its help does
  not name
- WHEN the tests run
- THEN a test fails and names the command
