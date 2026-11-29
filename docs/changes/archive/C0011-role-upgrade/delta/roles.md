---
capability: roles
---

# Delta: roles

## ADDED

### REQ-roles-009: Upgrade preview

When `keellay roles upgrade` runs without `--apply`, the CLI shall write nothing; take the skills named, as
`keellay roles scaffold` names them (REQ-roles-004), or else every skill folder in the skills path whose `SKILL.md`
has `keellay-contract` under `metadata`; report status `ok` with, for each of those skills, every file the upgrade
would change, add or remove, each with its unified diff, and the skills it would leave unchanged; and exit with code 0.

#### Scenario: preview after the contract changed

- GIVEN a skill `shop-architect` written by `keellay roles scaffold` and filled, whose Rules section differs from the
  Rules section of `method/contracts/architect.md` in one line
- WHEN `keellay roles upgrade architect` runs
- THEN the output has `"status": "ok"` and a diff of `shop-architect/SKILL.md` that replaces that line with the
  contract's
- AND `shop-architect/SKILL.md` is unchanged on disk, and the exit code is 0

#### Scenario: nothing to upgrade

- GIVEN the four core skills written by `keellay roles scaffold` and filled, the method unchanged since
- WHEN `keellay roles upgrade` runs
- THEN the output has `"status": "ok"`, lists the four skills as unchanged and has no diff

### REQ-roles-010: What the upgrade writes

The CLI shall upgrade a skill to what `keellay roles scaffold` would write from the current contract (REQ-roles-002),
with these differences: each project section the contract still has keeps the text it holds in the skill; a section
the contract does not have, whether the contract dropped it or the project added it, is left out; the References
section keeps, after the lines the contract gives, the lines that list the project's own files in `references/`.
In `references/`, every file the contract needs is copied again unchanged from the method; a file the manifest
records for the skill that the contract no longer needs is removed; any other file is the project's own and is kept.

#### Scenario: filled sections kept

- GIVEN a skill `shop-architect` as in "preview after the contract changed", whose Review focus holds the project's
  text
- WHEN `keellay roles upgrade architect --apply` runs
- THEN its Rules section is the contract's, word for word
- AND its Review focus holds the same text as before

#### Scenario: a project section the contract added

- GIVEN a skill `shop-architect` without the section Review focus, as if written from an older contract
- WHEN `keellay roles upgrade architect --apply` runs
- THEN the skill has the section Review focus holding its fill marker (REQ-roles-003)

#### Scenario: a section the contract does not have

- GIVEN a skill `shop-architect` with a section `## Old notes` that its contract does not have
- WHEN `keellay roles upgrade architect` runs
- THEN the diff of `shop-architect/SKILL.md` removes the section Old notes and its text

#### Scenario: a reference of the project's own

- GIVEN a skill `shop-developer` with `references/style.md`, which the manifest does not record for it, listed in its
  References section
- WHEN `keellay roles upgrade developer --apply` runs
- THEN `references/style.md` is unchanged and still listed under References

#### Scenario: a reference the contract no longer needs

- GIVEN a skill `shop-architect` with `references/old.md`, which the manifest records for it with a source in the
  method that the architect contract no longer names
- WHEN `keellay roles upgrade architect --apply` runs
- THEN `references/old.md` is removed

### REQ-roles-011: Upgrade applied

When `keellay roles upgrade` runs with `--apply`, the CLI shall write each file as the preview without `--apply`
reports it, remove the files it reports removed, record in `.keellay/manifest.json` each upgraded skill's contract
version and copied references as `keellay roles scaffold` records them (REQ-roles-008), keeping the entries of the
other skills; report status `ok` with the same files and diffs; and exit with code 0. A skill whose files are up to
date but whose manifest entry records another contract version or other references is reported, with and without
`--apply`, with no files and with its manifest entry to be written.

#### Scenario: manifest after upgrade

- GIVEN a skill `shop-architect` whose manifest entry records an older contract version
- WHEN `keellay roles upgrade architect --apply` runs
- THEN its manifest entry has the contract's current version and the hash of each copied reference

### REQ-roles-012: Upgrade refused

If no skills path is set; a name given is neither a core role nor `<core role>-<qualifier>`; a skill named has no
folder; a skill's `SKILL.md` is not UTF-8, has no `keellay-contract` under `metadata`, names a contract the method
does not have, or its front matter cannot be read; a skill's folder is not the name its contract and the prefix give
(REQ-roles-001, 004); a skill has a project section twice, or a code example that is not closed; or
`.keellay/manifest.json` cannot be read, then the CLI shall write nothing, report status `error` with a message that
names the skill, the name, the file or the setting, and exit with code 2; for a skill with no folder, the message also
names `keellay roles scaffold`.

#### Scenario: skill not scaffolded

- GIVEN `prefix = "shop"` under `[roles]` and no folder `shop-manager` in the skills path
- WHEN `keellay roles upgrade manager` runs
- THEN the output has `"status": "error"` and a message that names `shop-manager` and `keellay roles scaffold`
- AND nothing is written, and the exit code is 2
