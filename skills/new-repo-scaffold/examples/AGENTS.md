# AGENTS.md — <project>

Instructions for AI agents working in this repo. This is the bootloader, not
the operating system: it holds only what is genuinely relevant to 100% of
agents here. Anything a subset needs lives in the doc or skill this tree
links to.

## Quick start

- `make install` — the one-shot: deps, `.env`, hooks, and any toolchain in `.tools/`.
- `make test` — the gate: lint + typecheck + tests.
- `make check` — lint + typecheck; the same command the pre-push hook runs.
- NEVER run ad-hoc build/test commands for these — use `make`.

## Where things live — decision tree

| Task | Route to |
|---|---|
| What commands the tool has / how to run an operation | `<tool> --help` — the CLI is the command index; not `make`, not README |
| What this repo is for — JTBD, personas, constraints | `docs/PRD.md` |
| How the software is built | `docs/TECHSPEC.md` |
| What's being built, in what order | `docs/PLAN.md` |
| Coding standard (design principles, toolchain gates) | `docs/coding-standards.md` |
| Testing standard | `docs/testing-standards.md` |
| UX standard | `docs/ux-standards.md` |
| UX spec | `docs/UX.md` |
| Documentation standard (what good documentation is) | `docs/writing-documentation.md` |
| Doc folder structure | `docs/documentation-structure.md` |

Read the relevant doc before changing behavior. `README.md` is the human entry point; this file is the agent entry point — agent-facing operational detail stays here or in a linked doc, never in README. The Makefile is build/release only; tool operations come from `<tool> --help`.

## Tool selection

| Task | Use |
|---|---|
| Load a skill or rule | `skill://<name>` / `rule://<name>` |
| Read a doc, skill, or directory | `read` |
| Locate files or search text | `glob` / `grep` |
| Edit a file | `edit` (surgical) / `write` (create/replace) |
| Verify the repo | `make test` |

## Testing rules

- ALWAYS use `make` targets; NEVER construct ad-hoc test commands.
- `make test` is the gate.

## Secrets

- Real secrets live in the shell environment — never in code, docs, or logs.
- In shell: `test -n "$VAR"` to check a variable — NEVER `echo $VAR` (leaks).

## Git workflow

- NEVER commit to main. Branch off main, PR required, protected main.
