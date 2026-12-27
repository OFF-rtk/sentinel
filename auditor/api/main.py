import threading
from contextlib import asynccontextmanager

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI

from agents import (
    brain_triage, brain_intel, brain_judge,
    check_rate_limit, is_user_blacklisted, get_ban_reason,
    confirm_block, unblock_user, send_pardon_email,
)
from agents.database import connect
from agents.policies import store_policies
from agents.utils import log_trace

load_dotenv()

PAUSE_WHEN_EMPTY = 1  # seconds
PAUSE_AFTER_ERROR = 5

# A trigger puts every new audit record in the queue (db/migrations/0005_review_queue.sql).
# SKIP LOCKED: a second auditor takes the next record instead of the same one.
LOCK_NEXT = "SELECT id, payload FROM auditor.review_queue ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED"
REMOVE = "DELETE FROM auditor.review_queue WHERE id = %(id)s"


def process_audit_log(log_entry: dict):
    """
    The Orchestrator function. It runs the 3-Brain Loop in the background.
    """

    event_id = log_entry.get("event_id", "unknown_event")
    user_id = log_entry.get("actor", {}).get("user_id", "unknown")
    print(f"\n [New Record] Analyzing {event_id} / {user_id}...")

    if not check_rate_limit(user_id, limit=5, window=60):
        log_trace(event_id, "ENFORCER", "BLOCKED", {"reason": "Rate Limit Exceeded"})
        print(f" RATE LIMITER: Traffic throttled for {user_id}.")
        return

    if is_user_blacklisted(user_id):
        # Only short-circuit on CONFIRMED bans (auditor-set).
        # Provisional bans (sentinel-ml 5-min) must still go through
        # the full pipeline so confirm_block() can escalate to a real ban.
        ban_reason = get_ban_reason(user_id)
        if ban_reason and not ban_reason.startswith("provisional_"):
            log_trace(event_id, "ENFORCER", "BLOCKED", {"reason": "User Blacklisted (confirmed)"})
            print(f" SHIELD: User {user_id} is blacklisted (confirmed ban). Request dropped.")
            return
        else:
            print(f" SHIELD: User {user_id} has provisional ban — processing for escalation...")

    log_trace(event_id, "TRIAGE", "THINKING", {"msg": "Analyzing intent..."})

    try:
        plan = brain_triage(log_entry)

        if plan["status"] == "SAFE":
            log_trace(event_id, "TRIAGE", "COMPLETED", {"risk": "LOW", "reason": plan.get("reason")})
            print(f" {user_id} is SAFE. (Architect cleared it)")
            return

 
        log_trace(event_id, "TRIAGE", "COMPLETED", {
            "risk": "HIGH",
            "search_vectors": plan.get("search_terms")
        })

    except Exception as e:
        log_trace(event_id, "TRIAGE", "FAILED", {"error": str(e)})
        print(f" TRAIGE: Failed to analyze intent. Error: {e}")
        return

    log_trace(event_id, "INTEL", "THINKING", {"msg": "Searching Vector DB..."})

    try:
        policies = brain_intel(plan["search_terms"])

        log_trace(event_id, "INTEL", "COMPLETED", {
            "found_docs": len(policies),
            "top_policy": policies[0][:50] + "..."
        })

    except Exception as e:
        log_trace(event_id, "INTEL", "FAILED", {"error": str(e)})
        print(f" INTEL: Failed to search vector DB. Error: {e}")
        return

    log_trace(event_id, "JUDGE", "THINKING", {"msg": "Deliberating..."})

    try:
        decision = brain_judge(log_entry, policies)
    
        model_tag = decision.get("model_used", "Junior Analyst")

        role_label = "CISO" if model_tag == "CISO" else "JUDGE"

        log_trace(event_id, role_label, "COMPLETED", {
            "verdict": decision["decision"],
            "confidence": decision.get("confidence", 100),
            "reason": decision.get("reasoning")
        })

        print(f" FINAL DECISION: {decision['decision']}")
        print(f" REASON: {decision.get('reasoning', 'No Reasoning Provided')}")

    except Exception as e:
        log_trace(event_id, "JUDGE", "FAILED", {"error": str(e)})
        print(f" JUDGE: Failed to deliberate. Error: {e}")
        return

    if decision["decision"] == "BLOCK":
        log_trace(event_id, "ENFORCER", "THINKING", {"msg": "Confirming block — escalating strikes..."})

        success = confirm_block(user_id, decision.get('reasoning', 'Blocked by Sentinel'))

        if success:
            log_trace(event_id, "ENFORCER", "BLOCK_CONFIRMED", {
                "action": "STRIKE_ESCALATED",
                "redis_key": f"blacklist:{user_id}",
                "reasoning": decision.get("reasoning"),
            })
        else:
            log_trace(event_id, "ENFORCER", "FAILED", {"error": "Redis unavailable"})
    else:
        # Check if the original sentinel-ml decision was BLOCK
        # If so, the judge is overriding a BLOCK → false positive pardon
        sentinel_decision = log_entry.get("sentinel_analysis", {}).get("decision")

        if sentinel_decision == "BLOCK":
            log_trace(event_id, "ENFORCER", "FALSE_POSITIVE_PARDONED", {
                "msg": f"Judge overrode sentinel BLOCK → ALLOW for {user_id}",
                "reasoning": decision.get("reasoning"),
            })
            unblock_user(user_id)

            # Attempt pardon email (best-effort, needs user email)
            user_email = log_entry.get("actor", {}).get("email")
            if user_email:
                send_pardon_email(user_email, decision.get("reasoning", "False positive"))

            print(f" PARDONED: User {user_id} unblocked (false positive).")
        else:
            log_trace(event_id, "ENFORCER", "IDLE", {"msg": "User Allowed. No action taken."})
            print(f" ALLOWING User {user_id}. No enforcement needed.")


def review_next_record() -> bool:
    """
    Review the oldest record that waits. False when there is none.

    The record stays in the queue, locked, until its review has ended. If the auditor stops before that, its connection
    closes, Postgres drops the lock, and the next start finds the record again.
    """
    with connect() as conn, conn.transaction():
        record = conn.execute(LOCK_NEXT).fetchone()
        if record is None:
            return False
        try:
            process_audit_log(record["payload"])
        except Exception as e:  # an error ends a review too: it is not tried again
            print(f" REVIEW: {type(e).__name__}: {e}")
        conn.execute(REMOVE, {"id": record["id"]})
    return True


def review_new_records(stop: threading.Event) -> None:
    """Review records one after the other until told to stop."""
    while not stop.is_set():
        try:
            if not review_next_record():
                stop.wait(PAUSE_WHEN_EMPTY)
        except Exception as e:
            print(f" REVIEWS: {type(e).__name__}: {e}")
            stop.wait(PAUSE_AFTER_ERROR)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store_policies()
    stop = threading.Event()
    worker = threading.Thread(target=review_new_records, args=(stop,), daemon=True)
    worker.start()
    yield
    stop.set()
    worker.join(timeout=8)  # time for a running review to finish; Docker waits 10 seconds


app = FastAPI(lifespan=lifespan)


@app.get("/")
def health_check():
    return {"status": "active", "service": "Sentinel Auditor"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)