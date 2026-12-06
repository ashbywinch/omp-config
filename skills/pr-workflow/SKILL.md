---
name: pr-workflow
description: |
  Create a pull request and hand it to the person who merges it: validate the
  change, commit and push, open it as the bot, and route the rest — the
  description to `skill://pr-description`, the rounds to `skill://pr-loop`, the
  answers to `skill://pr-findings`, readiness to `skill://pr-state`.
---

# GitHub Pull Request Workflow

**Goal** — open a pull request a reviewer can act on.
**Scope** — the branch, the PR body and author, the review handoff.
**Constraints** — open as the bot; never commit on the base branch; never merge or approve.
**Acceptance** — `gh pr view <n> --json author,state` prints the PR open and authored by the bot.

Create a PR, then drive it through review. Works for any repo, with or without
automated AI code review. This is the entry point; the rest is
`skill://pr-description` (the title and body), `skill://pr-loop` (the rounds),
`skill://pr-checks` (the runs), `skill://pr-findings` (what a finding means and
how to answer it), and `skill://pr-state` (ready, and the handoff).

**A PR is not done when it is opened.** The work ends when the loop has no
unanswered thread (`skill://pr-loop`) and the state is ready (`skill://pr-state`).
Do not end the turn after `gh pr create`.

## The desk

When a PR is opened or updated, call `pr-desk ensure <owner/name>` and hand the
author-side loop to the desk. The desk is a top-level agent in its own workspace
under the `pr-desk` project, with its own clone; it ranks the repo's open PRs
and works the chosen one.

**No agent approves or merges.** A review thread is marked resolved only under
`skill://pr-loop` §5a. The repo's `merge-when-approved` workflow merges on the
person's approval. Report it as a bug when it is absent or not firing.

With `PR_DESK=1` you are the desk, which adds one rule. You are the channel to
the person, so the desk's messages reach them; a worker's do not.

## Prerequisites

- `gh` CLI installed and authenticated
- All work committed on a feature branch (not default branch)
- Local branch is up to date with base branch

---

## Always give the link

Every PR, issue, commit, run or file you mention is a **link whose text names
the kind and the number**:

| Thing | Write | Never |
|---|---|---|
| A pull request | `[PR#2](https://github.com/<owner>/<repo>/pull/2)` | `#2`, `PR 2`, the bare URL |
| An issue | `[Issue#3](https://github.com/<owner>/<repo>/issues/3)` | `#3`, the bare URL |
| A commit | `[a1b2c3d](https://github.com/<owner>/<repo>/commit/<sha>)` | `a1b2c3d` |
| A run | `[run 4242](https://github.com/<owner>/<repo>/actions/runs/<id>)` | `4242` |
| A file outside the repo | `[<file name>](<Drive or Notion URL>)` | its path |

This holds on **every surface**, and a summary is not an exception:

- the chat reply — including "five PRs are green, awaiting your approval". Chat
  has no autolink, so the form is required there too;
- the PR description (`pr_description.md`) — see `skill://pr-description` for
  the one form the ticket extractor forces on a PR number;
- every review-thread reply.

An unlinked `#2` is unfindable to whoever reads the message next — on a phone, in
a transcript, hours later. A pasted raw URL is findable but ugly, and it pushes
the sentence it belongs to off the screen. Link the number; never spell the URL
out in prose.

**Where a message spans repositories, the text names the repo too.** Write
`[omp-config PR#189](https://github.com/<owner>/omp-config/pull/189)`, not
`[PR#189](https://github.com/<owner>/<repo>/pull/189)`: a bare number is looked
up in the repository the reader has in front of them, and lands on a 404 when
that is the wrong one. One repo in the conversation means the number alone is
enough.

**Open the link before you send it.** One fetch settles it. When the reader
reports a 404, re-check your own URL first: the link you typed is the first
suspect and their client is the last. "Works for me" is not a diagnosis.

**Self-check before you send.** Scan your own text for `#\d+` that sits outside a
link: each one is the defect this section exists to stop. A list of PR numbers
in a status line is where it happens most — the numbers are known, the links
were not looked up. Then fetch every link once, and fix the ones that 404.

## Part 1: Create the PR

### 1. Change Validation

```bash
git status                                    # must be clean
git fetch origin <base-branch>                # get latest base
git diff <base-branch> --name-only            # every file changed
git log --oneline <base-branch>..HEAD         # every commit
```

