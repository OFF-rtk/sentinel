import re

from .policies import LONG_SESSION, NAMED_ACTIONS, SANCTIONED
from .record import LEFT_OUT, facts

HIGH_RISK = 0.7
SIGNS_OF_POLICIES = ("impossible_travel", "infra_mismatch", "policy_violation")  # policies name these


CLEARED = "A customer with a low risk, no signs, and nothing that a policy names."


def letters(action: str) -> str:
    """'Payment Approval', 'payment_approval' and 'PaymentApproval' are the same action."""
    return re.sub(r"[^a-z0-9]", "", action.lower())


NAMED = {letters(action) for action in NAMED_ACTIONS}


def is_harmless(log_entry: dict) -> bool:
    """A quiet record that needs no review. Only when every fact below is there and as expected: what is missing or strange
    is reviewed (D-072). Never true for a block: every block gets its review (FR-020)."""
    known = facts(log_entry)
    risk, age, country, action = (known.get(key, LEFT_OUT) for key in ("risk_score", "session_age_seconds", "country", "action_type"))
    return (known.get("engine_decision") in ("ALLOW", "CHALLENGE")
            and isinstance(risk, (int, float)) and 0 <= risk < 0.5
            and known.get("anomaly_vectors") == []
            and known.get("role") == "customer"
            and country != LEFT_OUT and country not in SANCTIONED
            and action != LEFT_OUT and letters(action) not in NAMED
            and isinstance(age, (int, float)) and 0 <= age <= LONG_SESSION)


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
        if sign.startswith(SIGNS_OF_POLICIES):
            terms.append(f"{sign} in anomaly_vectors")
            if isinstance(risk, (int, float)) and risk > HIGH_RISK:  # some policies are about the two together (P-058)
                terms.append(f"risk_score exceeds {HIGH_RISK} and anomaly_vectors contains {sign}")
        elif sign != LEFT_OUT:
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
