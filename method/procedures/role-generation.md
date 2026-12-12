# Role generation

How an agent gives a project its role skills: the CLI writes each skill's skeleton from its contract, the agent fills
the project sections from the project's evidence and the owner's answers, and `keellay check` confirms the result.
Run it when a project gets its core roles, and again for each instance the owner adds (`developer-flutter`); when the
method changes, its last section brings the skills to the new contracts.

The contracts, the schema of a skill and what the CLI writes are in `contracts/README.md` of the method; `keellay info`
gives the method's folder (`method_dir`). This file is copied into a skill's `references/`, so it names the method's
files rather than linking to them. The `keellay` CLI must be installed in the project's environment.

After `keellay init`, steps 1 and 2 are done: `init` wrote `skills`, `prefix` and `project` under `[roles]`, from its
`--project` and `--prefix` or its defaults, and scaffolded the core roles; so fill the constitution and the PRD first,
by the next section, then start at step 3, and end with version control, by the section after step 5. Where the owner
wants another `prefix` or `project`, do it before any project section is filled: set them under `[roles]`, remove the
skill folders `init` wrote and `.keellay/manifest.json`, run step 2, and change the name in the front matter and
title of the constitution and the PRD by hand.

## The constitution and the PRD

`keellay init` leaves fill markers in the constitution's Project section and in the PRD's Purpose, Users, Non-goals
and Areas, in the form of the skills' markers (step 3), and the `constitution` and `prd` checks report each one left.
Fill them before the roles: they are what the role skills' sections are filled from, and every idea and change is
assessed against the PRD.

- Ask the owner in one message what the markers' Ask the owner lines ask, with what the repository shows (a README,
  build files) as the options and one recommendation where it settles anything. Nothing is guessed: what is the
  owner's to say stays a question until the owner says it.
- Replace each whole marker, from `<!-- keellay:fill` to `-->`, with what its Holds line says, in the owner's words.
  Areas may be one line saying no area is set yet, when the owner has none: the first change that serves an outcome
  adds its area.
- A project that has no marker in these files, because they were written by hand or by an earlier `init`, skips this
  section.

## Steps

1. **Settle the role settings with the owner.** Read `[roles]` in `.keellay/config.toml`. For each of `skills`,
   `prefix` and `project` that is not set, ask the owner in one message, offering a default and its alternative:
   - `skills`, the folder the skills go to: `.claude/skills` where the project has a `.claude/` folder, with
     `.agents/skills`, the folder several agents read, as the alternative; otherwise `.agents/skills`, with
     `.claude/skills` as the alternative. Where the project already keeps skills in a folder, offer that one.
   - `prefix`, the start of each skill's name: the root folder's name in lowercase words joined by hyphens (`shop`
     gives `shop-architect`), the CLI's default; it may be empty.
   - `project`, the name each skill's description opens with ("Shop project role: …"): the root folder's name as
     written, the CLI's default; where the README names the project otherwise, offer that name too.

   Write the owner's answers for `prefix` and `project` under `[roles]` before anything else, creating
   `.keellay/config.toml` or the table where missing, so the skills' names do not change when the folder is renamed or
   checked out under another name; an empty prefix is `prefix = ""`. `skills` is recorded by the scaffold in the next
   step. Nothing is written before the owner answers.

   ```toml
   [roles]
   prefix = "shop"
   project = "Shop"
   ```
2. **Scaffold.** Run `keellay roles scaffold --skills <skills>` for the core roles, or
   `keellay roles scaffold <role> ...` for the ones named (an instance is `<core role>-<qualifier>`). It writes each
   skill's folder with the contract's fixed sections, one fill marker per project section and the copied references,
   records them in `.keellay/manifest.json`, and stops without writing anything if a skill's folder exists. A skill
   that exists is brought to the current contract by the upgrade below, not scaffolded again.