Never rely on memory — check the actual diff.

### 1b. Stage only your own files

Use `git add <path>` for each path you edited. In a working tree you share with
other sessions, the catch-all forms are hazards:

- **`git add -A` and `git add .`** stage untracked files too, including another
  agent's work in progress, and put it in your PR under your name.
- **`git commit -a`** stages every *tracked* modification — so it sweeps up
  another session's edits to files you never opened, which is harder to notice
  than a new file appearing in the diff.

### 1c. Commit, then read the commit back

The hooks reformat the whole Python tree, so a commit that stages before
formatting is refused after the formatter rewrote the file — and a refused commit
leaves the head where it was, so the next push sends the old head.

- **Never report a commit from a piped command.** A pipeline's status is its last
  stage's: `git commit … | tail -1` exits 0 when the commit was refused.
- **Keep git's own status**: `git commit -q -m "<subject>"` prints nothing and
  returns git's; inside a pipeline use `${pipestatus[1]}` (zsh) or `PIPESTATUS[0]`
  (bash).
- **Read it back**: `git log -1 --format=%s` prints the subject, and that is what
  you report. The same rule covers a push — `git ls-remote origin <branch>` names
  the head that landed — and a PR create — `gh pr view <n> --json author`.

### 2. Push Feature Branch

```bash
git branch                     # confirm not on base branch
git push -u origin <branch-name>
```

### 3. Write the title and body

Use `skill://pr-description`: the four sections, the first-paragraph test, and
the PATCH procedure for updates.

### 4. Create PR

**Create it as the bot; never export a token to do it.** `gh` here is a shim:
it mints the App token in an agent session and passes through to the user's own
account in their terminal, subagent sessions included. A PR authored as the
human cannot be approved by that human — GitHub greys "Approve" on your own PR.

```bash
gh pr create \
  --title "type: description" \
  --body-file pr_description.md \
  --base <base-branch> \
  --head <branch-name>
rm pr_description.md
```

**Updating the description later — never `gh pr edit`** (Projects-classic
deprecation GraphQL error on some orgs); PATCH instead:

```bash
gh api -X PATCH repos/<owner>/<repo>/pulls/<number> --input body.json \
  --jq '.body[0:60]'   # verify the patch applied
```
`body.json` is `{"body": "<description>"}` with newlines escaped as `\n`
(raw newlines break the JSON).

**Never append to the tail of an existing body.** PR-Agent appends its own
boilerplate (`### PR Type`, Description, File Walkthrough) to the description
after each review. A body edit that concatenates text at the end lands BELOW
that boilerplate — and the reviewer's compliance check reads only the
description portion, so the addition is invisible to it. To add anything,
rebuild the description: fetch the current body; if the boilerplate marker
(`___` followed by `### **PR Type**`) is absent (no review has run yet),
PATCH the whole body directly — otherwise split just before the marker,
insert the new text into the description half, rejoin, PATCH the whole body.

## Constraints

- CAN create PRs, add comments, request reviews
- CANNOT approve or merge PRs
- CANNOT override branch protection rules

## Success Criteria

- The description opens with the problem and the user-visible change, and carries no process history
- The confusion behind every comment (from `skill://pr-findings`) is refactored out of the code
- All CI checks pass
- All actionable reviewer findings are fixed in the same session
- No dead code, backward compatibility shims, or swallowed exceptions
- Agent does NOT need a follow-up session to address review feedback

## Pitfalls of creating a PR

- **A pre-commit hook blocked your commit — never `--no-verify`.** A hook
  that modifies files (a formatter) blocks the commit; the safe recovery
  is to re-stage the hook-modified files and commit again WITH the hook —
  but first verify what the re-stage captured: a blocked commit's
  stash/restore cycle can leave the working tree different from your
  intent, and a blind `git add -A` commits the reverted content silently.
  `--no-verify` also skips the secrets and standards checks. The fix for
  a blocked commit is re-stage + verify the staged diff + re-commit with
  the hook (2026-08-06: a formatter-blocked commit silently shipped a
  reverted fix).
- **An unlinked PR or issue number** — write it as a link (§4).
- **Deleting a branch a workflow references** — never. Before deleting any
  branch, grep `.github/workflows/` for its name. `pr-agent-config`'s role
  and its two false-stale signals are stated in the workflow that pins
  it — read that comment before auditing branches.
