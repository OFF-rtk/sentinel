"""
Sentinel Test Keys

Fixed answers for an app that is being built (FR-010). No app is served here, so every read or write of the storage would raise an error:
nothing of a test can reach real data, a real limit or the auditor.
"""

import secrets
from datetime import datetime, timedelta, timezone

from .checks import ANSWER_COUNTS, Checks
from .errors import Refusal
from .forms import Answer, Batch, Decision, NewSession, Outcome, Question, Reason, SessionStarted

SESSION = "ses_test_"
BLOCK_COUNTS = 3600


class Trial(Checks):
    def start(self, new: NewSession) -> SessionStarted:
        return SessionStarted(session=SESSION + secrets.token_urlsafe(32), test=True)

    def behave(self, session: str, batch: Batch) -> None:
        self._mine(session)

    def decide(self, question: Question) -> Answer:
        action = self.action(question.action)
        self._mine(question.session)
        decision = question.test_answer or Decision.challenge  # never an allow that nobody asked for
        return Answer(
            decision=decision,
            reasons={Decision.allow: [], Decision.challenge: [Reason.unknown_device], Decision.block: [Reason.robot_mouse]}[decision],
            missing=[],
            proofs=self.proofs(action) if decision == Decision.challenge else [],
            reference=f"evt_test_{secrets.token_hex(16)}",
            counts_until=datetime.now(timezone.utc) + timedelta(seconds=BLOCK_COUNTS if decision == Decision.block else ANSWER_COUNTS),
            test=True)

    def report(self, outcome: Outcome) -> None:
        self.outcome(outcome)
        if outcome.session is not None:
            self._mine(outcome.session)

    def forget(self, user: str) -> None:
        """There is nobody to forget."""

    @staticmethod
    def _mine(session: str) -> None:
        if not session.startswith(SESSION):
            raise Refusal("no_session")
