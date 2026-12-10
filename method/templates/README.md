# Templates

What `keellay init` lays down in a new project, one file per file it writes. Each follows its format in
[formats/](../formats/); `$project`, `$date`, `$level` and `$skills` stand for the project's name (its root folder's
name), the day `init` runs, the level and the folder of the role skills, `$project_yaml` for the name as front
matter holds it, always quoted, and `$skills_toml`, `$prefix_toml` and `$project_toml` for the skills folder, the
skills' name prefix (the name in lowercase words joined by hyphens) and the name as quoted TOML strings. The role
skills themselves are not here: `init` writes them from the [contracts](../contracts/) as `keellay roles scaffold`
does.

| Template | Laid down as | Level |
|---|---|---|
| [config.toml](config.toml) | `.keellay/config.toml` | all |
| [agents-line.txt](agents-line.txt) | the line added to `AGENTS.md`; plain text, since its link is relative to the project root | all |
| [constitution.md](constitution.md) | `docs/constitution.md` | all |
| [product/README.md](product/README.md) | `docs/product/README.md` | all |
| [product/prd.md](product/prd.md) | `docs/product/prd.md` | all |
| [specs/README.md](specs/README.md) | `docs/specs/README.md` | standard, strict |
| [changes/README.md](changes/README.md) | `docs/changes/README.md` | all |
| [adr/README.md](adr/README.md) | `docs/adr/README.md` | all |
| [lessons/README.md](lessons/README.md) | `docs/lessons/README.md` | all |
| [keellay.yml](keellay.yml) | `.github/workflows/keellay.yml`; `$version` is the only placeholder in it, since GitHub's `${{ }}` and the shell's variables start with `$` too | standard, strict |
| [pre-commit](pre-commit) | the repository's `pre-commit` hook, written last; none outside git | all |
