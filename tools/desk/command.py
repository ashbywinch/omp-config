"""One bounded command, keeping its output whatever its exit status."""

from __future__ import annotations

import subprocess
from pathlib import Path


def run(
    args: list[str],
    timeout: int,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one command, bounded, keeping its output whatever its status.

    A missing tool and a timeout are answers too: they come back as a failed
    result carrying the reason, so every caller reports them the same way.

    `env` is the environment the command runs in; omitting it inherits this
    process's, which a git command must not do (see `Merge`).
    """
    try:
        return subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))
