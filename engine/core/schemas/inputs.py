"""
Sentinel Core Input Schemas - Decoupled Ingestion Pattern

This module defines Pydantic V2 models for:
- Async biometric stream payloads (KeystrokePayload, MousePayload)
- Sync evaluation request (EvaluationRequest)
"""

import json
import re
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Dict, List, Optional

from pydantic import AfterValidator, BaseModel, Field, PrivateAttr

from core.rules import Rules


# =============================================================================
# Limits (FR-012, D-063)
# =============================================================================
# Far above what a normal client sends. What is outside them is refused with 422 before anything is stored.

MAX_KEYBOARD_EVENTS = 2_000  # 1,000 keystrokes: minutes of typing, 0.15 s of work
MAX_MOUSE_EVENTS = 5_000  # 80 seconds of movement at 60 events a second
MAX_DETAILS_LENGTH = 20_000  # transaction_details, written as JSON
MAX_DETAILS_DEPTH = 5
MAX_DETAILS_NUMBER = 10**30

# Control characters, and halves of characters (surrogates). Postgres can't store NUL or a half, so one of them in an audit
# record made the whole record disappear (PRIV-21); a line break could forge a line in the log.
NOT_TEXT = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")
NOT_TEXT_IN_DETAILS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]")  # a note may have lines and tabs


def _only_text(value: str) -> str:
    if NOT_TEXT.search(value):
        raise ValueError("Control characters and incomplete characters are not allowed")
    return value


def _check_details(value: Any, depth: int = 0) -> None:
    if depth > MAX_DETAILS_DEPTH:
        raise ValueError(f"At most {MAX_DETAILS_DEPTH} levels are allowed")
    if isinstance(value, str) and NOT_TEXT_IN_DETAILS.search(value):
        raise ValueError("Control characters and incomplete characters are not allowed")
    if isinstance(value, (int, float)) and not abs(value) <= MAX_DETAILS_NUMBER:  # also true for NaN
        raise ValueError("A number is too large, or not a number")
    if isinstance(value, dict):
        for name, inner in value.items():
            _check_details(name, depth)
            _check_details(inner, depth + 1)
    if isinstance(value, list):
        for inner in value:
            _check_details(inner, depth + 1)


def _small_details(value: Dict[str, Any]) -> Dict[str, Any]:
    _check_details(value)
    if len(json.dumps(value, ensure_ascii=False)) > MAX_DETAILS_LENGTH:
        raise ValueError(f"At most {MAX_DETAILS_LENGTH} characters are allowed, written as JSON")
    return value


Text = Annotated[str, Field(max_length=256), AfterValidator(_only_text)]
LongText = Annotated[str, Field(max_length=2048), AfterValidator(_only_text)]  # browser names, addresses of pages
KeyName = Annotated[str, Field(max_length=64), AfterValidator(_only_text)]
Id = Annotated[str, Field(min_length=1, max_length=256), AfterValidator(_only_text)]
Coordinate = Annotated[int, Field(ge=-100_000, le=100_000)]
# Milliseconds, up to the year 2100. A browser may count from 1970 or from when the page opened, and its clock may be wrong.
Milliseconds = Annotated[float, Field(ge=0, le=4_102_444_800_000, allow_inf_nan=False)]
BatchNumber = Annotated[int, Field(ge=1, le=2**53 - 1)]  # the largest whole number a browser can count to
Details = Annotated[Dict[str, Any], AfterValidator(_small_details)]


# =============================================================================
# Enums
# =============================================================================

class KeyEventType(str, Enum):
    """Keyboard event type for dwell/flight time calculation."""
    DOWN = "DOWN"
    UP = "UP"


class MouseEventType(str, Enum):
    """Mouse event type for movement/click tracking."""
    MOVE = "MOVE"
    CLICK = "CLICK"


# =============================================================================
# Biometric Event Models
# =============================================================================

class KeyboardEvent(BaseModel):
    """Single keyboard event captured by the client wrapper."""
    key: KeyName = Field(..., description="Key code or character pressed")
    event_type: KeyEventType = Field(..., description="DOWN or UP event")
    timestamp: Milliseconds = Field(..., description="Event timestamp in milliseconds")


class MouseEvent(BaseModel):
    """Single mouse event captured by the client wrapper."""
    x: Coordinate = Field(..., description="X coordinate on screen")
    y: Coordinate = Field(..., description="Y coordinate on screen")
    event_type: MouseEventType = Field(..., description="MOVE or CLICK event")
    timestamp: Milliseconds = Field(..., description="Event timestamp in milliseconds")


# =============================================================================
# Async Biometric Stream Payloads
# =============================================================================

class KeystrokePayload(BaseModel):
    """
    Async payload for keystroke stream ingestion.
    Sent periodically by the client during a session.
    """
    session_id: str = Field(..., description="Active session identifier")
    user_id: str = Field(..., description="Unique user identifier")
    sequence_id: int = Field(..., description="Sequence number for ordering batches")
    events: List[KeyboardEvent] = Field(..., description="Batch of keyboard events")


class MousePayload(BaseModel):
    """
    Async payload for mouse movement/click stream ingestion.
    Sent periodically by the client during a session.
    """
    session_id: str = Field(..., description="Active session identifier")
    user_id: str = Field(..., description="Unique user identifier")
    sequence_id: int = Field(..., description="Sequence number for ordering batches")
    events: List[MouseEvent] = Field(..., description="Batch of mouse events")


