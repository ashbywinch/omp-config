---
name: update-skills
description: |
  Where skills, rules and APPEND_SYSTEM.md live, and how to update them
  correctly. Use when creating or changing a skill, a rule, or the system append.
---

# Update Skills

Skills are the harness's specialised-knowledge files, loaded on demand via
`skill://<name>`. They live in the neighbouring **omp-config** repo, one
folder per skill; the harness reads them through symlinks that `make install`
creates in `~/.omp/agent/`. `skill://<name>` resolves to those installed
links, so an edit to the source is live as soon as it is saved.

## Where things live

| What | Source (edit here, in the omp-config repo) | Installed to (by `make install`) |
|---|---|---|
| Skills | `skills/<name>/SKILL.md` | `~/.omp/agent/skills/<name>/SKILL.md` |
| Rules | `rules/*.md` | `~/.omp/agent/rules/*.md` |
| System append | `APPEND_SYSTEM.md` | `~/.omp/agent/APPEND_SYSTEM.md` |
| Companion tools a skill needs to run | `tools/<name>.sh` | `~/.local/bin/<name>` (PATH) |

## How to update correctly

1. **Write it to the documentation standards.** A skill follows the same rules as
   any doc: `docs/writing-documentation.md` and `docs/documentation-structure.md`.
   Read both before rewriting one.
2. **Edit the source in the repo** — never a file under `~/.omp/agent/` or
   `~/.agent/`. The installed files are symlinks to the repo, so editing
   through them happens to work, but the repo is the canonical, reviewed
   location.
3. **Follow the format**: YAML frontmatter (`name` — kebab-case, matching the
   folder — and `description`) then markdown. One skill per concern. Domain
   skills reference a mechanics skill (e.g. `skill://notion-database-management`)
   rather than inlining its content — a second copy of the same mechanics is
   the anti-pattern.
4. **`make install` in the omp-config repo** after adding, renaming or deleting a skill, to
   refresh the symlinks and drop the entry of a deleted one. Editing an existing one needs nothing.
5. **When a skill crosses its size target, refactor it — never trim it.** A
   skill over ~150–200 lines / 32 KiB is carrying a second task: move that task
   into its own skill (one task per skill), link the two, and keep every rule.
   The size test is the signal to split; a rule deleted to make a number is a
   lesson lost.
5. **Commit and push** on a branch with a PR, like any repo — never commit to
   main.

## When a lesson becomes a skill

The `skill://learn-from-this-session` flow decides *what* to codify; this
skill is the mechanics for *how*. A lesson earns a skill when it would
prevent a repeated mistake or cut real investigation time. Translate it into
a generic principle first — no codebase-specific file names or project
jargon in the rule itself (a Notion-relational quirk belongs in
`notion-database-management`, not in a repo's standards).

Then pass the **placement test**: who needs this information, and where will
they stand when they need it? Shared operations — updating an installed tool,
harness behaviour, cross-repo conventions — belong in a harness skill HERE.
A tool repo's own docs are invisible to client-repo agents, which load their
own repo's context and never another repo's `AGENTS.md`. Project internals
stay in the project.

## Anti-patterns

✗ editing `~/.omp/agent/skills/...` directly without `make install` — the
next install refreshes the symlink and the edit is silently lost.
✗ inlining the same mechanics (auth flows, API shapes, property types) into
every domain skill — update the one mechanics skill and reference it.
✗ deleting rules, examples or caveats from a skill to get under the size gate —
split the skill by concern instead (see the size rule above).
✗ a skill that tells the reader to `curl <url> | bash` a companion script —
materialise it via `make install` (see the Companion tools row above) and
reference the installed command (docs/writing-documentation.md: distribute
runnable code through the deployment mechanism).
✗ shell inside a skill for the agent to execute (`cp a b && cmd`, `cmp -s a b`,
a pipeline) — put the mechanics in the script the skill names; the skill says
which command to run and what to do with its output.
✗ a skill that restates a tool's decision as prose (a table of "if live = X
run Y") — make the tool decide and print the next step, then tell the agent to
run it and follow that output; a hand-kept table drifts from the tool and makes
the agent re-derive what the tool already knows.
✗ machine-specific source paths (`~/Documents/...`, `/home/<user>/...`)
in skills or the Where-things-live table — they resolve only on one
machine; use repo-relative paths (docs/writing-documentation.md: never
reference machine-specific paths).
✗ embedding per-release facts in a skill (a version, a tag pin, a
"latest" claim) — they rot silently and nothing detects it; teach the
lookup that resolves the current value at run time instead, and put the
version only in the verification step's expectation. The lookup, concretely:
`VER=$(gh release view --repo <owner>/<repo> --json tagName -q .tagName)` —
the version literal then appears once, as the expected output of the check.
✓ edit `SKILL.md` in omp-config → `make install` → branch + PR.
