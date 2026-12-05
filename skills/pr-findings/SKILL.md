---
name: pr-findings
description: |
  Read every review finding, decide whether it needs a code change or evidence,
  and reply so the reviewer can verify the disposition. Load when a PR has
  findings to answer, or when a review round came back with comments that look
  wrong or contradictory.
---

# Findings

A finding is a reader's report of confusion. The confusion is the code's if they
are right, and the reader's if they are not; either way the code failed to
explain itself. **Never argue with a finding; change the code instead.**

- Make it structural first: a name, a type, a branch, one decision function.
- Use a doc line, comment or test only when the code cannot express the fact.
- Reply with the evidence either way (`§7b`); a silent fix and a bare refusal
  leave the reviewer unable to confirm the disposition.

## 7. Collect All Sources of Findings

Findings can come from multiple places. Read **all of them** before deciding
what to fix. One command fetches every source at once — inline PR comments,
issue comments, and review threads — with FULL comment bodies:

```bash
fetch-pr-findings.sh <n>
```

`fetch-pr-findings.sh` is on PATH (installed with `skill://pr-workflow` by `make
install`). If it is not found, run `make install` in the omp-config repo
first. It fetches all three sources: inline file comments, issue/PR
comments, and review thread comments, never truncated, each with the numeric
id a reply needs. Read the tally it prints first — it marks a person with `*`.
Run it before fixing anything — do not hand-roll the queries: a `reviewThreads`
page or the rendered PR view misses findings, and a missed finding reads to the
user as ignored. If you must query directly, inline comments are
`repos/<owner>/<repo>/pulls/<n>/comments` (numeric `id` per comment) and
unresolved threads are GraphQL `reviewThreads` filtered on `isResolved == false`.

**CRITICAL: Human reviewers (including the user who opened the PR) may leave
inline comments on specific lines of the changed files. The `pulls/<n>/comments`
endpoint is the ONLY place these appear. If you skip them, you miss the user's
feedback entirely.**

## 7b. Reply to every inline comment

After fixing a finding, **reply to the inline comment that raised it** —
one concise line per comment: how it was fixed, or why you disagree. A
silently-resolved comment leaves the reviewer unsure their feedback was
seen. Reply to a thread with:

**Self-verifying replies only.** A reply must let the reviewer confirm the
disposition without re-deriving it. Fixed: name the commit (sha or message)
AND the exact referent — file:line, config key, or doc section — plus the
one check that confirms it. Disagreed (no change): cite the evidence —
source file:line at the pinned version, a config read path, or a command
and its output — that refutes the claim. A bare `Fixed` or `No` is a
non-reply: it carries no referent, so neither bot nor human can verify it,
and the thread reopens the same question it was meant to close.
Pass the reply body as ONE argument — `-f body="…"` from a script, or
`--input` from a file. A body that travels through shell word-splitting
(`set -- $pair`, unquoted expansion) is split into separate arguments and
truncates to its first word — quote the argument, or write the body to a
file and pass it with `--input`.
```bash
gh api repos/<owner>/<repo>/pulls/<n>/comments/<comment-id>/replies \
  -f body="Fixed in <commit-sha> — <file>:<line> now <what changed>; <the one check that confirms it>." 
```

The comment-id is the numeric `id` from `fetch-pr-findings.sh`'s inline
output (`[id:<n>]`) or `pulls/<n>/comments`. A GraphQL node id (`PRRC_…`)
fails there with `404 Parent comment not found`.
For issue comments (not inline), reply with `gh api
repos/<owner>/<repo>/issues/<n>/comments -f body=...`.

**Never mark the thread resolved yourself** — that is `skill://pr-loop` §5a's
permission, not the reply's job. Replying is the agent's half of the cycle;
marking resolved is the reviewer's verdict that the fix answers the finding.
Reply, push, and leave the thread open unless the person granted that
permission.

## 8. Parse AI Review Comments Thoroughly

If the repo has an AI code reviewer (PR-Agent or similar), its review comment contains **multiple distinct sections**. Do NOT rely on counting `<details>` elements — you will miss issues.

| Section | Location in comment | How it reports issues |
|---|---|---|
| **Security concerns** | Table row with 🔒 icon | Inline text AND/OR `<details>` elements |
| **Recommended focus areas** | Table row with ⚡ icon | `<details>` elements (one per finding) |
| **Compliance: Coding Standards** | Below the table as a link | Text: "Violations found" or "No violations" |
| **Compliance: Testing Standards** | Below the table as a link | Text: "Violations found" or "No violations" |
| **Compliance: Documentation Standards** | Below the table as a link | Text: "Violations found" or "No violations" |

**To get all findings, extract the full comment body and look at every section, not just the `<details>` tags.**

