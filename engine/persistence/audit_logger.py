"""
Sentinel Audit Logger

Saves one record in the Postgres table `engine.audit_logs` for every answer of /evaluate, before the answer is given.
A block is saved in the same statement as its record (`engine.blocks`), so neither can exist without the other (D-057).
The tables are in db/migrations/0002_engine.sql, 0008_blocks.sql and 0014_app_on_every_row.sql.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import psycopg

from core.version import ENGINE_VERSION

from .database import get_database
from .location_file import open_location_file

logger = logging.getLogger(__name__)

BLOCK_LASTS = timedelta(hours=1)
STRICT_FOR = timedelta(hours=24)  # how long a block counts for new sessions of the same user on the same device
BLOCKED_ANSWER_EVERY = timedelta(seconds=10)

SELECT_REPORT = "SELECT encode(fingerprint, 'hex') AS found FROM engine.outcomes WHERE app = %(app)s AND report = %(report)s"
INSERT_REPORT = """
    INSERT INTO engine.outcomes (app, report, fingerprint, outcome, user_id, session_id, reference, action, proof, did)
    VALUES (%(app)s, %(report)s, decode(%(fingerprint)s, 'hex'), %(outcome)s, %(user)s, %(session)s, %(reference)s, %(action)s, %(proof)s, %(did)s)
    ON CONFLICT (app, report) DO NOTHING
"""
INSERT_LOG = """
    INSERT INTO engine.audit_logs (app, event_id, payload, settings_number, typing_model_version)
    VALUES (%(app)s, %(event_id)s, %(payload)s, %(settings_number)s, %(typing_model_version)s)
"""

INSERT_LOG_AND_BLOCK = """
    WITH record AS (
        INSERT INTO engine.audit_logs (app, event_id, payload, settings_number, typing_model_version)
        VALUES (%(app)s, %(event_id)s, %(payload)s, %(settings_number)s, %(typing_model_version)s))
    INSERT INTO engine.blocks (app, event_id, session_id, user_id, device_id, reason, created_at, ends_at)
    VALUES (%(app)s, %(event_id)s, %(session_id)s, %(user_id)s, %(device_id)s, %(reason)s, %(now)s, %(ends_at)s)
"""

# The block that stops this session, else the last one that makes it strict; its columns are NULL when there is none. A lifted one doesn't count.
# With it, the sessions here whose newest block a person lifted, and that block's id (D-086). No row: there was no block at all
SELECT_BLOCK = """
    WITH here AS MATERIALIZED (
        SELECT id, session_id, user_id, ends_at, lifted_at FROM engine.blocks
        WHERE app = %(app)s AND (session_id = %(session_id)s OR (user_id = %(user_id)s AND device_id = %(device_id)s))
            AND created_at > %(strict_since)s
    ), newest AS (
        SELECT DISTINCT ON (session_id) session_id, id, lifted_at FROM here ORDER BY session_id, id DESC
    ), counts AS (
        SELECT id, session_id = %(session_id)s AND (user_id = %(user_id)s OR %(any_user)s) AND ends_at > %(now)s AS stops,
            ceil(extract(epoch FROM ends_at - %(now)s))::integer AS seconds_left
        FROM here WHERE lifted_at IS NULL ORDER BY stops DESC, ends_at DESC LIMIT 1
    )
    SELECT counts.id, counts.stops, counts.seconds_left,
        (SELECT coalesce(jsonb_object_agg(session_id, id), '{}') FROM newest WHERE lifted_at IS NOT NULL) AS lifted
    FROM (SELECT WHERE EXISTS (SELECT FROM here)) AS any_block LEFT JOIN counts ON true
"""

# No row is returned, and nothing is recorded, when the last answer is too fresh. A try is no new case: needs_review is false
INSERT_BLOCKED_TRY = """
    WITH allowed AS (
        UPDATE engine.blocks SET last_answer_at = %(now)s
        WHERE app = %(app)s AND id = %(block_id)s AND (last_answer_at IS NULL OR last_answer_at <= %(answered_before)s)
        RETURNING id
    )
    INSERT INTO engine.audit_logs (app, event_id, payload, needs_review, settings_number)
    SELECT %(app)s, %(event_id)s, %(payload)s, false, %(settings_number)s FROM allowed
    RETURNING true AS saved
