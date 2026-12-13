---
capability: cli
prefix: cli
---

# CLI

The `keellay` command: how it reports its version, the shape of its output, what its help says, the `info` command
and what `init` answers in a project where work has already begun. What each command does is specified with it.

## Requirements

### REQ-cli-001: Version

When invoked with `--version`, the CLI shall print `keellay <version>` and exit with code 0.

Verified by: `tests/test_cli.py::test_version`

#### Scenario: version flag

- WHEN `keellay --version` runs
- THEN the output is `keellay ` followed by the installed package version
- AND the exit code is 0

### REQ-cli-002: One JSON object per command

The CLI shall print the result of every command as one JSON object on one line of standard output, with the fields
`command` and `status`, in ASCII, with every other character written as a `\u` escape.

Verified by: `tests/test_cli.py::test_info_finds_the_method`,
`tests/test_init.py::test_init_lays_down_the_layout_for_standard`,
`tests/test_cli.py::test_output_is_ascii_with_escapes`

#### Scenario: any command

- WHEN any command runs
- THEN standard output is one line that parses as a JSON object
- AND the object has `command` set to the command's name and a `status`

#### Scenario: a character outside ASCII

- GIVEN a project whose root path contains `ё`
- WHEN `keellay paths` runs
- THEN standard output contains only ASCII characters, with `ё` written as `\u0451`
- AND the parsed `root` contains `ё`

### REQ-cli-003: Info

When invoked with `info`, the CLI shall report status `ok`, its version, the method directory and whether that
directory is the copy bundled in the installed package, and exit with code 0.

Verified by: `tests/test_cli.py::test_info_finds_the_method`

#### Scenario: info from a source checkout

- GIVEN Keellay runs from a source checkout or an editable install
- WHEN `keellay info` runs
- THEN `method_dir` is the repository's `method/` folder and `method_bundled` is false

### REQ-cli-004: Method bundled in the package

Where Keellay is installed from a wheel, the CLI shall read the method from the copy inside the installed package.

Verified by: `tests/check_wheel.py`

#### Scenario: installed wheel

- GIVEN the wheel is installed in an environment without the source tree
- WHEN `keellay info` runs
- THEN `method_bundled` is true and `method_dir` contains the method's `README.md`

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
