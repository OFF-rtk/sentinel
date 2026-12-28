import re

from .policies import LONG_SESSION, NAMED_ACTIONS, SANCTIONED
from .record import LEFT_OUT, facts
from .signs import FAULTS, MISSING, OF_POLICIES, word_of

HIGH_RISK = 0.7
LOW_RISK = 0.5  # below it

CLEARED = "A customer with a low risk, no signs, and nothing that a policy names."

# The signs that a code answers, and what a person reads about each on a cleared case. A sign without such a text is reviewed
ANSWERED_BY_CODE = {
    "unknown_device": "the device was new, and that is what the code was for",
    "mouse_teleportation_#": "clicks without movement, as every tap on a phone is, but a program clicks like that too",
}


def letters(action: str) -> str:
    """'Payment Approval', 'payment_approval' and 'PaymentApproval' are the same action."""
    return re.sub(r"[^a-z0-9]", "", action.lower())


NAMED = {letters(action) for action in NAMED_ACTIONS}


def is_ordinary(known: dict) -> bool:
    """A customer in a situation that no policy names, as far as every fact below is there and as expected (D-072)."""
    age, country, action = (known.get(key, LEFT_OUT) for key in ("session_age_seconds", "country", "action_type"))
    return (known.get("role") == "customer"
            and country != LEFT_OUT and country not in SANCTIONED
            and action != LEFT_OUT and letters(action) not in NAMED
            and isinstance(age, (int, float)) and 0 <= age <= LONG_SESSION)


def is_harmless(log_entry: dict) -> bool:
    """A quiet record that needs no review. What is missing or strange is reviewed (D-072). Never true for a block: every block
    gets its review (FR-020)."""
    known = facts(log_entry)
    risk = known.get("risk_score")
    return (known.get("engine_decision") in ("ALLOW", "CHALLENGE")
            and isinstance(risk, (int, float)) and 0 <= risk < LOW_RISK
            and known.get("anomaly_vectors") == []
            and is_ordinary(known))


def is_settled_by_code(log_entry: dict) -> bool:
    """A login needs no review once its new device was proven with a code and its session allowed (D-074). Only for the signs of an ordinary first
    login: the new device itself, and clicks without movement, which every tap on a phone is. The engine counts both as answered by the code.
    Never for what is done after the login: a program with a stolen code clicks like that too, and takes the money. Any name but "Login" is reviewed.
    Whether there was a code is not in the record: reviews.py asks the database."""
    known = facts(log_entry)
    risk, decision, signs = known.get("risk_score"), known.get("engine_decision"), known.get("anomaly_vectors")
    return (isinstance(risk, (int, float)) and (decision == "CHALLENGE" and 0 <= risk <= 1 or decision == "ALLOW" and 0 <= risk < LOW_RISK)
            and isinstance(signs, list) and signs != []
            and all(word_of(sign) in ANSWERED_BY_CODE for sign in signs)
            and letters(known.get("action_type", "")) == "login"
            and is_ordinary(known))


def cleared_by_code(log_entry: dict) -> str:
    """What the case says. It names the signs that the record really has, so it can't leave one out."""
    signs = "; ".join(f"{sign} ({ANSWERED_BY_CODE[word_of(sign)]})" for sign in facts(log_entry)["anomaly_vectors"])
    return ("A customer's login on a new device. The device was proven with a code, in this session or in another of the same user, "
            f"and this session was allowed. What Sentinel noticed: {signs}.")


def asks_for_code(log_entry: dict) -> bool:
    """A first login that may still end well: the user has to find and type the code first."""
    known = facts(log_entry)
    return is_settled_by_code(log_entry) and known["engine_decision"] == "CHALLENGE" and "unknown_device" in known["anomaly_vectors"]


def search_terms(known: dict) -> list[str]:
    """What to look for in the policies, from the facts of the record. No model is asked. The names of the action and the role
    are texts of the app: they decide what their own terms find, and can take nothing away from what the others find."""
    terms = []
    if known.get("action_type", LEFT_OUT) != LEFT_OUT:
        terms += [known["action_type"], f"{known['action_type']} by {known.get('role', 'a user')}"]
    if "details.amount" in known:
        terms.append("transaction amount exceeds a limit in USD")
    if known.get("country", LEFT_OUT) not in (LEFT_OUT, "unknown", "private"):
        terms.append(f"access from country {known['country']}")
    if isinstance(known.get("time_utc"), str):
        day, _, clock = known["time_utc"].partition(" ")
        if day in ("Saturday", "Sunday") or clock < "06:00":
            terms.append("actions off-hours, at night or on weekends")
    age = known.get("session_age_seconds")
    if isinstance(age, (int, float)) and age > LONG_SESSION:
        terms.append("session older than 8 hours")
    signs, risk = known.get("anomaly_vectors"), known.get("risk_score")
    for sign in signs if isinstance(signs, list) else []:
        if word_of(sign) in OF_POLICIES:
            terms.append(f"{sign} in anomaly_vectors")
            if isinstance(risk, (int, float)) and risk > HIGH_RISK:  # some policies are about the two together (P-058)
                terms.append(f"risk_score exceeds {HIGH_RISK} and anomaly_vectors contains {sign}")
        elif sign != LEFT_OUT and word_of(sign) not in MISSING | FAULTS:  # no policy is about those
            terms.append("behavioral anomalies")
    if known.get("block_reason") == "robot_mouse":
        terms.append("behavioral anomalies")
    return list(dict.fromkeys(terms))


def brain_triage(log_entry: dict):
    """
    Step 1: The Triage.
    Decides if the log is suspicious enough to investigate.
    If yes, says what to look for in the policies.
    """
    if is_harmless(log_entry):
        return {"status": "SAFE", "reason": CLEARED}
    return {"status": "INVESTIGATE", "search_terms": search_terms(facts(log_entry))}
