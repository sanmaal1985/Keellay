---
capability: inventory
prefix: inventory
---

# Delta: inventory

## Purpose

The `keellay inventory` command for a project where work has already begun: it lists what the project holds that a
process lives in, by kind, and what the method expects at the project's level, each part present or missing. It gives
the agent the verdict and the target; how to move the project from one to the other is the agent's work by the
brownfield procedure, with the owner's yes before anything is written. `inventory` writes nothing and never reads the
project's code.

## ADDED

### REQ-inventory-001: What the project holds, by kind

When `keellay inventory` runs, the CLI shall look through the project's files, those git does not ignore in a git
repository and all but `.git`, `node_modules`, `.venv` and `venv` outside one, plus, in a git repository, the hooks
in the folder git runs them from (`.git/hooks`, a worktree's, or the one `core.hooksPath` names) that are not samples,
and report status `ok` with `found`, one item for each file or folder below, each with its `path`, its `kind` and
`what` it is, sorted by kind in the order below and then by path:

- `agent`, an agent's instructions or settings: an `AGENTS.md` with any text; `CLAUDE.md`, `CLAUDE.local.md`,
  `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules` or `.github/copilot-instructions.md`; a `.mdc` file;
  a `.cursor`, `.windsurf` or `.github/instructions` folder; a `.claude` folder, for what it holds outside the
  folders of kind `skills`.
- `skills`, an agent's skills, commands or subagents: a `.claude/skills`, `.claude/commands`, `.claude/agents` or
  `.agents/skills` folder.
- `decisions`: a folder named `adr` or `decisions` that holds Markdown.
- `sdd`, another spec-driven tool's files: a `.specify` (Spec Kit), `openspec` (OpenSpec), `.kiro` (Kiro),
  `.bmad-core`, `_bmad` or `_bmad-output` (BMAD) or `agent-os` (Agent OS) folder at the root.
- `hooks`: a git hook in that folder that is not a `.sample`, at the path git gives; a `.pre-commit-config.yaml`,
  `lefthook.yml` or `lefthook.yaml` file; a `.husky` folder.
- `ci`: a `.github/workflows` or `.circleci` folder; a `.gitlab-ci.yml`, `azure-pipelines.yml`,
  `bitbucket-pipelines.yml` or `Jenkinsfile` file.
- `keellay`: a path the method's layout writes, at the paths `.keellay/config.toml` gives or by default.
- `markdown`: any other Markdown file, `README.md` included.

A folder is one item, and a file inside a folder already listed is not listed again: a folder of kind `agent`,
`skills` or `sdd` holds all that is in it, an `adr` folder inside included. Any other file two kinds name is given the
first of them in the order above, so a project's own `docs/adr` is `decisions` though the layout would use it. Names,
and the paths of the layout, are matched in any case. Code, and any file that is not Markdown and is not named
above, is not listed; nor is an `AGENTS.md` git lists but the disk no longer has. The CLI shall exit with code 0.

Verified by: `tests/test_inventory.py::test_each_known_place_is_found_with_its_kind`,
`tests/test_inventory.py::test_names_are_matched_in_any_case`,
`tests/test_inventory.py::test_a_file_inside_a_listed_folder_is_not_listed_again`,
`tests/test_inventory.py::test_another_tool_s_folder_holds_its_own_decisions`,
`tests/test_inventory.py::test_the_layout_s_paths_are_matched_in_any_case`,
`tests/test_inventory.py::test_the_project_s_own_decisions_come_before_the_section_keellay_would_use`,
`tests/test_inventory.py::test_a_folder_s_kind_does_not_depend_on_the_order_of_its_files`,
`tests/test_inventory.py::test_a_section_mapped_in_the_config_is_a_keellay_path`,
`tests/test_inventory.py::test_code_is_not_listed`,
`tests/test_inventory.py::test_files_git_ignores_are_not_listed`,
`tests/test_inventory.py::test_outside_git_other_projects_files_are_not_listed`,
`tests/test_inventory.py::test_an_empty_agents_md_is_not_listed`,
`tests/test_inventory.py::test_a_tracked_agents_md_deleted_from_disk_is_not_listed`,
`tests/test_inventory.py::test_a_hook_sample_is_not_listed`,
`tests/test_inventory.py::test_hooks_are_found_where_git_runs_them`,
`tests/test_inventory.py::test_a_hooks_folder_that_is_not_there_lists_no_hook`,
`tests/test_inventory.py::test_a_project_with_an_agent_s_setup_and_its_own_decisions`,
`tests/test_inventory.py::test_an_empty_project_lists_nothing`

#### Scenario: a project with an agent's setup and its own decisions

- GIVEN a git repository with `CLAUDE.md`, `.claude/skills/review/SKILL.md`, `docs/adr/0001-database.md`,
  `.github/workflows/build.yml`, `docs/notes.md` and `lib/main.dart`
- WHEN `keellay inventory` runs
- THEN `found` lists `CLAUDE.md` as `agent`, `.claude/skills` as `skills`, `docs/adr` as `decisions`,
  `.github/workflows` as `ci` and `docs/notes.md` as `markdown`, in that order
- AND `found` does not list `lib/main.dart` or `.claude/skills/review/SKILL.md`
- AND the exit code is 0

#### Scenario: an empty project

- GIVEN an empty git repository
- WHEN `keellay inventory` runs
- THEN the output has `"status": "ok"` and an empty `found`

### REQ-inventory-002: What the method expects at the level

The CLI shall report `level`, the one given with `--level`, else the one in `.keellay/config.toml`, else `light`, and
`target`, one item for each part the method's layout has at that level, each with its `part`, its `path` resolved as
`keellay paths` resolves it (`null` when no path is set), whether it is `present` and `what` it is; and `missing`, the
parts that are not present, in the order of `target`. The parts, at every level unless named otherwise:

- `config`: `.keellay/config.toml`.
- `constitution`: the constitution file.
- `agents-line`: an `AGENTS.md` with a link to the constitution file.
- `prd` and `ideas-index`: `prd.md` and `README.md` of the product section.
- `specs-index`, at levels standard and strict: `README.md` of the specs section.
- `changes-index`, `adr-index` and `lessons-index`: `README.md` of those sections.
- `roles`: the four core role skills, `SKILL.md` in the folders the role settings name, present when all four are
  there; its path is the skills folder, `null` when `[roles]` sets none.
- `hook`: present when the git `pre-commit` hook git runs, `.pre-commit-config.yaml`, `lefthook.yml`, `lefthook.yaml`
  or `.husky/pre-commit` holds the text `keellay check`; its path is the first that does, or else the path git gives
  for the `pre-commit` hook, `null` outside a git repository.
- `ci`, at levels standard and strict: present when a file in `.github/workflows` or `.gitlab-ci.yml` holds the text
  `keellay check`; its path is the first that does, or `null`.

A section mapped in `.keellay/config.toml` to a folder the project already has counts at that path, so mapping a
section in place makes its part present.

Verified by: `tests/test_inventory.py::test_an_empty_project_misses_every_part_of_level_light`,
`tests/test_inventory.py::test_level_standard_adds_the_specs_index_and_ci`,
`tests/test_inventory.py::test_the_level_comes_from_the_option_then_the_config_then_light`,
`tests/test_inventory.py::test_a_section_mapped_in_place_is_present`,
`tests/test_inventory.py::test_agents_md_without_the_link_misses_the_agents_line`,
`tests/test_inventory.py::test_roles_are_present_only_when_all_four_skills_are_there`,
`tests/test_inventory.py::test_a_hook_that_runs_the_check_is_present`,
`tests/test_inventory.py::test_a_hook_that_does_not_run_the_check_is_missing`,
`tests/test_inventory.py::test_an_existing_project_before_the_move`,
`tests/test_inventory.py::test_a_section_switched_off_has_no_path`,
`tests/test_inventory.py::test_roles_without_a_skills_folder_have_no_path`,
`tests/test_inventory.py::test_outside_git_the_hook_has_no_path`,
`tests/test_inventory.py::test_a_workflow_that_runs_the_check_is_present`,
`tests/test_inventory.py::test_a_workflow_without_the_check_leaves_ci_missing`,
`tests/test_inventory.py::test_a_section_in_a_neighbouring_repository_counts_there`,
`tests/test_inventory.py::test_a_project_laid_down_by_init_misses_nothing`

#### Scenario: an existing project before the move

- GIVEN a git repository with `CLAUDE.md` and `docs/adr/0001-database.md`, and no `.keellay/config.toml`
- WHEN `keellay inventory` runs
- THEN the output has `"level": "light"`
- AND `missing` is `config`, `constitution`, `agents-line`, `prd`, `ideas-index`, `changes-index`, `adr-index`,
  `lessons-index`, `roles` and `hook`

#### Scenario: decisions mapped in place

- GIVEN that project with `.keellay/config.toml` mapping the `adr` section to `docs/adr`, and `docs/adr/README.md`
- WHEN `keellay inventory` runs
- THEN `target` has `adr-index` with path `docs/adr/README.md` and `"present": true`
- AND `missing` does not name `config` or `adr-index`

#### Scenario: a project laid down by init

- GIVEN a git repository where `keellay init` has run at level standard
- WHEN `keellay inventory` runs
- THEN `missing` is empty

### REQ-inventory-003: Nothing written

The CLI shall write, create and change no file in the project when `keellay inventory` runs, whatever it finds, in a
git repository or outside one.

Verified by: `tests/test_inventory.py::test_inventory_writes_nothing`,
`tests/test_inventory.py::test_outside_git_inventory_lists_and_writes_nothing`

#### Scenario: an existing project is left as it was

- GIVEN a git repository with `CLAUDE.md`, `.claude/settings.json` and `docs/adr/`
- WHEN `keellay inventory` runs
- THEN every file in the project is unchanged and no file is added

### REQ-inventory-004: What cannot be read

If git cannot list the files, a folder the CLI must look into cannot be listed, a file it must read cannot be read
or is not UTF-8, `.keellay/config.toml` is invalid, or `--level` names no level, then the CLI shall report status
`error` with a message that names the path or the value and exit with code 2.

Verified by: `tests/test_inventory.py::test_git_that_cannot_list_the_files_is_an_error`,
`tests/test_inventory.py::test_git_that_cannot_tell_where_the_hooks_are_is_an_error`,
`tests/test_inventory.py::test_outside_git_a_folder_that_cannot_be_listed_is_an_error`,
`tests/test_inventory.py::test_a_hooks_folder_that_cannot_be_listed_is_an_error`,
`tests/test_inventory.py::test_an_agents_md_that_is_not_utf8_is_an_error`,
`tests/test_inventory.py::test_an_agents_md_the_disk_refuses_to_read_is_an_error`,
`tests/test_inventory.py::test_a_hook_that_cannot_be_read_is_an_error`,
`tests/test_inventory.py::test_a_workflows_folder_that_cannot_be_listed_is_an_error`,
`tests/test_inventory.py::test_an_invalid_config_is_an_error`,
`tests/test_inventory.py::test_an_unknown_level_is_an_error`

#### Scenario: an unknown level

- WHEN `keellay inventory --level heavy` runs
- THEN the output has `"status": "error"` and its message names `heavy`
- AND the exit code is 2
