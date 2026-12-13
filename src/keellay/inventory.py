"""`keellay inventory`: what an existing project holds that a process lives in, by kind.

It gives the agent the verdict; how to move the project onto the method is the agent's work by the brownfield
procedure: Keellay reports and checks, the agent decides. It lists places by their names from a closed list and says
which parts of the method's layout the project has at its level (`target`). It reads an `AGENTS.md`, the hooks and
the workflows for their text, never code, and writes nothing.

A folder of kind `agent`, `skills` or `sdd` claims everything in it, an `adr` folder inside included, so a folder is
one item and the files in it are not listed again. Any other file is given the first kind that claims it, in the
order of `KINDS`: the layout's own paths come after every other process kind, so a `docs/adr` of the project's own is
its decisions before it is a section Keellay would use.
"""

import posixpath
from dataclasses import dataclass
from pathlib import Path

from keellay.checks.links import links_in, target_path
from keellay.listing import ListingError, hooks_folder, project_files, read_text, shown
from keellay.paths import CONFIG_FILE, Project
from keellay.roles.scaffold import wanted_roles

AGENTS_FILE = "AGENTS.md"

KINDS = ("agent", "skills", "decisions", "sdd", "hooks", "ci", "keellay", "markdown")

# Folders whose files are an agent's skills, commands or subagents, by their lowercase path.
_SKILL_FOLDERS = {
    ".claude/skills": "Claude Code's skills",
    ".claude/commands": "Claude Code's commands",
    ".claude/agents": "Claude Code's subagents",
    ".agents/skills": "agent skills, in the folder several agents read",
}
# Folders that hold an agent's setup, by their lowercase path; `.claude` stands for what is not in a skills folder.
_AGENT_FOLDERS = {
    ".claude": "Claude Code's settings (its hooks among them), rules or other files, outside the skills, commands and "
    "subagents listed apart",
    ".cursor": "Cursor's rules or settings",
    ".windsurf": "Windsurf's rules or settings",
    ".github/instructions": "instructions for GitHub Copilot",
}
# Files that are an agent's instructions wherever they lie, by lowercase name.
_AGENT_FILES = {
    "claude.md": "instructions for Claude Code",
    "claude.local.md": "instructions for Claude Code, local to one person",
    "gemini.md": "instructions for Gemini",
    ".cursorrules": "rules for Cursor",
    ".windsurfrules": "rules for Windsurf",
    ".clinerules": "rules for Cline",
}
_COPILOT = ".github/copilot-instructions.md"
_DECISION_FOLDERS = {"adr", "decisions"}
# Folders other spec-driven tools keep at the root, by lowercase name; checked against their documentation.
_SDD_FOLDERS = {
    ".specify": "Spec Kit's files",
    "openspec": "OpenSpec's specs and changes",
    ".kiro": "Kiro's steering and specs",
    ".bmad-core": "BMAD's agents and templates",
    "_bmad": "BMAD's agents and workflows",
    "_bmad-output": "BMAD's documents",
    "agent-os": "Agent OS's standards, product and specs",
}
# Hook managers' files and folders at the root, by lowercase name.
_HOOK_FILES = {
    ".pre-commit-config.yaml": "pre-commit's hooks",
    "lefthook.yml": "Lefthook's hooks",
    "lefthook.yaml": "Lefthook's hooks",
}
_HOOK_FOLDERS = {".husky": "Husky's git hooks"}
# CI at the root, by lowercase path.
_CI_FOLDERS = {".github/workflows": "GitHub Actions workflows", ".circleci": "CircleCI's config"}
_CI_FILES = {
    ".gitlab-ci.yml": "GitLab CI's pipeline",
    "azure-pipelines.yml": "Azure Pipelines' pipeline",
    "bitbucket-pipelines.yml": "Bitbucket Pipelines' pipeline",
    "jenkinsfile": "Jenkins' pipeline",
}


@dataclass(frozen=True)
class Item:
    path: str
    kind: str
    what: str

    def to_json(self) -> dict[str, str]:
        return {"path": self.path, "kind": self.kind, "what": self.what}


