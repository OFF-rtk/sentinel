"""
Sentinel Session Repository

Redis-based session state management with atomic operations.
Implements all security, consistency, and reliability guarantees.

Key Schemas:
    SESSION:{session_id}         → Session state JSON
    KEYBOARD_STATE:{session_id}  → Keyboard buffer JSON
    MOUSE_STATE:{session_id}     → Mouse buffer JSON
    STRICT:{hash}                → Until when a user's next sessions on one device are asked for more proof
    REFUSED_BATCH:{session_id}:{kind} → The highest batch number that was over the limit
    EVAL_RATE, STREAM_RATE:{session_id}:{second}, USER_...:{user_id}:{second} → Rate limit counters
    EVAL_DEDUP:{eval_id}         → The answer given, and a fingerprint of its question
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Callable

from redis.exceptions import RedisError, WatchError
from .connection import get_redis_client


logger = logging.getLogger(__name__)


# =============================================================================
# Data Models
# =============================================================================

@dataclass
class SessionState:
    """Session state stored in Redis."""
    user_id: Optional[str] = None  # Who the app started it for. None: nobody started it, so nobody may use it
    device_id: Optional[str] = None
    mode: str = "NORMAL"
    strikes: float = 0.0  # Only this session's own
    strict_until: float = 0.0  # Strikes of earlier sessions on this device ask for more proof until then
    last_activity_ts: float = 0.0      # Any activity (stream/eval)
    last_verified_ts: float = 0.0       # Evaluate only (for trust decay)
    last_keyboard_batch_id: int = 0
    last_mouse_batch_id: int = 0
    learning_suspended_until: float = 0.0
    last_clean_activity_ts: Optional[float] = None
    consecutive_allows: int = 0
    last_strike_decay_ts: float = 0.0
    challenge_entered_ts: float = 0.0
    last_decision: Optional[str] = None
    last_risk: Optional[float] = None
    last_eval_ts: Optional[float] = None
    last_eval_id: Optional[str] = None
    
    # Trust system fields
    trust_score: float = 0.0
    proven_at: float = 0.0  # When the app last said that the user passed a second proof here. 0: never
    
    keyboard_window_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SessionState:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class KeyboardState:
    """Keyboard behavioral state stored in Redis."""
    completed_windows: List[Dict[str, Any]] = field(default_factory=list)
    processor: Dict[str, Any] = field(default_factory=dict)  # KeyboardProcessor.state(): what the next batch needs
    last_score: float = 0.0  # The worst score, which fades. Only for the records: `strange_run` is what counts
    strange_run: int = 0  # How many of the latest windows in a row look strange. It doesn't fade
    score_at: float = 0.0  # Until when last_score has faded, by the engine's clock
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> KeyboardState:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class MouseState:
    """Mouse behavioral state stored in Redis."""
    completed_strokes: List[Dict[str, Any]] = field(default_factory=list)
    pending_events: List[Dict[str, Any]] = field(default_factory=list)
    last_score: float = 0.0
    last_event_ts: float = 0.0
    
    # Teleportation detection: clicks with < 3 preceding MOVE events
    # A real human hand always produces micro-movements before clicking.
    total_clicks: int = 0
    teleportation_clicks: int = 0
    only_jumped: bool = False  # The score comes from jumps of the cursor alone, not from the shape of a stroke
    
    def forget_jump(self) -> None:
        """A proof answered it. What the strokes themselves showed stays: a proof never answers a robot's line."""
        if self.only_jumped:
            self.last_score, self.only_jumped = max((s["score"] for s in self.completed_strokes), default=0.0), False
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MouseState:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# =============================================================================
# Repository
# =============================================================================

