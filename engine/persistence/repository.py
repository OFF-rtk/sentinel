"""
Sentinel State Repository

Errors are not hidden here: "could not read" is never "nothing there" (FR-017).

What outlives a session of a user: their known devices, in Postgres (engine.user_context), and where each was last seen, in Redis
({app}:LAST_PLACE:{hash of the user}:{hash of the device}).
"""

import json
import logging
import time
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

import psycopg

from .audit_logger import INSERT_REPORT
from .connection import get_redis_client, name_of, one_of
from .database import get_database


logger = logging.getLogger(__name__)

MAX_KNOWN_DEVICES = 20  # the newest ones; an older one needs a new proof

SELECT_DEVICES = "SELECT proven_devices FROM engine.user_context WHERE app = %(app)s AND user_id = %(user_id)s"

SAVE_DEVICE = """
    INSERT INTO engine.user_context AS saved (app, user_id, proven_devices)
    SELECT %(app)s, %(user_id)s, ARRAY[%(device_id)s::text] WHERE %(device_id)s::text IS NOT NULL
    ON CONFLICT (app, user_id) DO UPDATE SET
        proven_devices = (array_remove(saved.proven_devices, %(device_id)s::text) || %(device_id)s::text)
            [greatest(1, cardinality(array_remove(saved.proven_devices, %(device_id)s::text)) + 2 - %(most)s):],
        updated_at = now()
"""

# The report of a full proof with what it changes here, saved together or not at all: the device is known, and damaged models are gone
INSERT_PROOF = f"""
    WITH device AS ({SAVE_DEVICE}), models AS (
        DELETE FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = ANY(%(damaged)s::text[])
    ) {INSERT_REPORT}
"""


class Place(NamedTuple):
    coords: Tuple[float, float]
    seen_at: float  # seconds, by the engine's clock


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
    
    def save_proof(self, fingerprint: str, report: Dict[str, Any], device_id: Optional[str], damaged: List[str]) -> None:
        """What the app reported at /v1 for a proof that every action takes, together with the known device. Raises psycopg.Error: then neither is saved."""
        if self.db is None:
            raise psycopg.OperationalError("DATABASE_URL is not set")
        self.db.execute(INSERT_PROOF, {"fingerprint": fingerprint, **report, "user_id": report["user"], "device_id": device_id, "damaged": damaged,
                                       "most": MAX_KNOWN_DEVICES})
    
    # -------------------------------------------------------------------------
    # The last place (FR-022), per device: a phone and a laptop may be in two places
    # -------------------------------------------------------------------------
    
    def _place_key(self, user_id: str, device_id: str) -> str:
        return name_of("LAST_PLACE", *one_of(user_id, device_id))
    
    def get_last_place(self, user_id: str, device_id: str) -> Optional[Place]:
        """Raises RedisError."""
        data = self.client.get(self._place_key(user_id, device_id))
        if not data:
            return None
        lat, lon, seen_at = json.loads(data)  # type: ignore[arg-type]
        return Place((lat, lon), seen_at)
    
    def last_place(self, user_id: str, device_id: str, coords: Tuple[float, float]) -> Dict[str, Optional[Tuple[int, str]]]:
        """What to store for this device's last place: the key, its seconds and its value."""
        return {self._place_key(user_id, device_id): (self.PLACE_TTL, json.dumps([*coords, time.time()]))}
    
    def save_last_place(self, user_id: str, device_id: str, coords: Tuple[float, float]) -> None:
        """Raises RedisError."""
        for key, value in self.last_place(user_id, device_id, coords).items():
            self.client.setex(key, *value)  # type: ignore[misc]
