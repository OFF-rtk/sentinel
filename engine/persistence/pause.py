"""
Sentinel Pause

When Redis or Postgres can't be reached, finding that out takes up to 2 seconds. If every request found it out by itself, a crowd
of them would use up the engine's threads, and requests that don't need that part would wait too (SC-005).
"""

import threading
import time


class Pause:
    """After a failed try the next ones fail at once, for a second. Then one tries, and the others don't wait for it."""

    LASTS = 1.0  # seconds
    ONE_TRY = 3.0  # seconds: longer than finding out takes

    def __init__(self) -> None:
        self._until = 0.0  # 0: the last try worked
        self._lock = threading.Lock()

    def may_try(self) -> bool:
        with self._lock:
            now = time.monotonic()
            if now < self._until:
                return False
            if self._until:
                self._until = now + self.ONE_TRY
            return True

    def worked(self) -> None:
        self._until = 0.0

    def failed(self) -> None:
        self._until = time.monotonic() + self.LASTS
