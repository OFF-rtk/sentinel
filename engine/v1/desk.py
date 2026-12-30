"""
Sentinel Desk of /v1

Translates what an app sends into what the engine knows, and its answer back. It decides nothing: main.answer() does, for /evaluate too.
"""

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel

import main  # main imports this package when it is complete, so its names are used only inside of functions
from core.rules import Rules
from core.schemas.inputs import (
    BusinessContext, ClientFingerprint, EvaluatePayload, KeyboardEvent, KeyEventType, MouseEvent, MouseEventType, RequestContext,
)
from core.schemas.outputs import EvaluateResponse, SentinelDecision
from core.sentences import COUNTS_FOR, SENTENCES, TRIES, shortest, was_typed
from persistence.audit_logger import BLOCK_LASTS
from persistence.session_repository import NoRoom

from .checks import ANSWER_COUNTS, Checks
from .errors import Refusal
from .forms import NO_ACCOUNT, Answer, Batch, Decision, KeyKind, Missing, NewSession, Outcome, OutcomeKind, Press, Question, Reason, SentenceResult, SessionStarted, TypedSentence

LOGIN = "login"  # the one name with a meaning (D-074). The settings let no other name look like it

WORDS: "dict[str, Union[Reason, Missing]]" = {
    "unknown_device": Reason.unknown_device,
    "strict_device": Reason.blocked_before,
    "blocked": Reason.blocked_before,
    "unusual_typing": Reason.unusual_typing,
    "unusual_mouse": Reason.unusual_mouse,
    "fast_travel": Reason.fast_travel,
    "robot_mouse": Reason.robot_mouse,
    "strikes": Reason.too_many_strikes,
    "no_input": Missing.no_behaviour,
    "unreadable_typing": Missing.unreadable_typing,
    "behaviour_incomplete": Missing.behaviour_incomplete,
    "damaged_model": Missing.sentinel_fault,
    "storage_unreachable": Missing.sentinel_fault,
}


