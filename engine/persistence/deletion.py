"""
Sentinel Deletion

Deletes a user, and lets old data end (FR-014, D-089). What goes and what stays is in the two functions of db/migrations/0020_data_has_an_end.sql.
"""

import logging
import threading
import time

import psycopg

from .database import Database, get_database
from .errors import said

logger = logging.getLogger(__name__)

DELETE_USER = "SELECT engine.forget_user(%(app)s, %(user_id)s)"
REMOVE_OLD = "SELECT engine.remove_old_data(%(part)s, 500, %(place)s) AS place"  # rows in one round, far below the 2 seconds that a statement may take
# A round holds the lock until its COMMIT. When its engine freezes before that, Postgres ends the connection, so the others can go on. Shorter than the
# 2 seconds that a deletion waits for the lock
FROZEN_AFTER = "-c idle_in_transaction_session_timeout=1s"
PARTS = ("deleted users", "waiting", "expired")  # a part that fails stops no other


class Cleaner:
    """The hourly job, in a thread of its own. Several engines may have one: Postgres lets them take turns, round by round."""

    TURN = 0.1  # seconds until the next try, when another engine has its turn
    EVERY = 3600.0  # seconds. A block that ended has to lose its user's name in time
    FIRST_AFTER = 60.0  # after the start, so that an engine that is often restarted does it too

    def __init__(self) -> None:
        shared = get_database()
        self.db = Database(shared._address, FROZEN_AFTER) if shared else None  # its own: when a round fails, no request has to wait for that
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
            self.remove_old_data()

    def remove_old_data(self) -> None:
        """Every part, whatever happens to the others."""
        for part in PARTS:
            try:
                rounds = self._finish(part)
                logger.info(f"Old data ({part}): {rounds} rounds")
            except Exception as e:
                logger.error(f"Old data could not be removed ({part}), it is tried again in an hour: {said(e)}")

    def _finish(self, part: str) -> int:
        """One round after the other, until nothing is left to do. Each goes on where the one before ended.

        A user with too many waiting records is counted where their top record is. When the auditor finishes just that one between two rounds, and the
        next one is in a part that was already looked at, they are missed. The next run does it.
        """
        assert self.db
        rounds, place, told = 0, 1, False
        while place and not self._stopped:
            answer = self.db.execute_for_no_app(REMOVE_OLD, {"part": part, "place": place})[0]["place"]
            if answer is None:  # another engine has its turn. It may do another part, so this one isn't done yet
                if not told:
                    logger.info(f"Old data ({part}): another engine has its turn, trying again until it is done")
                    told = True
                time.sleep(self.TURN)
                continue
            place = answer
            rounds += 1
        return rounds
