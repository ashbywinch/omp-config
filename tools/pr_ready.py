#!/usr/bin/env python3
"""Prove a PR's state before anyone calls it ready.

    pr-ready <pr> [--repo owner/name] [--me login]

Exit status follows `grep`: 0 the PR is ready, 1 it is blocked, 2 the read
failed, 3 the PR is merged or closed — there is nothing left to ready. `readiness.evaluate` decides from records; this file only gathers them
and prints the verdict.

Procedure: `skill://pr-state`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tools.desk.checks import Checks
from tools.desk.contexts import Contexts
from tools.desk.errors import SourceUnknown
from tools.desk.identity import answering_login
from tools.desk.merge import Merge
from tools.desk.model import PullRequest, Reading, Verdict
from tools.desk.pulls import PullRequests
from tools.desk.readiness import evaluate
from tools.desk.repository import Repository
from tools.desk.threads import Threads, unanswered

def next_step(verdict: Verdict, unresolved: int = 0) -> str:
    fixes = {
        "head": "push the head, or read the PR again",
        "checks": "run the failing check again, or fix what it reports",
        "merge": "merge the base in and resolve the conflict, then push",
        "threads": "answer every thread the reviewer opened, and resolve none of them",
        "draft": "mark the PR ready for review",
    }
    broken = [fixes[fact.name] for fact in verdict.facts if not fact.ok]
    if not broken:
        if unresolved:
            # Approved and green is not mergeable while a thread is unresolved:
            # the merge gate counts those, and only a person closes one.
            return (f"hand it over — {unresolved} thread(s) still to resolve "
                    "before the merge")
        return "hand it over: the merge is the user's to make"
    return "blocked — " + "; ".join(broken)


def report(pull: PullRequest, verdict: Verdict, unresolved: int = 0) -> str:
    lines = [f"PR {pull.number} ({pull.repo}) @ {pull.head[:12] or 'unknown'}"]
    lines += [
        f"  {fact.name:7} {'ok   ' if fact.ok else 'FAIL '} {fact.detail}"
        for fact in verdict.facts
    ]
    verdict_word = "READY" if verdict.ready else "BLOCKED"
    lines += [f"{verdict_word}: {next_step(verdict, unresolved)}"]
    return "\n".join(lines)


def read(number: int, repo: str | None, me: str) -> Reading:
    """The five records a verdict needs, or ``SourceUnknown`` if one cannot be read.

    Every read is in one function because a verdict is only worth deciding on a
    complete set: one failure here is what turns "not ready" into "not known".
    """
    pull = PullRequests(repo or Repository().current()).view(number)
    slug = pull.repo
    all_threads = Threads(slug).all(number)
    return Reading(
        pull=pull,
        threads=unanswered(all_threads, me),
        unresolved=sum(1 for thread in all_threads if not thread.resolved),
        checks=Checks(slug).on(pull.head),
        contexts=Contexts(slug).required(pull.base),
        merge=Merge(slug).state(
            pull, reread=lambda: PullRequests(slug).view(number)
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pr", type=int, help="pull request number")
    parser.add_argument("--repo", default=None, help="owner/name (default: this checkout)")
    parser.add_argument("--me", default=None, help="login whose reply answers a thread")
    args = parser.parse_args()

    me = args.me or answering_login()
    try:
        reading = read(args.pr, args.repo, me)
    except SourceUnknown as exc:
        print(f"pr-ready: {exc}", file=sys.stderr)
        return 2

    if reading.pull.finished:
        # Facts about a merged PR are noise: its head is behind main by
        # definition, so the merge fact would report a defect that is not one.
        print(f"PR {reading.pull.number} ({reading.pull.repo}) is "
              f"{reading.pull.state} — nothing to ready")
        return 3

    verdict = evaluate(reading)
    print(report(reading.pull, verdict, reading.unresolved))
    return 0 if verdict.ready else 1


if __name__ == "__main__":
    sys.exit(main())
