"""What a language model gets to see of a record: a short list of facts, in one marked block (FR-004).

No text that a person may have typed is in it, and no address, name, email or number of a device. A field that isn't listed here is
left out, so a new one stays out until somebody adds it. That costs something: a note can also hold a clue, and the model doesn't get it.
"""

import json
import re
from collections.abc import Callable
from datetime import datetime, timezone

from .signs import BLOCK_REASONS

LEFT_OUT = "(left out: not in the expected form)"
NOT_KNOWN = "not known"
MAX_SIGNS = 20


def _matches(pattern: str) -> Callable[[object], object]:
    return lambda value: value if isinstance(value, str) and re.fullmatch(pattern, value) else LEFT_OUT


def number(value: object) -> object:
    fits = isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) < 1e12
    return value if fits else LEFT_OUT


def yes_or_no(value: object) -> object:
    return value if isinstance(value, bool) else LEFT_OUT


# Names that the connected app gives its actions, roles and services. Without @ and dots, so no email and no address fits
name = _matches(r"[A-Za-z][A-Za-z0-9 _-]{0,59}")
sign = _matches(r"[a-z][a-z0-9_]{0,59}(\.[0-9]{1,4}(_[a-z]{1,20}_[0-9]\.[0-9]{1,4})?)?")
country = _matches(r"[A-Z]{2}|unknown|private")
decision = _matches(r"ALLOW|CHALLENGE|BLOCK")
second_proof = _matches(r"verified|not_verified")


def signs(value: object) -> object:
    return [sign(one) for one in value[:MAX_SIGNS]] if isinstance(value, list) else LEFT_OUT


def reasons(value: object) -> object:
    """Why the engine blocked: only our own words. One unknown word, and nothing of it is passed on."""
    words = value.split(", ") if isinstance(value, str) else []
    return words if words and all(word in BLOCK_REASONS for word in words) else NOT_KNOWN


def moment(value: object) -> object:
    """Weekday and time: what a rule about nights and weekends needs."""
    try:
        return datetime.fromisoformat(str(value)).astimezone(timezone.utc).strftime("%A %H:%M")
    except (ValueError, OverflowError):
        return LEFT_OUT


def browser(value: object) -> str:
    """Only our own words: the browser's name is a text that anybody can set."""
    if isinstance(value, str):
        if re.match(r"(curl|wget|python|go-http|java|node|axios|okhttp|libwww|postman)|.{0,300}headless", value, re.I):
            return "an automated program"
        if re.match(r"Mozilla/5\.0 \([^()]{1,200}\) .{0,200}\b(Firefox|Chrome|Safari)/\d", value):
            return "a common browser"
    return NOT_KNOWN


# The details an app may send with an action. Free texts, such as a note or a recipient, are not here on purpose
DETAILS: dict[str, Callable[[object], object]] = {
    "currency": _matches(r"[A-Z]{3}"),
    "method": _matches(r"password|passkey|bank account|card|link sent by email"),
    "requested_role": name,
    **dict.fromkeys((
        "amount", "balance", "old_balance", "new_balance", "old_limit", "new_limit", "limit_for_a_check", "largest_sale",
        "largest_sale_paid_minutes_ago", "open_orders", "paid_every_days", "payments_per_minute", "actions_last_10_minutes", "changes_this_hour",
        "account_age_days", "account_age_minutes", "last_login_days_ago", "device_known_for_days", "card_used_before", "earlier_methods",
        "earlier_payments", "earlier_withdrawals", "same_invoice_paid_days_ago", "payout_method_added_days_ago",
        "payout_method_added_minutes_ago", "bank_account_changed_hours_ago", "email_changed_minutes_ago", "sim_changed_hours_ago",
        "closing_requested_days_ago", "last_day_days_ago", "requested_minutes_ago", "minutes_without_input_before", "link_age_seconds",
        "accounts_on_this_device_today", "browsers_on_this_device_this_hour", "users_with_this_account_today", "other_open_sessions",
        "failed_from_this_address", "second_proof_refused_before", "rows", "months"), number),
    **dict.fromkeys((
        "confirmed_from_old_address", "confirmed_from_old_number", "device_managed_by_company", "first_login", "name_matches",
        "test_payment_confirmed"), yes_or_no),
}

# Name in the block, as the policies call it, place in the record, and what may be there. The record's format: engine/persistence/audit_logger.py
FIELDS: list[tuple[str, str, Callable[[object], object]]] = [
    ("time_utc", "timestamp", moment),
    ("role", "actor.role", name),
    ("session_age_seconds", "actor.session_age_seconds", number),
    ("mfa_status", "security_enforcement.mfa_status", second_proof),
    ("country", "network_context.geo_location.country", country),
    ("browser", "network_context.client_fingerprint.user_agent", browser),
    ("service", "action_context.service", name),
    ("action_type", "action_context.action_type", name),
    *((f"details.{key}", f"action_context.details.{key}", check) for key, check in DETAILS.items()),
    ("engine_decision", "sentinel_analysis.decision", decision),
    ("risk_score", "sentinel_analysis.risk_score", number),
    ("anomaly_vectors", "sentinel_analysis.anomaly_vectors", signs),
    ("block_reason", "block_reason", reasons),  # not in the engine's record: main.py asks the database and adds it
]


def facts(record: dict) -> dict:
    """The fields above, as far as the record has them."""
    found = {}
    for short, place, check in FIELDS:
        value: object = record
        for key in place.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if value is not None:
            found[short] = check(value)
    return found


def marked(content: dict) -> str:
    """The block. The signs that could end it are written as codes, as is everything that isn't plain ASCII."""
    text = json.dumps(content, ensure_ascii=True, indent=1).replace("<", "\\u003c").replace(">", "\\u003e")
    return f"<record>\n{text}\n</record>"
