"""
Sentinel Pause

When Redis or Postgres can't be reached, finding that out takes up to 2 seconds. If every request found it out by itself, a crowd
of them would use up the engine's threads, and requests that don't need that part would wait too (SC-005).
"""

import threading
import time


class Pause:
    """
    After a failed try the next ones fail at once, for a second. Then one tries.
    
    Whoever comes during that try waits for its result, but only in the try's first quarter of a second. When the part is back the
    try takes milliseconds, and refusing the others for that would refuse real users (issue 62). When it hangs, nobody queues up behind it.
    """

    LASTS = 1.0  # seconds
    ONE_TRY = 3.0  # seconds: longer than finding out takes
    WAIT = 0.25  # seconds. The slowest new connection to a healthy Postgres took 0.053 (docs/storage.md)

    def __init__(self) -> None:
        self._until = 0.0  # 0: the last try worked
        self._trying_since = 0.0  # 0: nobody is trying
        self._changed = threading.Condition()

    def may_try(self) -> bool:
        with self._changed:
            now = time.monotonic()
            if now < self._until:
                since = self._trying_since
                if since:
                    self._changed.wait_for(lambda: self._trying_since != since, max(since + self.WAIT - now, 0))
                return not self._until
            if self._until:
                self._until, self._trying_since = now + self.ONE_TRY, now
            return True

    def worked(self) -> None:
        if self._until:  # nearly always it is 0, and then nobody waits
            self._ended(0.0)

    def failed(self) -> None:
        self._ended(time.monotonic() + self.LASTS)

    def _ended(self, until: float) -> None:
        with self._changed:
            self._until, self._trying_since = until, 0.0
            self._changed.notify_all()
