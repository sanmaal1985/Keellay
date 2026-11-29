---
capability: paths
---

# Delta: paths

## MODIFIED

### REQ-paths-004: Invalid config

If `.keellay/config.toml` cannot be parsed, names an unknown level or section, gives a section a value that is
neither a path nor `false`, or has under `[roles]` an unknown key, a `skills`, `prefix` or `project` that is not a
string, or a `skills` that is absolute, is the project root or leaves it, then the CLI shall report status `error`
with a message that names the problem, and exit with code 2.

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