def inventory(root: Path, in_git: bool, layout_paths: list[str]) -> list[Item]:
    """What the project at `root` holds, by kind, sorted by kind and then by path.

    `layout_paths` are the paths the method's layout writes, as the project's config maps them; `inventory` is told
    them, as `assess` is, so it needs no config of its own.
    """
    items: dict[str, Item] = {}

    def add(item: Item) -> None:
        # Files of one folder can name it with different kinds (a `.gitkeep` matches only the layout, an ADR beside it
        # makes the folder `decisions`); the kind first in KINDS wins, whatever order the files come in.
        kept = items.get(item.path)
        if kept is None or KINDS.index(item.kind) < KINDS.index(kept.kind):
            items[item.path] = item

    for path in project_files(root, in_git):
        item = _item_of(root, path, layout_paths)
        if item is not None:
            add(item)
    if in_git:
        for hook in _git_hooks(root):
            add(Item(shown(hook, root), "hooks", "a git hook, run by git itself"))
    return sorted(items.values(), key=lambda item: (KINDS.index(item.kind), item.path))


def _git_hooks(root: Path) -> list[Path]:
    """The hooks in the folder git runs them from, samples left out; none when that folder is not there."""
    hooks = hooks_folder(root)
    try:
        if not hooks.is_dir():
            return []
        return sorted(hook for hook in hooks.iterdir() if hook.is_file() and not hook.name.endswith(".sample"))
    except OSError as error:
        # A hook nobody can see may still run on every commit, so the listing cannot go on without it.
        raise ListingError(f"{shown(hooks, root)} cannot be listed ({error.strerror})") from error


def _item_of(root: Path, path: str, layout_paths: list[str]) -> Item | None:
    lower = path.lower()
    parts = path.split("/")
    name = parts[-1].lower()

    for folder, what in _SKILL_FOLDERS.items():
        if lower.startswith(folder + "/"):
            return Item(_as_found(parts, folder), "skills", what)
    for folder, what in _AGENT_FOLDERS.items():
        if lower.startswith(folder + "/"):
            return Item(_as_found(parts, folder), "agent", what)
    if lower == _COPILOT:
        return Item(path, "agent", "instructions for GitHub Copilot")
    if name in _AGENT_FILES:
        return Item(path, "agent", _AGENT_FILES[name])
    if name == "agents.md":
        text = read_text(root / path, root)
        # An empty AGENTS.md says nothing to an agent; `init` writes its line into such a file.
        return Item(path, "agent", "instructions for agents") if text and text.strip() else None
    if name.endswith(".mdc"):
        return Item(path, "agent", "rules for Cursor")

    # Another tool's folder is one item with all it holds, its own `adr` folder included.
    top = parts[0].lower()
    if len(parts) > 1 and top in _SDD_FOLDERS:
        return Item(parts[0], "sdd", _SDD_FOLDERS[top])

    is_markdown = name.endswith(".md")
    # A record of decisions is Markdown; a code module named `decisions` is not one.
    for depth, folder in enumerate(parts[:-1]):
        if is_markdown and folder.lower() in _DECISION_FOLDERS:
            return Item("/".join(parts[: depth + 1]), "decisions", "a folder of decision records")

    if len(parts) == 1 and name in _HOOK_FILES:
        return Item(path, "hooks", _HOOK_FILES[name])
    if len(parts) > 1 and top in _HOOK_FOLDERS:
        return Item(parts[0], "hooks", _HOOK_FOLDERS[top])
    for folder, what in _CI_FOLDERS.items():
        if lower.startswith(folder + "/"):
            return Item(_as_found(parts, folder), "ci", what)
    if len(parts) == 1 and name in _CI_FILES:
        return Item(path, "ci", _CI_FILES[name])

    for layout in layout_paths:
        if lower == layout.lower() or lower.startswith(layout.lower() + "/"):
            return Item(_as_found(parts, layout), "keellay", "a path Keellay's layout writes")
    if is_markdown:
        return Item(path, "markdown", "Markdown: notes, documents, tasks or an agent's instructions")
    return None


def _as_found(parts: list[str], folder: str) -> str:
    """The folder as the project spells it: `folder` is lowercase, the project's path may not be."""
    return posixpath.join(*parts[: folder.count("/") + 1])


# What every hook manager's file says when it runs the checks; the hook `init` writes holds it too.
CHECK_COMMAND = "keellay check"
# Where a hook that runs the checks may be, besides the `pre-commit` hook git runs, in the order they are tried.
_HOOK_CONFIGS = (".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml", ".husky/pre-commit")
# CI runs the checks from level standard up, and light has no living specs (`levels.md`).
_CI_LEVELS = ("standard", "strict")
_SPECS_LEVELS = ("standard", "strict")
DEFAULT_LEVEL = "light"


