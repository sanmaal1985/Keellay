# Specs

What Keellay does now, one file per capability. The format is [method/formats/spec.md](../../method/formats/spec.md).

| Capability | Covers |
|---|---|
| [cli](cli.md) | The `keellay` command: version, output contract, `info`, help, `init` in an existing project |
| [init](init.md) | `keellay init` for a new project: the layout, constitution, `AGENTS.md` line, role skeletons, hook and CI workflow for the level, after rating how sure it is that the project is new |
| [inventory](inventory.md) | `keellay inventory` for an existing project: what it holds by kind and what the method expects at its level, present or missing, writing nothing |
| [paths](paths.md) | `keellay paths`: the project's root, level, sections and role settings, from defaults and `.keellay/config.toml` |
| [check](check.md) | `keellay check`: front matter, numbers, indexes, links, the rules inside artifacts and role skills, on the working tree or the staged files; the branch and the fix commit lines from git |
| [roles](roles.md) | `keellay roles scaffold` and `keellay roles upgrade`: a project's role skills written from the contracts, with fill markers in the project sections, brought to changed contracts keeping what the project wrote, and the manifest |
