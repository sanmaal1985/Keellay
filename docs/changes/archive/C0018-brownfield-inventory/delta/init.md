---
capability: init
---

# Delta: init

## MODIFIED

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
