# The Keellay method

Everything Keellay knows about how to run a project lives here, in plain Markdown that any agent can read: role
contracts, artifact formats, procedures and the strictness levels. The CLI ships a copy of this folder inside its
package and derives each project's own setup from it.

| Path | What it holds | Status |
|---|---|---|
| [layout.md](layout.md) | Default artifact layout in a project and how a project overrides it | decided |
| [levels.md](levels.md) | Strictness levels and change paths | decided |
| [contracts/](contracts/) | Role contracts: product owner, architect, developer, manager; who does what | draft |
| [formats/](formats/) | Artifact formats: change, living spec, delta, bugfix, ADR, lesson, PRD, idea, constitution | draft |
| [procedures/](procedures/) | Role generation and upgrade; planned: brownfield analysis, delta merge, closing a change | draft |
| [templates/](templates/) | What `keellay init` lays down in a new project: config, constitution, section indexes, PRD | draft |
