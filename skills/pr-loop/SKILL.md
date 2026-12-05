---
name: pr-loop
description: |
  Drive a PR through review rounds until it is clean: wait for the review of the
  current head, answer every thread, push once, and repeat only when an answer
  needed a code change. Load after opening a PR, or before deciding whether to
  push again. How to answer a finding is `skill://pr-findings`.
---

# The review loop

The reviewer reviews every push. One pass per review, in this order:

1. Land every code change first.
2. Run `pr-threads <pr>`. Answer every thread on the current head
   (`skill://pr-findings`).
3. Push once.
4. Run `pr-threads --wait <pr>`. Answer the batch it lists.
5. Push again only when an answer needed a code change.

A watcher that exits with `NEW THREADS` has work for you now. It never waits for
a thread to be resolved.

## Part 2: Post-Creation — Monitor Checks

### 5. Wait for Checks to Complete

CI usually takes 1-3 minutes. If AI code review is configured, it takes 3-5 minutes (longer for large PRs).

**Never cancel a running check.**
A run that appears stuck may still be progressing. The GitHub API's `updatedAt` field can lag behind actual progress — treat it as a loose indicator, not a reliable heartbeat.

To check real progress without cancelling:

```bash
# List check statuses — poll every 30s
gh pr view <number> --json statusCheckRollup \
  --jq '.statusCheckRollup[] | "\(.workflowName): \(.status) \(.conclusion)"'

# If you need finer detail, inspect step-level jobs for a specific run
gh api repos/<owner>/<repo>/actions/runs/<run-id>/jobs \
  | python3 -c "import json,sys; d=json.load(sys.stdin); [print(f'{s[\"name\"]}: {s[\"status\"]}') for j in d['jobs'] for s in j['steps']]"
```

**Investigate a stalled review before cancelling it.** A review still running after 10 minutes, with no step-level progress for 5, has something stuck behind it.

**Read the logs from the GitHub API endpoint, not the CLI.** `gh run view <run-id>
--log` prints nothing at all for some runs — re-runs, and jobs that failed
inside a step — while the logs exist and are complete. The endpoint that always
serves them returns a zip. Fetch and unpack it with
`skill://pr-workflow/scripts/fetch-run-logs.sh <owner/repo> <run-id>`. Then read
the failing step's file.

**Never report "no logs" while the zip endpoint is untried.** An empty `gh`
result says nothing about whether a log exists, so that report is a finding.
Fetch the zip with `skill://pr-workflow/scripts/fetch-run-logs.sh` and read it,
or state what you found.

### 5a. Never mark a thread resolved without explicit permission

A review thread belongs to the person who opened it. Marking it resolved is
their statement that the point is settled — not the author's, and not an
agent's.

- **Reply, fix, push.** Then leave it open.
- **Mark a thread resolved only with explicit, PR-scoped permission.** The
  person may authorise marking threads resolved on one named PR. That
  permission covers that PR in the current session; it does not cover another
  PR or a later session. Name the PR in the reply before marking; if the
  request does not name one, ask which PR.
- **"Resolve" means "fix" until the fixes are obvious.** A request to
  "resolve the threads" can mean "fix the findings" or "mark the threads
  resolved". If a finding has no fix, or the fix is not pushed and verified,
  it means fix it and leave the thread open. Marking a thread resolved is the
  second reading; it needs the PR-scoped permission above.
- **Mark only threads your reply answers.** Never mark an unanswered thread
  resolved.
- **Clearing a merge gate is not permission.** If a gate wants resolution,
  the reviewer's click is the permission; an agent that marks threads
  resolved to unblock has removed the human check.
- Marking a thread resolved hides the reply that came after it and removes the
  judgement from the person who made the point. A thread shows as
  `outstanding` precisely because somebody has not yet agreed it is done.

### 5b. Never Push While a Review Is in Flight, and Never Rebase Mid-Review

A push re-triggers the AI review (`synchronize`). Pushing mid-run discards the
in-flight run's review — a full generation already burned — and splits the
review of its findings from the review of your fixes.

**Never rebase a branch under review.** The reviewer is incremental: it reviews
the commits since the last one it reviewed, found by ancestry. A rebase rewrites
every id, so the whole branch reads as new and every finding is raised again
with a new comment, because the lines moved.

Catch up with `gh pr update-branch` (a merge commit) or `git merge
origin/<base>`. Rebase once, before the first review; after that push ordinary
commits, and expect a full re-review when a rebase is unavoidable.

The loop, one push per pass:

1. Push once, then **wait for the run to finish** (poll step-level status).
2. Read the review it posts — it will probably have comments.
3. Fix those findings **together with your local changes**, run lint + tests,
   commit once.
4. Push once — the next review covers the whole change in one pass.

Never push while a pr-review check is in flight: every push costs a full
review generation, so batch fixes.

### 5c. Skipping the AI Review (`/skip`) — only on explicit user request

