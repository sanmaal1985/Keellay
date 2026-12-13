---
capability: init
prefix: init
---

# Init

The `keellay init` command for a new project: it lays down the layout of `method/layout.md` for the chosen level, the
constitution and the line of `AGENTS.md` that points to it, the skeletons of the four core roles, a git hook that runs
`keellay check` and, from level standard, a CI workflow that runs the same checks. It asks nothing up front. Before it
writes, it looks for signs that work in the project has already begun, with agents or without, and rates how sure it
is that the project is new: it lays the method down when it is sure, asks for the owner's confirmation when it finds
only weak signs, and leaves a project with strong signs to brownfield, which the agent carries out with
`keellay inventory` and the brownfield procedure (REQ-cli-005). `init` never deletes or changes what it finds.

## Requirements

### REQ-init-001: The layout for the level

When `keellay init` runs in a project rated `high`, or `medium` with `--confirmed`, the CLI shall write
`.keellay/config.toml` with the level and the role settings `skills`, `prefix` and `project` (REQ-init-011), so the
skills keep their names when the folder is renamed, the sections of `method/layout.md` with their indexes, the
constitution, the `AGENTS.md` line, the core role skeletons, the git hook and, at levels standard and strict, the CI
workflow; report status `ok` with the files written; and exit with code 0. At level light it shall leave out the
`specs` section and the CI workflow.

Verified by: `tests/test_init.py::test_init_lays_down_the_layout_for_standard`,
`tests/test_init.py::test_init_at_level_light_leaves_out_the_specs`,
`tests/test_init.py::test_a_project_renamed_after_init_keeps_its_skill_names`,
`tests/test_init.py::test_a_project_name_outside_ascii_is_written_into_the_config_as_it_reads`,
`tests/test_init.py::test_a_project_name_outside_the_bmp_is_written_into_the_config_as_it_reads`,
`tests/test_init.py::test_a_write_that_fails_midway_is_reported_as_an_error`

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

### REQ-init-002: The laid-down project passes the check but for its fill markers

When `keellay check` runs right after `keellay init`, the CLI shall report no finding other than those for the fill
markers: the `roles` findings of the role skeletons, the `constitution` finding of its `Project` section and the
`prd` findings of its sections (REQ-init-012).

Verified by: `tests/test_init.py::test_check_after_init_finds_only_the_fill_markers`

#### Scenario: check after init

- GIVEN `keellay init` has run in an empty git repository, at any level
- WHEN `keellay check` runs
- THEN every finding is from the `roles`, `constitution` or `prd` check and names a fill marker

### REQ-init-003: Constitution and the AGENTS.md line

The CLI shall write the constitution with the four sections of `method/formats/constitution.md`, the three rules every
role follows under Rules and the project's name (REQ-init-011), as a quoted string in front matter, and shall write
to `AGENTS.md` the line of that format that links to the constitution and names the CLI, creating `AGENTS.md` when
there is none; an `AGENTS.md` with any text is a strong sign (REQ-init-009), so the only one `init` writes to is
empty.

Verified by: `tests/test_init.py::test_constitution_has_its_sections_the_three_rules_and_the_project_name`,
`tests/test_init.py::test_a_project_name_yaml_would_read_as_another_type_is_quoted`,
`tests/test_init.py::test_empty_agents_md_gets_the_line`,
`tests/test_init.py::test_agents_md_that_cannot_be_read_stops_init_before_anything_is_written`,
`tests/test_init.py::test_agents_md_that_is_a_folder_stops_init_before_anything_is_written`

#### Scenario: empty AGENTS.md

- GIVEN an empty git repository with an empty `AGENTS.md`
- WHEN `keellay init` runs
- THEN `AGENTS.md` holds the line that links to `docs/constitution.md`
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

Verified by: `tests/test_init_hook.py::test_init_writes_the_hook_after_the_constitution_and_agents_md`,
`tests/test_init_hook.py::test_init_writes_the_hook`,
`tests/test_init_hook.py::test_the_hook_goes_to_an_absolute_core_hooks_path_outside_the_project`,
`tests/test_init_hook.py::test_the_hook_stops_the_commit_when_keellay_is_not_on_the_path`,
`tests/test_init_hook.py::test_a_commit_with_the_role_skeletons_not_filled_is_stopped`,
`tests/test_init_hook.py::test_a_commit_with_the_role_skills_filled_goes_through`,
`tests/test_init_hook.py::test_the_hook_goes_where_core_hooks_path_points`,
`tests/test_init_hook.py::test_a_hook_already_there_is_a_strong_sign`

#### Scenario: a commit with the role skeletons not filled

- GIVEN `keellay init` has run in an empty git repository
- WHEN every file it wrote is committed
- THEN the commit is stopped and the hook prints the `roles` findings

