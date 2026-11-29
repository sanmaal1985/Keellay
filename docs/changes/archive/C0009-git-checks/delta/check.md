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
not a list of paths, a path in `repositories` does not leave the project root by a relative path, `--base` is given
in a project root that is not in a git repository, or the ref given with `--base` does not resolve to a commit, then
`keellay check` shall report status `error` with a message that names the problem and no findings, and exit with
code 2.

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
ref) and the branch from `--branch <name>` or else from the current branch of the repository; a check whose input is
not given, or that needs git in a project root that is not in a git repository, shall be skipped without a finding,
except that `--base` given there is an error (REQ-check-008).

#### Scenario: no inputs given

- GIVEN a project in a git repository with HEAD detached, and a fix commit without the Current, Expected and
  Unchanged lines
- WHEN `keellay check` runs without `--base` and `--branch`
- THEN there is no `branch` or `commits` finding

#### Scenario: not a git repository

- GIVEN a project root that is not in a git repository
- WHEN `keellay check` runs
- THEN the status is `ok` for artifacts that follow their formats

### REQ-check-018: Branch and change

When the branch is known and is not `main` or `master`, the CLI shall report, as check `branch`, a branch name that is
neither `<type>/<change ID>` nor `<type>/<topic>` with a type of `feat`, `fix`, `docs`, `ci`, `chore`, `refactor` or
`test`, and a branch `<type>/<change ID>` whose change ID has no change plan, open or archived; at severity advice at
level light and warning at levels standard and strict, never an error, since a project cannot yet set its own branch
pattern; where the project's `changes` section is outside its root, or holds no change plan, open or archived, the
project's plans live elsewhere and the CLI shall not check the change ID.

#### Scenario: branch names a change that does not exist

- GIVEN level strict, a change `C0041-y` with a plan, and no change `C0042-x`, open or archived
- WHEN `keellay check --branch feat/C0042-x` runs
- THEN there is a `branch` warning that names `C0042-x`

#### Scenario: severity by level

- GIVEN a branch `work-in-progress`
- WHEN `keellay check` runs at level light
- THEN there is a `branch` advice that names `work-in-progress`
- AND at levels standard and strict it is a warning, and the exit code is 0

#### Scenario: branch without a change

- WHEN `keellay check --branch ci/ci-ok` runs
- THEN there is no `branch` finding

#### Scenario: plans in another repository

- GIVEN level strict, and a `changes` section that holds the folder `C0041-y` with a delta and no change plan, open
  or archived
- WHEN `keellay check --branch feat/C0042-x` runs
- THEN there is no `branch` finding

### REQ-check-019: Fix commit lines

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
