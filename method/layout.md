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
- **Brownfield.** `keellay init` detects existing sections and proposes, per section, to map it in place or move it
  to the default. Nothing is written before the owner's yes.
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