def fingerprint(form: BaseModel) -> str:
    return hashlib.sha256(json.dumps(form.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


def key_events(keys: List[Press]) -> List[KeyboardEvent]:
    """The engine pairs a key's two events by its name. The number of the press is a better one: a capital goes down as "A" and up as "a"."""
    events = []
    for press in keys:
        name = "Backspace" if press.kind == KeyKind.delete else f"press-{press.press}"
        for time_of_it, kind in ((press.down, KeyEventType.DOWN), (press.up, KeyEventType.UP)):
            if time_of_it is not None:
                events.append(KeyboardEvent(key=name, event_type=kind, timestamp=time_of_it))
    return sorted(events, key=lambda event: event.timestamp)  # a press's own two stay in order, also at the same time


class Desk(Checks):
    def start(self, new: NewSession) -> SessionStarted:
        return SessionStarted(session=main.open_session(new.user, new.device), test=False)

    def behave(self, session_id: str, batch: Batch) -> None:
        repo = main.state.repo
        if not repo.app_may_send_behaviour():
            session = repo.get_started_session(session_id, before_login=True)  # Redis only: without a session, check_owner also asks Postgres
            if session and session.user_id == batch.user:
                self._refuse_batch(session_id, batch)
            raise Refusal("too_many")
        self._check_sender(session_id, batch)
        if not repo.check_stream_rate_limit(session_id, batch.user):
            self._refuse_batch(session_id, batch)
            raise Refusal("too_many")
        try:
            with repo.locked(session_id):
                self._check_sender(session_id, batch)  # a login may have come in between
                main.state.orchestrator.process_behaviour(
                    session_id, batch.user, batch.number, fingerprint(batch), key_events(batch.keys),
                    [MouseEvent(x=p.x, y=p.y, event_type=MouseEventType(p.kind.value.upper()), timestamp=p.at) for p in batch.pointer])
        except NoRoom:
            self._refuse_batch(session_id, batch)
            raise Refusal("too_many")

    @staticmethod
    def _refuse_batch(session_id: str, batch: Batch) -> None:
        """It came, so its number isn't missing later."""
        for kind in ("keyboard", "mouse"):
            main.state.repo.remember_refused_batch(session_id, kind, batch.number)

    @staticmethod
    def _check_sender(session_id: str, batch: Batch) -> None:
        session = main.check_owner(session_id, batch.user, before_login=True)
        if session.open and batch.user is not None:
            raise Refusal("login_first")

    def decide(self, question: Question) -> Answer:
        action = self.action(question.action)
        if question.test_answer is not None:
            raise Refusal("test_only")
        assert self.app.settings  # else no action is known
        rules = Rules(strictness=action.strictness, proofs=action.proofs, settings_number=self.app.settings.number, fingerprint=fingerprint(question),
                      last_batch=question.last_batch, login=question.action == LOGIN, sentence_for=self._asked(question) if action.sentence else None, kept_for=ANSWER_COUNTS)
        client = question.client
        payload = EvaluatePayload(
            session_id=question.session,
            eval_id=f"v1:{question.session}:{question.question}",
            role=question.role.value,
            mfa_status="not_verified",  # both are corrected from the session, see main.about_session()
            session_start_time=time.time() * 1000.0,
            client_fingerprint=ClientFingerprint(device_id=client.device) if client.device else None,
            request_context=RequestContext(ip_address=client.address, user_agent=client.browser, endpoint="/v1/decisions", method="POST",
                                           user_id=question.user if question.user is not None else NO_ACCOUNT),
            business_context=BusinessContext(service=self.app.app, action_type=question.action, resource_target=question.action,
                                             transaction_details=question.details),
        ).under(rules)
        return self._translate(main.answer(payload), self.proofs(action))

    @staticmethod
    def _translate(result: EvaluateResponse, proofs: list) -> Answer:
        decision = {SentinelDecision.ALLOW: Decision.allow, SentinelDecision.CHALLENGE: Decision.challenge, SentinelDecision.BLOCK: Decision.block}[result.decision]
        words = [WORDS[cause] for cause in result.inside.causes]
        lasts = ANSWER_COUNTS
        if decision == Decision.block:  # the answer that starts a block doesn't say how long it is
            lasts = int(BLOCK_LASTS.total_seconds()) if result.ban_expires_in_seconds is None else result.ban_expires_in_seconds
        return Answer(
            decision=decision,
            reasons=[w for w in words if isinstance(w, Reason)] if decision != Decision.allow else [],
            missing=[w for w in words if isinstance(w, Missing)],
            proofs=proofs if decision == Decision.challenge else [],
            sentence=None if result.inside.sentence is None else SENTENCES[result.inside.sentence],
            reference=result.inside.reference,
            counts_until=datetime.fromtimestamp(result.inside.answered_at + lasts, timezone.utc),
            test=False)

    @staticmethod
    def _asked(question: Question) -> str:
        """A typed sentence is for the same action with the same details. The question's own number is another one the next time."""
        return hashlib.sha256(json.dumps([question.action, question.details], sort_keys=True).encode()).hexdigest()

    def type_sentence(self, session_id: str, given: TypedSentence) -> SentenceResult:
        """Compares what was typed with the session's open sentence, and forgets it. Only right or wrong is kept."""
        repo = main.state.repo
        # Limited like the batches of a page, not like reports: a flood of tries must not stop the proofs of others
        if not repo.app_may_send_behaviour():
            raise Refusal("too_many")
        main.check_owner(session_id, given.user, before_login=True)
        if not repo.check_stream_rate_limit(session_id, given.user):
            raise Refusal("too_many")
        with repo.locked(session_id):
            main.refuse_if_blocked(session_id, given.user, main.check_owner(session_id, given.user, before_login=True))
            session = repo.get_session(session_id)  # read again: a lift may have changed it just now, and saving the older one would undo that
            if session is None:
                raise main.SESSION_ENDED
            sentence, now = session.sentence, time.time() * 1000.0
            if sentence is None or now - sentence["shown_at"] >= COUNTS_FOR * 1000.0:
                raise Refusal("no_sentence")
            if not sentence["passed"] and sentence["attempt"] != given.attempt:  # else its answer got lost, and this is the same try again
                if sentence["tries"] >= TRIES:
                    raise Refusal("no_sentence")
                text = SENTENCES[sentence["number"]]
                right = (was_typed(text, [(typed.character, typed.at) for typed in given.typed])
                         and now - sentence["shown_at"] >= shortest(text))  # by our own clock: the page's times can be invented
                sentence.update(tries=sentence["tries"] + 1, attempt=given.attempt, passed=right)
                repo.save(session_id, session)
            return SentenceResult(passed=sentence["passed"], tries_left=TRIES - sentence["tries"])

    def report(self, outcome: Outcome) -> None:
        self.outcome(outcome)
        repo, kind = main.state.repo, outcome.outcome
        came = time.time() * 1000.0
        first, now = None, {"at": came, "since": came, "lift": 0, "strikes": 0.0}
        changes = outcome.session is not None and kind in (OutcomeKind.login_worked, OutcomeKind.proof_passed)
        if outcome.session and changes and (begun := repo.get_session(outcome.session)):
            now["lift"], now["strikes"] = begun.lift, begun.strikes_given
            first = repo.note_first_try(outcome.session, outcome.report, now)  # before anything can fail, the limit too: a stranger can cause that one
        if not repo.app_may_report() or kind == OutcomeKind.proof_passed and not repo.app_may_prove():
            raise Refusal("too_many")
        if outcome.session is None or kind in (OutcomeKind.fraud_confirmed, OutcomeKind.went_on_without_answer):
            if not self._came_before(outcome):
                self._keep(outcome)
            return
        with repo.locked(outcome.session):
            session = main.check_owner(outcome.session, outcome.user, before_login=True)
            came_before = self._came_before(outcome)
            if not changes:
                if not came_before:
                    self._keep(outcome)
                return
            # Read again: another copy of this report may just have been taken back, or settled, while this one waited for the lock
            taken_back = repo.taken_back(outcome.session, outcome.report)
            first = taken_back or first
            if not came_before or taken_back:
                assert outcome.user is not None  # the form asks for it
                main.refuse_if_blocked(outcome.session, outcome.user, session)
                latest = repo.get_session(outcome.session)  # read again: a lift may have changed it just now
                if latest is None:
                    raise main.SESSION_ENDED
                # Its first try: it ends every strike until now, also one that came while it waited for the lock
                first = first or {"at": came, "since": time.time() * 1000.0, "lift": latest.lift, "strikes": latest.strikes_given}
                if kind == OutcomeKind.login_worked or first["lift"] >= latest.lift:
                    self._change_and_keep(outcome, outcome.session, outcome.user, session.device_id, first)
                elif not came_before:  # a lift ended this proof, and sending it again doesn't change that (D-086)
                    self._keep(outcome)
            repo.forget_first_try(outcome.session, outcome.report)

    def _change_and_keep(self, outcome: Outcome, session_id: str, user_id: str, device_id: Optional[str], first: Dict[str, Any]) -> None:
        """
        A login or a proof changes the session, and is kept as a report. Both or neither: after a 503 the app sends it again. Call it with the lock.

        First Redis, which can be taken back, then all of Postgres in one statement. When its answer gets lost on the way, Postgres may have kept
        the report, and the device of a full proof, while the session is put back. So its note says that the same report, sent again, still has to
        bring its change, as old as it was at its first try. Only when Redis goes away in that moment too, the note doesn't say so: then a new report helps.
        """
        repo, take_back = main.state.repo, []
        try:
            take_back.append(repo.give_to(session_id, user_id, logged_in=outcome.outcome == OutcomeKind.login_worked))
            if outcome.outcome == OutcomeKind.login_worked:
                self._keep(outcome)
            else:
                assert outcome.proof is not None and self.app.settings
                full = outcome.proof in self.app.settings.full_proofs
                damaged = main.state.orchestrator.model_store.damaged(user_id) if full else []
                proven = repo.prove_session(session_id, outcome.proof.value, full, first)
                if proven is None:
                    raise main.SESSION_ENDED
                take_back.append(proven)
                if full:
                    main.state.reports.save_proof(fingerprint(outcome), outcome.model_dump(mode="json"), device_id, damaged)
                else:
                    self._keep(outcome)
        except Exception:
            for undo in reversed(take_back):
                undo()
            repo.note_taken_back(session_id, outcome.report, first)
            raise
        repo.end_unused(session_id, user_id)

    def forget(self, user: str) -> None:
        """The app deletes a user (FR-014). Whether Sentinel knew them makes no difference. After an error it can be sent again."""
        if not main.state.repo.app_may_report():
            raise Refusal("too_many")
        main.state.cleaner.forget(user)
        main.state.repo.forget_user(user)

    @staticmethod
    def _came_before(outcome: Outcome) -> bool:
        earlier = main.state.reports.find(outcome.report)
        if earlier is not None and earlier != fingerprint(outcome):
            raise Refusal("report_used")
        return earlier is not None

    @staticmethod
    def _keep(outcome: Outcome) -> None:
        values = outcome.model_dump(mode="json")
        main.state.reports.save(fingerprint(outcome), values)
