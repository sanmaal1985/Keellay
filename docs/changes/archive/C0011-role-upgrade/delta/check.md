---
capability: check
---

# Delta: check

## MODIFIED

### REQ-check-020: Role skills

Where `skills` is set under `[roles]` in `.keellay/config.toml`, the CLI shall report, as check `roles`, at severity
error, for every folder in that path whose `SKILL.md` has `keellay-contract` under `metadata`: a `name` that is not
the folder's name, or not `<prefix>-<role>` (with `-<qualifier>` for an instance); a `description` longer than 1024
characters, or other than `<project> project role: ` followed by the text the contract gives (REQ-roles-002); an
Owns, Hands off or Rules section that differs from the contract's; a project section of the contract that is missing
or has no text; a fill marker left at the start of a line outside a code example; a body of 500 lines or more; a
References section that is missing, or that does not list a file the contract's references need; a file in
`references/` that the References section does not list, or whose content differs from its source in the method when
compared with LF line endings; a file the References section lists that `references/` does not hold; and a
`SKILL.md` whose text names `keellay-contract` but whose front matter cannot be read. Each finding says how to put it
right. Where `skills` is not set, the check shall be skipped without a finding.

#### Scenario: fill marker left

- GIVEN a skill `shop-architect` whose section Review focus still holds `<!-- keellay:fill Review focus`
- WHEN `keellay check` runs
- THEN there is a `roles` error that names `shop-architect/SKILL.md` and Review focus

#### Scenario: rule edited in the skill

- GIVEN a skill `shop-developer` whose Rules section differs from the Rules section of the developer contract in one
  word
- WHEN `keellay check` runs
- THEN there is a `roles` error that names `shop-developer/SKILL.md` and Rules

#### Scenario: skill filled

- GIVEN the four core skills written by `keellay roles scaffold`, with every fill marker replaced by text
- WHEN `keellay check` runs
- THEN there is no `roles` finding

#### Scenario: section emptied

- GIVEN a skill `shop-architect` whose section Review focus has no text
- WHEN `keellay check` runs
- THEN there is a `roles` error that names Review focus and says to fill it or say why it is not needed

#### Scenario: references removed

- GIVEN a skill `shop-architect` whose References section and `references/` folder are both removed
- WHEN `keellay check` runs
- THEN there is a `roles` error that names `shop-architect/SKILL.md` and References

#### Scenario: a skill of the project's own

- GIVEN a folder `.agents/skills/release-notes` whose `SKILL.md` has no `keellay-contract`
- WHEN `keellay check` runs
- THEN there is no `roles` finding for it
