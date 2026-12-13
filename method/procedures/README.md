# Procedures

Step-by-step instructions that any agent can follow, with the CLI doing the deterministic parts.

| Procedure | What it does | Status |
|---|---|---|
| [role-generation.md](role-generation.md) | Gives a project its role skills: settings agreed with the owner, `keellay roles scaffold`, project sections filled from evidence, `keellay check`; and keeps them current with `keellay roles upgrade` | draft |
| [brownfield.md](brownfield.md) | Moves an existing project onto the method: `keellay inventory` gives what it holds and what is missing, the agent gives each artifact a verdict (keep, convert or archive) and each section a place (mapped in place or moved), the owner says yes before anything is written, and the move ends when nothing is missing and `keellay check` passes | draft |

Planned: merging a delta into living specs, closing a change (fresh-context review).
