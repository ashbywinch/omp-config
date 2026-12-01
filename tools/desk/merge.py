"""Whether a head merges into its base, and whether it is behind it."""

from __future__ import annotations

from collections.abc import Callable

from tools.desk.errors import SourceUnknown
from tools.desk.github import Github
from tools.desk.model import MergeState, PullRequest, absent
from tools.desk.wait import Wait


class Merge(Github):
    """Reads a pull request's merge state, waiting for GitHub to compute it.

    ``mergeStateStatus`` is GitHub's answer about the pull request itself: the
    service that performs the merge works it out against the current base. It is
    computed asynchronously, so a head pushed a moment ago answers ``UNKNOWN``.

    ``UNKNOWN`` is not a verdict. The read waits for GitHub to finish, re-reading
    the pull at ``Wait.interval_s`` for up to ``Wait.budget_s`` of elapsed time,
    and raises when the budget runs out: a merge nobody computed is not a merge.
    """

    _CONFLICT = "DIRTY"
    _BEHIND = "BEHIND"
    _UNKNOWN = ("UNKNOWN", "-")

    def __init__(self, repo: str, timeout: int = 30, wait: Wait = Wait()) -> None:
        super().__init__(repo, timeout)
        self.wait = wait

    def state(
        self, pull: PullRequest, reread: Callable[[], PullRequest] | None = None
    ) -> MergeState:
        """The pull's merge state, or ``SourceUnknown`` when GitHub cannot say.

        ``reread`` supplies a fresh pull while GitHub is still computing; without
        it, an unknown state raises immediately. ``pull`` is the record the
        caller already read, so the first question costs no request.

        The budget is elapsed time, not the sleeps asked for: a sleep that runs
        long spends it, and the message names the time actually spent.
        """
        if absent(pull.base):
            raise SourceUnknown(f"no base branch to prove {pull.slug} against")
        if pull.finished:
            # A merged or closed pull has no merge question left, and GitHub
            # stops computing one; the caller reports its state instead.
            return MergeState(base=pull.base, merges=True, behind=False)
        started = self.wait.clock()
        current = pull
        while True:
            state = self._from_status(current)
            if state is not None:
                return state
            waited = self.wait.clock() - started
            if reread is None or waited >= self.wait.budget_s:
                raise SourceUnknown(
                    f"GitHub has not computed the merge state for {pull.slug} yet "
                    f"(waited {waited:.0f}s)"
                )
            self.wait.sleep(self.wait.interval_s)
            current = reread()

    def _from_status(self, pull: PullRequest) -> MergeState | None:
        """The state ``mergeStateStatus`` names, or None while it is unknown."""
        if pull.merge_state in self._UNKNOWN:
            return None
        return MergeState(
            base=pull.base,
            merges=pull.merge_state != self._CONFLICT,
            behind=pull.merge_state == self._BEHIND,
        )
