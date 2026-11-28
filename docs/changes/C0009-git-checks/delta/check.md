---
capability: check
---

# Delta: check

## MODIFIED

### REQ-check-006: Links

The CLI shall report, as check `links`, every relative link that points to no existing file or folder in `AGENTS.md`,
in the Markdown files of the project's sections and in the Markdown files and folders listed in `links` under `[check]`
in `.keellay/config.toml`; links inside fenced code blocks and inline code, links with a URL scheme and links that
leave the project root are not checked, unless they lead into a folder listed in `repositories` under `[check]`; such a
folder that does not exist is reported once as a `links` warning, and the links into it are not checked; the part
after `#` is ignored.

#### Scenario: extra paths from the config

- GIVEN `.keellay/config.toml` with `links = ["method", "README.md"]` under `[check]`, and `method/formats/adr.md`
  that links to `missing.md` outside a code block
- WHEN `keellay check` runs
- THEN there is a `links` error for `method/formats/adr.md`

#### Scenario: link in an example

- GIVEN a fenced code block in a format file that links to `docs/changes/C0007-x/plan.md`, which does not exist
- WHEN `keellay check` runs
- THEN there is no `links` finding for that link

#### Scenario: link into another repository

- GIVEN `.keellay/config.toml` with `repositories = ["../other"]` under `[check]`, the folder `../other`, and a plan
  that links to `../other/docs/changes/C0007-x/delta/check.md`, which does not exist
- WHEN `keellay check` runs
- THEN there is a `links` error for the plan that names that link

#### Scenario: other repository not checked out

- GIVEN the same config and plan, and no folder `../other`
- WHEN `keellay check` runs
- THEN there is one `links` warning that names `../other`
- AND there is no `links` error for the plan

### REQ-check-008: Invalid config or input

If `.keellay/config.toml` is invalid as described in REQ-paths-004, its `links` or `repositories` under `[check]` is
not a list of paths, one of its keys `title-type`, `no-ai-attribution`, `noreply-identity` and
`fix-lines-in-description` under `[check]` is not true or false, `--base` is given in a project root that is not in a
git repository, the ref given with `--base` does not resolve to a commit, or the file given with `--message` cannot be
read, then `keellay check` shall report status `error` with a
message that names the problem and no findings, and exit with code 2.

#### Scenario: config with an unknown section

- GIVEN `.keellay/config.toml` that maps a section `tasks`
- WHEN `keellay check` runs
- THEN the output has `"status": "error"` and a message that names `tasks`
- AND the exit code is 2

#### Scenario: base that does not exist

- WHEN `keellay check --base no-such-ref` runs
- THEN the output has `"status": "error"` and a message that names `no-such-ref`
- AND the exit code is 2

#### Scenario: base outside git

- GIVEN a project root that is not in a git repository
- WHEN `keellay check --base main` runs
- THEN the output has `"status": "error"` and a message that names `--base`
- AND the exit code is 2

## ADDED

### REQ-check-017: Git inputs

The CLI shall take the commits of the work from `--base <ref>` (the commits reachable from HEAD and not from the
ref), the branch from `--branch <name>` or else from the current branch of the repository, and the pull request's
title and description from `--message <file>` (the first line is the title, the lines after it the description); a
check whose input is not given, or that needs git history in a project root that is not in a git repository, shall be
skipped without a finding, except that `--base` given there is an error (REQ-check-008); in a shallow repository the checks that need git history shall be skipped, and the CLI
shall report it once, as a `history` warning that names the checks it skipped.

#### Scenario: no inputs given

- GIVEN a project in a git repository with HEAD detached, and a fix commit without the Current, Expected and
  Unchanged lines
- WHEN `keellay check` runs without `--base`, `--branch` and `--message`
- THEN there is no `branch`, `commits` or `message` finding

#### Scenario: not a git repository

- GIVEN a project root that is not in a git repository
- WHEN `keellay check` runs
- THEN the status is `ok` for artifacts that follow their formats

#### Scenario: shallow repository

- GIVEN a project in a shallow clone of a git repository
- WHEN `keellay check` runs
- THEN there is one `history` warning that names `numbers` and `prd`
- AND there is no `numbers` or `prd` finding drawn from git history

### REQ-check-018: Requirement IDs not reused

Where the project root is in a git repository, the CLI shall report, as check `numbers`, a requirement ID that a
living spec has, or that an open change's delta adds, while an earlier commit of that spec's file had it and a later
commit removed it.

#### Scenario: removed ID added again

- GIVEN a spec `check` whose git history has a commit with `REQ-check-003` and a later commit without it, and an
  open change whose delta has `REQ-check-003` under ADDED
- WHEN `keellay check` runs
- THEN there is a `numbers` error for the delta that names `REQ-check-003`

#### Scenario: ID that was never removed

- GIVEN a spec whose git history has `REQ-check-003` in every commit since it was added
- WHEN `keellay check` runs
- THEN there is no `numbers` finding for `REQ-check-003`

### REQ-check-019: PRD area removed

