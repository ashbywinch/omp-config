---
name: pr-checks
description: |
  Watch a pull request's checks and read a failure without cancelling a live
  run: status, step-level jobs, and the log zip when `gh run view` prints
  nothing. Load when a PR's checks are running or a run failed.
---

# A PR's checks

**Goal** — get every required check to a completed, successful state.
**Scope** — GitHub Actions runs and check-runs on the PR's head.
**Constraints** — never cancel a running check; never report "no logs" while the zip endpoint is untried.
**Acceptance** — `gh pr view <n> --json statusCheckRollup` shows every required check `completed`/`SUCCESS`.

## 5. Wait for Checks to Complete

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

## 6. When Checks Fail

CI failures:

```bash
# Get failure details
gh run view <run-id> --log 2>&1 | grep -E "FAILED|Error:|error:" | head -20
```

- **Lint failure** — fix locally with `ruff check --fix .`, never guess
- **Test failure** — read the error message, reproduce locally
- Fix locally, run the full suite, push — see `skill://pr-loop` §5b for the one-push-per-pass rule

## Pitfalls of a check

- **Cancelling runs prematurely** — checks take minutes and `updatedAt`
  lags; investigate step-level status before cancelling (§5).
- **Treating a cancelled check as either verdict** — cancelled means superseded
  by a newer run; the head's newer run is the answer.
- **A `pr-review` run failing with `Failed to parse AI prediction`** — that is
  the model's own output, not your diff; re-run the job once and report it only
  if it recurs.
- **Fetching logs with `gh run view --log` and calling it empty** — fetch the
  REST zip with the script above; an empty CLI result is not "no logs".
