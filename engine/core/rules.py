"""
Sentinel Rules of a Question

What the contract /v1 adds to a question (issue 52): the app's settings for the action, and what the engine must know about how it was asked.
A question at /evaluate has none of it, and is judged by the defaults below, which are what M1 did.
"""

from dataclasses import dataclass
from typing import FrozenSet, Optional

STRICT_LIMIT = 0.40
RELAXED_LIMIT = 0.60


@dataclass(frozen=True)
class Rules:
    strictness: str = "normal"
    proofs: Optional[FrozenSet[str]] = None  # which count for this action. None: the app's proof, whatever it was
    settings_number: Optional[int] = None
    fingerprint: Optional[str] = None  # of the question as the app asked it. Set only by /v1
    last_batch: Optional[int] = None  # the last one the app passed on
    login: bool = False  # it may be asked before the session has a user, and not after the login
    sentence_for: Optional[str] = None  # what was asked (the action with its details), when a typed sentence is enough for it. None: it isn't
    kept_for: int = 60  # seconds in which the same question gets the same answer

    def limit(self, usual: float, mode: str, known_device: bool) -> float:
        """From which risk a proof is asked. `usual` is the engine's own limit for this session."""
        if self.strictness == "strict":
            return STRICT_LIMIT
        if self.strictness == "relaxed" and mode == "NORMAL" and known_device:
            return RELAXED_LIMIT
        return usual

    def every_action(self, risk: float, full_proof: bool, weak_proof: bool) -> bool:
        """
        Would an ALLOW with this risk have been one for every action of the app, whatever its level and its proofs?
        
        Only such an ALLOW may change what counts for the next question. Else somebody asks about a small action first, and is a stranger no more
        when they ask about a big one. At /evaluate there are no levels and no kinds of proof, so there it is always true.
        """
        return self.proofs is None or not weak_proof and (full_proof or risk < STRICT_LIMIT)
