from .record import LEFT_OUT, facts


def is_harmless(log_entry: dict) -> bool:
    """A low risk and no signs. Never true for a block: every block gets its review (FR-020)."""
    analysis = log_entry.get("sentinel_analysis", {})
    return (analysis.get("decision") != "BLOCK" and analysis.get("risk_score", 0) < 0.5
            and not analysis.get("anomaly_vectors", []))


def search_terms(known: dict) -> list[str]:
    """What to look for in the policies, from the facts of the record. No model is asked, so no text can steer the search."""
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
    if isinstance(age, (int, float)) and age > 8 * 3600:
        terms.append("session older than 8 hours")
    signs = known.get("anomaly_vectors")
    for sign in signs if isinstance(signs, list) else []:
        if sign.startswith(("impossible_travel", "infra_mismatch", "policy_violation")):
            terms.append(f"{sign} in anomaly_vectors")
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
        return {"status": "SAFE", "reason": "Low risk score and no anomalies."}
    return {"status": "INVESTIGATE", "search_terms": search_terms(facts(log_entry))}
