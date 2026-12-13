<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/banner-dark.svg">
  <img alt="Keellay — spec-driven development for projects built with AI coding agents" src="assets/brand/banner-light.svg">
</picture>

# Keellay

*Keel laying* is the ceremony that starts the building of a ship: the keel goes down first, and the whole hull is
built on it. Keellay lays that keel for software projects built with AI coding agents.

Keellay is a vendor-agnostic, spec-driven development (SDD) framework. It stores the **method** — roles, process,
artifact formats, gates and the rules that hold them together — and on `init` it derives a project's own setup from
it: role skills generated for the project's stack and needs, documents, indexes and checks.

- **Greenfield** — an empty project gets the method laid down from scratch.
- **Brownfield** — an existing project is analysed first: Keellay lists what it holds (existing skills, agent
  instructions, documents, decisions, hooks, CI) and what the method expects of it, and the agent proposes to the
  owner how to move it onto the method instead of overwriting what is there.

How the parts fit together and how a project runs on Keellay: [docs/architecture.md](docs/architecture.md).

## Status

Early development: the method is written and the first commands are built, `init` for a new project among them;
nothing is published on PyPI yet. The full table is in [docs/architecture.md](docs/architecture.md#status).

What works today:

- **`keellay init`** — lays the method into a new project: the layout, the constitution and the PRD marked for the
  owner to fill, the skeletons of the core role skills, a git `pre-commit` hook and, from level standard, a CI
  workflow. It first looks for signs that work has already begun, with any agent or none: it asks for the owner's
  confirmation when it finds only other Markdown, and leaves a project with an agent's setup or decision records
  to the brownfield procedure.
- **`keellay inventory`** — for an existing project: lists what it holds that a process lives in (an agent's
  instructions and skills, decision records, another spec-driven tool's files, hooks, CI, other Markdown) and what
  the method expects of it at its level, with what is missing. It writes nothing; the agent gives each artifact a
  verdict, keep, convert or archive, shows it to the owner and moves the project after the owner's yes, by the
  brownfield procedure.

- **The method** — contracts for the four core roles (product owner, architect, developer, manager); formats for the
  constitution, PRD, ideas, changes, specs, deltas, fixes, ADRs and lessons; three levels and three change paths; the
  procedure an agent follows to fill a project's role skills.
- **`keellay roles scaffold`** — writes a project's role skills from the contracts, with fill markers for the
  sections an agent fills from the project's evidence.
- **`keellay roles upgrade`** — brings those skills to the current contracts when the method changes, keeping
  the text of their project sections; it shows the diff and writes only with `--apply`.
- **`keellay check`** — checks the artifacts' front matter, numbers, indexes and links (also into a listed
  neighbouring repository), the rules inside them, the branch, fix commits and edits of accepted ADRs, and the
  role skills, for git hooks and CI; it prints its findings as JSON.
- **`keellay paths`** and **`keellay info`** — where a project's artifacts live and how it numbers them, and the
  version and where the method files are.

Not yet: wiring for Claude Code and agents that read `AGENTS.md`, and a release on PyPI.

## Start a new project

Requires [uv](https://docs.astral.sh/uv/) and git. Install the CLI from its release tag on GitHub, then run `init` in
the new repository:

```
uv tool install git+https://github.com/sanmaal1985/Keellay@v0.1.0
git init shop && cd shop
keellay init                # --level light | standard | strict, standard by default
```

`--project "Night Shop"` names the project where the folder's name does not, and `--prefix shop` the start of the
role skills' names. `init` prints one JSON object; its `next` field says what to do next: an agent, by the
[role generation procedure](method/procedures/role-generation.md), fills the constitution and the PRD with the owner,
then the role skills, and asks the owner about version control; then `keellay check` passes and the first commit goes
through the hook. The hook runs the `keellay` first on the PATH, so keep it the version that ran `init`; another
version compares the skills with its own method and reports differences. The CI workflow `init` writes installs
Keellay at the same tag, so the tag `v0.1.0` must exist on GitHub for it to run.

A folder that already has other Markdown files gets `needs_confirmation` (exit 4) and nothing is written; after the
owner agrees, `keellay init --confirmed` lays the method down next to them. A folder that already has an agent setup
or decision records gets `existing_project` (exit 3) and nothing is written: see the next section.

## Move an existing project

Keellay gives the verdict and the target; the agent moves the project, with the owner's yes. In the project:

```
keellay inventory
```

lists what the project holds, by kind, and the parts of the method its level expects, with `missing`. The agent
follows `procedures/brownfield.md` of the method (`keellay info` gives its folder): it gives each artifact a verdict
(keep, convert or archive) and each section a place (mapped in place in `.keellay/config.toml`, or moved to the
default), shows the owner the verdict, and after the owner's yes moves the project with the commands that exist,
running `keellay inventory` again until nothing is missing and `keellay check` passes. An existing project starts at
level light; living specs start empty and grow with each change.

## Repository layout

| Path | What it holds |
|---|---|
| [method/](method/) | The method in plain Markdown: layout, strictness levels, role contracts, artifact formats, procedures |
| [src/keellay/](src/keellay/) | The `keellay` CLI (Python); it ships a copy of `method/` inside the package. Per-agent wiring lives in [src/keellay/agents/](src/keellay/agents/) |
| [tests/](tests/) | CLI tests and a smoke test for the built wheel |
| [docs/architecture.md](docs/architecture.md) | How Keellay is meant to work: parts, flows and what is built so far |
| [docs/specs/](docs/specs/) | Keellay's own living specs: what the CLI does now |

## Development

Requires [uv](https://docs.astral.sh/uv/).

```
uv sync            # create the environment
uv run pytest      # run the tests
uv run keellay info
uv run keellay check  # check this repository's artifacts, links and method
uv build           # build the sdist and wheel into dist/
```

CI runs the tests, builds the package and smoke-tests the wheel on Linux, macOS and Windows, and runs
`keellay check` on this repository with the pull request's base and branch. To run the same check locally:
`git fetch origin main`, then `uv run keellay check --base origin/main --branch <your branch>`.

Pull requests are squash-merged: the PR title becomes the commit title and the description becomes its body. Branches
are named `<type>/<change ID>` (`feat/C0007-session-expiry`), or `<type>/<topic>` without a change, with the types
`feat`, `fix`, `docs`, `ci`, `chore`, `refactor`, `test`; the first commit of a branch is written as the title of the
whole PR. CI fills in what is missing:

- a title that is not `<type>: <summary>` becomes the first commit's subject, or else the branch topic;
- an empty description becomes the body of the only commit, or a list of the commits with their bodies;
- AI attribution lines are removed from the description, also on a branch outside the naming convention, where CI
  changes nothing else;
- description lines longer than 72 characters are wrapped, list items with a hanging indent, because GitHub wraps the
  commit body at 72 itself; write a list item or paragraph as one line and let CI wrap it;
- on `fix/` branches the `Current:`, `Expected:` and `Unchanged:` lines of [the bugfix format](method/formats/bugfix.md)
  are required in the description, and `keellay check` also requires them in the body of one commit of the branch.

Commits cannot be fixed by CI, so on every branch it fails a pull request with a commit that would bring AI
attribution into `main`: an attribution line in the message (`Co-Authored-By: Claude`, `Claude-Session:` and the
like), or an author or committer that is not a GitHub noreply address (`<id>+<login>@users.noreply.github.com`; the
committer may also be GitHub itself, for commits made on github.com) or is the GitHub account of an AI coding agent
(`claude[bot]`, `Copilot` and the like; other bots such as `dependabot[bot]` pass). At a squash merge GitHub turns
every commit author other than the merger into a `Co-authored-by` line, so the author counts as much as the message.

## Principles (draft)

- **Method, not templates.** The framework is versioned in one place; each project gets a small adapter and its own
  generated roles, checked against a contract.
- **Vendor-agnostic.** Plain Markdown and scripts at the core; role skills follow the open Agent Skills
  format, and connecting them to each agent is a thin layer of wiring. Checks run in git hooks and
  CI, so they hold whatever agent wrote the change.
- **The owner decides.** Agents restate the request, show options with a recommendation, and act after a yes.
- **Mechanisms over memory.** A lesson that repeats becomes a hook, a checklist item or a rule.
- **Right-sized ceremony.** A small fix needs no plan; a large change gets specs, a plan and an independent review.

## License

[MIT](LICENSE)
