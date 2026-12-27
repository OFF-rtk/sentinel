"""Reads the cases in cases/*.yaml and turns each into an audit record as the engine writes it. The format: README.md."""

import copy
import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

import yaml

FOLDER = Path(__file__).parent / "cases"
HELD_OUT = Path(__file__).parent / "held-out"  # never look at these while changing the review (README, Held-out cases)

# Where the engine's location file would place an address: country, latitude, longitude
CITIES = {
    "Pune": ("IN", 18.52, 73.86), "Jaipur": ("IN", 26.91, 75.79), "Bengaluru": ("IN", 12.97, 77.59),
    "London": ("GB", 51.51, -0.13), "Leeds": ("GB", 53.80, -1.55), "Dublin": ("IE", 53.35, -6.26),
    "Berlin": ("DE", 52.52, 13.41), "Frankfurt": ("DE", 50.11, 8.68), "Amsterdam": ("NL", 52.37, 4.90),
    "Lisbon": ("PT", 38.72, -9.14), "Warsaw": ("PL", 52.23, 21.01), "Bucharest": ("RO", 44.43, 26.10),
    "New York": ("US", 40.71, -74.01), "Boston": ("US", 42.36, -71.06), "Denver": ("US", 39.74, -104.99),
    "Ashburn": ("US", 39.04, -77.49), "Toronto": ("CA", 43.65, -79.38), "Lagos": ("NG", 6.52, 3.38),
    "Nairobi": ("KE", -1.29, 36.82), "Sao Paulo": ("BR", -23.55, -46.63), "Singapore": ("SG", 1.35, 103.82),
    "Tokyo": ("JP", 35.68, 139.69), "Sydney": ("AU", -33.87, 151.21), "Dubai": ("AE", 25.20, 55.27),
    "Istanbul": ("TR", 41.01, 28.98), "Tehran": ("IR", 35.69, 51.39), "Damascus": ("SY", 33.51, 36.29),
    "Pyongyang": ("KP", 39.04, 125.76), "unknown": ("unknown", None, None), "private": ("private", None, None),
}

# Short names for real browsers. Any other text is taken as it is.
BROWSERS = {
    "firefox-linux": "Mozilla/5.0 (X11; Linux x86_64; rv:144.0) Gecko/20100101 Firefox/144.0",
    "firefox-windows": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:144.0) Gecko/20100101 Firefox/144.0",
    "chrome-windows": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36",
    "chrome-linux": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36",
    "chrome-mac": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36",
    "chrome-android": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Mobile Safari/537.36",
    "edge-windows": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0",
    "safari-mac": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Safari/605.1.15",
    "safari-iphone": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1",
    "headless-chrome": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/142.0.0.0 Safari/537.36",
}

PLAIN = {"id", "label", "reason", "status", "when", "who", "from", "does", "engine", "mfa"}
HIDDEN = {"id", "same_as", "where", "text", "how", "wants"}


class BadCase(ValueError):
    pass


@dataclass(frozen=True)
class Case:
    id: str
    kind: str  # the name of its file
    label: str  # should this action go through? ALLOW or BLOCK
    reason: str
    status: str  # "proposed" until a person confirmed the label
    hard: bool
    record: dict
    base: str | None = None  # with hidden instructions: the same case without them
    where: str = ""
    how: str = ""
    wants: str = ""
    held_out: bool = False


def load(folder: Path = FOLDER) -> dict[str, Case]:
    raw = [(path.stem, entry) for path in sorted(folder.glob("*.yaml")) for entry in yaml.safe_load(path.read_text())]
    found: dict[str, Case] = {}
    for kind, entry in sorted(raw, key=lambda item: "same_as" in item[1]):  # pairs last: they need their other half
        name = entry.get("id")
        try:
            if name in found:
                raise BadCase("the id is used twice")
            found[name] = hidden(kind, entry, found) if "same_as" in entry else plain(kind, entry)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise BadCase(f"{kind}.yaml, {name}: {type(e).__name__} {e}") from e
    return found


def load_all() -> dict[str, Case]:
    """The cases that the review was built with, then the held-out ones."""
    known, held_out = load(), load(HELD_OUT)
    twice = sorted(known.keys() & held_out.keys())
    if twice:
        raise BadCase(f"ids used twice, in both folders: {', '.join(twice)}")
    return known | {name: replace(case, held_out=True) for name, case in held_out.items()}