### REQ-init-006: No git repository

If `keellay init` runs outside a git repository, then the CLI shall write everything but the hook, report status `ok`
with a warning that no hook was installed, and exit with code 0.

Verified by: `tests/test_init_hook.py::test_outside_git_everything_but_the_hook_is_written_with_a_warning`

#### Scenario: a folder without git

- GIVEN an empty folder that is not a git repository
- WHEN `keellay init` runs
- THEN the constitution and `.keellay/config.toml` exist
- AND the output has `"status": "ok"` and a warning that names the hook
- AND the exit code is 0

### REQ-init-007: CI workflow pinned to the version

Where the level is standard or strict, the CLI shall write `.github/workflows/keellay.yml`, which on every pull request
installs Keellay from `git+https://github.com/sanmaal1985/Keellay` at the tag `v<version>` of the CLI that wrote it
and runs `keellay check` with `--base` set to the pull request's base and `--branch` to its head; a workflow already
at that path is a strong sign (REQ-init-009); where the CLI's version is not a release version
(`<major>.<minor>.<patch>`), a warning says that the tag the workflow names may not exist.

Verified by: `tests/test_init_workflow.py::test_the_version_is_0_1_0`,
`tests/test_init_workflow.py::test_the_workflow_checks_every_pull_request_with_the_version_that_wrote_it`,
`tests/test_init_workflow.py::test_level_light_writes_no_workflow`,
`tests/test_init_workflow.py::test_a_version_with_no_release_tag_is_named_in_a_warning`,
`tests/test_init_workflow.py::test_a_workflow_already_there_is_a_strong_sign`

#### Scenario: workflow pinned

- GIVEN the CLI's version is `0.1.0`
- WHEN `keellay init` runs in an empty git repository
- THEN `.github/workflows/keellay.yml` installs Keellay at `@v0.1.0`
- AND runs `keellay check --base` and `--branch` on pull requests

### REQ-init-008: The next step named

When `keellay init` reports status `ok`, the CLI shall name the next steps in its output, before the first commit: fill
the constitution and the PRD where they carry fill markers, with the owner; fill the role skills by the role
generation procedure of the method; ask the owner about version control, as that procedure's last step says; then run
`keellay check` and commit.

Verified by: `tests/test_init.py::test_init_names_the_next_step`

#### Scenario: next step

- WHEN `keellay init` runs in an empty git repository
- THEN the output has a `next` field that names the constitution, the PRD, the role generation procedure, the skills
  folder and version control

### REQ-init-009: Signs of work already begun

