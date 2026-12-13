# Brownfield

How an agent moves a project where work has already begun onto the method. Keellay gives the verdict and the target:
`keellay inventory` says what the project holds and what the method expects of it, and `keellay check` says when the
target is reached. How to get there is the agent's to decide with the owner; no command carries the move out, and
nothing in the project is written or changed before the owner's yes.

Run it when `keellay init` reports `existing_project`, or when the owner asks to bring an existing project onto the
method. The formats named here are in the method's folder (`keellay info`: `method_dir`), as are the templates of
every file `init` would write (`templates/`).

## The target

At its level, a project on the method has the parts `keellay inventory` lists under `target`: the config, the
constitution and the line of `AGENTS.md` that points to it, the PRD and the indexes of its sections, the four core
role skills, a `pre-commit` hook that runs `keellay check`, and from level standard the specs index and a CI workflow
that runs it. The move is done when `missing` is empty, `keellay check` reports no finding and the approved verdict
is carried out (4. Done).

An existing project starts at level light unless the owner chooses another (`levels.md`): no living specs, no CI
workflow. It moves up later through an ADR. `keellay inventory` measures against the level the config names, else
light; `keellay inventory --level standard` shows what a higher level the owner considers would add. Living specs
start empty: a capability's spec appears with the first change that touches it, never from reading the existing code.

## 1. The verdict

Run `keellay inventory` at the project's root. `found` lists what the project holds that a process lives in, by kind;
`target` and `missing` say what the method expects. Read each item found, and give it a verdict:

- **Keep**: it stays as it is and goes on serving, next to the method (the build's CI, a README, an agent file the
  owner wants kept, with the `AGENTS.md` line added).
- **Convert**: its content goes into an artifact of the method, by that artifact's format, and the original is then
  archived. Decisions become ADRs, one per topic (`formats/adr.md`): a decision revised in place gets the History
  entry its revision deserves, and the notes say which ones were revised only where the owner confirms it. Rules in
  an agent's files become the constitution's Rules where the evidence supports them (`formats/constitution.md`,
  Brownfield), and so do working agreements written in notes. What the project is, for whom and why becomes the PRD.
  Planned work becomes ideas or changes, keeping the numbers the project already gave it (task 3 becomes change 3),
  and where the owner wants the project's own prefixes kept (`ADR-`), `[numbers]` in the config sets them (`layout.md`);
  lessons learned become lessons. A skill the project wrote becomes an instance of a core role or a project section
  of one (`procedures/role-generation.md`).
- **Archive**: it no longer guides the work. It moves out of the agents' way, to where the owner says, and is never
  deleted without the owner's yes.

And for each section of the target (`constitution`, `product`, `changes`, `adr`, `lessons`, and `specs` from level
standard), one of:

- **Map it in place**: the project already keeps that kind of artifact in a folder; `.keellay/config.toml` maps the
  section to it (`[sections]`, `adr = "docs/decisions"`), and its index is added there. An index the project already
  keeps under another name (`index.md`) converts into the method's, so the section has one, and whatever names the
  old one (an agent's file, a hook) is pointed to the new. Links the templates make to a section's index (the
  constitution's to the ADR index) are pointed to the mapped folder; `keellay check` reports any left behind.
- **Move it to the default**: the section goes to its default path (`layout.md`), and what converts into it is
  written there.

What the inventory cannot judge is the agent's to read:

- **Each `markdown` item by its content.** A file of tasks, a plan, a handoff note or decisions written as notes looks
  like any note to the inventory; open it and give it the verdict of what it holds. One file may hold several kinds:
  a handoff note with decisions, agreements, the state of work and the story of the project gets a verdict per part,
  and what is left once the rest is converted is kept or archived. A folder of files alike (one task or one retro
  entry per file) is read through its index and a few of its files, and gets one verdict for all of them.
- **An agent's settings for hooks.** Claude Code keeps its hooks in `.claude/settings.json` and
  `.claude/settings.local.json`, often with the scripts they run beside them, listed only as the `.claude` folder;
  other agents keep theirs in their own folders. A hook there may already do what a check of the
  method does, or conflict with one.
- **Evidence over guesses.** Where the content does not settle a verdict, it is a question for the owner, with the
  options and one recommendation.

Propose no artifact the project does not need yet: each one the verdict adds names the problem it solves from the
first day. The project's code is out of scope: it is neither read for the verdict nor rewritten.

## 2. The owner's yes

Show the owner the verdict in one message, in the form the agent chooses (in the conversation, or one file the owner
can read and remove): every item found with its verdict and the reason, every section mapped or moved, the level, and
the questions the evidence left open, numbered. Nothing in the project is written, moved or deleted before the
owner's yes; the owner may answer item by item.

## 3. The move

Do what the owner approved, with the commands and formats the method has, and run `keellay inventory` again after
each step to see what is still missing:

- **Config and sections.** Write `.keellay/config.toml` with the level, the sections mapped in place and the role
  settings (`layout.md`, `templates/config.toml`); `keellay paths` shows where each section now resolves.
- **Constitution and `AGENTS.md`.** Write the constitution by its format, from the evidence and the owner's answers;
  add the line of `templates/agents-line.txt` to `AGENTS.md`, creating it where missing and leaving the rest of an
  existing one as it is. Where the project's agent reads its own file rather than `AGENTS.md` (Claude Code reads
  `CLAUDE.md`), make that file load the constitution as the constitution format's Wiring section says.
- **PRD, ideas and the indexes.** Write them by their formats, from `templates/`, with what converts into them.
- **Roles.** Agree the skills folder with the owner first: until `[roles] skills` is set, the `roles` part has no path.
  Where the project already keeps skills in a folder, offer that one. Then run
  `keellay roles scaffold --skills <folder>` and fill the skills by `procedures/role-generation.md`; its first section
  fills the constitution and the PRD where they still carry fill markers.
- **Hook.** Where the project has a hook manager (`pre-commit`, Lefthook, Husky), add `keellay check --staged` to it;
  otherwise copy `templates/pre-commit` to the path `git rev-parse --git-path hooks/pre-commit` gives. An existing hook
  keeps what it did.
- **CI** (level standard and up). Add a workflow that runs `keellay check`, from `templates/keellay.yml`, next to the
  project's own.
- **Convert and archive** the items as approved.

## 4. Done

The move is done when `keellay inventory` misses nothing, `keellay check` reports no finding and every item of the
approved verdict has been carried out: the two commands see the target, not the verdict, so a note left unconverted
or an agent's file left unwired is found only by going through the verdict item by item. Hand the result over
to the owner: what was converted, mapped, moved and archived, and anything the owner still has to decide. Version
control is usually there already; where it is not, ask as `procedures/role-generation.md` asks at its end.