3. **Fill each project section.** A marker reads:

   ```markdown
   <!-- keellay:fill Build and test
   - Holds: commands that build the project and run its tests
   - Evidence: build files, CI workflows, README
   - Ask the owner: which command is the one to trust, when several disagree
   -->
   ```

   Replace the whole marker, from `<!-- keellay:fill` to `-->`, with what Holds says the section holds:
   - Read the files Evidence names, in this repository, and write only what they show: the commands, paths and names
     as the project uses them. Say where a fact comes from when a reader would want to check it (a file, an ADR, a
     lesson).
   - Collect what the evidence does not settle, or settles two ways, into one message to the owner, phrased as the
     Ask the owner column puts it, each with the options found and one recommendation. Fill those parts from the
     answers; nothing is guessed.
   - A section the project does not need gets one line saying why ("No database: the project keeps no state.").
   - Where the repository holds no evidence yet, as in a new project, the owner's answers are the evidence; what the
     owner cannot answer yet gets one line saying so and when it will be filled ("No tests yet: the first change adds
     them."), and is named in the hand-over in step 5. The check cannot tell such a line from a filled section.
   - An instance's sections hold what is particular to its part of the repository (`developer-flutter`: the Flutter
     app's commands, conventions and folders), not what the core role's skill already says.
   - Write nothing a capable agent knows already, and nothing from another project: no names, paths or commands that
     are not this project's.
   - Content too long for the section goes to a file in the skill's `references/`, listed under References with a
     line saying when to read it; the body stays under 500 lines.

   Edit nothing outside the project sections: the front matter, Owns, Hands off, Rules and the copied references are
   the contract's, and the check compares them with it. A reference of the project's own may be added to
   `references/` and listed under References.
4. **Check.** Add the skills folder to `links` under `[check]`, creating the table where missing, so the links the
   filled sections add are checked too (`links = [".agents/skills"]`, next to the paths already there). Run
   `keellay check`. The `roles` check reports a section left with its marker or empty, a fixed part that differs from
   the contract, a reference missing, unlisted or changed, and each finding says how to put it right. Fix every
   `roles` and `links` finding in the skills and run it again until there is none. Findings of other checks are not
   this procedure's: a project without a constitution, for one, sets it up by the constitution format, which the
   skills' references hold.
5. **Hand over for review.** Show the owner the filled sections and the answers they came from. Review reads them
   for what the check cannot: a fact the evidence does not support, and names from another project.

## Version control

Once a new project's roles are handed over, ask the owner about version control, once; not when an instance is added
or the skills are upgraded. Look first, then ask only what is open, in one message:

- **No git repository** (`git rev-parse --git-dir` fails): propose `git init`.
- **No hook** (`git rev-parse --git-path hooks/pre-commit` names no file, as after an `init` that ran outside a
  repository and warned so): propose copying `templates/pre-commit` of the method to that path.
- **No identity** (`git config user.name` or `git config user.email` is empty): ask for the name and e-mail the
  commits carry, offering the address the owner's git host keeps private for commits where the owner uses one.
- **No commit yet** (`git rev-parse HEAD` fails): propose the first commit of everything `init` wrote and the filled
  files, after `keellay check` passes.

Git is the owner's choice, not the method's. Where the owner does not want it, say what the project goes without: the
`pre-commit` hook that runs `keellay check` on every commit, the checks of the branch and of the commits after a base
(`--branch`, `--base`), and the CI workflow; `keellay check` still runs by hand. Write that choice into the
constitution's Project section, so no later session asks again.

## Upgrade

Run it when the method changes, after a new version of the `keellay` CLI is installed: the contracts and the files
the skills copy may have changed, and the `roles` check then reports the skills that no longer match.

1. **Preview.** Run `keellay roles upgrade`, or `keellay roles upgrade <role> ...` for the ones named. It writes
   nothing. For each skill it lists every file it would modify, add or remove with its unified diff, and the skills
   already current under `unchanged`; `manifest_update` alone means only the record in `.keellay/manifest.json`
   changes.
2. **Show the owner the diffs as text,** with what the upgrade keeps: the text of every project section the contract
   still has, and the project's own files in `references/` with their lines under References. Say what it removes: a
   section the contract no longer has, or one the project added, whose text is in the diff (move what should stay
   into a project section first, and preview again), and copies of method files the contract no longer needs. Say
   what it reverts: any edit to the contract's fixed parts or to a copied reference, front matter keys the project
   added, text before the first section, and lines under References that are not a list item linking a file of
   `references/`. A section the contract added shows as added lines holding a fill marker. A long diff may be
   summarised this way, with the whole of it shown when the owner asks.
3. **Apply after the owner's yes.** Run the same command with `--apply`, then the check of step 4. A section the
   contract added holds its fill marker: fill it by step 3 above and hand it over by step 5.

Project setup needs the owner's yes; this procedure is that setup for the role skills, and the upgrade keeps them
current. Agent wiring, which makes each agent load the skills from the `skills` folder, is not part of it.
