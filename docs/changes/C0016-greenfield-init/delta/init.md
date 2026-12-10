---
capability: init
prefix: init
---

# Delta: init

## Purpose

The `keellay init` command for a new project: it lays down the layout of `method/layout.md` for the chosen level, the
constitution and the line of `AGENTS.md` that points to it, the skeletons of the four core roles, a git hook that runs
`keellay check` and, from level standard, a CI workflow that runs the same checks. It asks nothing up front. A project
that already has any of these files is brownfield, which `init` does not lay down yet (REQ-cli-005).

## ADDED

### REQ-init-001: The layout for the level

When `keellay init` runs in a project that has none of the files it would write, the CLI shall write
`.keellay/config.toml` with the level, the sections of `method/layout.md` with their indexes, the constitution, the
`AGENTS.md` line, the core role skeletons, the git hook and, at levels standard and strict, the CI workflow; report
status `ok` with the files written; and exit with code 0. At level light it shall leave out the `specs` section and
the CI workflow.

Verified by: `tests/test_init.py::test_init_lays_down_the_layout_for_standard`,
`tests/test_init.py::test_init_at_level_light_leaves_out_the_specs`

#### Scenario: an empty repository

- GIVEN an empty git repository
- WHEN `keellay init` runs
- THEN `.keellay/config.toml` has `level = "standard"`
- AND `docs/constitution.md`, `AGENTS.md` and the indexes of `docs/product`, `docs/specs`, `docs/changes`,
  `docs/adr` and `docs/lessons` exist
- AND `.github/workflows/keellay.yml` exists
- AND the output has `"status": "ok"` and lists every file written
- AND the exit code is 0

#### Scenario: level light

- GIVEN an empty git repository
- WHEN `keellay init --level light` runs
- THEN `.keellay/config.toml` has `level = "light"`
- AND neither `docs/specs` nor `.github/workflows/keellay.yml` exists

### REQ-init-002: The laid-down project passes the check but for its roles

When `keellay check` runs right after `keellay init`, the CLI shall report no finding other than the `roles` findings
for the fill markers of the role skeletons.

Verified by: `tests/test_init.py::test_check_after_init_finds_only_the_fill_markers_of_the_roles`

#### Scenario: check after init

- GIVEN `keellay init` has run in an empty git repository, at any level
- WHEN `keellay check` runs
- THEN every finding is from the `roles` check and names a fill marker

### REQ-init-003: Constitution and the AGENTS.md line

The CLI shall write the constitution with the four sections of `method/formats/constitution.md`, the three rules every
role follows under Rules and the name of the project root folder as the project's name, and shall add the line of
that format that links to the constitution and names the CLI to `AGENTS.md`, creating `AGENTS.md` when there is none
and keeping its other text when there is one.

Verified by: `tests/test_init.py::test_constitution_has_its_sections_the_three_rules_and_the_project_name`,
`tests/test_init.py::test_agents_md_already_there_keeps_its_own_text`,
`tests/test_init.py::test_empty_agents_md_gets_the_line`,
`tests/test_init.py::test_agents_md_that_already_has_the_line_gets_it_once`,
`tests/test_init.py::test_agents_md_not_utf8_stops_init_before_anything_is_written`

#### Scenario: AGENTS.md already there

- GIVEN an empty git repository with an `AGENTS.md` that holds one line of its own
- WHEN `keellay init` runs
- THEN `AGENTS.md` holds its own line and the line that links to `docs/constitution.md`
- AND the output has `"status": "ok"`

### REQ-init-004: Core role skeletons

The CLI shall write the skeletons of the four core roles as `keellay roles scaffold` writes them (REQ-roles-001 to
REQ-roles-008), into the folder given by `--skills <path>`, or `.agents/skills` when none is given, and record that
folder as `skills` under `[roles]`.

Verified by: `tests/test_init.py::test_skills_go_to_the_folder_given`,
`tests/test_init.py::test_skills_go_to_agents_skills_by_default`,
`tests/test_init.py::test_a_skills_path_outside_the_project_stops_init_before_anything_is_written`

#### Scenario: skills folder given

- GIVEN an empty git repository
- WHEN `keellay init --skills .claude/skills` runs
- THEN the four core role skills are under `.claude/skills`
- AND `.keellay/config.toml` has `skills = ".claude/skills"` under `[roles]`

### REQ-init-005: Git hook after the constitution

The CLI shall write a `pre-commit` hook in the repository's hooks folder that runs `keellay check --staged` and stops
the commit when it fails, and shall write it after the constitution and the `AGENTS.md` line.

#### Scenario: a commit with the role skeletons not filled

- GIVEN `keellay init` has run in an empty git repository
- WHEN every file it wrote is committed
- THEN the commit is stopped and the hook prints the `roles` findings

### REQ-init-006: No git repository

If `keellay init` runs outside a git repository, then the CLI shall write everything but the hook, report status `ok`
with a warning that no hook was installed, and exit with code 0.

#### Scenario: a folder without git

- GIVEN an empty folder that is not a git repository
- WHEN `keellay init` runs
- THEN the constitution and `.keellay/config.toml` exist
- AND the output has `"status": "ok"` and a warning that names the hook
- AND the exit code is 0

### REQ-init-007: CI workflow pinned to the version

Where the level is standard or strict, the CLI shall write `.github/workflows/keellay.yml`, which on every pull request
installs Keellay from `git+https://github.com/sanmaal1985/Keellay` at the tag `v<version>` of the CLI that wrote it
and runs `keellay check` with `--base` set to the pull request's base and `--branch` to its head.

#### Scenario: workflow pinned

- GIVEN the CLI's version is `0.1.0`
- WHEN `keellay init` runs in an empty git repository
- THEN `.github/workflows/keellay.yml` installs Keellay at `@v0.1.0`
- AND runs `keellay check --base` and `--branch` on pull requests

### REQ-init-008: The next step named

When `keellay init` reports status `ok`, the CLI shall name the next step in its output: fill the role skills by the
role generation procedure of the method before the first commit.

Verified by: `tests/test_init.py::test_init_names_the_next_step`

#### Scenario: next step

- WHEN `keellay init` runs in an empty git repository
- THEN the output has a `next` field that names the role generation procedure and the skills folder
