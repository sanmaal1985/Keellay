---
capability: paths
---

# Delta: paths

## ADDED

### REQ-paths-005: Role settings

When `keellay paths` runs, the CLI shall also report `roles` with `skills` (the path under `[roles]`, relative to the
root, or null when it is not set), `prefix` and `project`, each from `[roles]` in `.keellay/config.toml` or from its
default (REQ-roles-006).

#### Scenario: roles without a config

- GIVEN a project root folder `shop` without `.keellay/config.toml`
- WHEN `keellay paths` runs
- THEN `roles` is `{"skills": null, "prefix": "shop", "project": "shop"}`

## MODIFIED

### REQ-paths-004: Invalid config

If `.keellay/config.toml` cannot be parsed, names an unknown level or section, gives a section a value that is
neither a path nor `false`, or has under `[roles]` an unknown key or a `skills`, `prefix` or `project` that is not a
string, then the CLI shall report status `error` with a message that names the problem, and exit with code 2.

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
