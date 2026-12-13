# Artifact layout

A project that uses Keellay gets this layout by default:

```
AGENTS.md            the project's own file; one line points agents to the constitution and the CLI
docs/
  constitution.md    what every agent reads first: project, owner, read-first list, rules
  product/           PRD, ideas, index with the ideas register
  specs/             living specs, one per capability, index
  changes/           open changes (plan, delta); closed ones move to changes/archive/
  adr/               ADRs, one per topic, edited with a History; index of what is in force
  lessons/           one file per lesson, active-lessons index
.keellay/
  config.toml        method version, level, section paths, check settings, role settings, number settings, adapters
  manifest.json      generated files with contract version and content hash
```

- **Any section can live elsewhere**, the constitution included. `.keellay/config.toml` maps a section to the
  project's own path, so an existing project keeps its documents where they are.
- **Plans and specs in different repositories.** Deltas live next to the specs: at the same `changes/` path in the
  specs' repository, while plans stay where they are (see `formats/delta.md`). `repositories` under `[check]` lists
  the other repository by its relative path from the root (`repositories = ["../specs-repo"]`), and `keellay check`
  then follows the links into it, in its working tree; when it is not checked out, one warning says so. A link that
  leaves the root into a folder not listed there is not checked.
- **Check settings** under `[check]`: `links`, the Markdown files and folders outside the sections whose links are
  checked too, and `repositories`, the neighbouring repositories whose links are followed:

  ```toml
  [check]
  links = ["README.md", "docs/architecture.md"]
  repositories = ["../specs-repo"]
  ```
- **`AGENTS.md` is not Keellay's.** Keellay adds one line that links to the constitution and names the CLI, where an
  agent starts with `keellay --help` (see `formats/constitution.md`), and edits nothing else in it; agent wiring makes
  agents that can import a file load the constitution directly.
- **One resolver.** Tools, checks and generated role files find sections only through `keellay paths`; nothing
  hardcodes a path.
- **A new project.** `keellay init` lays this layout down from the templates in `templates/`: the config with the
  level, the project's name and the skills' prefix (`--project`, `--prefix`; by default the name is the folder's and
  the prefix comes from the name), the constitution, the section indexes and the PRD, the `AGENTS.md` line, the
  skeletons of the core role skills, from level standard a CI workflow, and last a git `pre-commit` hook that runs
  `keellay check --staged`. The constitution's Project section and the PRD's Purpose, Users, Non-goals and Areas carry
  fill markers, as the role skeletons do, so the first commit waits until the owner has described the project;
  `procedures/role-generation.md` fills them before the roles and ends by asking the owner about version control.
  Agent wiring is planned.
- **Is the project new?** Before it writes, `keellay init` looks through the files git does not ignore for signs that
  work has already begun, with any agent or none, and rates its confidence. A strong sign rates it `low`: an
  `AGENTS.md` with text, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`,
  `.github/copilot-instructions.md`, a `.claude`, `.cursor`, `.windsurf`, `.agents` or `.github/instructions` folder,
  a `.mdc` file, an `adr` or `decisions` folder that holds Markdown, a `pre-commit` hook, or a path this layout writes.
  Any other Markdown but `README.md`, `CHANGELOG.md`, `LICENSE.md` and `CONTRIBUTING.md` is a weak sign and rates it
  `medium`; nothing rates it `high`. At `high` it lays the method down; at `medium` it writes nothing until the owner
  confirms (`--confirmed`), and then leaves those files as they are; at `low` it writes nothing, reports
  `existing_project` and leaves the project to brownfield, or to the owner, who may remove what was found and start
  clean. It never deletes or changes what it finds. Its limits: the agent folders are a closed list, so another
  agent's folder counts only through the Markdown in it; and everything git does not ignore is looked through, so an
  untracked `node_modules` in a repository without a `.gitignore` is too.
- **An existing project** (brownfield). `keellay inventory` lists what it holds, by kind, and the parts of this layout
  its level expects (`target`), each at the path the config gives it, with what is `missing`; it writes nothing.
  `procedures/brownfield.md` takes the agent from there: a verdict for every artifact (keep, convert or archive) and
  every section (mapped in place or moved to the default), the owner's yes before anything is written, then the move,
  until nothing is missing and `keellay check` passes. No command carries the move out.
- **Role settings** under `[roles]`: `skills`, the folder the role skills go to, relative to the root, set once when
  they are first scaffolded (`keellay roles scaffold --skills <path>` records it; `.agents/skills` is the folder
  several agents read); `prefix`, the start of each skill's name (`shop-architect`), by default the root folder's name
  in lowercase words joined by hyphens, and may be empty; `project`, the project's name a skill's description opens
  with, by default the root folder's name:

  ```toml
  [roles]
  skills = ".agents/skills"
  prefix = "shop"
  project = "Shop"
  ```
- **Number settings** under `[numbers]`: the prefix of each numbered kind, `change`, `idea`, `adr` and `lesson`, one
  or more letters in any script, by default `C`, `I`, `A` and `L`, no two kinds alike; and `separator`, what stands
  between a prefix and its digits, the same for every kind, empty by default, with no letters, digits, whitespace,
  control characters, `..`, `@{` or a character a file name or a git branch name cannot hold. A kind left out keeps
  its default. A project that changes a setting renames its existing artifacts itself; `keellay check` reports every
  name and number not in the new form:

  ```toml
  [numbers]
  idea = "IDEA"
  adr = "ADR"
  separator = "-"
  ```

  gives `IDEA-0004` and `ADR-0012`; changes and lessons keep their prefixes and take the separator too, `C-0007`
  and `L-0003`, since the separator is one for every kind.
- **Role files** go to the `skills` folder; agent wiring makes each agent find them there. The manifest records which
  files the CLI copied into each skill, so `keellay roles upgrade` replaces or removes only those and leaves the
  project's own files alone.
