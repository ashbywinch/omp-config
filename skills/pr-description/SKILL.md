---
name: pr-description
description: |
  Write a pull request's title and body for the person using the change: the
  problem, what they will see, what changed, and how it was verified — in words
  the reader already has. Load when opening a PR or updating its description.
---

# The PR description

**Goal** — write a title and body a reader who knows the product but not the plan can follow.
**Scope** — the PR title and body (`pr_description.md`, the PR's description field).
**Constraints** — never `gh pr edit`; never append below the bot's boilerplate; no plan increments or internal shorthand in the title or first paragraph.
**Acceptance** — `gh pr view <n> --json title,body` shows the four sections and a first paragraph with no internal terms.

## The body

The description is for the person using the change, not the author's process.
Open with the problem; say next what they will see different. Every section
answers the problem: what was wrong, what the user sees now, and how the change
removes the cause.

Create a `pr_description.md` with:

- **The problem** — what was wrong or missing, in the user's terms, with the
  measurement that makes it real (the line count, the failing case, the
  concrete result). Not how you found it.
- **What you will see** — the new behaviour: kinds, messages, flags, commands,
  and the concrete counts.
- **What changed** — the code, grouped by concern, one line per area, each
  saying how it removes part of the problem.
- **Verification** — the commands that passed and what the tests pin.

Cut the design history (plan docs hold it), what the PR does not do, follow-up
work, and decision-neutral metrics. A body over ~40 lines needs a plan doc, not
a longer PR.

The first paragraph must use words the reader already has. An internal name —
"the flip", "the switch", a plan increment ("B7-ii") — is not context; it is a
term the description has not taught. Name the concrete thing (the server, the
database, the archive files) and define any new term in the first sentence. The
test: a reader who knows the product but not the plan can follow the opening
paragraph. The title follows the same rule — no plan increments, no internal
shorthand.

**In a PR description, leave the `#` off a pull request number.** This is the one
exception to the rule in `skill://pr-workflow`, because PR-Agent reads any `#N`
in the body as an issue to fetch and a PR number crashes the review.

| What | Write | Why |
|---|---|---|
| Pull request | `[PR 51](https://github.com/<owner>/<repo>/pull/51)` | a `#` here makes the review job fail |
| Issue | `[Issue#3](https://github.com/<owner>/<repo>/issues/3)` | the extractor can fetch it |
| Anything else | name it, don't number it | a placeholder or a run is not a ticket |

## Updating the description later

**Never `gh pr edit`** (Projects-classic deprecation GraphQL error on some
orgs); PATCH instead:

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

## Pitfalls of a description

- **Start with the problem and the user-visible difference.** History, rejected
  designs and non-goals belong in the plan doc. If the body needs a
  "background" section to be understood, rewrite the change or split it.
- **Updating the description** — never `gh pr edit`, and never append at the
  tail: rebuild the description half and PATCH the whole body (above).