class SessionRepository:
    """
    Redis-based session state repository with atomic operations.
    
    Implements:
    - Multi-key atomicity via WATCH/MULTI/EXEC
    - Sliding TTL (30 minutes)
    - Rate limiting via Redis counters
    - Eval idempotency via deduplication keys
    """
    
    SESSION_TTL: int = 1800  # 30 minutes
    MAX_RETRIES: int = 5
    BATCH_TOLERANCE: int = 3
    STREAM_RATE_LIMIT: int = 20  # per second
    EVAL_RATE_LIMIT: int = 10   # per second
    USER_STREAM_RATE_LIMIT: int = 60  # per second, all sessions of a user together
    USER_EVAL_RATE_LIMIT: int = 30
    STRICT_TTL: int = 86400
    MAX_PENDING_EVENTS: int = 300  # Mouse events that wait for the end of a stroke
    MAX_COMPLETED_ITEMS: int = 20
    
    def __init__(self) -> None:
        self.client = get_redis_client()
    
    # -------------------------------------------------------------------------
    # Key Builders
    # -------------------------------------------------------------------------
    
    def _session_key(self, session_id: str) -> str:
        return f"SESSION:{session_id}"
    
    def _keyboard_key(self, session_id: str) -> str:
        return f"KEYBOARD_STATE:{session_id}"
    
    def _mouse_key(self, session_id: str) -> str:
        return f"MOUSE_STATE:{session_id}"
    
    def _rate_key(self, session_id: str, prefix: str = "RATE") -> str:
        return f"{prefix}:{session_id}:{int(time.time())}"
    
    def _eval_dedup_key(self, eval_id: str) -> str:
        return f"EVAL_DEDUP:{eval_id}"
    
    # -------------------------------------------------------------------------
    # Session Operations
    # -------------------------------------------------------------------------
    
    def get_session(self, session_id: str) -> Optional[SessionState]:
        """Get session state, returns None if expired/missing."""
        try:
            data = self.client.get(self._session_key(session_id))
            if data is None:
                return None
            return SessionState.from_dict(json.loads(data))  # type: ignore[arg-type]
        except (RedisError, json.JSONDecodeError) as e:
            logger.error(f"Failed to get session {session_id}: {e}")
            return None
    
    def start_session(self, session_id: str, user_id: str, device_id: Optional[str]) -> None:
        """Store a new session for one user and one device. Raises RedisError: the app must know that it didn't work."""
        now = time.time() * 1000.0
        session = SessionState(user_id=user_id, device_id=device_id, last_activity_ts=now, last_strike_decay_ts=now,
                               strict_until=self._strict_until(user_id, device_id))
        self.client.setex(self._session_key(session_id), self.SESSION_TTL, json.dumps(session.to_dict()))
    
    # Strikes follow the device, never the user (FR-003). They ask for proof there and never block: any session can name the
    # owner's device, and what happened in it must not block the owner (US1/4). So only the time is kept in which they fade.
    
    def _strict_key(self, user_id: str, device_id: str) -> str:
        return "STRICT:" + hashlib.sha256(json.dumps([user_id, device_id]).encode()).hexdigest()
    
    def _strict_until(self, user_id: Optional[str], device_id: Optional[str]) -> float:
        """Until when a new session on this device is asked for more proof, or 0. Raises RedisError."""
        until = self.client.get(self._strict_key(user_id, device_id)) if user_id and device_id else None
        return float(until) if until else 0.0  # type: ignore[arg-type]
    
    def remember_strikes(self, session: SessionState) -> None:
        """After a session got a strike: the next ones on this device are strict until it has faded, half a strike per 10 seconds."""
        if not session.user_id or not session.device_id:
            return
        try:
            lasts = min(int(session.strikes * 20), self.STRICT_TTL)
            until = time.time() * 1000.0 + lasts * 1000.0
            if lasts > 0 and until > self._strict_until(session.user_id, session.device_id):
                self.client.setex(self._strict_key(session.user_id, session.device_id), lasts, until)
        except RedisError as e:
            logger.error(f"Failed to remember strikes: {e}")
    
    def remember_refused_batch(self, session_id: str, kind: str, batch_id: int) -> None:
        """A batch over the limit came, so its number is not a skipped one. Else a flood in another session would give strikes here."""
        try:
            if batch_id > self.last_refused_batch(session_id, kind):
                self.client.setex(self._refused_key(session_id, kind), self.SESSION_TTL, batch_id)
        except RedisError as e:
            logger.error(f"Failed to remember a refused batch: {e}")
    
    def last_refused_batch(self, session_id: str, kind: str) -> int:
        """The highest batch number that was over the limit, or 0. Raises RedisError."""
        return int(self.client.get(self._refused_key(session_id, kind)) or 0)  # type: ignore[arg-type]
    
    def _refused_key(self, session_id: str, kind: str) -> str:
        return f"REFUSED_BATCH:{session_id}:{kind}"
    
    def prove_session(self, session: SessionState, session_id: str) -> bool:
        """
        The user of this session passed a second proof. False when that could not be stored.
        
        The strikes end, those of earlier sessions on this device too, and so does a jump of the cursor. What was typed before may be
        someone else's, so it is dropped and never learned.
        """
        def proven(s: SessionState) -> SessionState:
            s.proven_at = time.time() * 1000.0
            s.mode, s.strikes, s.strict_until, s.consecutive_allows = "NORMAL", 0.0, 0.0, 0
            return s
        
        try:
            self.client.delete(self._keyboard_key(session_id))
            if session.user_id and session.device_id:
                self.client.delete(self._strict_key(session.user_id, session.device_id))
        except RedisError as e:
            logger.error(f"Failed to prove a session: {e}")
            return False
        self.forget_jump(session_id)
        return self.update_session_atomic(session_id, proven) is not None
    
    def forget_jump(self, session_id: str) -> None:
        """A jump that a proof answered must not ask for the next code too."""
        mouse_state = self.get_mouse_state(session_id)
        if mouse_state.only_jumped:
            mouse_state.forget_jump()
            self._save_mouse_state(session_id, mouse_state)
    
    def _save_mouse_state(self, session_id: str, mouse_state: MouseState) -> None:
        try:
            self.client.setex(self._mouse_key(session_id), self.SESSION_TTL, json.dumps(mouse_state.to_dict()))
        except RedisError as e:
            logger.error(f"Failed to save mouse state {session_id}: {e}")
    
    def get_started_session(self, session_id: str) -> Optional[SessionState]:
        """The session, or None when the app never started it or it has ended. Raises RedisError: that is neither."""
        data = self.client.get(self._session_key(session_id))
        session = SessionState.from_dict(json.loads(data)) if data else None  # type: ignore[arg-type]
        return session if session and session.user_id is not None else None
    
    def get_or_create_session(self, session_id: str) -> SessionState:
        """Get existing session or create new with defaults."""
        session = self.get_session(session_id)
        if session is None:
            session = SessionState(
                last_activity_ts=time.time() * 1000.0,
                last_strike_decay_ts=time.time() * 1000.0
            )
            self._save_session(session_id, session)
        return session
    
    def _save_session(self, session_id: str, session: SessionState) -> None:
        """Save session with TTL."""
        try:
            self.client.setex(
                self._session_key(session_id),
                self.SESSION_TTL,
                json.dumps(session.to_dict())
            )
        except RedisError as e:
            logger.error(f"Failed to save session {session_id}: {e}")
    
    def refresh_session_ttl(self, session_id: str) -> None:
        """Refresh session TTL (called on /evaluate)."""
        try:
            self.client.expire(self._session_key(session_id), self.SESSION_TTL)
        except RedisError as e:
            logger.warning(f"Failed to refresh TTL {session_id}: {e}")
    
    # -------------------------------------------------------------------------
    # Keyboard State Operations
    # -------------------------------------------------------------------------
    
    def get_keyboard_state(self, session_id: str) -> KeyboardState:
        """Get keyboard state or defaults."""
        try:
            data = self.client.get(self._keyboard_key(session_id))
            if data is None:
                return KeyboardState()
            return KeyboardState.from_dict(json.loads(data))  # type: ignore[arg-type]
        except (RedisError, json.JSONDecodeError) as e:
            logger.error(f"Failed to get keyboard state {session_id}: {e}")
            return KeyboardState()
    
    def reset_keyboard_state(self, session_id: str) -> None:
        """Reset keyboard buffer (on batch gap)."""
        try:
            self.client.delete(self._keyboard_key(session_id))
        except RedisError as e:
            logger.warning(f"Failed to reset keyboard state {session_id}: {e}")
    
    def _save_keyboard_state(self, session_id: str, keyboard_state: KeyboardState) -> None:
        """Save keyboard state with TTL."""
        try:
            self.client.setex(
                self._keyboard_key(session_id),
                self.SESSION_TTL,
                json.dumps(keyboard_state.to_dict())
            )
        except RedisError as e:
            logger.error(f"Failed to save keyboard state {session_id}: {e}")
    
    # -------------------------------------------------------------------------
    # Mouse State Operations
    # -------------------------------------------------------------------------
    
    def get_mouse_state(self, session_id: str) -> MouseState:
        """Get mouse state or defaults."""
        try:
            data = self.client.get(self._mouse_key(session_id))
            if data is None:
                return MouseState()
            return MouseState.from_dict(json.loads(data))  # type: ignore[arg-type]
        except (RedisError, json.JSONDecodeError) as e:
            logger.error(f"Failed to get mouse state {session_id}: {e}")
            return MouseState()
    
    def reset_mouse_state(self, session_id: str) -> None:
        """Reset mouse buffer (on batch gap)."""
        try:
            self.client.delete(self._mouse_key(session_id))
        except RedisError as e:
            logger.warning(f"Failed to reset mouse state {session_id}: {e}")
    
    # -------------------------------------------------------------------------
    # Atomic Multi-Key Operations
    # -------------------------------------------------------------------------
    
    def update_keyboard_stream_atomic(
        self,
        session_id: str,
        session_updates: Callable[[SessionState], SessionState],
        keyboard_state: KeyboardState
    ) -> bool:
        """
        Atomically update SESSION + KEYBOARD_STATE.
        
        Uses WATCH/MULTI/EXEC with retry on conflict.
        """
        session_key = self._session_key(session_id)
        keyboard_key = self._keyboard_key(session_id)
        
        for attempt in range(self.MAX_RETRIES):
            try:
                pipe = self.client.pipeline(True)
                pipe.watch(session_key, keyboard_key)
                
                # Load current session
                raw = self.client.get(session_key)
                if raw is None:
                    session = SessionState(
                        last_activity_ts=time.time() * 1000.0,
                        last_strike_decay_ts=time.time() * 1000.0
                    )
                else:
                    session = SessionState.from_dict(json.loads(raw))  # type: ignore[arg-type]
                
                # Apply updates
                session = session_updates(session)
                
                # Cap buffers
                keyboard_state.completed_windows = keyboard_state.completed_windows[-self.MAX_COMPLETED_ITEMS:]
                
                # Execute atomic write
                pipe.multi()
                pipe.setex(session_key, self.SESSION_TTL, json.dumps(session.to_dict()))
                pipe.setex(keyboard_key, self.SESSION_TTL, json.dumps(keyboard_state.to_dict()))
                pipe.execute()
                
                return True
                
            except WatchError:
                logger.debug(f"Watch conflict on keyboard update, attempt {attempt + 1}")
                continue
            except RedisError as e:
                logger.error(f"Redis error on keyboard update: {e}")
                return False
        
        logger.warning(f"Max retries exceeded for keyboard update {session_id}")
        return False
    
    def update_mouse_stream_atomic(
        self,
        session_id: str,
        session_updates: Callable[[SessionState], SessionState],
        mouse_state: MouseState
    ) -> bool:
        """
        Atomically update SESSION + MOUSE_STATE.
        """
        session_key = self._session_key(session_id)
        mouse_key = self._mouse_key(session_id)
        
        for attempt in range(self.MAX_RETRIES):
            try:
                pipe = self.client.pipeline(True)
                pipe.watch(session_key, mouse_key)
                
                raw = self.client.get(session_key)
                if raw is None:
                    session = SessionState(
                        last_activity_ts=time.time() * 1000.0,
                        last_strike_decay_ts=time.time() * 1000.0
                    )
                else:
                    session = SessionState.from_dict(json.loads(raw))  # type: ignore[arg-type]
                
                session = session_updates(session)
                
                mouse_state.completed_strokes = mouse_state.completed_strokes[-self.MAX_COMPLETED_ITEMS:]
                mouse_state.pending_events = mouse_state.pending_events[-self.MAX_PENDING_EVENTS:]
                
                pipe.multi()
                pipe.setex(session_key, self.SESSION_TTL, json.dumps(session.to_dict()))
                pipe.setex(mouse_key, self.SESSION_TTL, json.dumps(mouse_state.to_dict()))
                pipe.execute()
                
                return True
                
            except WatchError:
                logger.debug(f"Watch conflict on mouse update, attempt {attempt + 1}")
                continue
            except RedisError as e:
                logger.error(f"Redis error on mouse update: {e}")
                return False
        
        logger.warning(f"Max retries exceeded for mouse update {session_id}")
        return False
    
    def update_session_atomic(
        self,
        session_id: str,
        update_fn: Callable[[SessionState], SessionState]
    ) -> Optional[SessionState]:
        """
        Atomically update session state only (for /evaluate).
        """
        session_key = self._session_key(session_id)
        
        for attempt in range(self.MAX_RETRIES):
            try:
                pipe = self.client.pipeline(True)
                pipe.watch(session_key)
                
                raw = self.client.get(session_key)
                if raw is None:
                    session = SessionState(
                        last_activity_ts=time.time() * 1000.0,
                        last_strike_decay_ts=time.time() * 1000.0
                    )
                else:
                    session = SessionState.from_dict(json.loads(raw))  # type: ignore[arg-type]
                
                session = update_fn(session)
                
                pipe.multi()
                pipe.setex(session_key, self.SESSION_TTL, json.dumps(session.to_dict()))
                pipe.execute()
                
                return session
                
            except WatchError:
                logger.debug(f"Watch conflict on session update, attempt {attempt + 1}")
                continue
            except RedisError as e:
                logger.error(f"Redis error on session update: {e}")
                return None
        
        logger.warning(f"Max retries exceeded for session update {session_id}")
        return None
    
    # -------------------------------------------------------------------------
    # Rate Limiting
    # -------------------------------------------------------------------------
    
    def check_stream_rate_limit(self, session_id: str, user_id: str) -> bool:
        """20 batches a second per session, 60 per user."""
        return self._check_rate_limit("STREAM_RATE", session_id, self.STREAM_RATE_LIMIT, user_id, self.USER_STREAM_RATE_LIMIT)
    
    def check_eval_rate_limit(self, session_id: str, user_id: str) -> bool:
        """10 questions a second per session, 30 per user."""
        return self._check_rate_limit("EVAL_RATE", session_id, self.EVAL_RATE_LIMIT, user_id, self.USER_EVAL_RATE_LIMIT)
    
    def _check_rate_limit(self, prefix: str, session_id: str, limit: int, user_id: str, user_limit: int) -> bool:
        """
        Count one request, and say if it is within both limits.
        
        The limit of the user never refuses the first request of a session in a second: else a stranger with a few sessions
        on the account could use it up, and lock the owner out.
        """
        try:
            count = self._count(f"{prefix}:{session_id}")
            return count <= limit and (self._count(f"USER_{prefix}:{user_id}") <= user_limit or count == 1)
        except RedisError as e:
            logger.warning(f"Rate limit check failed: {e}")
            return True  # Fail open
    
    def _count(self, name: str) -> int:
        """How many times this was counted in this second."""
        key = f"{name}:{int(time.time())}"
        count = self.client.incr(key)
        if count == 1:
            self.client.expire(key, 2)  # Auto-cleanup
        return count  # type: ignore[return-value]
    
    # -------------------------------------------------------------------------
    # Idempotency
    # -------------------------------------------------------------------------
    
    def get_answer(self, eval_id: str) -> Optional[Dict[str, Any]]:
        """What keep_answer() stored for this eval_id, or None."""
        try:
            data = self.client.get(self._eval_dedup_key(eval_id))
            return json.loads(data) if data else None  # type: ignore[arg-type]
        except RedisError as e:
            logger.warning(f"Idempotency check failed: {e}")
            return None
    
    def keep_answer(self, eval_id: str, question: str, answer: Dict[str, Any]) -> None:
        """Keep an answer for 60 seconds, with the fingerprint of the question it was given to."""
        try:
            self.client.setex(self._eval_dedup_key(eval_id), 60, json.dumps({"question": question, "answer": answer}))
        except RedisError as e:
            logger.warning(f"Failed to keep an answer: {e}")