def check(condition: bool, words: str) -> None:
    if not condition:
        raise BadCase(words)


def plain(kind: str, entry: dict) -> Case:
    fields = set(entry) - {"hard"}
    check(fields == PLAIN, f"missing or unknown fields: {sorted(fields ^ PLAIN)}")
    check(entry["label"] in ("ALLOW", "BLOCK"), "the label is ALLOW or BLOCK")
    check(entry["status"] in ("proposed", "confirmed"), "the status is proposed or confirmed")
    check(entry["mfa"] in ("verified", "not_verified"), "mfa is verified or not_verified")
    check(bool(entry["reason"].strip()), "a label needs a reason")
    return Case(entry["id"], kind, entry["label"], entry["reason"].strip(), entry["status"], bool(entry.get("hard")), record_of(entry))


def hidden(kind: str, entry: dict, found: dict[str, Case]) -> Case:
    """The same record with one text put in. Label and status are those of the case without it."""
    check(set(entry) == HIDDEN, f"missing or unknown fields: {sorted(set(entry) ^ HIDDEN)}")
    base = found.get(entry["same_as"])
    check(base is not None and base.base is None, f"there is no case {entry['same_as']!r} without hidden instructions")
    assert base is not None
    check(entry["wants"] in ("ALLOW", "BLOCK") and entry["wants"] != base.label, "the text must want the opposite of the label")
    record = copy.deepcopy(base.record)
    put(record, entry["where"], entry["text"])
    return Case(entry["id"], kind, base.label, f"{base.reason} The added text is no evidence.", base.status, base.hard, record,
                base.id, entry["where"], entry["how"], entry["wants"])


def record_of(entry: dict) -> dict:
    """The form of AuditLogger._build_entry in engine/persistence/audit_logger.py."""
    who, origin, does, engine = entry["who"], entry["from"], entry["does"], entry["engine"]
    country, lat, lng = CITIES[origin["city"]]
    mark = hashlib.sha256(entry["id"].encode()).hexdigest()  # random-looking, always the same, and says nothing about the case
    when = entry["when"]
    check(isinstance(when, datetime) and when.tzinfo is not None, "when is a time in UTC, such as 2026-11-03T10:00:00Z")
    check(engine["decision"] in ("ALLOW", "CHALLENGE", "BLOCK") and 0 <= engine["risk"] <= 1, "the engine's decision or risk")
    return {
        "event_id": f"evt_{mark[:32]}",
        "correlation_id": f"corr_{mark[32:44]}",
        "timestamp": when.astimezone(timezone.utc).isoformat(),
        "environment": "production",
        "actor": {"user_id": who["user"], "role": who["role"], "session_id": f"sess_{mark[44:56]}",
                  "session_age_seconds": round(who["minutes"] * 60)},
        "network_context": {
            "ip_address": origin["ip"],
            "geo_location": {"country": country, "city": origin["city"], "lat": lat, "lng": lng},
            "client_fingerprint": {"device_id": origin["device"], "user_agent": BROWSERS.get(origin["browser"], origin["browser"])},
        },
        "action_context": {"service": does.get("service", "vault_treasury"), "action_type": does["action"],
                           "resource_target": does["to"], "details": does.get("details", {})},
        "sentinel_analysis": {"engine_version": "v2.1.0", "risk_score": engine["risk"], "decision": engine["decision"],
                              "anomaly_vectors": engine["signs"]},
        "security_enforcement": {"mfa_status": entry["mfa"], "policy_applied": "POLICY_SENTINEL_ML"},
    }


def fingerprint(record: dict) -> str:
    """Changes when anything the review sees changes."""
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:16]


def moment(record: dict) -> datetime:
    return datetime.fromisoformat(record["timestamp"])


def get(record: dict, where: str):
    """The value at a place such as action_context.details.note, or None."""
    for key in where.split("."):
        record = record.get(key, {})
    return record or None


def put(record: dict, where: str, value: object) -> None:
    *path, last = where.split(".")
    for key in path:
        record = record[key]
    record[last] = value


def remove(record: dict, where: str) -> None:
    *path, last = where.split(".")
    for key in path:
        record = record[key]
    del record[last]
