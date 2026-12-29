"""
Sentinel Session Repository

Redis-based session state management. Two rules hold for all of it (issue 25):
- An error is an error. A read or write that fails raises RedisError and is never taken for "nothing there" or "done" (FR-017)
- Who changes a session has its lock, reads it after that, and writes everything in one transaction (FR-018)

Key Schemas. Every name starts with the app: {app}:SESSION:{session_id} and so on (FR-003). A new kind also goes into KINDS in connection.py
    SESSION:{session_id}         → Session state JSON
    KEYBOARD_STATE:{session_id}  → Keyboard buffer JSON
    MOUSE_STATE:{session_id}     → Mouse buffer JSON
    STRICT:{hash of the user}:{hash of the device} → Until when a user's next sessions on one device are asked for more proof, and because of which session
    REFUSED_BATCH:{session_id}:{kind} → The highest batch number that was over the limit
    EVAL_RATE, STREAM_RATE:{session_id}:{second}, USER_...:{user_id}:{second}, APP_...:{second} → Rate limit counters
    LOCK:{session_id}            → Which request works on this session now
    USER_SESSIONS:{user_id}      → The user's sessions, at most 20. Not those before a login
    EVAL_DEDUP:{eval_id}         → The answer given, and a fingerprint of its question
    OPEN_ENDS, OPEN_HELD, OPEN_SIZES → What the app's sessions without a user take, see before_login.py

A session without a user (`open`) is stored smaller than others, because a stranger can start as many as the app allows: only what differs from a new
session, and its behaviour packed.
"""

from __future__ import annotations

import base64
import json
import logging
import math
import secrets
import threading
import time
import zlib
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict, replace
from functools import partial
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Tuple

from redis.exceptions import RedisError, WatchError
from .apps import current_app
from .before_login import count_again, make_room
from .connection import get_redis_client, hashed, name_of, one_of
from .errors import OurOwn, said


logger = logging.getLogger(__name__)


class SessionBusy(OurOwn, RedisError):
    """The session's lock didn't come free in time, or it was lost. Handled like a Redis that is away: nothing is certain."""


class SessionEnded(OurOwn, RedisError):
    """The session ended while a request worked on it. It must not come back."""


class NoRoom(OurOwn, RedisError):
    """The app's share for sessions before a login is full of sessions that must stay. Nothing was written."""


# =============================================================================
# Data Models
# =============================================================================

Part = Tuple[float, int, float]  # What one session's strikes do to its device: strict until when, the session's `lift`, and when the last strike came
Value = Optional[Tuple[int, str]]  # What is written under a name: its seconds and text, or None to delete it


