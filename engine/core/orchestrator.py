"""
Sentinel Orchestrator

Stateless orchestrator with identity continuity and trust system.

Detection Layers:
    Physics → HST → Identity → Trust → Decision

Only the app's proof makes a device known (FR-008). Missing or unusable information asks for a proof and earns nothing (FR-007),
and the models learn only from proven sessions (FR-009).
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import time
from dataclasses import asdict
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import psycopg
from redis.exceptions import RedisError

from core.models import KeyboardAnomalyModel, PhysicsMouseModel, NavigatorPolicyEngine
from core.sentences import COUNTS_FOR, pick
from core.processors import KeyboardProcessor, MouseProcessor, NavigatorContextProcessor
from core.schemas.inputs import (
    KeyboardStreamPayload,
    MouseStreamPayload,
    EvaluatePayload,
    KeyboardEvent,
    MouseEvent,
)
from core.schemas.outputs import EvaluateResponse, Inside, SentinelDecision
from persistence.session_repository import (
    SessionRepository,
    SessionState,
    KeyboardState,
    MouseState,
    is_strict,
)
from persistence.errors import said
from persistence.model_store import DamagedModel, Models, ModelStore, ModelType

if TYPE_CHECKING:  # audit_logger imports core.version, and with it this file
    from persistence.audit_logger import AuditLogger


logger = logging.getLogger(__name__)


# =============================================================================
# Constants
# =============================================================================

RISK_EPSILON = 0.001

# Base weights by mode
WEIGHTS = {
    "NORMAL": {"keyboard": 0.70, "mouse": 0.90, "navigator": 1.00},
    "CHALLENGE": {"keyboard": 0.85, "mouse": 1.00, "navigator": 1.00},
}

# Base thresholds by mode. A risk from here on asks for proof; no risk alone blocks
THRESHOLDS = {
    "NORMAL": {"allow": 0.50},
    "CHALLENGE": {"allow": 0.40},
}

# Trusted session
TRUSTED_THRESHOLDS = {"allow": 0.60}
TRUSTED_THRESHOLD = 0.75
TRUSTED_HYSTERESIS_ALLOWS = 3
TRUSTED_HYSTERESIS_TIME = 10.0

# Timing
LEARNING_SUSPENSION_DURATION = 30.0
SUSPENSION_RECOVERY_WINDOW = 60.0
STRIKE_DECAY_INTERVAL = 10.0
MAX_STRIKE_DECAY_INTERVALS = 6
CHALLENGE_HYSTERESIS_TIME = 20.0
CHALLENGE_HYSTERESIS_ALLOWS = 5
DECAY_TIME_CONSTANT = 45.0

# Trust system
TRUST_INACTIVITY_HALFLIFE = 300.0
TRUST_UPDATE_COEFFICIENT = 0.12

# Strange typing (D-066). A window's score is its place among the user's own earlier scores, so one high score is normal: a
# quarter of the user's own windows are in the upper quarter. Strange is a long run of them. 20 windows are 145 keystrokes.
STRANGE_SCORE = 0.75
STRANGE_RUN = 20
YOUNG_MODEL = 50   # up to here it learns in any mode
JUDGES_FROM = 100  # from here on a score has at least 50 others to be compared with

# So long a proof answers a CHALLENGE. The device stays known, and what is a trait of the device stays answered in the session
WORTH_NAMING = 0.1  # a smaller part of the risk is no reason to tell. The parts of a risk of 0.40 can't all be smaller
PROOF_ANSWERS_FOR = 300.0


# =============================================================================
# Exceptions
# =============================================================================

class ReplayAttackError(Exception):
    """Raised when a replay attack is detected."""
    pass


class AnotherQuestionError(Exception):
    """Raised when an eval_id comes back with another question than the one it was answered for."""
    pass


class RateLimitError(Exception):
    """Raised when rate limit is exceeded."""
    pass


def question_fingerprint(payload: EvaluatePayload) -> str:
    """The same for the same question only: every field counts, also who asks and in which session. /v1 brings its own, of what the app sent."""
    return payload.rules.fingerprint or hashlib.sha256(json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


# =============================================================================
# Orchestrator
# =============================================================================

class SentinelOrchestrator:
    """
    Stateless orchestrator with HST/identity persistence.
    
    HST model is persistent per-user (not in-memory).
    """
    
    def __init__(
        self,
        repo: Optional[SessionRepository] = None,
        model_store: Optional[ModelStore] = None,
        records: Optional[AuditLogger] = None
    ) -> None:
        """Initialize orchestrator. Without records (some tests), answers are not recorded and nothing is blocked."""
        self.records = records
        self.repo = repo or SessionRepository()
        self.model_store = model_store or ModelStore()
        
        # Physics model (truly stateless)
        self.mouse_model = PhysicsMouseModel()
        
        # Identity Context & Policy Engine
        self.context_processor = NavigatorContextProcessor()
        self.policy_engine = NavigatorPolicyEngine()
        
        logger.info("SentinelOrchestrator initialized (Navigator Integrated)")
    
    # -------------------------------------------------------------------------
    # Keyboard Stream Processing
    # -------------------------------------------------------------------------
    
    def _skipped(self, session_id: str, kind: str, batch_id: int, last_accepted: int) -> int:
        """How far this batch is from the last one that came. Those the engine refused for the limit did come."""
        gap = batch_id - last_accepted
        return gap if gap <= 10 else batch_id - max(last_accepted, self.repo.last_refused_batch(session_id, kind))
    
    def process_keyboard_stream(self, payload: KeyboardStreamPayload) -> None:
        """Process keyboard stream with persistent HST. Raises RedisError or psycopg.Error: then nothing of the batch is kept."""
        with self.repo.locked(payload.session_id):
            self._process_keyboard(payload)
    
    def process_behaviour(self, session_id: str, user_id: Optional[str], number: int, fingerprint: str,
                          keys: List[KeyboardEvent], mouse: List[MouseEvent]) -> None:
        """
        One batch of /v1, with keys and mouse. Both are saved in one step, so it is kept whole or not at all and can be sent again.
        
        user_id: None before a login; then no model of anybody is asked. The same batch once more changes nothing.
        Raises RedisError, psycopg.Error or ReplayAttackError.
        """
        with self.repo.locked(session_id):
            session = self._session_of_batch(session_id, before_login=True)
            last = max(session.last_keyboard_batch_id, session.last_mouse_batch_id)
            if number == last and fingerprint == session.last_batch:
                return
            if number <= last:
                raise ReplayAttackError("Duplicate/old batch")
            keyboard_state, gap = self._take_keys(session, session_id, user_id if keys else None, number, keys)
            mouse_state, mouse_gap = self._take_mouse(session, session_id, number, mouse)
            session.last_batch = fingerprint
            session.missed_batches += max(gap, mouse_gap) - 1
            strike = self._note_batch(session, max(gap, mouse_gap))
            self.repo.save(session_id, session, keyboard=keyboard_state, mouse=mouse_state, new_strikes=strike)
    
    def _session_of_batch(self, session_id: str, before_login: bool = False) -> SessionState:
        """
        The session, to add a batch to it. Raises RecordError when it was blocked and the block can't be read.
        
        After a lift, what came before is forgotten first. Else the next question would do it, and forget this batch too: a robot could
        go on right after the lift without being noticed.
        """
        session = self.repo.get_open_session(session_id, before_login)
        blocked = session.was_blocked or session.last_decision == SentinelDecision.BLOCK.value  # the second: from before `was_blocked`
        if not blocked or not self.records:
            return session
        _, lifted = self.records.find_blocks(session_id, session.user_id or "", None, any_user=session.open)
        if session_id in lifted and self.repo.start_over(session_id, lifted[session_id]):
            return self.repo.get_open_session(session_id, before_login)
        return session
    
    @staticmethod
    def _note_batch(session: SessionState, gap: int) -> bool:
        """What every batch changes in the session. True: so many were skipped that it is half a strike."""
        session.last_activity_ts = time.time() * 1000.0  # Stream activity
        if gap > 10:
            session.strike(0.5)
        return gap > 10
    
    def _process_keyboard(self, payload: KeyboardStreamPayload) -> None:
        session = self._session_of_batch(payload.session_id)
        keyboard_state, gap = self._take_keys(session, payload.session_id, payload.user_id, payload.batch_id, payload.events)
        self.repo.save(payload.session_id, session, keyboard=keyboard_state, new_strikes=self._note_batch(session, gap))
    
    def _take_keys(self, session: SessionState, session_id: str, user_id: Optional[str], batch_id: int,
                   events: List[KeyboardEvent]) -> Tuple[KeyboardState, int]:
        """The typing after this batch, and how far it is from the last one. Nothing is saved yet."""
        keyboard_state = self.repo.get_keyboard_state(session_id)
        
        # Validate batch_id (high-water-mark — tolerates out-of-order proxy delivery)
        if batch_id <= session.last_keyboard_batch_id:
            raise ReplayAttackError(
                f"Duplicate/old batch: received {batch_id}, "
                f"last accepted was {session.last_keyboard_batch_id}"
            )
        
        session.silent_since_login = session.silent_since_login and not events
        gap = self._skipped(session_id, "keyboard", batch_id, session.last_keyboard_batch_id)
        if gap > 10:
            logger.warning(
                f"Large keyboard batch gap: last={session.last_keyboard_batch_id}, "
                f"got={batch_id} (gap={gap})"
            )
            keyboard_state = KeyboardState()
            session.keyboard_window_count = 0
        elif gap > 1:
            logger.info(
                f"Out-of-order keyboard batch accepted: expected {session.last_keyboard_batch_id + 1}, "
                f"got {batch_id} (gap={gap})"
            )
        
        # Go on where the last batch ended, so the windows don't depend on the size of a batch (P-037)
        processor = KeyboardProcessor(keyboard_state.processor, session_id)
        features_list = []
        
        # Load the user's HST model for scoring
        try:
            stored_hst = self.model_store.load_model(user_id, ModelType.HST) if user_id is not None else None
        except DamagedModel:
            session.damaged_model = True  # nothing else of this batch is kept, but the next question must know
            self.repo.save(session_id, session)
            raise
        if stored_hst:
            hst_model = stored_hst.model
            session.typing_model_version = stored_hst.model_version
        else:
            hst_model = KeyboardAnomalyModel()
        
        # Process new events. The engine's clock says when the batch came; the client's only how long before its
        # last event another one was (FR-015).
        now = time.time() * 1000.0  # Milliseconds
        last_event_ts = max((event.timestamp for event in events), default=0.0)
        
        for event in events:
            features = processor.process_event(event)
            
            if features is not None:
                features_list.append((features, now - (last_event_ts - event.timestamp)))
        
        # Score each feature window
        for features, typed_at in features_list:
            score, vectors = hst_model.score_one(features)
            
            # Apply decay (frozen during suspension)
            prev_score = keyboard_state.last_score
            if now < session.learning_suspended_until:
                decayed_score = prev_score
            else:
                decayed_score = self._apply_decay(
                    prev_score,
                    keyboard_state.score_at,
                    typed_at
                )
            # Moved on by every window, and by nothing else: so the size of a batch makes no difference (P-071)
            keyboard_state.score_at = max(keyboard_state.score_at, typed_at)
            
            keyboard_state.last_score = max(decayed_score, score)
            keyboard_state.completed_windows.append({
                "features": features,
                "score": score,
                "event_ts": typed_at,
                "vectors": vectors,
            })
            
            session.keyboard_window_count += 1
            strange = stored_hst is not None and stored_hst.feature_window_count >= JUDGES_FROM and score >= STRANGE_SCORE
            keyboard_state.strange_run = keyboard_state.strange_run + 1 if strange else 0
        
        keyboard_state.processor = processor.state()
        
        session.last_keyboard_batch_id = batch_id
        return keyboard_state, gap
    
    # -------------------------------------------------------------------------
    # Mouse Stream Processing
    # -------------------------------------------------------------------------
    
    def process_mouse_stream(self, payload: MouseStreamPayload) -> None:
        """Process mouse stream. Raises RedisError: then nothing of the batch is kept."""
        with self.repo.locked(payload.session_id):
            self._process_mouse(payload)
    
    def _process_mouse(self, payload: MouseStreamPayload) -> None:
        session = self._session_of_batch(payload.session_id)
        mouse_state, gap = self._take_mouse(session, payload.session_id, payload.batch_id, payload.events)
        self.repo.save(payload.session_id, session, mouse=mouse_state, new_strikes=self._note_batch(session, gap))
    
    def _take_mouse(self, session: SessionState, session_id: str, batch_id: int, events: List[MouseEvent]) -> Tuple[MouseState, int]:
        """The mouse after this batch, and how far it is from the last one. Nothing is saved yet."""
        mouse_state = self.repo.get_mouse_state(session_id)
        
        # Validate batch_id (high-water-mark — tolerates out-of-order proxy delivery)
        if batch_id <= session.last_mouse_batch_id:
            raise ReplayAttackError(
                f"Duplicate/old mouse batch: received {batch_id}, "
                f"last accepted was {session.last_mouse_batch_id}"
            )
        
        session.silent_since_login = session.silent_since_login and not events
        gap = self._skipped(session_id, "mouse", batch_id, session.last_mouse_batch_id)
        if gap > 10:
            logger.warning(
                f"Large mouse batch gap: last={session.last_mouse_batch_id}, "
                f"got={batch_id} (gap={gap})"
            )
            mouse_state = MouseState()
        elif gap > 1:
            logger.info(
                f"Out-of-order mouse batch accepted: expected {session.last_mouse_batch_id + 1}, "
                f"got {batch_id} (gap={gap})"
            )
        
        processor = MouseProcessor()
        for event_dict in mouse_state.pending_events:
            event = MouseEvent(**event_dict)
            processor.process_event(event)
        jumps_before = processor.jumps
        
        new_pending = []
        last_event_ts = mouse_state.last_event_ts
        moves_since_last_click = 0  # Track MOVE events between CLICKs
        
        # Count pending MOVEs already in buffer (from previous batches)
        for evt in mouse_state.pending_events:
            if evt.get("event_type") == "MOVE":
                moves_since_last_click += 1
        
        for event in events:
            last_event_ts = max(last_event_ts, event.timestamp)
            features = processor.process_event(event)
            new_pending.append(event.model_dump())
            
            # Teleportation detection: count MOVEs between CLICKs
            if event.event_type == "MOVE":
                moves_since_last_click += 1
            elif event.event_type == "CLICK":
                mouse_state.total_clicks += 1
                if moves_since_last_click < 3:
                    # < 3 MOVEs before click = cursor teleported to target
                    # Human hand micro-tremor ALWAYS produces 3+ move events
                    mouse_state.teleportation_clicks += 1
                    logger.info(
                        f"[MOUSE] Teleportation detected: {moves_since_last_click} moves "
                        f"before click (total: {mouse_state.teleportation_clicks}/{mouse_state.total_clicks})"
                    )
                moves_since_last_click = 0  # Reset counter after each click
            
            if features is not None:
                score, vectors = self.mouse_model.score_one(features)
                mouse_state.last_score = max(mouse_state.last_score, score)
                if score > 0:
                    mouse_state.only_jumped = False
                mouse_state.completed_strokes.append({
                    "features": features,
                    "score": score,
                    "event_ts": last_event_ts,
                })
                new_pending = []
        
        if processor.jumps > jumps_before and mouse_state.last_score < 1.0:
            mouse_state.last_score, mouse_state.only_jumped = 1.0, True
        
        mouse_state.pending_events = new_pending
        mouse_state.last_event_ts = last_event_ts
        
        session.last_mouse_batch_id = batch_id
        return mouse_state, gap
    
    # -------------------------------------------------------------------------
    # Evaluate
    # -------------------------------------------------------------------------
    
    def kept_answer(self, payload: EvaluatePayload) -> Optional[EvaluateResponse]:
        """Same question, same answer. An answer is never given to another question (FR-004)."""
        kept = self.repo.get_answer(payload.eval_id) if payload.eval_id else None
        if kept is None:
            return None
        if kept["question"] != question_fingerprint(payload):
            raise AnotherQuestionError("This eval_id was used for another question")
        response = EvaluateResponse(**kept["answer"])
        response._inside = Inside(**kept.get("inside", {}))
        return response
    
    def _save_record(self, payload: EvaluatePayload, response: EvaluateResponse) -> None:
        """Before anything else of the answer is kept: no record, no answer (FR-013)."""
        if self.records:
            self.records.save(payload, response)
    
    def evaluate(self, payload: EvaluatePayload, strict: bool = False, lifted: Optional[Dict[str, int]] = None) -> EvaluateResponse:
        """
        Evaluate session risk with full fusion pipeline, and save the record of the answer.
        
        strict: this device was blocked in the last 24 hours. It is asked for more proof every time (FR-003), and so is a new
        session while the strikes of earlier ones on its device last.
        lifted: the sessions on this device whose block a person lifted (AuditLogger.find_blocks). Their strikes from before it don't count.
        
        Raises RedisError or psycopg.Error when something it needs can't be read or kept. Then no record exists yet.
        """
        with self.repo.locked(payload.session_id):
            return self._evaluate(payload, strict, lifted or {})
    
    def _evaluate(self, payload: EvaluatePayload, strict: bool, lifted: Dict[str, int]) -> EvaluateResponse:
        kept = self.kept_answer(payload)
        if kept and kept.inside.lift >= lifted.get(payload.session_id, 0):  # an answer from before a lift is judged anew
            return kept
        
        models = self.model_store.models_of(payload.request_context.user_id)  # read once, when the first of them is needed (FR-015)
        session = self.repo.get_session(payload.session_id)
        if session is None:
            logger.warning("[EVAL DEBUG] Session NOT FOUND in Redis. Returning CHALLENGE 0.5 early.")
            response = EvaluateResponse(
                decision=SentinelDecision.CHALLENGE,
                risk=0.5,
                mode="NORMAL"
            )
            self._save_record(payload, response)
            return response
        if session.damaged_model:
            models.open(ModelType.HST)  # raises, unless it was replaced since
            session.damaged_model = False
        # When a proof was passed that counts for this action. An app's settings can say which do (/v1)
        rules = payload.rules
        proven_at = session.proven_at if rules.proofs is None else max((session.proofs.get(kind, 0.0) for kind in rules.proofs), default=0.0)
        fresh_proof = proven_at > 0 and time.time() * 1000.0 - proven_at <= PROOF_ANSWERS_FOR * 1000.0
        weak_proof = proven_at > 0 and not session.proven_at  # not every action takes it, so it leaves no trace for the others
        parts, until = session.strict_by, session.strict_until
        if session.open:  # it has no user yet, so nobody could look this up when it started
            parts = self.repo.strict_by(payload.request_context.user_id, session.device_id)
        strict = (strict or is_strict(parts, until, lifted)) and not proven_at
        typed = self._use_sentence(session, rules.sentence_for)
        logger.info(f"[EVAL DEBUG] Session found: mode={session.mode}, trust={session.trust_score:.3f}, strikes={session.strikes}, consecutive_allows={session.consecutive_allows}")
        
        now = time.time() * 1000.0  # Milliseconds
        keyboard_state = self.repo.get_keyboard_state(payload.session_id)
        mouse_state = self.repo.get_mouse_state(payload.session_id)
        
        mouse_risk_physics = mouse_state.last_score
        
        # ===== Mouse teleportation risk =====
        # Clicks with < 3 preceding MOVE events indicate cursor teleportation.
        # A real human hand always produces micro-tremor movements before clicking.
        teleportation_risk = 0.0
        if mouse_state.total_clicks >= 2:  # Need at least 2 clicks to judge
            teleport_ratio = mouse_state.teleportation_clicks / mouse_state.total_clicks
            teleportation_risk = teleport_ratio  # 0.0 (all human) to 1.0 (all teleported)
            logger.info(
                f"[EVAL DEBUG] Mouse teleportation: {mouse_state.teleportation_clicks}/{mouse_state.total_clicks} "
                f"clicks teleported, ratio={teleport_ratio:.2f}"
            )
        if proven_at:
            teleportation_risk = 0.0  # a touch screen or the Enter key: every click is like this, and the proof answered it
        
        # Combine physics + teleportation (either detector alone can flag)
        mouse_risk = max(mouse_risk_physics, teleportation_risk)
        logger.info(f"[EVAL DEBUG] Raw scores: keyboard={keyboard_state.last_score:.4f}, mouse={mouse_risk:.4f} (physics={mouse_risk_physics:.4f}, teleport={teleportation_risk:.4f}), kb_windows={session.keyboard_window_count}")
        
        # ===== Navigator Risk =====
        # 1. Build EvaluationRequest
        from datetime import datetime, timezone
        from core.schemas.inputs import (
            EvaluationRequest, 
            UserSessionContext, 
            ClientNetworkContext
        )
        
        # Convert ms timestamp to datetime
        start_dt = datetime.fromtimestamp(payload.session_start_time / 1000.0, tz=timezone.utc)
        
        eval_request = EvaluationRequest(
            user_session=UserSessionContext(
                user_id=payload.request_context.user_id,
                session_id=payload.session_id,
                role=payload.role,
                session_start_time=start_dt,
                mfa_status=payload.mfa_status
            ),
            business_context=payload.business_context,
            network_context=ClientNetworkContext(
                ip_address=payload.request_context.ip_address,
                user_agent=payload.request_context.user_agent,
                client_fingerprint=payload.client_fingerprint
            )
        )
        
        # 2. Get Metrics
        nav_metrics = self.context_processor.process(eval_request)
        
        # A device is known after a proof. A proof in this session counts for it, also when it has no device ID.
        user_id = payload.request_context.user_id
        device_id = payload.client_fingerprint.device_id if payload.client_fingerprint else ""
        known_device = bool(device_id) and device_id in self.context_processor.repo.get_known_devices(user_id)
        vouched = known_device or proven_at > 0
        nav_metrics["is_new_device"], nav_metrics["known_device"] = float(not vouched), known_device
        
        # 3. Assess Decision
        nav_analysis = self.policy_engine.evaluate(nav_metrics)
        navigator_risk = nav_analysis.risk_score
        # Thread anomaly vectors into nav_metrics for audit logging
        nav_metrics["anomaly_vectors"] = nav_analysis.anomaly_vectors
        logger.info(f"[EVAL DEBUG] Navigator: risk={navigator_risk:.4f}, decision={nav_analysis.decision}")
        
        pause = session.learning_suspended_until, session.last_clean_activity_ts
        if not weak_proof:
            self._update_learning_suspension(session, navigator_risk)
        self._apply_strike_decay(session)
        
        # ===== Typing =====
        typing_strange = keyboard_state.strange_run >= STRANGE_RUN or self._looks_strange_to_identity(models, keyboard_state)
        
        # ===== Trust inactivity decay (uses last_verified_ts) =====
        self._apply_trust_inactivity_decay(session, now)
        
        # ===== Trusted session status =====
        if not vouched or session.open:  # before a login each question may name another user
            session.trust_score = 0.0
        is_trusted = known_device and session.trust_score >= TRUSTED_THRESHOLD
        logger.info(f"[EVAL DEBUG] Trust: score={session.trust_score:.4f}, is_trusted={is_trusted}, threshold={TRUSTED_THRESHOLD}")
        
        # ===== Hard block priority =====
        # Only what a person doesn't cause by chance. The rest is weighed below and asks for proof, also together: clicks without
        # movement (touch, Enter), a jump of the cursor (a page that hung), impossible travel (a VPN), strange typing (D-066, D-073).
        robot_mouse = 0.0 if mouse_state.only_jumped else mouse_risk_physics
        block_reason = None
        if session.strikes >= 3:
            block_reason = "strikes"
        elif robot_mouse >= 1.0 - RISK_EPSILON:
            block_reason = "robot_mouse"
        elif nav_metrics["policy_violation"] == 1.0:
            block_reason = "forbidden_action"
        
        if block_reason:
            session.trust_score = 0
            return self._finalize_evaluate(
                payload, session, models, SentinelDecision.BLOCK, 1.0,
                keyboard_state, mouse_state, typing_strange,
                block_reason=block_reason,
                causes=[block_reason],
                nav_metrics=nav_metrics
            )
        
        # ===== Trusted session modifiers =====
        weights = dict(WEIGHTS[session.mode])
        thresholds = dict(THRESHOLDS[session.mode])
        hysteresis_allows = CHALLENGE_HYSTERESIS_ALLOWS
        hysteresis_time = CHALLENGE_HYSTERESIS_TIME
        
        if is_trusted:
            thresholds = dict(TRUSTED_THRESHOLDS)
            hysteresis_allows = TRUSTED_HYSTERESIS_ALLOWS
            hysteresis_time = TRUSTED_HYSTERESIS_TIME
        thresholds["allow"] = rules.limit(thresholds["allow"], session.mode, known_device)
        
        # ===== Weighted SUM fusion (cumulative risk) =====
        # Signals compound: suspicious UA + robotic typing + mouse teleportation
        # all add up. Much harder for a bot to stay below threshold when
        # multiple independent detectors each contribute partial risk.
        kb_weighted = typing_strange * weights["keyboard"]
        ms_weighted = mouse_risk * weights["mouse"]
        nv_weighted = navigator_risk * weights["navigator"]
        
        logger.info(f"[EVAL DEBUG] Weighted risks: kb={kb_weighted:.4f}, mouse={ms_weighted:.4f}, nav={nv_weighted:.4f}")
        logger.info(f"[EVAL DEBUG] Weights: {weights} | Thresholds: {thresholds} | Mode: {session.mode}")
        
        final_risk = kb_weighted + ms_weighted + nv_weighted
        final_risk = max(0.0, min(1.0, final_risk))
        
        # ===== Decision =====
        # The sum decides between ALLOW and CHALLENGE, and never blocks.
        # What is missing asks for a proof too (FR-007). A trait of the device, such as a blocked script, is answered by one per session
        missing = []
        if not vouched:
            missing.append("unknown_device")
        if not proven_at and keyboard_state.processor.get("unreadable"):
            missing.append("unreadable_typing")
        if not proven_at and self._nothing_came(session, keyboard_state, mouse_state, rules.login):
            missing.append("no_input")
        too_risky = final_risk >= thresholds["allow"]
        clean = not missing and not too_risky
        # Strict only turns this session's ALLOW into a CHALLENGE. It leaves the session's own mode and trust alone, because
        # strict can come from someone else's session (US1/4)
        only_strict = strict and clean and not typed
        if strict:
            clean = False
            missing.append("strict_device")
        # Would every action have been allowed? Only then may the answer change what counts for the others
        full_proof = fresh_proof and time.time() * 1000.0 - session.proven_at <= PROOF_ANSWERS_FOR * 1000.0
        typed_answers = typed and not clean and not fresh_proof  # it answers this one question. Everything else stays as if it had not been asked
        full = rules.every_action(final_risk, full_proof, weak_proof) and not typed_answers
        if typed_answers:  # not whenever one was typed: beside a code it must not end a pause that the code alone would leave
            session.learning_suspended_until, session.last_clean_activity_ts = pause
        nav_metrics["anomaly_vectors"] += [m for m in missing if m not in nav_metrics["anomaly_vectors"]]
        if missing:
            final_risk = max(final_risk, THRESHOLDS["NORMAL"]["allow"])
        
        decision = SentinelDecision.ALLOW if clean or fresh_proof or typed else SentinelDecision.CHALLENGE
        
        # Why, in words. Only /v1 tells them, and only to the app's server
        causes = [m for m in missing]
        if too_risky:
            travel = min(nav_metrics["geo_velocity_mph"] / self.policy_engine.MAX_VELOCITY, 1.0) * weights["navigator"]
            causes += [cause for cause, part in (("unusual_typing", kb_weighted), ("unusual_mouse", ms_weighted), ("fast_travel", travel))
                       if part >= WORTH_NAMING]
        last_batch = max(session.last_keyboard_batch_id, session.last_mouse_batch_id)
        if session.missed_batches or last_batch < (rules.last_batch or 0):
            causes.append("behaviour_incomplete")
        
        logger.info(f"[EVAL DEBUG] ★ FINAL: risk={final_risk:.4f}, decision={decision}, missing={missing}, fresh_proof={fresh_proof}")
        
        return self._finalize_evaluate(
            payload, session, models, decision, final_risk,
            keyboard_state, mouse_state, typing_strange,
            clean=clean,
            fresh_proof=fresh_proof,
            full=full,
            hysteresis_allows=hysteresis_allows,
            hysteresis_time=hysteresis_time,
            only_strict=only_strict,
            typed_answers=typed_answers,
            causes=causes,
            nav_metrics=nav_metrics
        )
    
    # -------------------------------------------------------------------------
    # Evidence & Trust Helpers
    # -------------------------------------------------------------------------
    
    @staticmethod
    def _nothing_came(session: SessionState, keyboard_state: KeyboardState, mouse_state: MouseState, login: bool) -> bool:
        """
        Not one key or mouse event of this session: there is no page, or its script is blocked.
        
        What came before a login counts for the login only, also when a proof has dropped the typing since. It says nothing about this user (/v1).
        What was dropped at a lift had come (D-099).
        """
        if login and session.input_before_login:
            return False
        if not login and session.silent_since_login:
            return True
        return not (session.input_before_lift or SessionRepository.any_input(keyboard_state, mouse_state))
    
    @staticmethod
    def new_sentence(asked: str, now: float) -> Dict[str, Any]:
        """The only one of its session that can be typed now: an earlier one no longer counts. It keeps its number, never what was typed."""
        return {"number": pick(), "asked": asked, "shown_at": now, "tries": 0, "attempt": None, "passed": False}
    
    @staticmethod
    def _use_sentence(session: SessionState, asked: Optional[str]) -> bool:
        """Was a sentence typed for exactly this question? Then it is used up now, whatever the answer will be."""
        sentence = session.sentence
        if asked is None or sentence is None or sentence["asked"] != asked:
            return False
        session.sentence = None
        return sentence["passed"] and time.time() * 1000.0 - sentence["shown_at"] < COUNTS_FOR * 1000.0
    
    def _looks_strange_to_identity(self, models: Models, keyboard_state: KeyboardState) -> bool:
        """The same rule with the identity model, over the windows that wait to be learned. Its effect is not proven (P-003)."""
        windows = keyboard_state.completed_windows[-STRANGE_RUN:]
        if len(windows) < STRANGE_RUN:
            return False
        stored = models.open(ModelType.IDENTITY)
        if stored is None or stored.feature_window_count < JUDGES_FROM:
            return False
        return all(stored.model.score_one(window["features"])[0] >= STRANGE_SCORE for window in windows if window["features"])
    
    def _apply_trust_inactivity_decay(
        self,
        session: SessionState,
        now: float
    ) -> None:
        """Apply trust decay based on time since last EVALUATE (not stream)."""
        if session.last_verified_ts > 0:
            idle_time = now - session.last_verified_ts
            # TRUST_INACTIVITY_HALFLIFE stored as seconds (300.0). Convert to ms.
            decay = math.exp(-idle_time / (TRUST_INACTIVITY_HALFLIFE * 1000.0))
            session.trust_score *= decay
    
    # -------------------------------------------------------------------------
    # Core Helpers
    # -------------------------------------------------------------------------
    
    def _apply_decay(
        self,
        prev_score: float,
        prev_event_ts: float,
        current_event_ts: float
    ) -> float:
        """Let a score fade with the time between two events, both by the engine's clock."""
        if prev_event_ts <= 0:
            return prev_score
        
        delta_ms = current_event_ts - prev_event_ts
        # DECAY_TIME_CONSTANT is 45.0 (seconds). We need consistent units.
        # If delta_ms is ms, and constant is seconds, we need to convert constant to ms.
        # exp(-t/T). t and T must match in units.
        # Original code: delta_seconds = delta_ms / 1000.0
        # return prev_score * math.exp(-delta_seconds / DECAY_TIME_CONSTANT)
        # This is correct if DECAY_TIME_CONSTANT is seconds.
        # We can keep it or use pure ms: math.exp(-delta_ms / (DECAY_TIME_CONSTANT * 1000.0))
        # Let's preserve the existing logic which was correct:
        
        delta_seconds = delta_ms / 1000.0
        
        if delta_seconds <= 0:
            return prev_score
        
        return prev_score * math.exp(-delta_seconds / DECAY_TIME_CONSTANT)
    
    def _update_learning_suspension(
        self,
        session: SessionState,
        navigator_risk: float
    ) -> None:
        """Update learning suspension state."""
        now = time.time() * 1000.0
        
        # Constants in seconds -> convert to ms
        suspension_dur_ms = LEARNING_SUSPENSION_DURATION * 1000.0
        recovery_win_ms = SUSPENSION_RECOVERY_WINDOW * 1000.0
        
        if navigator_risk >= 0.85:
            session.learning_suspended_until = now + suspension_dur_ms
            session.last_clean_activity_ts = None
        elif navigator_risk < 0.5:
            if session.last_clean_activity_ts is None:
                session.last_clean_activity_ts = now
            elif now - session.last_clean_activity_ts >= recovery_win_ms:
                session.learning_suspended_until = 0
                session.last_clean_activity_ts = now
        else:
            session.last_clean_activity_ts = None
    
    def _apply_strike_decay(self, session: SessionState) -> None:
        """Apply time-based strike decay."""
        now = time.time() * 1000.0
        time_since = now - session.last_strike_decay_ts
        
        decay_interval_ms = STRIKE_DECAY_INTERVAL * 1000.0
        
        intervals = min(int(time_since / decay_interval_ms), MAX_STRIKE_DECAY_INTERVALS)
        
        if intervals > 0:
            session.strikes = max(0, session.strikes - (0.5 * intervals))
            session.last_strike_decay_ts = now
    
    def _update_strikes(
        self,
        session: SessionState,
        decision: SentinelDecision
    ) -> None:
        """
        A BLOCK is two strikes. A CHALLENGE is none: missing proof, or one sign that a person can cause, would else become a
        block after three tries (FR-006).
        """
        if decision == SentinelDecision.BLOCK:
            session.strike(2)
            session.consecutive_allows = 0
            session.trust_score = 0  # Always reset trust on block
            session.proven_at, session.proofs, session.sentence = 0.0, {}, None  # The code was typed before what led to this block. If the app keeps the session, it needs a new one
        elif decision == SentinelDecision.CHALLENGE:
            session.consecutive_allows = 0
        else:
            session.consecutive_allows += 1
    
    def _update_trust(
        self,
        session: SessionState,
        final_risk: float,
        typing_strange: bool,
        judged: bool
    ) -> None:
        """Update trust using stabilizer formula. It only grows when there was new typing that looked ordinary."""
        if typing_strange:
            session.trust_score = 0
            return
        
        trust_delta = TRUST_UPDATE_COEFFICIENT * (0.5 - final_risk)
        if judged or trust_delta < 0:
            session.trust_score = max(0.0, min(1.0, session.trust_score + trust_delta))
    
    def _update_mode(
        self,
        session: SessionState,
        decision: SentinelDecision,
        hysteresis_allows: int,
        hysteresis_time: float
    ) -> None:
        """Update session mode with hysteresis."""
        now = time.time() * 1000.0
        
        if decision == SentinelDecision.CHALLENGE and session.mode == "NORMAL":
            session.mode = "CHALLENGE"
            session.challenge_entered_ts = now
            session.consecutive_allows = 0
        
        elif session.mode == "CHALLENGE":
            time_in_challenge = now - session.challenge_entered_ts
            # hysteresis_time is in seconds (10.0 or 20.0). Convert to ms.
            if (session.consecutive_allows >= hysteresis_allows and
                    time_in_challenge >= (hysteresis_time * 1000.0)):
                session.mode = "NORMAL"
                session.consecutive_allows = 0
    
    def _take_what_to_learn(self, models: Models, session: SessionState, keyboard_state: KeyboardState) -> List[Dict[str, Any]]:
        """
        The new windows that may be learned now: only after an ALLOW without any bad sign on a known device or in a proven session
        (FR-009). They leave the session, so that each is learned once, also when the learning itself fails.
        
        Windows that look strange wait until an ordinary one follows. Else someone at the owner's desk would teach the
        first part of a strange run, before it is long enough to count.
        """
        windows = keyboard_state.completed_windows
        ready = windows[:len(windows) - keyboard_state.strange_run] if keyboard_state.strange_run else windows
        if not ready:
            return []
        young = models.count(ModelType.HST) < YOUNG_MODEL
        if (session.mode != "NORMAL" and not young) or time.time() * 1000.0 < session.learning_suspended_until:
            return []
        keyboard_state.completed_windows = windows[len(ready):]
        keyboard_state.last_score = 0.0
        return ready
    
    def _learn(self, models: Models, windows: List[Dict[str, Any]]) -> None:
        """Both models learn the same windows (FR-011). The answer is saved by now, so an error is no reason to take it back."""
        def learn(model: Any) -> None:
            for window in windows:
                model.learn_one(window["features"])
        
        try:
            for kind in (ModelType.HST, ModelType.IDENTITY):
                self.model_store.learn_with_retry(models.user_id, kind, learn, KeyboardAnomalyModel, len(windows), known=models)
            logger.info(f"[LEARNING] {len(windows)} windows")
        except psycopg.Error as e:
            logger.error(f"{len(windows)} windows were not learned: {said(e)}")
    
    def _finalize_evaluate(
        self,
        payload: EvaluatePayload,
        session: SessionState,
        models: Models,
        decision: SentinelDecision,
        risk: float,
        keyboard_state: KeyboardState,
        mouse_state: MouseState,
        typing_strange: bool,
        clean: bool = False,
        fresh_proof: bool = False,
        full: bool = True,
        block_reason: Optional[str] = None,
        only_strict: bool = False,
        typed_answers: bool = False,
        hysteresis_allows: int = CHALLENGE_HYSTERESIS_ALLOWS,
        hysteresis_time: float = CHALLENGE_HYSTERESIS_TIME,
        causes: Optional[List[str]] = None,
        nav_metrics: Optional[Dict] = None
    ) -> EvaluateResponse:
        """
        Finalize evaluation and persist state. The order decides what is true when a part goes away in between (D-068):
        
        1. The session in Redis. If that fails, nobody is allowed: there is no answer from here, and the caller asks for more proof.
           Only a BLOCK goes on, because the block itself is in Postgres.
        2. The record in Postgres, with the block. If that fails there is no answer (503), and step 1 is taken back.
        3. What may fail without making the answer wrong: keeping it for the same question, and learning.
        
        full: every action of the app would have been allowed. After another ALLOW nothing grows and nothing is forgotten: no place, trust,
        mode, learning, jump or missing batch. An ALLOW for a typed sentence is never full. Whatever is added here has to ask it too (docs/api/settings.md, tests/v1/test_full_allow.py).
        """
        now = time.time() * 1000.0
        user_id = payload.request_context.user_id
        
        # Update strikes and mode: ALLOWs in a row end the mode CHALLENGE, in which the limits are lower
        own_decision = SentinelDecision.ALLOW if only_strict else decision
        if full or own_decision != SentinelDecision.ALLOW:
            self._update_strikes(session, own_decision)
            self._update_mode(session, own_decision, hysteresis_allows, hysteresis_time)
        
        # Update trust (stabilizer formula)
        self._update_trust(session, risk, typing_strange, judged=full and clean and bool(keyboard_state.completed_windows))
        
        to_learn: List[Dict[str, Any]] = []
        last_place = None
        if decision == SentinelDecision.ALLOW and full:
            session.missed_batches = 0
        if decision == SentinelDecision.ALLOW and full and not session.open:  # before a login nobody knows whose typing and place this is
            if clean:
                to_learn = self._take_what_to_learn(models, session, keyboard_state)
            # Where the user is now, to notice impossible travel next time (FR-022)
            coords = nav_metrics["current_geo_data"]["coords"] if nav_metrics else None
            device_id = payload.client_fingerprint.device_id if payload.client_fingerprint else ""
            if coords and device_id:
                last_place = self.context_processor.repo.last_place(user_id, device_id, coords)
        
        # Persist audit fields
        session.last_decision = decision.value
        session.was_blocked = session.was_blocked or decision == SentinelDecision.BLOCK
        session.last_risk = risk
        session.last_eval_ts = now
        session.last_verified_ts = now  # For trust decay
        session.last_eval_id = payload.eval_id
        session.last_activity_ts = now
        
        # Collect anomaly vectors from ALL detection layers
        anomaly_vectors = []
        
        # Navigator vectors (user-agent, geo, etc.)
        if nav_metrics:
            anomaly_vectors.extend(nav_metrics.get("anomaly_vectors", []))
        
        # Keyboard vectors (Z-score attribution from HST)
        for window in keyboard_state.completed_windows:
            for v in window.get("vectors", []):
                if v not in anomaly_vectors:
                    anomaly_vectors.append(v)
        
        # High-level keyboard anomaly signal (when percentile risk is elevated)
        kb_risk = keyboard_state.last_score
        if kb_risk > 0.0:
            confidence = min(1.0, session.keyboard_window_count / 10.0)
            if kb_risk >= 0.5:
                anomaly_vectors.append(
                    f"keystroke_anomaly_{kb_risk:.2f}_confidence_{confidence:.2f}"
                )
            elif kb_risk >= 0.3:
                anomaly_vectors.append(
                    f"keystroke_elevated_{kb_risk:.2f}_confidence_{confidence:.2f}"
                )
        
        # Mouse teleportation vector
        if (mouse_state.total_clicks >= 2 and
                mouse_state.teleportation_clicks > 0):
            ratio = mouse_state.teleportation_clicks / mouse_state.total_clicks
            anomaly_vectors.append(
                f"mouse_teleportation_{ratio:.2f}"
            )
        if mouse_state.only_jumped:
            anomaly_vectors.append("mouse_jump")
        
        response = EvaluateResponse(
            decision=decision,
            risk=risk,
            mode="CHALLENGE" if only_strict else session.mode,
            anomaly_vectors=anomaly_vectors,
            block_reason=block_reason
        )
        response._inside = Inside(causes=causes or [], answered_at=now / 1000.0, typing_model_version=session.typing_model_version, lift=session.lift,
                                   typed_sentence=typed_answers)
        if decision == SentinelDecision.CHALLENGE and payload.rules.sentence_for:
            session.sentence = self.new_sentence(payload.rules.sentence_for, now)
            response._inside.sentence = session.sentence["number"]
        jump_answered = fresh_proof and full and decision != SentinelDecision.BLOCK and mouse_state.only_jumped
        if jump_answered:
            mouse_state.forget_jump()  # a jump that a proof answered must not ask for the next code too
        take_back = None
        try:
            take_back = self.repo.save(payload.session_id, session, keyboard=keyboard_state if to_learn else None,
                                       mouse=mouse_state if jump_answered else None,
                                       new_strikes=decision == SentinelDecision.BLOCK, also=last_place)
        except RedisError as e:
            if decision != SentinelDecision.BLOCK:
                raise
            logger.error(f"A blocked session could not be saved, its block can: {said(e)}")
        try:
            self._save_record(payload, response)
        except Exception:
            if take_back:
                take_back()  # nobody gets this answer, so it changes nothing: strikes would add up until the owner is blocked
            raise
        if payload.eval_id:
            self.repo.keep_answer(payload.eval_id, question_fingerprint(payload), response.model_dump(mode="json"),
                                  asdict(response.inside), payload.rules.kept_for, before_login=session.open)
        if to_learn:
            self.repo.after_unlock(lambda: self._learn(models, to_learn))  # it is slow, and the next batch waits for the lock
        return response
