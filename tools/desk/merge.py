"""Whether a head merges into its base, and whether it is behind it."""

from __future__ import annotations

import time
from collections.abc import Callable

from tools.desk.errors import SourceUnknown
from tools.desk.github import Github
from tools.desk.model import MergeState, PullRequest, absent


class Merge(Github):
    """Reads a pull request's merge state, waiting for GitHub to compute it.

    ``mergeStateStatus`` is GitHub's answer about the pull request itself: the
    service that performs the merge works it out against the current base. It is
    computed asynchronously, so a head pushed a moment ago answers ``UNKNOWN``.

    ``UNKNOWN`` is not a verdict. The read waits for GitHub to finish, re-reading
    the pull at :attr:`interval_s` for up to :attr:`wait_s`, and raises when the
    budget runs out: a merge nobody computed is not a merge.
    """

    _CONFLICT = "DIRTY"
    _BEHIND = "BEHIND"
    _UNKNOWN = ("UNKNOWN", "-")

    def __init__(
        self,
        repo: str,
        timeout: int = 30,
        wait_s: float = 30.0,
        interval_s: float = 3.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(repo, timeout)
        self.wait_s = wait_s
        self.interval_s = interval_s
        self.sleep = sleep

    def state(
        self, pull: PullRequest, reread: Callable[[], PullRequest] | None = None
    ) -> MergeState:
        """The pull's merge state, or ``SourceUnknown`` when GitHub cannot say.

        ``reread`` supplies a fresh pull while GitHub is still computing; without
        it, an unknown state raises immediately. ``pull`` is the record the
        caller already read, so the first question costs no request.
        """
        if absent(pull.base):
            raise SourceUnknown(f"no base branch to prove {pull.slug} against")
        if pull.finished:
            # A merged or closed pull has no merge question left, and GitHub
            # stops computing one; the caller reports its state instead.
            return MergeState(base=pull.base, merges=True, behind=False)
        waited = 0.0
        current = pull
        while True:
            state = self._from_status(current)
            if state is not None:
                return state
            if reread is None or waited >= self.wait_s:
                raise SourceUnknown(
                    f"GitHub has not computed the merge state for {pull.slug} yet "
                    f"(waited {waited:.0f}s)"
                )
            self.sleep(self.interval_s)
            waited += self.interval_s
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