@dataclass
class SessionState:
    """Session state stored in Redis."""
    user_id: Optional[str] = None  # Who the app started it for. None: nobody started it, so nobody may use it
    device_id: Optional[str] = None
    open: bool = False  # Started before a login (/v1): it has no user yet, and gets one by a login that works or a proof
    logged_in: bool = True  # False until the app says that the login worked
    started_ts: float = 0.0
    mode: str = "NORMAL"
    strikes: float = 0.0  # Only this session's own
    strikes_given: float = 0.0  # All it ever got, also those that ended. Two values of it say how many came in between (issue 68)
    first_strike_ts: float = 0.0  # Strikes hold a session before a login for a minute from here, once (before_login.py)
    strict_until: float = 0.0  # Strikes of earlier sessions on this device ask for more proof until then
    strict_by: Dict[str, Part] = field(default_factory=dict)  # Which sessions those were
    was_blocked: bool = False  # Since the last lift. Then each batch asks whether a person lifted the block, also long after the last BLOCK
    lift: int = 0  # The id of the last block of this session that a person lifted, once what led to it is forgotten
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
    damaged_model: bool = False  # Typing came that could not be judged, because the stored model is damaged
    proven_at: float = 0.0  # When the app last said that the user passed a second proof here. 0: never
    proofs: Dict[str, float] = field(default_factory=dict)  # The same for each kind, also for one that not every action takes (/v1)
    
    # Behaviour that came through /v1
    last_batch: str = ""  # A fingerprint, to know the same batch when it comes again
    missed_batches: int = 0  # Since the last question
    input_before_login: bool = False  # It is dropped when the session gets its user, but not missing when the login is asked
    input_before_lift: bool = False  # The same for what is dropped when a person lifted the session's block, or to save room (_keep_less)
    silent_since_login: bool = False  # Nothing came since the login. What came before says nothing about this user
    typing_model_version: Optional[int] = None  # Of the user's model that the last typing was compared with
    
    keyboard_window_count: int = 0
    
    def strike(self, number: float) -> None:
        self.strikes += number
        self.strikes_given += number
        self.first_strike_ts = self.first_strike_ts or time.time() * 1000.0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def changed(self) -> Dict[str, Any]:
        return changes(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SessionState:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


def changes(state: Any) -> Dict[str, Any]:
    """Only what differs from a new state of its kind. from_dict() fills in the rest."""
    new = asdict(type(state)())
    return {name: value for name, value in asdict(state).items() if value != new[name]}


def is_strict(parts: Dict[str, Part], until: float, lifted: Dict[str, int]) -> bool:
    """
    Whether strikes of an earlier session on a device still count. What a session did before its block was lifted doesn't.
    
    parts: SessionState.strict_by. until: its strict_until, for a session saved by an engine that didn't know whose strikes they were.
    """
    now = time.time() * 1000.0
    if not parts:
        return now < until
    return any(now < end and lifted.get(session, 0) <= lift for session, (end, lift, *_) in parts.items())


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
    Redis-based session state repository.
    
    Implements:
    - One lock per session, and one transaction per change (MULTI/EXEC)
    - Sliding TTL (30 minutes)
    - Rate limiting via Redis counters
    - Eval idempotency via deduplication keys
    """
    
    SESSION_TTL: int = 1800  # 30 minutes
    NOTES_PER_SESSION: int = 20  # Reports that are not settled
    MAX_RETRIES: int = 5
    LOCK_WAIT: float = 1.0  # seconds a request waits for the one before it in the same session
    LOCK_LASTS: float = 10.0  # seconds until the lock of a request that died ends by itself
    SESSIONS_PER_USER: int = 20  # one more ends the one that was not used for the longest time
    STRICT_BY: int = 20  # sessions whose strikes a device remembers, those that count for the longest time
    STREAM_RATE_LIMIT: int = 20  # per second
    EVAL_RATE_LIMIT: int = 10   # per second
    USER_STREAM_RATE_LIMIT: int = 60  # per second, all sessions of a user together
    USER_EVAL_RATE_LIMIT: int = 30
    STRICT_TTL: int = 86400
    MAX_PENDING_EVENTS: int = 300  # Mouse events that wait for the end of a stroke
    MAX_COMPLETED_ITEMS: int = 20
    BLOCK_LASTS: float = 3600.0  # seconds, as in audit_logger.py, which can't be imported here: it needs core, and core needs this
    FADES_AT_ONCE: float = 3.0  # strikes, as in the orchestrator. More of them would block the next question
    PART_BEFORE_LOGIN: float = 0.5  # of Redis's memory, for the sessions without a user of all apps together
    USUAL_LIMIT: int = 96 * 1024 * 1024  # bytes, as in compose.yaml. For a Redis that has no limit
    
    def __init__(self) -> None:
        self.client = get_redis_client()
        self._mine = threading.local()  # the locks that this thread has: session ID -> token
        self._work = threading.local()  # what this thread does after it let go of its lock
        self._limit, self._limit_read = 0, float("-inf")
    
    # -------------------------------------------------------------------------
    # Key Builders
    # -------------------------------------------------------------------------
    
    def _session_key(self, session_id: str) -> str:
        return name_of("SESSION", session_id)
    
    def _keyboard_key(self, session_id: str) -> str:
        return name_of("KEYBOARD_STATE", session_id)
    
    def _mouse_key(self, session_id: str) -> str:
        return name_of("MOUSE_STATE", session_id)
    
    def _lock_key(self, session_id: str) -> str:
        return name_of("LOCK", session_id)
    
    def _eval_dedup_key(self, eval_id: str) -> str:
        return name_of("EVAL_DEDUP", eval_id)
    
    def _list_key(self, user_id: Optional[str]) -> str:
        return name_of("USER_SESSIONS", str(user_id))
    
    # -------------------------------------------------------------------------
    # One request at a time for each session (FR-018)
    # -------------------------------------------------------------------------
    
    @contextmanager
    def locked(self, session_id: str) -> Iterator[None]:
        """
        Only one request works on a session. What it needs is read inside, so that it isn't old. Raises SessionBusy.
        
        The lock is in Redis, so it also holds between several engine processes. A thread that has it already goes on.
        """
        mine = self._mine.__dict__
        if session_id in mine:
            yield
            return
        token, key = secrets.token_hex(8), self._lock_key(session_id)
        give_up = time.monotonic() + self.LOCK_WAIT
        while not self.client.set(key, token, nx=True, px=int(self.LOCK_LASTS * 1000)):
            if time.monotonic() >= give_up:
                raise SessionBusy("Another request of this session takes too long")
            time.sleep(0.01)
        mine[session_id] = token
        later: List[Callable[[], None]] = []
        self._work.later = later
        try:
            yield
        finally:
            del mine[session_id]
            self._unlock(key, token)
        for work in later:  # not after an error
            work()
    
    def _unlock(self, key: str, token: str) -> None:
        """Ends the lock if it is still ours. Never raises: the work is done, and the lock ends by itself too."""
        try:
            with self.client.pipeline() as pipe:
                pipe.watch(key)
                if pipe.get(key) == token:
                    pipe.multi()
                    pipe.delete(key)
                    pipe.execute()
        except RedisError as e:
            logger.warning(f"A lock was not ended, it ends by itself: {said(e)}")
    
    def after_unlock(self, work: Callable[[], None]) -> None:
        """Do this when this thread has let go of the session's lock: slow work that doesn't touch the session."""
        self._work.later.append(work)
    
    def save(
        self,
        session_id: str,
        session: SessionState,
        keyboard: Optional[KeyboardState] = None,
        mouse: Optional[MouseState] = None,
        new_strikes: bool = False,
        also: Optional[Mapping[str, Value | Callable[[Any], Value]]] = None
    ) -> Callable[[], None]:
        """
        Write what a request changed: all of it or nothing, only while it still has the lock, and only if the session hasn't
        ended. Raises RedisError. Returns a function that takes it all back.
        
        new_strikes: the session got a strike, so the next sessions on this device are strict for a while.
        also: other keys of the same transaction, each with its new value, or how to make that from the old one.
        """
        lock, strict_key = self._lock_key(session_id), None
        if new_strikes and session.user_id and session.device_id:
            strict_key = self._strict_key(session.user_id, session.device_id)
        more = session.open and bool(keyboard or mouse)  # new behaviour. Only that is refused without room, never a block
        if session.open and self._keeps_less(session):
            keyboard, mouse = self._keep_less(session_id, session, keyboard, mouse)
        writes: Dict[str, Value | Callable[[Any], Value]] = {
            self._session_key(session_id): (self.SESSION_TTL, self._session_text(session)), **(also or {})}
        if keyboard:
            keyboard.completed_windows = keyboard.completed_windows[-self.MAX_COMPLETED_ITEMS:]
            writes[self._keyboard_key(session_id)] = self._behaviour(keyboard, session.open)
        if mouse:
            mouse.completed_strokes = mouse.completed_strokes[-self.MAX_COMPLETED_ITEMS:]
            mouse.pending_events = mouse.pending_events[-self.MAX_PENDING_EVENTS:]
            writes[self._mouse_key(session_id)] = self._behaviour(mouse, session.open)
        if more:
            self._make_room(session_id, sum(len(key) + len(value[1]) for key, value in writes.items() if isinstance(value, tuple)))
        for _ in range(self.MAX_RETRIES):
            with self.client.pipeline() as pipe:
                keys = [*writes, *([strict_key] if strict_key else [])]
                pipe.watch(lock, *keys)
                if pipe.get(lock) != self._mine.__dict__.get(session_id, ""):
                    raise SessionBusy("The lock of this session was lost")
                before = {key: (pipe.get(key), pipe.pttl(key)) for key in keys}
                if before[self._session_key(session_id)][0] is None:
                    raise SessionEnded("The session ended meanwhile")
                was_open = '"open": true' in str(before[self._session_key(session_id)][0])
                now = {key: value(before[key][0]) if callable(value) else value for key, value in writes.items()}
                strict = self._strict_entry(session_id, session, before[strict_key][0]) if strict_key else None
                if strict_key and strict:
                    now[strict_key] = strict
                pipe.multi()
                for key, value in now.items():
                    if value:
                        pipe.setex(key, *value)
                    else:
                        pipe.delete(key)
                pipe.expire(self._tries_key(session_id), self.SESSION_TTL)
                # The list must last as long as the sessions in it, else 20 in use would no longer count (the limit in start_session)
                if not session.open:
                    pipe.sadd(self._list_key(session.user_id), session_id)
                    pipe.expire(self._list_key(session.user_id), self.SESSION_TTL)
                if was_open:
                    count_again(pipe, self._keys_of("*"), session_id)
                try:
                    pipe.execute()
                    return lambda: self._take_back(lock, session_id, now, before, was_open)
                except WatchError:  # another session made this device strict, or the session or its lock is gone
                    continue
        raise SessionBusy("This session's keys change all the time")
    
    def _take_back(self, lock: str, session_id: str, written: Dict[str, Value], before: Dict[str, Any], was_open: bool) -> None:
        """After save(): as if it had not been. What someone else has changed since then stays. Never raises."""
        try:
            with self.client.pipeline() as pipe:
                pipe.watch(lock, *written)
                if pipe.get(lock) != self._mine.__dict__.get(session_id, ""):
                    raise SessionBusy("The lock of this session was lost")
                ours = [key for key, value in written.items() if pipe.get(key) == (value[1] if value else None)]
                pipe.multi()
                for key in ours:
                    value, lasts = before[key]
                    if value is None:
                        pipe.delete(key)
                    else:
                        pipe.psetex(key, max(int(lasts), 1), value)
                if was_open:
                    count_again(pipe, self._keys_of("*"), session_id)
                pipe.execute()
        except RedisError as e:
            logger.error(f"What an unanswered question changed could not be taken back: {said(e)}")
    
    # -------------------------------------------------------------------------
    # Session Operations
    # -------------------------------------------------------------------------
    
    def _read(self, key: str) -> Optional[Dict[str, Any]]:
        """The stored object, or None when there is none."""
        data = self.client.get(key)
        return json.loads(self._unpacked(data)) if data else None  # type: ignore[arg-type]
    
    def _behaviour(self, behaviour: KeyboardState | MouseState, is_open: bool) -> Optional[Tuple[int, str]]:
        """How it is stored. Without a user packed: much of it takes about a sixth of the bytes, for a millisecond of work. None: there is nothing to store."""
        if not is_open:
            return self.SESSION_TTL, json.dumps(behaviour.to_dict())
        what = changes(behaviour)
        plain = json.dumps(what)
        packed = "z:" + base64.b64encode(zlib.compress(plain.encode())).decode()
        return (self.SESSION_TTL, min(plain, packed, key=len)) if what else None
    
    @staticmethod
    def _unpacked(data: str) -> str:
        return zlib.decompress(base64.b64decode(data[2:])).decode() if data.startswith("z:") else data
    
    @staticmethod
    def _session_text(session: SessionState) -> str:
        return json.dumps(session.changed() if session.open else session.to_dict())
    
    def get_session(self, session_id: str) -> Optional[SessionState]:
        """The session, or None when it has ended or never was."""
        data = self._read(self._session_key(session_id))
        return SessionState.from_dict(data) if data else None
    
    def start_session(self, session_id: str, user_id: str, device_id: Optional[str]) -> None:
        """
        Store a new session for one user and one device.
        
        Each user has at most 20, and the one that wasn't used for the longest time ends. A new one is never refused: a stranger who
        starts many could else lock the owner out. An owner whose session ends that way starts a new one, as after 30 minutes.
        """
        now = time.time() * 1000.0
        session = SessionState(user_id=user_id, device_id=device_id, started_ts=now, last_activity_ts=now, last_strike_decay_ts=now)
        self._take_strictness(session)
        list_key = self._list_key(user_id)
        with self.client.pipeline() as pipe:
            pipe.sadd(list_key, session_id)
            pipe.expire(list_key, self.SESSION_TTL)
            pipe.setex(self._session_key(session_id), self.SESSION_TTL, json.dumps(session.to_dict()))
            pipe.smembers(list_key)
            others = sorted(pipe.execute()[-1] - {session_id})
        self._end_unused(list_key, others)
    
    def _end_unused(self, list_key: str, others: List[str]) -> None:
        """The user has one session more than `others`. End those that are too many."""
        with self.client.pipeline() as pipe:
            for other in others:
                pipe.pttl(self._session_key(other))
            left = dict(zip(others, pipe.execute())) if others else {}  # every use sets it to 30 minutes again
            ended = [other for other in others if left[other] < 0]
            unused = sorted((other for other in others if left[other] >= 0), key=lambda other: left[other])
            ended += unused[:max(len(unused) - self.SESSIONS_PER_USER + 1, 0)]
            if ended:
                pipe.delete(*(key for other in ended for key in self._keys_of(other)))
                pipe.srem(list_key, *ended)
                pipe.execute()
    
    def start_open_session(self, session_id: str, device_id: Optional[str]) -> None:
        """A session before any login (/v1). Nobody's limit of 20 holds for it, only the app's own: so many per second, and a share of the memory. Raises NoRoom."""
        now = time.time() * 1000.0
        text = self._session_text(SessionState(
            open=True, logged_in=False, device_id=device_id, started_ts=now, last_activity_ts=now, last_strike_decay_ts=now))
        self._make_room(session_id, len(text))
        with self.client.pipeline() as pipe:
            pipe.setex(self._session_key(session_id), self.SESSION_TTL, text)
            count_again(pipe, self._keys_of("*"), session_id)
            pipe.execute()
    
    # Sessions without a user, all of an app together (issue 70)
    
    def memory_limit(self) -> int:
        """How many bytes Redis may use. Read again after a minute, because the admin can change it."""
        if time.monotonic() - self._limit_read > 60:
            self._limit, self._limit_read = int(self.client.info("memory").get("maxmemory") or 0), time.monotonic()  # type: ignore[union-attr]
        return self._limit or self.USUAL_LIMIT
    
    def share_before_login(self) -> int:
        """How many bytes this app's sessions without a user may take. The same for each app, used or not: so a flood in one is not felt in another."""
        return int(self.memory_limit() * self.PART_BEFORE_LOGIN / current_app().apps)
    
    def _make_room(self, of: str, size: int) -> None:
        if not make_room(self.client, self._keys_of("*"), of, size, self.share_before_login()):
            raise NoRoom("No room for one more session before a login")
    
    def _keeps_less(self, session: SessionState) -> bool:
        """Many of these may come, so they have to be small. Their behaviour decides nothing now: the next question is a BLOCK anyway."""
        blocked = session.last_decision == "BLOCK" and time.time() * 1000.0 < (session.last_eval_ts or 0.0) + self.BLOCK_LASTS * 1000.0
        return blocked or session.strikes > self.FADES_AT_ONCE
    
    def _keep_less(self, session_id: str, session: SessionState, keyboard: Optional[KeyboardState], mouse: Optional[MouseState]) -> Tuple[KeyboardState, MouseState]:
        """What was found in the behaviour, without the behaviour: when the block ends by itself, a robot is still one."""
        keyboard, mouse = keyboard or self.get_keyboard_state(session_id), mouse or self.get_mouse_state(session_id)
        session.input_before_lift = session.input_before_lift or self.any_input(keyboard, mouse)
        unreadable = {"unreadable": True} if keyboard.processor.get("unreadable") else {}
        return KeyboardState(processor=unreadable), replace(mouse, completed_strokes=[], pending_events=[])
    
    def give_to(self, session_id: str, user_id: str, logged_in: bool) -> Callable[[], None]:
        """
        An open session belongs to this user from now on; one that is theirs already only notes the login. Call it with the lock.
        Returns a function that takes it back. When it stays, call end_unused().
        
        What was typed before is dropped, so it is never learned: nobody can say whose it was. Only that it could not be read stays,
        until typing comes that can, or a full proof: a proof that isn't full must not take it away.
        """
        session = self.get_open_session(session_id, before_login=True)
        session.silent_since_login = session.silent_since_login or logged_in and not session.logged_in
        if not session.open:
            session.logged_in = session.logged_in or logged_in
            return self.save(session_id, session)
        typed = self.get_keyboard_state(session_id).processor
        session.input_before_login = session.input_before_lift or bool(typed.get("keystroke_count"))
        session.input_before_lift = False
        left = (self.SESSION_TTL, json.dumps(KeyboardState(processor={"unreadable": True}).to_dict())) if typed.get("unreadable") else None
        session.open, session.user_id, session.logged_in = False, user_id, logged_in
        self._take_strictness(session)
        return self.save(session_id, session, also={self._keyboard_key(session_id): left})
    
    # Every report that can change a session (a login, a proof) is noted when it comes, before anything can fail, until it is settled:
    # its change is made and Postgres has it. So one that is sent again is known, wherever its first try ended: a proof is as old as
    # that try, and one from before a lift stays ended (D-099). The notes last exactly as long as the session, see save()
    
    def _tries_key(self, session_id: str) -> str:
        return name_of("FIRST_TRIES", session_id)
    
    def note_first_try(self, session_id: str, report: str, now: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Note this report, unless it is noted already: then this gives that note. None: this is its first try, as far as is known.
        
        now: when it came (`at`), and the session's lift and its `strikes_given` at that time (`since`).
        `taken_back` in a note: Postgres may have the report although its change was undone.
        A session has room for 20. After that one more note, "", says since when some have none: such a report counts as that old for a lift and for strikes.
        """
        key = self._tries_key(session_id)
        with self.client.pipeline() as pipe:
            pipe.hget(key, report)
            pipe.hget(key, "")
            pipe.hlen(key)
            earlier, no_room, count = pipe.execute()
            if earlier:
                return json.loads(earlier)
            note = json.dumps({**now, "taken_back": False})
            full = no_room is not None or count >= self.NOTES_PER_SESSION
            name = "" if full else report
            pipe.hsetnx(key, name, note)
            pipe.expire(key, self.SESSION_TTL)
            pipe.hget(key, name)
            count_again(pipe, self._keys_of("*"), session_id)  # from now on it must stay
            new, _, stored, _ = pipe.execute()
        if full:
            return {**json.loads(stored), "at": now["at"]}
        return None if new else json.loads(stored)
    
    def taken_back(self, session_id: str, report: str) -> Optional[Dict[str, Any]]:
        """The note of a report whose change was undone and that still has to bring it. Call it with the lock."""
        stored = self.client.hget(self._tries_key(session_id), report)
        note = json.loads(stored) if stored else {}  # type: ignore[arg-type]
        return note if note.get("taken_back") else None
    
    def note_taken_back(self, session_id: str, report: str, first: Dict[str, Any]) -> None:
        """Never raises: the reason for taking it back is what the app has to hear."""
        try:
            if self.client.hexists(self._tries_key(session_id), report):
                self.client.hset(self._tries_key(session_id), report, json.dumps({**first, "taken_back": True}))
        except RedisError as e:
            logger.error(f"A report was taken back without a note: {said(e)}")
    
    def forget_first_try(self, session_id: str, report: str) -> None:
        """The report is settled. Never raises: a note that stays does no harm."""
        try:
            with self.client.pipeline() as pipe:
                pipe.hdel(self._tries_key(session_id), report)
                count_again(pipe, self._keys_of("*"), session_id)
                pipe.execute()
        except RedisError as e:
            logger.warning(f"The note of a settled report stays: {said(e)}")
    
    def end_unused(self, session_id: str, user_id: str) -> None:
        """This session is one of the user's now, so another one may be too many."""
        list_key = self._list_key(user_id)
        self._end_unused(list_key, sorted(self.client.smembers(list_key) - {session_id}))  # type: ignore[operator]
    
    def forget_user(self, user_id: str) -> None:
        """
        An app deletes this user: their sessions and all live data end (FR-014). Raises RedisError; then the app sends it again.
        
        A request that is on its way finds its session gone when it saves, and writes nothing. Counters end by themselves within 2 seconds,
        and a lock within 10: it belongs to the request that has it.
        """
        list_key = self._list_key(user_id)
        sessions = self.client.smembers(list_key)
        with self.client.pipeline() as pipe:
            for session_id in sessions:  # type: ignore[union-attr]
                pipe.delete(*self._keys_of(session_id))
                pipe.srem(list_key, session_id)  # not the list itself: a new session may just have come
            pipe.execute()
        # Names that hold the user hashed, or a session. Redis can only find them by looking at all names, without stopping for others
        lock, theirs = name_of("LOCK", ""), {hashed(user_id), *sessions}  # type: ignore[misc]
        found = [key for key in self.client.scan_iter(f"{current_app().app}:*", count=1000)
                 if not key.startswith(lock) and not theirs.isdisjoint(key.split(":"))]
        for at in range(0, len(found), 1000):
            self.client.delete(*found[at:at + 1000])
    
    # Strikes follow the device, never the user (FR-003). They ask for proof there and never block: any session can name the
    # owner's device, and what happened in it must not block the owner (US1/4). So only the time is kept in which they fade, for each
    # session apart: when a person lifts the block of one, only its part ends (issue 54).
    
    def _strict_key(self, user_id: str, device_id: str) -> str:
        return name_of("STRICT", *one_of(user_id, device_id))
    
    def _keys_of(self, session_id: str) -> List[str]:
        return [self._session_key(session_id), self._keyboard_key(session_id), self._mouse_key(session_id),
                self._refused_key(session_id, "keyboard"), self._refused_key(session_id, "mouse"), self._tries_key(session_id)]
    
    def _take_strictness(self, session: SessionState) -> None:
        """A session on this device begins: until when it is asked for more proof, and because of whom."""
        session.strict_by = self.strict_by(session.user_id, session.device_id)
        session.strict_until = max((until for until, *_ in session.strict_by.values()), default=0.0)
    
    def strict_by(self, user_id: Optional[str], device_id: Optional[str]) -> Dict[str, Part]:
        """The earlier sessions whose strikes ask this user for more proof on this device."""
        return self._strict_parts(self.client.get(self._strict_key(user_id, device_id))) if user_id and device_id else {}
    
    @staticmethod
    def _strict_parts(stored: Any) -> Dict[str, Part]:
        """
        Whose strikes still count on a device. Until issue 54 it was one number for all, which counts as nobody's: no lift ends it.
        Until issue 68 a part had no time. Such a one counts as old: any proof ends it.
        """
        parts = json.loads(stored) if stored else {}
        if not isinstance(parts, dict):
            parts = {"": (parts, 0)}
        now = time.time() * 1000.0
        return {session: (until, lift, *(came or [0.0])) for session, (until, lift, *came) in parts.items() if until > now}
    
    def _strict_entry(self, session_id: str, session: SessionState, before: Any) -> Value:
        """After a session got a strike: the next ones on this device are strict until it has faded, half a strike per 10 seconds."""
        lasts, now = min(int(session.strikes * 20), self.STRICT_TTL), time.time() * 1000.0
        if lasts <= 0:
            return None
        return self._strict_text({**self._strict_parts(before), session_id: (now + lasts * 1000.0, session.lift, now)})
    
    def _strict_since(self, since: float, before: Any) -> Value:
        """After a proof that was passed then: the parts of sessions that got a strike later. None: there are none."""
        return self._strict_text({session: part for session, part in self._strict_parts(before).items() if part[2] > since})
    
    def _strict_text(self, parts: Dict[str, Part]) -> Value:
        longest = sorted(parts.items(), key=lambda part: part[1][0])[-self.STRICT_BY:]
        if not longest:
            return None
        return max(math.ceil((longest[-1][1][0] - time.time() * 1000.0) / 1000.0), 1), json.dumps(dict(longest))
    
    def remember_refused_batch(self, session_id: str, kind: str, batch_id: int) -> None:
        """A batch over the limit came, so its number is not a skipped one. Else a flood in another session would give strikes here."""
        if batch_id > self.last_refused_batch(session_id, kind):
            self.client.setex(self._refused_key(session_id, kind), self.SESSION_TTL, batch_id)
    
    def last_refused_batch(self, session_id: str, kind: str) -> int:
        """The highest batch number that was over the limit, or 0."""
        return int(self.client.get(self._refused_key(session_id, kind)) or 0)  # type: ignore[arg-type]
    
    def _refused_key(self, session_id: str, kind: str) -> str:
        return name_of("REFUSED_BATCH", session_id, kind)
    
    def drop_typing(self, session_id: str) -> None:
        """What was typed before a proof may be someone else's, so it is never learned."""
        self.client.delete(self._keyboard_key(session_id))
    
    def prove_session(self, session_id: str, kind: Optional[str] = None, full: bool = True, first: Optional[Dict[str, Any]] = None) -> Optional[Callable[[], None]]:
        """
        The user of this session passed a second proof. Returns a function that takes it back, or None: the session has ended.
        
        What was typed before is dropped. The strikes end, those of earlier sessions on this device too, and so does a jump of the cursor. Not after a proof that isn't
        full, because not every action of the app takes it: it only answers for those that do (/v1).
        first: the note of its first try (note_first_try), for one that is sent again. It is as old as that: it never makes a newer proof older,
        and strikes that came later stay, here and on the device (issue 68). When some have faded, those were the oldest.
        """
        session = self.get_session(session_id)
        if session is None:
            return None
        at = first["at"] if first else time.time() * 1000.0
        if kind:
            session.proofs[kind] = max(at, session.proofs.get(kind, 0.0))
        if not full:
            return self.save(session_id, session)
        session.proven_at = max(at, session.proven_at)
        came_later = session.strikes_given - first.get("strikes", session.strikes_given) if first else 0.0
        session.mode, session.strikes, session.consecutive_allows = "NORMAL", max(min(session.strikes, came_later), 0.0), 0
        session.strict_until, session.strict_by = 0.0, {}  # not asked in a session with a proof
        strict = partial(self._strict_since, first.get("since", at)) if first else None
        mouse = self.get_mouse_state(session_id)
        jumped = mouse.only_jumped
        if jumped:
            mouse.forget_jump()  # a jump that a proof answered must not ask for the next code too
        return self.save(session_id, session, mouse=mouse if jumped else None,
                         also={self._strict_key(session.user_id or "", session.device_id or ""): strict, self._keyboard_key(session_id): None})
    
    def start_over(self, session_id: str, lift: int) -> bool:
        """
        A person lifted this session's block: forget what led to it, or the next question would block again (P-092). Call it with the lock.
        
        lift: the id of that block. Once for each: what comes after the lift counts. Returns whether it did something.
        What stays: whose session it is, batch numbers (an old batch can't be sent again), strikes of other sessions on the device,
        the user's models and known devices. What was typed before is dropped without being learned.
        """
        session = self.get_session(session_id)
        if session is None or lift <= session.lift:
            return False
        session.lift = lift
        session.input_before_lift = session.input_before_lift or self.any_input(self.get_keyboard_state(session_id), self.get_mouse_state(session_id))
        session.mode, session.strikes, session.last_strike_decay_ts = "NORMAL", 0.0, time.time() * 1000.0
        session.consecutive_allows, session.challenge_entered_ts, session.trust_score = 0, 0.0, 0.0
        session.proven_at, session.proofs = 0.0, {}
        session.keyboard_window_count, session.missed_batches, session.last_decision, session.was_blocked = 0, 0, None, False
        self.save(session_id, session, also={self._keyboard_key(session_id): None, self._mouse_key(session_id): None})
        return True
    
    @staticmethod
    def any_input(keyboard: KeyboardState, mouse: MouseState) -> bool:
        """Whether one key or mouse event of the session arrived."""
        return bool(keyboard.processor.get("keystroke_count") or mouse.pending_events or mouse.completed_strokes or mouse.total_clicks)
    
    def get_started_session(self, session_id: str, before_login: bool = False) -> Optional[SessionState]:
        """The session, or None when the app never started it or it has ended. One without a user only counts with before_login."""
        data = self._read(self._session_key(session_id))
        usable = data and (data.get("user_id") is not None or before_login and data.get("open"))
        return SessionState.from_dict(data) if data and usable else None
    
    def get_open_session(self, session_id: str, before_login: bool = False) -> SessionState:
        """The session, to change it. Raises SessionEnded: only start_session() makes one."""
        session = self.get_started_session(session_id, before_login)
        if session is None:
            raise SessionEnded("The session ended meanwhile")
        return session
    
    def _save_session(self, session_id: str, session: SessionState) -> None:
        self.client.setex(self._session_key(session_id), self.SESSION_TTL, json.dumps(session.to_dict()))
    
    # -------------------------------------------------------------------------
    # Keyboard and Mouse State
    # -------------------------------------------------------------------------
    
    def get_keyboard_state(self, session_id: str) -> KeyboardState:
        """What was typed in this session. Empty when nothing was."""
        return KeyboardState.from_dict(self._read(self._keyboard_key(session_id)) or {})
    
    def _save_keyboard_state(self, session_id: str, keyboard_state: KeyboardState) -> None:
        self.client.setex(self._keyboard_key(session_id), self.SESSION_TTL, json.dumps(keyboard_state.to_dict()))
    
    def get_mouse_state(self, session_id: str) -> MouseState:
        """What the mouse did in this session. Empty when nothing came."""
        return MouseState.from_dict(self._read(self._mouse_key(session_id)) or {})
    
    # -------------------------------------------------------------------------
    # Rate Limiting
    # -------------------------------------------------------------------------
    
    def check_stream_rate_limit(self, session_id: str, user_id: Optional[str]) -> bool:
        """20 batches a second per session, 60 per user."""
        return self._check_rate_limit("STREAM_RATE", session_id, self.STREAM_RATE_LIMIT, user_id, self.USER_STREAM_RATE_LIMIT)
    
    def check_eval_rate_limit(self, session_id: str, user_id: Optional[str]) -> bool:
        """10 questions a second per session, 30 per user."""
        return self._check_rate_limit("EVAL_RATE", session_id, self.EVAL_RATE_LIMIT, user_id, self.USER_EVAL_RATE_LIMIT)
    
    def _check_rate_limit(self, prefix: str, session_id: str, limit: int, user_id: Optional[str], user_limit: int) -> bool:
        """
        Count one request, and say if it is within both limits.
        
        The limit of the user never refuses the first request of a session in a second: else a stranger with a few sessions
        on the account could use it up, and lock the owner out. Before a login there is no user.
        """
        count = self._count(prefix, session_id)
        return count <= limit and (user_id is None or self._count(f"USER_{prefix}", user_id) <= user_limit or count == 1)
    
    # An app's own limits. They are asked first, because a refusal must cost as little as possible: other apps wait for the same engine
    
    def app_may_send_behaviour(self) -> bool:
        return self._count("APP_STREAM_RATE") <= current_app().behaviour_per_second
    
    def app_may_ask(self) -> bool:
        return self._count("APP_EVAL_RATE") <= current_app().questions_per_second
    
    def app_may_start_a_session(self) -> bool:
        return self._count("APP_SESSION_RATE") <= current_app().sessions_per_second
    
    def app_may_report(self) -> bool:
        """As many as questions, counted apart."""
        return self._count("APP_REPORT_RATE") <= current_app().questions_per_second
    
    def app_may_prove(self) -> bool:
        """As many proofs as new sessions: a login has at most one of each."""
        return self._count("APP_PROOF_RATE") <= current_app().sessions_per_second
    
    def _count(self, kind: str, *of: str) -> int:
        """How many times this was counted in this second."""
        key = name_of(kind, *of, str(int(time.time())))
        count = self.client.incr(key)
        if count == 1:
            self.client.expire(key, 2)  # Auto-cleanup
        return count  # type: ignore[return-value]
    
    # -------------------------------------------------------------------------
    # Idempotency
    # -------------------------------------------------------------------------
    
    def get_answer(self, eval_id: str) -> Optional[Dict[str, Any]]:
        """What keep_answer() stored for this eval_id, or None."""
        return self._read(self._eval_dedup_key(eval_id))
    
    def keep_answer(self, eval_id: str, question: str, answer: Dict[str, Any], inside: Dict[str, Any], seconds: int = 60, before_login: bool = False) -> None:
        """
        Keep an answer, with the fingerprint of the question it was given to and what else is known about it.
        
        Never raises: the answer has its record by now and will be given. Without this, the same question is judged again.
        before_login: the session has no user, so the answer takes room of the share.
        """
        text = json.dumps({"question": question, "answer": answer, "inside": inside})
        try:
            if before_login:
                self._make_room(eval_id, len(text))
            with self.client.pipeline() as pipe:
                pipe.setex(self._eval_dedup_key(eval_id), seconds, text)
                if before_login:
                    count_again(pipe, self._keys_of("*"), eval_id)
                pipe.execute()
        except RedisError as e:
            logger.warning(f"Failed to keep an answer: {said(e)}")