"""


class RecordError(Exception):
    """The records can't be read or written. Then no answer may be given: 503 (FR-013)."""


@dataclass
class Block:
    """What engine.blocks says about a session."""
    id: int
    stops: bool  # False: it makes the session strict, but doesn't stop it
    seconds_left: int


class AuditLogger:
    """
    Builds the audit records and saves them in Postgres, together with the blocks.
    
    Raises RecordError when that fails, so that nobody gets an answer without a record.
    """

    ENGINE_VERSION = f"v{ENGINE_VERSION}"

    def __init__(self) -> None:
        self.db = get_database()
        if self.db is None:
            logger.warning("DATABASE_URL is not set, so no question can be answered")

        # GeoIP reader — same file used by the context processor
        self.geoip = open_location_file()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def save(self, payload: Any, result: Any) -> None:
        """
        Save the record of an answer, before it is given. A BLOCK also stops the session from now on.

        Args:
            payload:  The EvaluatePayload from the request.
            result:   The EvaluateResponse for the caller. It gets the reference to its record.
        """
        entry = self._build_entry(payload, result)
        params = {"event_id": entry["event_id"], "payload": entry, "settings_number": payload.rules.settings_number,
                  "typing_model_version": result.inside.typing_model_version}
        result.inside.reference = entry["event_id"]
        if result.block_reason is None:
            self._execute(INSERT_LOG, params)
            return
        now = self._now()
        self._execute(INSERT_LOG_AND_BLOCK, {
            **params, "session_id": payload.session_id, "user_id": payload.request_context.user_id,
            "device_id": (payload.client_fingerprint.device_id if payload.client_fingerprint else None) or None, "reason": result.block_reason, "now": now, "ends_at": now + BLOCK_LASTS})

    def find_block(self, session_id: str, user_id: str, device_id: Optional[str], any_user: bool = False) -> Optional[Block]:
        """The same without the lifted ones: whether the session is stopped, or strict."""
        return self.find_blocks(session_id, user_id, device_id, any_user)[0]

    def find_blocks(self, session_id: str, user_id: str, device_id: Optional[str], any_user: bool = False) -> Tuple[Optional[Block], Dict[str, int]]:
        """
        The block that stops this session, or one of the last 24 hours that makes it strict. A lifted one is neither.
        
        An empty device name says as little as none: sessions without a device have nothing in common.
        any_user: before a login a session has no user, and a block in it stops it whatever name is tried next.
        
        Also the sessions, this one or others on the device, whose newest block a person lifted, each with that block's id. What they did
        before the lift no longer counts: SessionRepository.start_over() and SessionState.is_strict().
        """
        now = self._now()
        rows = self._execute(SELECT_BLOCK, {
            "session_id": session_id, "user_id": user_id, "device_id": device_id or None, "any_user": any_user, "now": now, "strict_since": now - STRICT_FOR})
        if not rows:
            return None, {}
        block, lifted = dict(rows[0]), rows[0]["lifted"]
        del block["lifted"]
        return Block(**block) if block["id"] is not None else None, lifted

    def save_blocked_try(self, payload: Any, result: Any, block: Block) -> bool:
        """Save the record of a try during a block, at most one per 10 seconds. False: too soon, and nothing is saved."""
        entry = self._build_entry(payload, result)
        now = self._now()
        result.inside.reference = entry["event_id"]
        return bool(self._execute(INSERT_BLOCKED_TRY, {
            "settings_number": payload.rules.settings_number, "event_id": entry["event_id"], "payload": entry, "block_id": block.id, "now": now, "answered_before": now - BLOCKED_ANSWER_EVERY}))

    def find_report(self, report: str) -> Optional[str]:
        """The fingerprint of what the app sent before with this number (/v1/outcomes)."""
        rows = self._execute(SELECT_REPORT, {"report": report})
        return rows[0]["found"] if rows else None

    def save_report(self, fingerprint: str, values: Dict[str, Any]) -> None:
        """Keep what the app reported. The same one at the same moment is kept once."""
        self._execute(INSERT_REPORT, {"fingerprint": fingerprint, **values})

    def _execute(self, sql: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        if self.db is None:
            raise RecordError("DATABASE_URL is not set")
        try:
            return self.db.execute(sql, params)
        except psycopg.Error as e:
            raise RecordError(str(e)) from e

    @staticmethod
    def _now() -> datetime:
        return datetime.fromtimestamp(time.time(), timezone.utc)

    # ------------------------------------------------------------------
    # GeoIP Lookup
    # ------------------------------------------------------------------

    def _resolve_ip(self, ip_address: str) -> Dict[str, Any]:
        """
        Resolve IP address to geo data using GeoLite2.
        Returns { country, city, lat, lng } — all best-effort.
        """
        if self.geoip is None:
            return {"country": "unknown", "city": "unknown", "lat": None, "lng": None}

        # Private/reserved IPs can't be resolved
        if ip_address.startswith((
            "10.", "172.16.", "172.17.", "172.18.", "172.19.",
            "172.20.", "172.21.", "172.22.", "172.23.",
            "172.24.", "172.25.", "172.26.", "172.27.",
            "172.28.", "172.29.", "172.30.", "172.31.",
            "192.168.", "127.", "0.", "::1", "fe80:",
        )):
            return {"country": "private", "city": "private", "lat": None, "lng": None}

        try:
            response = self.geoip.city(ip_address)
            lat = response.location.latitude if response.location.latitude else None
            lng = response.location.longitude if response.location.longitude else None
            return {
                "country": response.country.iso_code or "unknown",
                "city": response.city.name or "unknown",
                "lat": lat,
                "lng": lng,
            }
        except Exception as e:
            logger.debug(f"GeoIP lookup failed for {ip_address}: {e}")
            return {"country": "unknown", "city": "unknown", "lat": None, "lng": None}

    # ------------------------------------------------------------------
    # Payload Builder
    # ------------------------------------------------------------------

    def _build_entry(
        self,
        payload: Any,
        result: Any,
    ) -> Dict[str, Any]:
        """Assemble the full audit log payload."""

        now = datetime.now(timezone.utc)
        event_id = f"evt_{uuid.uuid4()}"
        correlation_id = (
            f"corr_{payload.eval_id}" if payload.eval_id
            else f"corr_{uuid.uuid4().hex[:12]}"
        )

        # Session age in seconds
        session_age = 0
        if payload.session_start_time:
            session_age = int(
                (now.timestamp() * 1000 - payload.session_start_time) / 1000
            )
            session_age = max(session_age, 0)

        # Geo lookup directly from IP
        geo = self._resolve_ip(payload.request_context.ip_address)

        # Client fingerprint (device_id + user_agent only, no ja3_hash)
        fingerprint = {
            "device_id": "unknown",
            "user_agent": payload.request_context.user_agent,
        }
        if payload.client_fingerprint:
            fingerprint["device_id"] = payload.client_fingerprint.device_id

        # Decision string
        decision_str = (
            result.decision.value
            if hasattr(result.decision, "value")
            else str(result.decision)
        )

        # Anomaly vectors — pull from the result if present
        anomaly_vectors: List[str] = []
        if hasattr(result, "anomaly_vectors") and result.anomaly_vectors:
            anomaly_vectors = result.anomaly_vectors

        return {
            # Metadata
            "event_id": event_id,
            "correlation_id": correlation_id,
            "timestamp": now.isoformat(),
            "environment": os.getenv("SENTINEL_ENV", "production"),

            # Actor
            "actor": {
                "user_id": payload.request_context.user_id,
                "role": payload.role,
                "session_id": payload.session_id,
                "session_age_seconds": session_age,
            },

            # Network
            "network_context": {
                "ip_address": payload.request_context.ip_address,
                "geo_location": geo,
                "client_fingerprint": fingerprint,
            },

            # Action
            "action_context": {
                "service": payload.business_context.service,
                "action_type": payload.business_context.action_type,
                "resource_target": payload.business_context.resource_target,
                "details": payload.business_context.transaction_details,
            },

            # Sentinel Analysis
            "sentinel_analysis": {
                "engine_version": self.ENGINE_VERSION,
                "risk_score": round(result.risk, 4),
                "decision": decision_str,
                "anomaly_vectors": anomaly_vectors,
            },

            # Security Enforcement
            "security_enforcement": {
                "mfa_status": payload.mfa_status,
                "policy_applied": "POLICY_SENTINEL_ML",
            },
        }
