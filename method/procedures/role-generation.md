# Role generation

How an agent gives a project its role skills: the CLI writes each skill's skeleton from its contract, the agent fills
the project sections from the project's evidence and the owner's answers, and `keellay check` confirms the result.
Run it when a project gets its core roles, and again for each instance the owner adds (`developer-flutter`).

The contracts, the schema of a skill and what the CLI writes are in `contracts/README.md` of the method; `keellay info`
gives the method's folder (`method_dir`). This file is copied into a skill's `references/`, so it names the method's
files rather than linking to them. The `keellay` CLI must be installed in the project's environment.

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
   records them in `.keellay/manifest.json`, and stops without writing anything if a skill's folder exists. A folder
   the owner wants replaced is moved out of the skills folder first, with the owner's yes; its filled sections are the
   first evidence for the new ones.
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

Project setup needs the owner's yes; this procedure is that setup for the role skills. Agent wiring, which makes each
agent load the skills from the `skills` folder, and the upgrade of skills when the method changes are not part of
it.
