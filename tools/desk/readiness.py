"""The one place that decides whether a PR is ready, from records a caller read."""

from __future__ import annotations

from tools.desk.model import (
    Check,
    Fact,
    MergeState,
    PullRequest,
    Reading,
    Thread,
    Verdict,
    absent,
)


def evaluate(reading: Reading) -> Verdict:
    """Whether the PR is ready, over the one set of records it is handed.

    ``checks`` are the latest run per name, as ``Checks.on`` returns them.
    ``threads`` are the unanswered ones; answering the definition is
    ``tools.desk.threads.unanswered``, and ``me`` stays the caller's.
    """
    pull = reading.pull
    facts = [
        _head(pull),
        _checks(reading.contexts, reading.checks),
        _merge(reading.merge),
        _threads(reading.threads, reading.unresolved),
        _draft(pull),
    ]
    return Verdict(ready=all(fact.ok for fact in facts), facts=facts)


def _head(pull: PullRequest) -> Fact:
    """A head that is not a commit sha cannot be read or merged."""
    if absent(pull.head):
        return Fact(name="head", ok=False, detail="no head sha")
    return Fact(name="head", ok=True, detail=f"head {pull.head[:12]}")


def _checks(contexts: list[str], checks: list[Check]) -> Fact:
    """Every run on the head passed, and every required context has a run.

    ``contexts`` is what the base branch requires and ``checks`` is the newest
    run per name. A context adds a run that must exist; it never excuses a run
    that failed. No runs at all means nothing was verified, which is a failure:
    a broken CI and a green one must not look the same.
    """
    if not checks:
        return Fact(name="checks", ok=False, detail="no check ran on this head")
    runs = {check.name: check for check in checks}
    broken = [
        f"{check.name} did not pass ({check.conclusion or check.status})"
        for check in checks
        if not check.passed
    ]
    broken += [
        f"{name} has no run on this head"
        for name in sorted(set(contexts))
        if name not in runs
    ]
    if broken:
        return Fact(name="checks", ok=False, detail="; ".join(broken))
    if not contexts:
        return Fact(
            name="checks",
            ok=True,
            detail=f"{len(checks)} run(s) passing; no context is required",
        )
    return Fact(
        name="checks",
        ok=True,
        detail=f"{len(checks)} run(s) passing, including {len(set(contexts))} required",
    )


def _merge(merge_state: MergeState) -> Fact:
    """No conflict and not behind; the approval gate is not a merge failure.

    The base is on the record because `Merge.state` refuses to produce one
    without it, so this fact never has to name a missing base or head.
    """
    origin_base = f"origin/{merge_state.base}"
    if not merge_state.merges:
        return Fact(name="merge", ok=False, detail=f"conflicts with {origin_base}")
    if merge_state.behind:
        return Fact(name="merge", ok=False, detail=f"behind {origin_base}")
    return Fact(name="merge", ok=True, detail=f"merges cleanly into {origin_base}")


def _threads(threads: list[Thread], unresolved: int) -> Fact:
    """A thread whose last voice is not mine is open work.

    ``unresolved`` is GitHub's count of threads nobody has resolved. It does not
    fail this fact: answering is the author's work and resolving is the
    reviewer's verdict. The merge gate counts the second, so a ready verdict
    names it rather than reporting nothing outstanding.
    """
    pending = f"{unresolved} unresolved" if unresolved else "none unresolved"
    if threads:
        return Fact(
            name="threads", ok=False,
            detail=f"{len(threads)} unanswered thread(s), {pending}",
        )
    return Fact(name="threads", ok=True, detail=f"no unanswered threads, {pending}")


def _draft(pull: PullRequest) -> Fact:
    """A draft is not yet asking for review."""
    if pull.draft:
        return Fact(name="draft", ok=False, detail="the PR is a draft")
    return Fact(name="draft", ok=True, detail="not a draft")
