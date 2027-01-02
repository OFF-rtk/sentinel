"""
Sentinel Checks of /v1

What a real key and a test key check alike: the values that only the app's settings know.
"""

from typing import List, Optional

from persistence.apps import Action, App

from .errors import Refusal
from .forms import Outcome, OutcomeKind, Proof

ANSWER_COUNTS = 300  # seconds, for an allow and a challenge. The same question gets the same answer as long


class Checks:
    def __init__(self, app: App) -> None:
        self.app = app

    def action(self, name: str) -> Action:
        found = self.app.settings.actions.get(name) if self.app.settings else None
        if found is None:
            raise Refusal("unknown_action")
        return found

    def outcome(self, outcome: Outcome) -> None:
        if outcome.action is not None:
            self.action(outcome.action)
        if outcome.outcome == OutcomeKind.proof_passed and not (self.app.settings and outcome.proof in self.app.settings.any_proofs):
            raise Refusal("proof_does_not_count")

    @staticmethod
    def proofs(action: Optional[Action]) -> List[Proof]:
        return [Proof(name) for name in sorted(action.proofs)] if action else []