@dataclass(frozen=True)
class Part:
    part: str
    path: str | None
    present: bool
    what: str

    def to_json(self) -> dict[str, str | bool | None]:
        return {"part": self.part, "path": self.path, "present": self.present, "what": self.what}


def target(project: Project, level: str, in_git: bool) -> list[Part]:
    """What the method's layout has at `level`, each part at the path the project's config gives it, present or not.

    A section mapped in place counts at its mapped path, so mapping one makes its part present: the agent moves the
    project and runs `inventory` again until nothing is missing.
    """
    root = project.root
    parts = [
        Part(
            "config",
            CONFIG_FILE.as_posix(),
            (root / CONFIG_FILE).is_file(),
            "Keellay's config: the level and where each section lives",
        )
    ]
    constitution = project.sections["constitution"].path
    parts.append(_file_part(root, "constitution", constitution, "the constitution every role reads first"))
    parts.append(_agents_line(root, constitution))
    product = project.sections["product"].path
    parts.append(_file_part(root, "prd", _in(product, "prd.md"), "the PRD: purpose, users, non-goals, areas"))
    parts.append(_file_part(root, "ideas-index", _in(product, "README.md"), "the index of ideas"))
    if level in _SPECS_LEVELS:
        specs = _in(project.sections["specs"].path, "README.md")
        parts.append(_file_part(root, "specs-index", specs, "the index of living specs"))
    for section, what in (("changes", "open changes"), ("adr", "decisions"), ("lessons", "lessons")):
        path = _in(project.sections[section].path, "README.md")
        parts.append(_file_part(root, f"{section}-index", path, f"the index of {what}"))
    parts.append(_roles(project))
    parts.append(_hook(root, in_git))
    if level in _CI_LEVELS:
        parts.append(_ci(root))
    return parts


def _in(folder: str | None, name: str) -> str | None:
    return None if folder is None else posixpath.join(folder, name)


def _file_part(root: Path, part: str, path: str | None, what: str) -> Part:
    return Part(part, path, path is not None and (root / path).is_file(), what)


def _agents_line(root: Path, constitution: str | None) -> Part:
    what = "the line of AGENTS.md that points every agent to the constitution"
    text = read_text(root / AGENTS_FILE, root) if (root / AGENTS_FILE).is_file() else None
    links = [] if text is None else [target_path(AGENTS_FILE, link) for _, link in links_in(text)]
    return Part("agents-line", AGENTS_FILE, constitution is not None and constitution in links, what)


def _roles(project: Project) -> Part:
    what = "the skills of the four core roles"
    skills = project.roles.skills
    if skills is None:
        return Part("roles", None, False, what)
    names = [role.name(project.roles.prefix) for role in wanted_roles([])]
    present = all((project.root / skills / name / "SKILL.md").is_file() for name in names)
    return Part("roles", skills, present, what)


def _hook(root: Path, in_git: bool) -> Part:
    what = f"a pre-commit hook that runs {CHECK_COMMAND}"
    git_hook = hooks_folder(root) / "pre-commit" if in_git else None
    candidates = ([git_hook] if git_hook is not None else []) + [root / name for name in _HOOK_CONFIGS]
    for candidate in candidates:
        if _runs_the_check(candidate, root):
            return Part("hook", shown(candidate, root), True, what)
    return Part("hook", None if git_hook is None else shown(git_hook, root), False, what)


def _ci(root: Path) -> Part:
    what = f"a CI workflow that runs {CHECK_COMMAND} on every pull request"
    workflows = root / ".github" / "workflows"
    try:
        candidates = sorted(path for path in workflows.iterdir() if path.is_file()) if workflows.is_dir() else []
    except OSError as error:
        raise ListingError(f"{shown(workflows, root)} cannot be listed ({error.strerror})") from error
    for candidate in [*candidates, root / ".gitlab-ci.yml"]:
        if _runs_the_check(candidate, root):
            return Part("ci", shown(candidate, root), True, what)
    return Part("ci", None, False, what)


def _runs_the_check(path: Path, root: Path) -> bool:
    if not path.is_file():
        return False
    text = read_text(path, root)
    return text is not None and CHECK_COMMAND in text
