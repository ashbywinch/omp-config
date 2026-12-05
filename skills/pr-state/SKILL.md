---
name: pr-state
description: |
  Never say a PR is "ready for approval" or "blocked" without running
  `pr-ready` first and reporting what it printed. A ready PR is handed to the
  person; the merge is theirs.
---

# A PR's state

**Goal** — report a PR's readiness from the tool's output, then hand the merge over.
**Scope** — the PR's head, checks, mergeability, threads and draft state.
**Constraints** — never report a state before `pr-threads --wait`; never merge, approve, or arm auto-merge.
**Acceptance** — `pr-ready <n>` prints `READY FOR APPROVAL`.

Report a PR's state only after the reviewer has finished: it is a claim about
someone else's next action.

## Always use the script

Run `pr-threads --wait <pr>` first: it blocks until the reviewer has finished
the current head, so the state is a settled one. Then run `pr-ready <pr>` and
report what it printed. Do not summarise an earlier run: the user's last
message can have changed the answer.

Both tools exit like `grep`: 0 the condition holds (no unanswered thread;
READY FOR APPROVAL), 1 it does not (threads to answer; NOT READY FOR
APPROVAL), 2 the read failed, 3 the PR is merged or closed. Treat a 2 as a
retry — never report it as ready or not ready.

A merged or closed PR is named in one line and exits 3, because it is finished
rather than blocked: its head is behind its base by definition, so printing the
five facts would report a defect that is not one, and a caller reading the code
alone must be able to tell the two apart.

## Five facts, each its own failure

**Never call a PR ready while a fact fails.** The five are separate claims: a
head that is a commit, required checks green, a merge that is clean and current,
answered threads, and a non-draft PR. One failing blocks the PR whatever the
others say. An empty required-check list passes: no check was asked for. The
last line is the tool's, in the failing facts' own words:

```
✓ READY FOR APPROVAL
✗ NOT READY: self-check did not pass (failure)
```

**Behind the base is not ready.** The base is `origin/<base>`, never a local
branch of that name. A PR behind its base is not ready: merging it drops the
base's newer commits. The fix is the branch's: merge the base in, resolve, push,
then ask again.

## What the script cannot decide

- **Reply to every thread; marking resolved follows `skill://pr-loop` §5a.**
  Quote the line at the pushed sha — `git show <sha>:<path> | grep -n` — because
  a bullet added in that push moves every anchor below it.

## Handing the merge to the user

If the repo releases by version (a semver in a version file, a release branch,
a tag), the bump goes in the PR under review, before handoff: one PR with the
change, its tests, its docs and the version. The merge that follows is the
release.

- Derive the number from the diff with semver: breaking change → major, new
  capability → minor, fixes only → patch.
- Check the bump is **committed** before you ask for approval: `git diff --stat
  origin/main...HEAD -- <version files>` must show it in the PR's commits —
  a working-tree diff would count an uncommitted bump that never reaches the
  PR. `<version files>` is wherever that stack keeps the version, plus its
  lockfile if it has one — `package.json` and `package-lock.json`, `Cargo.toml`,
  `pyproject.toml`.

**The merge is not the agent's step.** The house's `merge-when-approved`
workflow (`automerge.yml`, called by tag) merges on the user's approval. Do not
run `gh pr merge`, do not approve, and do not arm or re-arm auto-merge; the
workflow is already the mechanism. A repo where the workflow is absent or not
firing is a bug to report. Never merge by hand. Report readiness and stop.
