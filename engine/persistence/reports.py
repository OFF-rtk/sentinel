"""
Sentinel Reports

What an app reports at /v1/outcomes (`engine.outcomes`): a login that worked, a proof that was passed, fraud.
"""

from typing import Any, Dict, List, Optional

import psycopg

from .database import get_database
from .repository import MAX_KNOWN_DEVICES, SAVE_DEVICE

SELECT_REPORT = "SELECT encode(fingerprint, 'hex') AS found FROM engine.outcomes WHERE app = %(app)s AND report = %(report)s"
INSERT_REPORT = """
    INSERT INTO engine.outcomes (app, report, fingerprint, outcome, user_id, session_id, reference, action, proof, did)
    VALUES (%(app)s, %(report)s, decode(%(fingerprint)s, 'hex'), %(outcome)s, %(user)s, %(session)s, %(reference)s, %(action)s, %(proof)s, %(did)s)
    ON CONFLICT (app, report) DO NOTHING
"""
# The report of a full proof with what it changes here, saved together or not at all: the device is known, and damaged models are gone
INSERT_PROOF = f"""
    WITH device AS ({SAVE_DEVICE}), models AS (
        DELETE FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = ANY(%(damaged)s::text[])
    ) {INSERT_REPORT}
"""


class Reports:
    """Every method raises psycopg.Error when Postgres can't be asked, and then nothing is saved."""

    def __init__(self) -> None:
        self.db = get_database()

    def find(self, report: str) -> Optional[str]:
        """The fingerprint of what the app sent before with this number."""
        rows = self._execute(SELECT_REPORT, {"report": report})
        return rows[0]["found"] if rows else None

    def save(self, fingerprint: str, values: Dict[str, Any]) -> None:
        """Keep what the app reported. The same one at the same moment is kept once."""
        self._execute(INSERT_REPORT, {"fingerprint": fingerprint, **values})

    def save_proof(self, fingerprint: str, values: Dict[str, Any], device_id: Optional[str], damaged: List[str]) -> None:
        """The same for a proof that every action takes: the device is known from now on, and these models are gone."""
        self._execute(INSERT_PROOF, {"fingerprint": fingerprint, **values, "user_id": values["user"], "device_id": device_id, "damaged": damaged,
                                     "most": MAX_KNOWN_DEVICES})

    def _execute(self, sql: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        if self.db is None:
            raise psycopg.OperationalError("DATABASE_URL is not set")
        return self.db.execute(sql, params)
