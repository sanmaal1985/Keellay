---
capability: roles
prefix: roles
---

# Delta: roles

## Purpose

The `keellay roles` commands: the skeleton of a project's role skills, rendered from the role contracts in
`method/contracts/`, which an agent then fills by the role generation procedure in `method/procedures/`. The CLI
writes only what can be derived from a contract and the project's settings; the project sections are left with fill
markers for the agent.

## ADDED

### REQ-roles-001: Scaffold the core roles

When `keellay roles scaffold` runs with a known skills path and no roles named, the CLI shall write one skill folder
`<skills>/<name>/` for each of the four core roles, where `<name>` is `<prefix>-<role>`, or `<role>` when the prefix is
empty; report status `ok` with the folders written; and exit with code 0.

#### Scenario: four core roles

- GIVEN a project with `prefix = "shop"` and `skills = ".agents/skills"` under `[roles]` in `.keellay/config.toml`
- WHEN `keellay roles scaffold` runs
- THEN the folders `.agents/skills/shop-product-owner`, `shop-architect`, `shop-developer` and `shop-manager` exist,
  each with a `SKILL.md`
- AND the output has `"status": "ok"` and lists the four folders
- AND the exit code is 0

#### Scenario: empty prefix

- GIVEN `prefix = ""` under `[roles]`
- WHEN `keellay roles scaffold` runs
- THEN the folders are named `product-owner`, `architect`, `developer` and `manager`

### REQ-roles-002: The skill from its contract

The CLI shall write each `SKILL.md` as the contract schema in `method/contracts/README.md` ("Skill from a contract")
describes: front matter with `name`, a quoted `description` that opens with `<project> project role: ` followed by
the contract's Purpose and `Use when: ` with its When active items, and `metadata` with `keellay-contract` and
`keellay-contract-version`; then the sections Owns, Hands off and Rules copied word for word from the contract; one
section per row of the contract's Project sections table, headed by the row's Section and holding only a fill marker;
and References, listing each copied file with when to read it. Every reference the contract lists, and every file
those references link to, shall be copied unchanged into the skill's `references/` folder.

#### Scenario: architect skill

- GIVEN `project = "Shop"` and `prefix = "shop"` under `[roles]`
- WHEN `keellay roles scaffold architect` runs
- THEN `shop-architect/SKILL.md` has `name: shop-architect` and a `description` that starts with
  `"Shop project role: `
- AND its Rules section is the Rules section of `method/contracts/architect.md`, word for word
- AND it has the sections System map, Checks and tests and Review focus, each holding one fill marker
- AND `shop-architect/references/change.md` is identical to `method/formats/change.md`

### REQ-roles-003: Fill markers

The CLI shall write the fill marker of a project section as one HTML comment on its own line,
`<!-- keellay:fill <section> -->`, followed by the row's Holds, Evidence and Ask the owner as list items inside the
same comment, so the marker says what to write, where to look and what to ask, and is not shown when the Markdown is
rendered.

#### Scenario: marker of a project section

- WHEN `keellay roles scaffold architect` runs
- THEN under the heading `## Checks and tests` the skill has a comment that starts with
  `<!-- keellay:fill Checks and tests`
- AND the comment holds the Holds, Evidence and Ask the owner text of that row of the contract

### REQ-roles-004: Roles and instances named

When `keellay roles scaffold` is given role names, the CLI shall write only those roles; a name that is a core role
renders that contract, and a name `<core role>-<qualifier>` renders an instance of that core role, named
`<prefix>-<core role>-<qualifier>`, with the core contract's fixed parts and its project sections, and with
`keellay-instance: <qualifier>` added under `metadata`.

#### Scenario: an instance

- GIVEN `prefix = "shop"` under `[roles]`
- WHEN `keellay roles scaffold developer-flutter` runs
- THEN only `shop-developer-flutter/SKILL.md` is written, with `keellay-contract: developer` and
  `keellay-instance: flutter` under `metadata`
- AND its Rules section is the Rules section of `method/contracts/developer.md`

### REQ-roles-005: Skills path

The CLI shall take the skills path from `--skills <path>` or else from `skills` under `[roles]` in
`.keellay/config.toml`, as a folder inside the project, relative to its root; when `--skills` is given, it shall also
record the path as `skills` under `[roles]`, keeping the rest of the file, its line endings and its byte order mark as
they were; if neither gives a path, then the CLI shall write nothing, report status `error` with a message that names
`--skills` and suggests `.agents/skills`, and exit with code 2.

#### Scenario: no path anywhere

- GIVEN a project without `skills` under `[roles]`
- WHEN `keellay roles scaffold` runs
- THEN the output has `"status": "error"` and a message that names `--skills` and `.agents/skills`
- AND no file is written, and the exit code is 2

#### Scenario: path given once

- GIVEN a `.keellay/config.toml` with a comment and `level = "light"`, and no `[roles]`
- WHEN `keellay roles scaffold --skills .claude/skills` runs
- THEN the skills are written under `.claude/skills`
- AND the config has `skills = ".claude/skills"` under `[roles]`, and its comment and `level` are unchanged

### REQ-roles-006: Prefix and project name

The CLI shall take the prefix from `prefix` under `[roles]`, which may be empty, and the project name used in
`description` from `project` under `[roles]`; each defaults to the name of the project root folder, the prefix in
lowercase words joined by hyphens.

#### Scenario: defaults from the folder name

- GIVEN a project root folder `My Shop` with no `prefix` or `project` under `[roles]`
- WHEN `keellay roles scaffold architect` runs
- THEN the folder is `my-shop-architect`
- AND its `description` starts with `"My Shop project role: `

### REQ-roles-007: No skill overwritten

If a skill folder the command would write already exists; a name given is neither a core role nor
`<core role>-<qualifier>`; the skills path leaves the project root, is absolute or is a file; the prefix is not
lowercase letters and digits joined by hyphens; or a skill's name would be longer than 64 characters or its
description longer than 1024, then the CLI shall write nothing, report status `error` with a message that names the
folder, the name, the path or the setting, and exit with code 2.

#### Scenario: skill already there

- GIVEN the folder `.agents/skills/shop-manager` exists
- WHEN `keellay roles scaffold` runs
- THEN the output has `"status": "error"` and a message that names `shop-manager`
- AND no other skill folder is written, and the exit code is 2

#### Scenario: unknown role

- WHEN `keellay roles scaffold tester` runs
- THEN the output has `"status": "error"` and a message that names `tester`
- AND the exit code is 2

#### Scenario: skills outside the project

- WHEN `keellay roles scaffold --skills ../shared/skills` runs
- THEN the output has `"status": "error"` and a message that names `../shared/skills`
- AND nothing is written, and the exit code is 2

### REQ-roles-008: Manifest

When the CLI writes skills, it shall record in `.keellay/manifest.json`, for each skill folder relative to the root,
its contract, the contract's version, its instance qualifier if any, and each copied reference with its source path in
the method and the SHA-256 hash of its content, keeping the entries of skills it did not write.

#### Scenario: manifest after scaffold

- WHEN `keellay roles scaffold architect` runs with `prefix = "shop"` and `skills = ".agents/skills"`
- THEN `.keellay/manifest.json` has an entry for `.agents/skills/shop-architect` with `"contract": "architect"` and
  the contract's version
- AND the entry lists `references/change.md` with source `method/formats/change.md` and its hash
