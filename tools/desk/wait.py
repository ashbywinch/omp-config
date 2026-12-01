"""How long a read waits for an answer that is still being computed."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Wait:
    """A budget, the gap between reads, and how that gap is spent.

    The four are one policy, so they travel as one name. The budget is time
    elapsed, so a sleep that runs long spends what it took: the sleep and the
    clock are injected because a test must not spend the time it names.
    """

    budget_s: float = 30.0
    interval_s: float = 3.0
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