A human posting `/skip` as a PR comment opts that PR out of the AI review
(supported by the house pr-agent setup: `skip_commands` in `.pr_agent.toml`,
and the check-review step passes on a skip instead of failing with "no
comments posted"). This is a **deliberate opt-out only — do NOT use it on
your own initiative**. Use it only when the user explicitly asks to skip
the review on a specific PR (e.g. a trivial mechanical bump where review
adds nothing, and the user says so). The default is that every PR gets
reviewed; a skipped review is a decision the user makes, not the agent.

### 6. When Checks Fail

CI failures:

```bash
# Get failure details
gh run view <run-id> --log 2>&1 | grep -E "FAILED|Error:|error:" | head -20
```

- **Lint failure** — fix locally with `ruff check --fix .`, never guess
- **Test failure** — read the error message, reproduce locally
- Fix locally, run the full suite, push

## Part 4: Iterate

### 10. Fix, Commit, Push

```bash
# 1. Fix the issue
# 2. Run lint AND tests before pushing
cd <repo-root>
ruff check .                          # lint
pytest -x                             # tests (or specific test file)
# 3. Commit and push
git add -A
git commit -m "type: description of fix"
git push origin <branch>
```

**Always run lint and tests locally before pushing.** CI takes minutes per cycle. Broken pushes waste time.

**Work in the branch's own worktree.** The default checkout may sit on another
branch, so a claim about the code would describe something the PR does not
contain.

**Read what you changed whole before the push.** Zoom out from the diff and read
it as a reader meets it, then fix what that shows (`skill://pr-findings` §11c).

**The reviewer reads the house standard, never a repo's copy.** A repo's copy goes
out of date, and that is a defect to fix rather than a claim to refute. Diff the
two, update the copy, and the finding stops for every later PR
(`docs/standards-deployment.md`).

### 11. Verify Next Round

After push, checks trigger again automatically (if configured). Wait for completion, then:

1. **Wait for the review of this head, then ask what still needs an answer.**
   `pr-threads --wait <pr>` blocks until the reviewer has finished for the
   current head, then lists every thread it prints as UNANSWERED — including one
   you replied to earlier that the reviewer followed up on. A push starts a new
   review, so reading the threads before it lands reports a clean PR that is
   about to have findings; exit 1 means a thread is unanswered, so the PR is not
   ready to report, however green the checks are. Exit 2 is a failed read:
   retry it, do not report it as either verdict.
2. Re-read the review comments — the persistent review will be updated
3. Confirm the specific finding you fixed is no longer reported
4. Check for ANY new findings that may have been uncovered
5. Repeat until `pr-threads` prints nothing and the review reports "No security
   concerns" and "No major issues/detected"

### 12. Know When to Stop

The AI may keep finding new issues on each round (especially compliance nits). Stop iterating when:

- All **security concerns** are resolved
- All **actual bugs** are fixed
- Remaining findings are stylistic preferences, pre-existing issues, or config self-reviews
- A human reviewer would approve the PR as-is

## Before you report a PR's state

Run `pr-ready <pr>` and report what it printed. Answer every thread
`pr-threads <pr>` lists; marking resolved follows §5a. What each fact means and
what to do about a failed one is `skill://pr-state`.

## Pitfalls of the round

- **Count replies by who spoke last, not by how many comments.** The bot posts under its own login (this repo: `github-actions`, not `github-actions[bot]`), and the agent's replies appear under the token's login, which is not the repo owner's — so `totalCount < 2` and `author != <owner>` both report answered threads as unanswered and vice versa. Unanswered means: the last comment on the thread is the bot's.
- **Push and watch in one foreground command — never background it.**
  `git push … && watch-pr.sh <pr> [required-check]` blocks until the watcher
  prints `READY <sha>` (every run complete, the required check green, the head
  unchanged, the reviewer's last voice not on a thread) or `NEW THREADS n`; that
  line is the report. A backgrounded watcher is not a mechanism — its
  notification can arrive late or not at all, and a forgotten job looks
  finished. If you cannot wait this turn, say which check is still running and
  check it next turn.
- **A watcher that exits with work in hand** — answer it now; the tool's contract
  is above and in `skill://pr-findings`.
- **Cancelling runs prematurely** — checks take minutes and `updatedAt`
  lags; investigate step-level status before cancelling (§5).
- **Pushing while a review is in flight** — wait-read-fix-push, one push
  per pass (§5b).
- **Pushing without local lint/tests** — each CI cycle costs minutes; run
  the suite locally first (§10).
- **Calling a push done without re-reading the threads** — a green check says
  nothing about a comment. Run `pr-threads <pr>` after every push; the reviewer
  adds findings a round at a time, and the unread one is the one that mattered.
- **Treating a cancelled check as either verdict** — cancelled means superseded
  by a newer run; the head's newer run is the answer.
- **A `pr-review` run failing with `Failed to parse AI prediction`** — that is
  the model's own output, not your diff; re-run the job once and report it only
  if it recurs.
- **Posting `/skip` on your own initiative** — the review-skip command is
  a user decision, never the agent's; only use it when the user explicitly
  asks (§5c).