Before it writes anything, the CLI shall look through the project's files, those git does not ignore in a git
repository and all but `.git`, `node_modules`, `.venv` and `venv` outside one, and rate its confidence that the
project is new: `low` when it finds a strong sign, `medium` when it finds only weak signs, `high` when it finds none.
Strong signs are: an `AGENTS.md` with any text; `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `.cursorrules`,
`.windsurfrules`, `.clinerules` or `.github/copilot-instructions.md`; a `.claude`, `.cursor`, `.windsurf`, `.agents` or
`.github/instructions` folder; a `.mdc` file; a folder named `adr` or `decisions` that holds Markdown; any path the
layout would write (`.keellay`, the constitution, a section); and a `pre-commit` hook already there. Weak signs are
any other Markdown file except `README.md`, `CHANGELOG.md`, `LICENSE.md` and `CONTRIBUTING.md` (names in any case).
A tracked file deleted from disk is not a sign; if git cannot list the files, or a folder or a file the CLI must
look into cannot be read, the CLI shall write nothing, report status `error` and exit with code 2.
The output of `init` at status `ok`, `needs_confirmation` and `existing_project` carries `confidence` and `found`, the
signs with their path, `strong` or `weak`, and what each one is.

Verified by: `tests/test_init.py::test_an_empty_project_is_rated_high`,
`tests/test_init.py::test_each_strong_sign_rates_the_project_low`,
`tests/test_init.py::test_other_markdown_rates_the_project_medium`,
`tests/test_init.py::test_code_and_readme_alone_keep_the_project_high`,
`tests/test_init.py::test_files_git_ignores_are_not_signs`,
`tests/test_init.py::test_an_empty_folder_of_the_layout_is_a_strong_sign`,
`tests/test_init.py::test_outside_git_other_projects_files_are_not_signs`,
`tests/test_init.py::test_outside_git_a_strong_sign_is_found`,
`tests/test_init.py::test_a_code_folder_named_decisions_is_no_sign`,
`tests/test_init.py::test_a_tracked_agents_md_deleted_from_disk_is_no_sign`,
`tests/test_init.py::test_git_that_cannot_list_the_files_stops_init_before_anything_is_written`,
`tests/test_init.py::test_outside_git_a_folder_that_cannot_be_listed_stops_init_before_anything_is_written`,
`tests/test_init.py::test_agents_md_the_disk_refuses_to_read_stops_init_before_anything_is_written`,
`tests/test_init_hook.py::test_a_hook_already_there_is_a_strong_sign`

#### Scenario: code from a generator

- GIVEN a git repository with `README.md`, `pubspec.yaml` and `lib/main.dart`
- WHEN `keellay init` runs
- THEN the output has `"confidence": "high"` and `"status": "ok"`

#### Scenario: another agent's setup

- GIVEN a git repository with `CLAUDE.md` and `.claude/skills/`
- WHEN `keellay init` runs
- THEN the output has `"confidence": "low"` and `found` names `CLAUDE.md` and `.claude` as strong signs

### REQ-init-010: Confirmation when only weak signs are found

When the confidence is `medium`, the CLI shall write nothing, report status `needs_confirmation` with the signs found
and a message that the owner decides whether to lay the method down next to them, and exit with code 4; when
`--confirmed` is given, it shall lay the method down as at `high`, leaving the files it found as they are. At `low`,
`--confirmed` changes nothing.

Verified by: `tests/test_init.py::test_weak_signs_ask_for_confirmation_and_nothing_is_written`,
`tests/test_init.py::test_confirmed_lays_down_next_to_weak_signs`,
`tests/test_init.py::test_confirmed_does_not_pass_a_strong_sign`

#### Scenario: notes in docs

- GIVEN a git repository with `docs/notes.md`
- WHEN `keellay init` runs
- THEN the output has `"status": "needs_confirmation"` and `found` names `docs/notes.md` as weak
- AND no file is written, and the exit code is 4

#### Scenario: confirmed

- GIVEN a git repository with `docs/notes.md`
- WHEN `keellay init --confirmed` runs
- THEN the output has `"status": "ok"` and `docs/notes.md` is unchanged

### REQ-init-011: The project's name and skill prefix given

When `keellay init` runs with `--project <name>`, the CLI shall use that name, instead of the project root folder's,
wherever it writes the project's name: `project` under `[roles]`, the descriptions of the role skeletons, and the
front matter and title of the constitution and the PRD. When it runs with `--prefix <prefix>`, the CLI shall use that
prefix for the role skills and record it as `prefix` under `[roles]`; without it, the prefix is taken from the
project's name, given or not, as lowercase words joined by hyphens, and from the root folder's name when the
project's name gives none. If the prefix given is one the scaffold refuses, or the name given is empty, only
spaces, or holds a line break or another control character, then the CLI shall write nothing, report status `error`
with a message that names the option, and exit with code 2. Both options are optional.

Verified by: `tests/test_init.py::test_the_project_name_given_is_written_everywhere`,
`tests/test_init.py::test_the_prefix_given_names_the_skills`,
`tests/test_init.py::test_a_project_name_with_no_latin_letters_takes_the_prefix_from_the_folder`,
`tests/test_init.py::test_a_prefix_the_scaffold_refuses_stops_init_before_anything_is_written`,
`tests/test_init.py::test_a_project_name_blank_or_not_one_line_stops_init_before_anything_is_written`

#### Scenario: a name that is not the folder's

- GIVEN an empty git repository in a folder `magazin`
- WHEN `keellay init --project "Магазин"` runs
- THEN `.keellay/config.toml` has `project = "Магазин"` and `prefix = "magazin"` under `[roles]`
- AND the constitution and the PRD are titled with `Магазин`
- AND the skill `magazin-architect` has the description that starts `Магазин project role: `

#### Scenario: prefix given

- GIVEN an empty git repository in a folder `my-game`
- WHEN `keellay init --project "Night Shop" --prefix shop` runs
- THEN the role skills are named `shop-architect`, `shop-developer`, `shop-manager` and `shop-product-owner`

#### Scenario: prefix refused

- GIVEN an empty git repository
- WHEN `keellay init --prefix "Not A Prefix"` runs
- THEN no file is written
- AND the output has `"status": "error"` and a message that names `--prefix`, and the exit code is 2

### REQ-init-012: Constitution and PRD marked for filling

The CLI shall write a fill marker, as the role skeletons carry one (`<!-- keellay:fill <section>`, what the section
holds and what to ask the owner, then `-->`), in the constitution's `Project` section and in the PRD's `Purpose`,
`Users`, `Non-goals` and `Areas` sections, in place of the template's placeholder text.

Verified by: `tests/test_init.py::test_the_constitution_and_the_prd_carry_fill_markers`

#### Scenario: markers written

- GIVEN an empty git repository
- WHEN `keellay init` runs
- THEN the constitution's `Project` section holds a fill marker
- AND the PRD's `Purpose`, `Users`, `Non-goals` and `Areas` sections each hold one