```python
# This regex catches ALL finding types:
import re
body = ...  # the full comment body

# 1. Security concerns (may have text outside <details>)
security_match = re.search(r'🔒.*?</td>', body, re.DOTALL)

# 2. Focus area findings (inside <details><summary>)
focus_findings = re.findall(r'<details><summary>(.*?)</summary>', body)

# 3. Compliance lines (below the table, not in <details>)
compliance = re.findall(r'Compliance:.*?<br>(.*?)(?=\n|$)', body)

# 4. ANY text mentioning "security concern", "violation", "issue" in the body
all_issue_text = re.findall(r'(?:violation|issue|concern|suggestion)[^.]*\.', body, re.I)

# 5. Print the FULL body to inspect manually
print(body)
```

**The `re.findall(r'<summary>(.*?)</summary>', body)` approach is NOT sufficient** — it misses security concerns reported as plain text, compliance violations listed outside `<details>`, and any other non-collapsible sections.

**Always print/save the full comment body and read it yourself.** Do not rely on summary extraction.

## 9. Triage Each Finding

For each finding, classify it:

| Finding | Action |
|---|---|
| Security vulnerability | Fix — highest priority |
| Standards violation (coding, testing, docs) | Fix — align with project conventions |
| Self-referential config issue | Ignore — AI reviewing its own config/workflow |
| Pre-existing issue in unchanged code | Fix if quick; otherwise note for follow-up |
| Design preference, style nit, hypothetical risk | Assess severity — most are ignorable |
| Bug in the diff (logic error, race condition) | Fix |

**Fix all actionable findings in the same session.** If you defer any, track them explicitly.

## 11b. The reviewer sees the diff, not the design

The AI reviewer has the changed lines and a summary. It does not have the
codebase's history, the reason the shape is what it is, or the constraint that
forced it. So a comment can be wrong, and two rounds can contradict each other —
flagging a line, then flagging its fix for the opposite property.

Neither a wrong comment nor a contradiction is noise. Both are evidence that the
code surprised a careful reader, and the surprise is the finding even when the
proposed cause is not. Ask what would make someone holding only this diff ask
that question twice:

- Is a fact being inferred here that the code already knows? A walk searching its
  own body for a node it is standing on; a handler re-deriving the request's
  phase; a caller re-parsing what it was handed.
- Is a concept missing — a name, a type, a boundary — so each use reconstructs
  it?
- Or is the comment simply wrong? Then the code is fine, and the reply says why
  with the test or source line that settles it.

A reviewer that rejects a change and then its reversal is describing two
weaknesses of one design. Never propose a third version that answers neither of
them. Never dismiss a
comment because a bot wrote it: the bot stands in for a reader with less context
than you, and that is the reader the code has to work for.

One instance, to show the shape: identity versus span comparison for "is this
the node the function returns". Round one rejected the address, round two
rejected the span. The question was neither — the walk was standing on the
`return` and searching the body for it, so passing the statement kind down
removed both objections at once.

## 11c. Zoom out on every comment

Every comment is evidence of confusion: the code's if the reviewer is right, the
reviewer's if the code is. Either way, zoom out: read the file whole, look at the
big picture, find what is actually confusing, and refactor that.

**A cluster of refutations is the finding.** Two findings on one PR answered
"the code is fine", or three threads on one seam, means the code is hard to see
into: refactor the concept it keeps re-deriving before the next push, then
answer what is left.

`repeat-findings <pr>` lists the hunks a reviewer has already come back to.

## Pitfalls of answering

- **Treating a bot comment as a verdict** — the reviewer holds the diff, not the
  design. A wrong comment, or two that contradict, points at a smell it could not
  name. Fix the smell or refute it with evidence; never churn the code to satisfy
  the sequence (§11b).
- **Refuting a cluster instead of refactoring** — two findings on one PR answered
  "the code is fine", or three threads on one seam, is the code's verdict, not
  the reviewer's: refactor first, then say what is left (§11c).
- **Terse thread replies** (`Fixed` / `No`) — every reply names its
  referent: the commit + file:line (or the evidence that refutes the
  claim). A reply with no checkable referent is a non-reply (§7b).
- **Reply when the thread lands, not when the pass ends.** A finding gets its reply
  the moment it appears: read it, fix or refute it, and post the evidence. Batching
  replies behind the next push leaves the reviewer staring at an unanswered question
  for a whole CI cycle, and it is how a round of findings becomes a wall of them.
  Pushing is what waits for the review to finish; replying never does.
- **Reading only the `<details>` count** — the review comment has findings
  outside the collapsible sections (security table, compliance links);
  read the full body (§8).
- **Assuming all suggestions are from the current run** — stale
  suggestions accumulate; check the latest PR Reviewer Guide (§7).
- **Fixing AI config suggestions** — `.pr_agent.toml`/workflow
  self-reviews are almost never actionable (§9).
- **The review bot has a context budget, and the failure names the wrong thing.** `custom_model_max_tokens` is the model's CONTEXT (set it to the model's real size — a 1M-token model with 128k here made "the required prompt leaves no input capacity" look like a diff-size problem), `max_model_tokens` caps the INPUT so output has room, and "Review response was truncated" means the answer's budget, not the diff. Check the config before splitting a PR.
