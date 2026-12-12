---
capability: init
---

# Delta: init

## ADDED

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

## MODIFIED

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
