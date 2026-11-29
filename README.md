# omp-config — the house conventions

The canonical configuration for the OpenCode/omp agent harness: **skills**
(the specialised-knowledge files loaded via `skill://<name>`), **rules** (the
trigger rules), the **standards** (`standards/` — the canonical code-repo
standards — and `docs/` — the standards that govern omp-config itself), and
the system prompt append (`APPEND_SYSTEM.md`). It is the source repo for the
house's conventions — `make install` symlinks everything into `~/.omp/agent/`
(and rules into `~/.agent/rules/`), and the repo-scaffold skill copies the
standards into every new project repo.

## Quick start

```bash
make setup      # symlink rules/skills/APPEND_SYSTEM + install git hooks
make install    # re-symlink after an edit, prune retired skills/rules
make test       # repo self-check: every doc link resolves, every skill is well-formed
```

## Where things live

| Path | What it is |
|---|---|
| `skills/<name>/SKILL.md` | Skills — loaded on demand via `skill://<name>`; one folder per skill |
| `rules/*.md` | Trigger rules (greeting, session-start, fail-fast, …) |
| `docs/PRD.md` | Requirements — JTBD, personas, constraints, the overarching goal |
| `docs/writing-documentation.md` | The documentation standard — what good documentation is (from `skill://write-documentation`) |
| `docs/documentation-structure.md` | The doc folder-structure standard — the required doc set (PRD/TECHSPEC/PLAN) |
| `docs/standards-deployment.md` | How the standards reach new repos |
| `standards/coding-standards.md` | The canonical coding standard — scaffolded into code repos, not applicable to omp-config itself |
| `standards/testing-standards.md` | The canonical testing standard — scaffolded into code repos, not applicable to omp-config itself |
| `standards/ux-standards.md` | The canonical UX standard — scaffolded into code repos, not applicable to omp-config itself |
| `profiles/` | User profile |
| `APPEND_SYSTEM.md` | The system-prompt append |
| `tools/check_docs_links.py` | Contract checks, asserted by `tools/tests/` |
| `tools/generate_tree.py` | Notion structure tree generator (mirror-safe, superseded section) |
| `tools/desk/` | The PR library: the records, and one reader per GitHub concern |
| `tools/pr_threads.py` | `pr-threads` — the unanswered review threads; a console script |
| `tools/pr_ready.py` | `pr-ready` — the facts a ready PR must hold; a console script |
| `tools/pr_desk_watch.py` | `pr-desk-watch` — what the session owning a PR is told; a console script |
| `docs/desk-watcher.md` | How the watcher decides what to send |
| `tools/gh-app-shim` | GitHub App auth shim for `gh` — omp uses the app token, your terminal uses your creds (`make install-gh-shim`) |
| `tools/secrets.template` | Template for `~/.secrets` — copy, fill, `chmod 600`; never commit values |
| `.pr_agent.toml` | The review bot's context (`repo_context_files`) and instructions |

## The PR tools install as console scripts

`make install` installs `pr-threads`, `pr-ready` and `pr-desk-watch` with
`uv tool install --editable .`, not as symlinks. Each is a console script over
`tools/desk/`, and the editable install links this checkout into the tool's own
venv: an edit to the library is live for the installed tool without
reinstalling, and no tool imports another by path. Every other tool in `tools/`
still installs as a symlink to its file.

`uv` must be on PATH. Run a PR tool from any directory:
`pr-ready <number> --repo <owner/name>`.

## GitHub App auth for gh (omp vs your terminal)

omp shells out to `gh` for GitHub work. The `tools/gh-app-shim` makes an
**agent session** authenticate as the **omp-harness GitHub App**, while your
own terminal keeps your personal credentials:

- **agent process** — `OMP_GIT_IDENTITY=bot` → mint a fresh app installation
  token, override any inherited `GH_TOKEN`/`GITHUB_TOKEN` (a user token must
  not leak into agent calls), export `GH_TOKEN` for that call, exec real `gh`
- **otherwise** (your terminal, scripts, cron) → pass through to real `gh`

The flag is exported once, by the daemon (`~/.paseo/start.sh`), and inherited by
everything below it: the OpenCode servers, their sessions, subagents, and every
shell those spawn. One export therefore covers every agent process, at any
depth, and the shim reads only that flag.

Keying on one flag rather than on host markers is what makes it hold for a
subagent, which carries no agent id, and for any other agent host, which would
carry none of this harness's variables.

A PR opened by the human's account cannot be approved by that human: GitHub
greys out **Approve** on your own PR, and the approval is the one action the
desk's gate cannot supply. The same predicate gates `tools/git-app-shim`
(commits and pushes), so both halves of a session agree.

**No literal secret, anywhere.** The only secret is the App private key, at the
path in `GITHUB_APP_KEY_FILE` (`chmod 600`, outside the repo). The shim mints a
token per call from it — so no token is stored, none can go stale, and no
tracked file, shell profile or daemon env holds a value to leak. The app id and
installation id are public identifiers and live beside it in `~/.secrets`
(`GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`), sourced by the shim at runtime
— so it works under the Paseo daemon and a bare terminal alike.

Verify the identity in a shell started the way an agent's is:

```bash
env OPENCODE=1 zsh -c 'gh auth status'   # Active account: omp-harness[bot]
zsh -c 'gh auth status'                  # Active account: you
```

New machine: `make install-gh-shim` symlinks the shim to `~/.local/bin/gh`
and creates `~/.secrets` from `tools/secrets.template` if missing. Fill in
the values and `chmod 600 ~/.secrets`. Keep the private key at the path in
`GITHUB_APP_KEY_FILE`, `chmod 600`, never commit it.

## Updating a skill or rule

1. Edit the file in this repo (never `~/.omp/agent/...` — those are symlinks).
2. `make install` to refresh the symlinks, and to drop the entries of skills and rules the repo no longer has. OpenCode reloads skill content as it changes; restart only if a skill does not appear.
3. Branch + PR, like any repo — never commit to main.

See `skill://update-skills` for the full process, including when a lesson
earns a skill.
