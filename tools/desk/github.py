"""A GitHub read bound to one repository and one timeout."""

from __future__ import annotations

from pathlib import Path
import subprocess

from tools.desk.command import run
from tools.desk.errors import SourceUnknown


class Github:
    """One repository's GitHub state, read under one timeout.

    A subclass adds the reads for one concern. Raw payloads stay inside the
    subclass: a caller receives records, never the wire format. A read that
    fails raises ``SourceUnknown`` with the fact it could not read.
    """

    def __init__(self, repo: str, timeout: int = 30) -> None:
        self.repo = repo
        self.timeout = timeout

    def command(
        self,
        args: list[str],
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return run(args, self.timeout, cwd, env)

    def gh_result(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        """One ``gh`` call, outcome included.

        A caller that must tell a refusal from a failure reads this; everything
        else uses :meth:`gh`, which raises rather than returns.
        """
        return self.command(["gh", *args])

    def gh(self, args: list[str], reason: str) -> str:
        """The output of one ``gh`` call, or ``SourceUnknown(reason)``."""
        result = self.gh_result(args)
        if result.returncode != 0:
            said = (result.stderr or result.stdout).strip().splitlines()
            raise SourceUnknown(f"{reason}: {said[0]}" if said else reason)
        return result.stdout
