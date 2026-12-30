"""
Sentinel App Keys

Which app a key belongs to (issue 44, FR-001, FR-002). The table engine.app_keys holds only hashes, and the engine can't change it.
"""

import asyncio
import hashlib
import hmac
import logging
from dataclasses import replace
from time import monotonic
from typing import Any, Dict, List, Optional

import anyio
import psycopg

from .apps import Action, App, Settings
from .database import Database
from .errors import said

logger = logging.getLogger(__name__)

SELECT_KEYS = """
    SELECT key_hash, app, behaviour_per_second, questions_per_second, sessions_per_second, test, number, settings
    FROM engine.app_keys JOIN engine.apps USING (app)
        LEFT JOIN (SELECT DISTINCT ON (app) app, number, settings FROM engine.app_settings ORDER BY app, number DESC) AS newest USING (app)
    WHERE revoked_at IS NULL
"""


def app_from(row: Dict[str, Any]) -> App:
    number, given = row.pop("number", None), row.pop("settings")
    actions = {name: Action(**{**rules, "proofs": frozenset(rules["proofs"])}) for name, rules in given["actions"].items()} if given else {}
    return App(**row, settings=Settings(number, actions) if given else None)


class AppKeys:
    """
    Finds the app of a key. This is the only place that decides how long the engine trusts what it read (D-081).
    
    It holds a copy of all keys that count (their hashes, there are few) with the limits and settings of their apps, and trusts it for 60 seconds. With Postgres away for longer
    nobody is let in. The copy is renewed after 30 seconds beside the requests, so normally none waits for it.
    """

    TRUSTED = 60.0  # seconds. A revoked key stops after this at the latest (SC-002)
    RENEWED = 30.0
    LOOK_AGAIN = 1.0  # a key that isn't in the copy may be new. But whoever guesses keys must not cause a query each time

    def __init__(self, db: Optional[Database]) -> None:
        self._db = db
        self._apps: Dict[bytes, App] = {}
        self._read_at = float("-inf")
        self._reading = asyncio.Lock()
        self._thread = anyio.CapacityLimiter(1)  # its own: the others may all be waiting for something
        self._renewal: Optional[asyncio.Task[None]] = None

    async def find(self, key: bytes) -> Optional[App]:
        """The app of this key, or None. Raises psycopg.Error when that can't be said."""
        wanted = hashlib.sha256(key).digest()
        age = self._age()
        if age >= self.TRUSTED or (wanted not in self._apps and age >= self.LOOK_AGAIN):
            async with self._reading:
                if self._age() >= min(age, self.LOOK_AGAIN):  # nobody else has read them meanwhile
                    await self._read()
        elif age >= self.RENEWED and not self._reading.locked():
            self._renewal = asyncio.create_task(self._renew())
        app = self._apps.get(wanted)
        # Found by its hash, so the time of the search says nothing useful about a key. Compared once more in constant time
        return app if hmac.compare_digest(wanted if app else bytes(32), wanted) else None

    def _age(self) -> float:
        return monotonic() - self._read_at

    async def _read(self) -> None:
        begun = monotonic()  # before the read: a key that is revoked during it may still be in the answer
        rows = await anyio.to_thread.run_sync(self._rows, limiter=self._thread)
        found = {bytes(row.pop("key_hash")): app_from(row) for row in rows}
        apps = len({app.app for app in found.values() if not app.test})
        self._apps = {key: replace(app, apps=max(apps, 1)) for key, app in found.items()}
        self._read_at = begun

    async def _renew(self) -> None:
        async with self._reading:
            if self._age() >= self.RENEWED:
                try:
                    await self._read()
                except psycopg.Error as e:
                    logger.warning(f"The app keys could not be read again, the copy counts for {self.TRUSTED - self._age():.0f} more seconds: {said(e)}")

    def _rows(self) -> List[Dict[str, Any]]:
        if self._db is None:
            raise psycopg.OperationalError("DATABASE_URL is not set")
        return self._db.execute_for_no_app(SELECT_KEYS)