# =============================================================================
# Sync Evaluation Request Context Models
# =============================================================================

class UserSessionContext(BaseModel):
    """
    User and session context for evaluation.
    Maps to 'actor' and 'security_enforcement' in output.
    """
    user_id: str = Field(..., description="Unique user identifier")
    session_id: str = Field(..., description="Active session identifier")
    role: str = Field(..., description="User role (e.g., analyst, admin)")
    session_start_time: datetime = Field(
        ..., 
        description="Session start time for calculating session_age_seconds"
    )
    mfa_status: str = Field(..., description="MFA verification status")


class BusinessContext(BaseModel):
    """
    Business action context for evaluation.
    Maps to 'action_context' in output.
    """
    service: Text = Field(..., description="Service name (e.g., card_service)")
    action_type: Text = Field(..., description="Action being performed (e.g., card_activation)")
    resource_target: LongText = Field(..., description="Target resource identifier")
    transaction_details: Details = Field(
        default_factory=dict,
        description="Transaction details (amount, currency, recipient, etc.)"
    )


class ClientFingerprint(BaseModel):
    """Client device and TLS fingerprint data for input."""
    device_id: Text = Field(..., description="Unique device identifier")
    ja3_hash: Optional[Text] = Field(None, description="TLS fingerprint hash")


class ClientNetworkContext(BaseModel):
    """
    Network context captured by API gateway.
    Provides data for 'network_context' in output.
    """
    ip_address: str = Field(..., description="Client IP address")
    user_agent: str = Field(..., description="Raw user agent string")
    ja3_hash: Optional[str] = Field(
        None, 
        description="TLS fingerprint hash from gateway (deprecated, use client_fingerprint)"
    )
    client_fingerprint: Optional[ClientFingerprint] = Field(
        None,
        description="Client device fingerprint with device_id"
    )


# =============================================================================
# Sync Evaluation Request (Root Model)
# =============================================================================

class EvaluationRequest(BaseModel):
    """
    Synchronous evaluation request payload.
    Submitted when a high-risk action requires real-time risk assessment.
    """
    user_session: UserSessionContext = Field(..., description="User and session context")
    business_context: BusinessContext = Field(..., description="Business action context")
    network_context: ClientNetworkContext = Field(..., description="Network/client context")


# =============================================================================
# New Orchestrator API Schemas (Per Security Spec)
# =============================================================================

class SessionPayload(BaseModel):
    """For whom the app starts a session. The engine chooses the session's ID."""
    user_id: Id = Field(..., description="The user who logged in")
    device_id: Optional[Text] = Field(None, description="The device they use; leave it out when the app doesn't know it")


class ProofPayload(BaseModel):
    """The app says that this user passed a second proof in the session, such as a code. How is up to the app."""
    user_id: Id = Field(..., description="The user of the session")


class KeyboardStreamPayload(BaseModel):
    """
    Stream payload for keyboard events with anti-replay protection.
    batch_id must be higher than the last one of the session.
    """
    session_id: Id = Field(..., description="Active session identifier")
    user_id: Id = Field(..., description="Unique user identifier")
    batch_id: BatchNumber = Field(..., description="Batch number, higher than the last one (anti-replay)")
    events: List[KeyboardEvent] = Field(..., max_length=MAX_KEYBOARD_EVENTS, description="Batch of keyboard events")


class MouseStreamPayload(BaseModel):
    """
    Stream payload for mouse events with anti-replay protection.
    batch_id must be higher than the last one of the session.
    """
    session_id: Id = Field(..., description="Active session identifier")
    user_id: Id = Field(..., description="Unique user identifier")
    batch_id: BatchNumber = Field(..., description="Batch number, higher than the last one (anti-replay)")
    events: List[MouseEvent] = Field(..., max_length=MAX_MOUSE_EVENTS, description="Batch of mouse events")


class RequestContext(BaseModel):
    """Request context for /evaluate endpoint."""
    ip_address: Text = Field(..., description="Client IP address")
    user_agent: LongText = Field(..., description="Raw user agent string")
    endpoint: LongText = Field(..., description="API endpoint being accessed")
    method: Text = Field(..., description="HTTP method (GET, POST, etc.)")
    user_id: Id = Field(..., description="Authenticated user identifier")


class EvaluatePayload(BaseModel):
    """
    Payload for /evaluate endpoint with idempotency support.
    eval_id enables replay protection for evaluate calls.
    """
    session_id: Id = Field(..., description="Active session identifier")
    request_context: RequestContext = Field(..., description="Request context")
    business_context: BusinessContext = Field(..., description="Business action context")
    role: Text = Field(..., description="User role (e.g., analyst, admin)")
    mfa_status: Text = Field(..., description="MFA verification status")
    session_start_time: Milliseconds = Field(..., description="Session start timestamp (ms)")
    client_fingerprint: Optional[ClientFingerprint] = Field(None, description="Client device fingerprint")
    eval_id: Optional[Text] = Field(None, description="Unique eval ID for idempotency")
    _rules: Rules = PrivateAttr(default=Rules())  # private, so no request can set it
    
    @property
    def rules(self) -> Rules:
        """What /v1 adds to the question."""
        return self._rules
    
    def under(self, rules: Rules) -> "EvaluatePayload":
        self._rules = rules
        return self
