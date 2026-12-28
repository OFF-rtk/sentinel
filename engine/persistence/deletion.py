"""
Sentinel Deletion

Deletes a user, and lets old data end (FR-014, D-089). What goes and what stays is in the two functions of db/migrations/0020_data_has_an_end.sql.
"""

import logging
import threading

import psycopg

from .database import Database, get_database
from .errors import said

logger = logging.getLogger(__name__)

DELETE_USER = "SELECT engine.forget_user(%(app)s, %(user_id)s)"
REMOVE_OLD = "SELECT engine.remove_old_data(500) AS done"  # rows in one round, far below the 2 seconds that a statement may take


class Cleaner:
    """The hourly job, in a thread of its own. Several engines may have one: Postgres lets only one work at a time."""

    EVERY = 3600.0  # seconds. A block that ended has to lose its user's name in time
    FIRST_AFTER = 60.0  # after the start, so that an engine that is often restarted does it too

    def __init__(self) -> None:
        shared = get_database()
        self.db = Database(shared._address) if shared else None  # its own: when a round fails, no request has to wait for that
        self._wake, self._stopped = threading.Event(), False
        self._thread = threading.Thread(target=self._work, name="cleaner", daemon=True)

    def forget(self, user_id: str) -> None:
        """What was learned of this user and their devices are gone now, and the rest begins at once. Raises psycopg.Error, and then nothing is gone."""
        if self.db is None:
            raise psycopg.OperationalError("DATABASE_URL is not set")
        self.db.execute(DELETE_USER, {"user_id": user_id})
        self._wake.set()

    def start(self) -> None:
        if self.db:
            self._thread.start()

    def stop(self) -> None:
        self._stopped = True
        self._wake.set()
        if self._thread.is_alive():
            self._thread.join(timeout=5)

    def _work(self) -> None:
        wait = self.FIRST_AFTER
        while True:
            self._wake.wait(wait)
            self._wake.clear()
            if self._stopped:
                return
            wait = self.EVERY
            try:
                self.remove_old_data()
            except Exception as e:
                logger.error(f"Old data could not be removed, it is tried again in an hour: {said(e)}")

    def remove_old_data(self) -> None:
        """One round after the other, until nothing is left to do."""
        assert self.db
        rows = 0
        while not self._stopped and (done := self.db.execute_for_no_app(REMOVE_OLD)[0]["done"]):  # None: another engine does it
            rows += done
        if rows:
            logger.info(f"Removed or cleaned {rows} rows")
