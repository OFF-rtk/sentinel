"""
Sentinel State Repository

Errors are not hidden here: "could not read" is never "nothing there" (FR-017).

What outlives a session of a user: their known devices, in Postgres (engine.user_context), and where each was last seen, in Redis
(LAST_PLACE:{hash of user and device}).
"""

import hashlib
import json
import logging
import time
from typing import Dict, List, NamedTuple, Optional, Tuple


from .connection import get_redis_client
from .database import get_database


logger = logging.getLogger(__name__)

MAX_KNOWN_DEVICES = 20  # the newest ones; an older one needs a new proof

SELECT_DEVICES = "SELECT proven_devices FROM engine.user_context WHERE user_id = %(user_id)s"

SAVE_DEVICE = """
    INSERT INTO engine.user_context AS saved (user_id, proven_devices) VALUES (%(user_id)s, ARRAY[%(device_id)s::text])
    ON CONFLICT (user_id) DO UPDATE SET
        proven_devices = (array_remove(saved.proven_devices, %(device_id)s::text) || %(device_id)s::text)
            [greatest(1, cardinality(array_remove(saved.proven_devices, %(device_id)s::text)) + 2 - %(most)s):],
        updated_at = now()
"""


class Place(NamedTuple):
    coords: Tuple[float, float]
    seen_at: float  # seconds, by the engine's clock
    proven: bool  # Saved by a session with a proof of its own


class SentinelStateRepository:
    """Known devices and last places."""
    
    # After a day even the other side of the world is no impossible travel, so an older place says nothing
    PLACE_TTL: int = 25 * 3600
    
    def __init__(self) -> None:
        """Initialize repository with Redis and Postgres."""
        self.client = get_redis_client()
        self.db = get_database()
        if self.db is None:
            logger.warning("DATABASE_URL is not set, so no device is ever known")
    
    # -------------------------------------------------------------------------
    # Known devices (FR-008): only a proof from the app makes one
    # -------------------------------------------------------------------------
    
    def get_known_devices(self, user_id: str) -> List[str]:
        """The devices this user proved themselves on. Raises psycopg.Error."""
        if self.db is None:
            return []
        rows = self.db.execute(SELECT_DEVICES, {"user_id": user_id})
        return rows[0]["proven_devices"] if rows else []
    
    def save_known_device(self, user_id: str, device_id: str) -> None:
        """Raises psycopg.Error: the app must know that the proof was not kept."""
        if self.db is not None:
            self.db.execute(SAVE_DEVICE, {"user_id": user_id, "device_id": device_id, "most": MAX_KNOWN_DEVICES})
    
    # -------------------------------------------------------------------------
    # The last place (FR-022), per device: a phone and a laptop may be in two places
    # -------------------------------------------------------------------------
    
    def _place_key(self, user_id: str, device_id: str) -> str:
        return "LAST_PLACE:" + hashlib.sha256(json.dumps([user_id, device_id]).encode()).hexdigest()
    
    def get_last_place(self, user_id: str, device_id: str) -> Optional[Place]:
        """Raises RedisError."""
        data = self.client.get(self._place_key(user_id, device_id))
        if not data:
            return None
        lat, lon, seen_at, proven = json.loads(data)  # type: ignore[arg-type]
        return Place((lat, lon), seen_at, proven)
    
    def last_place(self, user_id: str, device_id: str, coords: Tuple[float, float], proven: bool) -> Dict[str, Optional[Tuple[int, str]]]:
        """What to store for this device's last place: the key, its seconds and its value."""
        return {self._place_key(user_id, device_id): (self.PLACE_TTL, json.dumps([*coords, time.time(), proven]))}
    
    def save_last_place(self, user_id: str, device_id: str, coords: Tuple[float, float], proven: bool = False) -> None:
        """Raises RedisError."""
        for key, value in self.last_place(user_id, device_id, coords, proven).items():
            self.client.setex(key, *value)  # type: ignore[misc]
