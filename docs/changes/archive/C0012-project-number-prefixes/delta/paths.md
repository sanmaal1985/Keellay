---
capability: paths
---

# Delta: paths

## ADDED

### REQ-paths-006: Number settings

When `keellay paths` runs, the CLI shall also report `numbers` with `prefixes`, the prefix of each numbered kind
(`change`, `idea`, `adr`, `lesson`), and `separator`, the text between a prefix and its digits, each from `[numbers]`
in `.keellay/config.toml` or from its default: `C`, `I`, `A`, `L` and an empty separator. A kind the table leaves
out keeps its default.

#### Scenario: numbers without a config

- GIVEN a project without `.keellay/config.toml`
- WHEN `keellay paths` runs
- THEN `numbers` is `{"prefixes": {"change": "C", "idea": "I", "adr": "A", "lesson": "L"}, "separator": ""}`

#### Scenario: the project's own prefixes

- GIVEN `.keellay/config.toml` with `idea = "Idea"`, `adr = "ADR"` and `separator = "-"` under `[numbers]`
- WHEN `keellay paths` runs
- THEN `numbers` is `{"prefixes": {"change": "C", "idea": "Idea", "adr": "ADR", "lesson": "L"}, "separator": "-"}`

## MODIFIED

### REQ-paths-004: Invalid config

If `.keellay/config.toml` cannot be parsed, names an unknown level or section, gives a section a value that is
neither a path nor `false`, has under `[roles]` an unknown key, a `skills`, `prefix` or `project` that is not a
string, or a `skills` that is absolute, is the project root or leaves it, or has under `[numbers]` an unknown key, a
prefix that is not one or more letters, two kinds with the same prefix, or a `separator` that is not a string or
holds a letter, a digit, whitespace, a control character, `..`, `@{` or a character that a file name on Windows or a
git branch name cannot hold (`/ \ : * ? " < > | ~ ^ [`), then the CLI shall report status `error` with a message that
names the problem, and exit with code 2.

#### Scenario: unknown level

- GIVEN `.keellay/config.toml` with `level = "medium"`
- WHEN `keellay paths` runs
- THEN the output has `"status": "error"` and a message that names `medium`
- AND the exit code is 2

#### Scenario: unknown roles key

- GIVEN `.keellay/config.toml` with `dir = "skills"` under `[roles]`
- WHEN `keellay paths` runs
- THEN the output has `"status": "error"` and a message that names `dir`
- AND the exit code is 2

#### Scenario: skills outside the project

- GIVEN `.keellay/config.toml` with `skills = "../shared/skills"` under `[roles]`
- WHEN `keellay paths` runs, and again when `keellay check` runs
- THEN each output has `"status": "error"` and a message that names `../shared/skills`
- AND the exit code is 2

#### Scenario: two kinds with one prefix

- GIVEN `.keellay/config.toml` with `change = "X"` and `idea = "X"` under `[numbers]`
- WHEN `keellay paths` runs, and again when `keellay check` runs
- THEN each output has `"status": "error"` and a message that names `X`
- AND the exit code is 2

#### Scenario: prefix that is not letters

- GIVEN `.keellay/config.toml` with `adr = "A1"` under `[numbers]`
- WHEN `keellay paths` runs
- THEN the output has `"status": "error"` and a message that names `A1`
- AND the exit code is 2