Where the project root is in a git repository, the CLI shall report, as check `prd`, an area ID that a commit in the
history of the PRD file had as an area heading under `## Areas` and the PRD no longer has.

#### Scenario: area deleted instead of dropped

- GIVEN a PRD whose git history has an area `PRD-export`, and a PRD that no longer has it
- WHEN `keellay check` runs
- THEN there is a `prd` error for the PRD that names `PRD-export`

#### Scenario: area dropped

- GIVEN a PRD whose area `PRD-export` has `Status: dropped`
- WHEN `keellay check` runs
- THEN there is no `prd` finding for `PRD-export`

### REQ-check-020: Branch and change

When the branch is known and is not `main` or `master`, the CLI shall report, as check `branch`, a branch name that is
neither `<type>/<change ID>` nor `<type>/<topic>` with a type of `feat`, `fix`, `docs`, `ci`, `chore`, `refactor` or
`test`, and a branch `<type>/<change ID>` whose change ID has no change plan, open or archived; at severity advice at
level light, warning at level standard and error at level strict; where the project's `changes` section is outside its
root, or holds no change plan, open or archived, the project's plans live elsewhere and the CLI shall not check the
change ID.

#### Scenario: branch names a change that does not exist

- GIVEN level strict, a change `C0041-y` with a plan, and no change `C0042-x`, open or archived
- WHEN `keellay check --branch feat/C0042-x` runs
- THEN there is a `branch` error that names `C0042-x`

#### Scenario: severity by level

- GIVEN a branch `work-in-progress`
- WHEN `keellay check` runs at level light
- THEN there is a `branch` advice that names `work-in-progress`
- AND at level standard it is a warning

#### Scenario: branch without a change

- WHEN `keellay check --branch ci/ci-ok` runs
- THEN there is no `branch` finding

#### Scenario: plans in another repository

- GIVEN level strict, and a `changes` section that holds the folder `C0041-y` with a delta and no change plan, open
  or archived
- WHEN `keellay check --branch feat/C0042-x` runs
- THEN there is no `branch` finding

### REQ-check-021: Fix commit lines

When `--base` is given and the branch's type is `fix`, the CLI shall report, as check `commits`, a branch none of
whose commits after the base has the lines `Current:`, `Expected:` and `Unchanged:`, each followed by text, in its
message body.

#### Scenario: fix without the lines

- GIVEN a branch `fix/session-expiry` with one commit after `main` whose body has no `Unchanged:` line
- WHEN `keellay check --base main` runs
- THEN there is a `commits` error that names `Unchanged`

#### Scenario: fix with the lines

- GIVEN the same branch, and a commit whose body has the Current, Expected and Unchanged lines
- WHEN `keellay check --base main` runs
- THEN there is no `commits` finding

### REQ-check-022: Project policy for commits and the pull request

Where a key under `[check]` in `.keellay/config.toml` is true, the CLI shall report the rule it turns on; each is off
when not set:

- `no-ai-attribution`, as check `commits`: a commit after the base whose message has an AI attribution line in the
  shape of a trailer (a `Co-Authored-By` line that names Claude, an `anthropic.com` address or the GitHub account of
  an AI coding agent, a `Claude-Session` line with a URL, a `Generated with Claude Code` line); and, as check
  `message`, such a line in the description, or a title that contains `Generated with`, `Co-Authored-By` or the
  robot emoji (U+1F916), ignoring case;
- `noreply-identity`, as check `commits`: a commit after the base whose author is not a GitHub noreply address
  (`<login>@users.noreply.github.com` or `<id>+<login>@users.noreply.github.com`), whose committer is neither such an
  address nor `noreply@github.com`, or whose author or committer is the GitHub account of an AI coding agent;
- `title-type`, as check `message`: a title that is not `<type>: <summary>` with the type of the branch;
- `fix-lines-in-description`, as check `message`: on a branch whose type is `fix`, a description without the
  `Current:`, `Expected:` and `Unchanged:` lines.

A finding names the commit by its short hash and subject, and never prints an e-mail address.

#### Scenario: attribution in a commit

- GIVEN `no-ai-attribution = true` under `[check]`, and a commit after `main` whose message ends with
  `Co-Authored-By: Claude <noreply@anthropic.com>`
- WHEN `keellay check --base main` runs
- THEN there is a `commits` error that names the commit's short hash
- AND the output contains no e-mail address

#### Scenario: honest title

- GIVEN `no-ai-attribution = true` under `[check]`, and a message file whose first line is
  `feat: Claude Code adapter`
- WHEN `keellay check --message <file>` runs
- THEN there is no `message` finding

#### Scenario: rules off by default

- GIVEN no keys under `[check]` besides `links`, a commit after `main` by a personal address, and a message file whose
  first line is `Update stuff`
- WHEN `keellay check --base main --branch feat/x --message <file>` runs
- THEN there is no `commits` or `message` finding

#### Scenario: title of another type

- GIVEN `title-type = true` under `[check]`, and a message file whose first line is `docs: spec wording`
- WHEN `keellay check --branch feat/C0042-x --message <file>` runs
- THEN there is a `message` error that names `feat`
