---
capability: paths
prefix: paths
---

# Paths

The `keellay paths` command: where a project's root is, which level it runs at and where each artifact section
lives, from the defaults in `method/layout.md` and the project's `.keellay/config.toml`. Checks and other commands
find sections only through it. The sections are `constitution` (a file), `product`, `specs`, `changes`, `adr` and
`lessons`; the role settings under `[roles]` are reported with them.

## Requirements

### REQ-paths-001: Project root

The CLI shall take as the project root the top-level folder of the git repository it runs in, or the current folder
when it runs outside a git repository.

#### Scenario: run from a subfolder

- GIVEN a git repository with the folder `docs/adr`
- WHEN `keellay paths` runs in `docs/adr`
- THEN `root` is the repository's top-level folder

### REQ-paths-002: Defaults without a config

When `keellay paths` runs in a project without `.keellay/config.toml`, the CLI shall report status `ok`, the root,
the level `standard` and every section at its default path from `method/layout.md` with whether it exists, and exit
with code 0.

#### Scenario: default layout

- GIVEN a project with `docs/adr/` and no `.keellay/config.toml`
- WHEN `keellay paths` runs
- THEN the output has `"level": "standard"`
- AND `sections.adr` is `{"path": "docs/adr", "exists": true}`
- AND `sections.lessons` is `{"path": "docs/lessons", "exists": false}`

### REQ-paths-003: Config overrides

Where `.keellay/config.toml` sets `level` or maps a section in its `[sections]` table, the CLI shall report that level
and that path, relative to the root, in place of the default; a section mapped to `false` is reported as
`{"path": null, "exists": false}`.

#### Scenario: specs in another repository, no lessons

- GIVEN `.keellay/config.toml` with `level = "light"`, `specs = "../other/docs/specs"` and `lessons = false` under
  `[sections]`
- WHEN `keellay paths` runs
- THEN the output has `"level": "light"`
- AND `sections.specs.path` is `../other/docs/specs`
- AND `sections.lessons` is `{"path": null, "exists": false}`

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

### REQ-paths-005: Role settings

When `keellay paths` runs, the CLI shall also report `roles` with `skills` (the path under `[roles]`, relative to the
root, or null when it is not set), `prefix` and `project`, each from `[roles]` in `.keellay/config.toml` or from its
default (REQ-roles-006).

#### Scenario: roles without a config

- GIVEN a project root folder `shop` without `.keellay/config.toml`
- WHEN `keellay paths` runs
- THEN `roles` is `{"skills": null, "prefix": "shop", "project": "shop"}`
