import threading
import time
from contextlib import asynccontextmanager, contextmanager

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from psycopg.rows import DictRow

from agents import brain_intel, brain_judge, brain_triage
from agents.database import connect
from agents.judge import prepare
from agents.model import NoLanguageModel
from agents.policies import store_policies
from agents.reviews import (
    APPS, CODE_LOOKS, LATER, LOCK, MAX_FOR_MODELS, MAX_TRIES, MOST_PER_APP, NO_ACCOUNT, NO_ROOM, REMOVE, WAIT_FOR_CODE, Turns, as_text, block_reason,
    new_device_proven, place_new_ones, save_result
)
from agents.triage import CLEARED, asks_for_code, cleared_by_code, is_harmless, is_settled_by_code
from agents.utils import log_trace

load_dotenv()

PAUSE_WHEN_EMPTY = 1  # seconds
PAUSE_AFTER_ERROR = 5
PAUSE_BEFORE_RETRY = 30  # times the number of tries so far

WAITS = "WAITS_FOR_PERSON"
WAIT, QUICK = "wait", "quick"  # what review() says when it asked no AI

turns = Turns()


def what_failed(error: Exception) -> str:
    """For the analyst. The text of an error can quote the record or the model, so only its kind is told."""
    if isinstance(error, NoLanguageModel):
        return as_text(error, 300)
    status = getattr(error, "status_code", None)
    return type(error).__name__ + (f" ({status})" if isinstance(status, int) else "")


@contextmanager
def step(app: str, event_id: str, role: str, msg: str, **more: object):
    """One step of a review. An error leaves a trace, and ends this try of the review."""
    log_trace(app, event_id, role, "THINKING", {"msg": msg, **more})
    try:
        yield
    except Exception as e:
        log_trace(app, event_id, role, "FAILED", {"error": what_failed(e)})
        print(f" {role}: failed. {type(e).__name__}")
        raise


def process_audit_log(log_entry: dict) -> str | None:
    """
    One review: triage, policies, judge. It ends in a result for a person to read, and changes nobody's access (D-060). QUICK: no AI was needed.
    """
    app, event_id = log_entry["app"], log_entry.get("event_id", "unknown_event")
    record = {
        "app": app,
        "event_id": event_id,
        "user_id": as_text((log_entry.get("actor") or {}).get("user_id", ""), 10_000),
        "engine_decision": log_entry.get("sentinel_analysis", {}).get("decision"),
    }
    print(f"\n [New Record] Analyzing {event_id}...")

    with step(app, event_id, "TRIAGE", "Analyzing intent..."):
        plan = brain_triage(log_entry)

    if plan["status"] == "SAFE":
        log_trace(app, event_id, "TRIAGE", "COMPLETED", {"risk": "LOW", "reason": plan.get("reason")})
        save_result(record, "CLEARED", plan.get("reason", ""))
        return QUICK
    log_trace(app, event_id, "TRIAGE", "COMPLETED", {"risk": "HIGH", "search_vectors": plan.get("search_terms")})

    with step(app, event_id, "INTEL", "Searching Vector DB..."):
        policies = brain_intel(plan["search_terms"])
    log_trace(app, event_id, "INTEL", "COMPLETED", {"found_docs": len(policies), "policies": policies})

    request = prepare(log_entry, policies)
    with step(app, event_id, "JUDGE", "Deliberating...", hard_because=request.hard, for_the_model=f"{request.instructions}\n\n{request.record}"):
        verdict = brain_judge(log_entry, policies)

    word, reason, model = verdict.get("decision"), as_text(verdict.get("reasoning", "")), verdict.get("model_used", "Junior Analyst")
    log_trace(app, event_id, "CISO" if model == "CISO" else "JUDGE", "COMPLETED", {
        "verdict": None if word is None else as_text(word, 100),
        "reason": reason,
        "policies": verdict.get("policies"),
        "answers": verdict.get("answers"),
    })

    # The fixed rule: exactly these two words are a recommendation. Anything else is for a person.
    if word in ("ALLOW", "BLOCK"):
        save_result(record, "RECOMMENDED", reason, word, model)
    elif word is None:
        save_result(record, WAITS, reason or "The AI gave no answer", model=model)
    else:
        save_result(record, WAITS, f"The AI answered {as_text(word, 100)!r}, which is neither ALLOW nor BLOCK", model=model)
    return None


def review(record: DictRow) -> str | None:
    """The review of one record from the queue, or the reason why the AI doesn't get to see it (QUICK). WAIT: it has to wait for a code first."""
    known = record["for_triage"]
    if record["user_id"] != NO_ACCOUNT and is_settled_by_code(known):
        if new_device_proven(record["event_id"]):
            log_trace(record["app"], record["event_id"], "TRIAGE", "COMPLETED", {"risk": "LOW", "reason": cleared_by_code(known)})
            save_result(record, "CLEARED", cleared_by_code(known))
            return QUICK
        if asks_for_code(known) and record["waited"] < CODE_LOOKS[-1]:
            return WAIT
    if record["size"] > MAX_FOR_MODELS:
        if is_harmless(record["for_triage"]):
            save_result(record, "CLEARED", CLEARED)
        else:
            save_result(record, WAITS, f"The record is too large for the AI: {record['size']:,} characters")
    elif not isinstance(record["payload"], dict):
        save_result(record, WAITS, "The record doesn't have the form of an audit record")
    else:
        # The app and the event are those of the row: what the record says about them doesn't count
        return process_audit_log({**record["payload"], "app": record["app"], "event_id": record["event_id"], "block_reason": block_reason(record)})
    return QUICK


def review_next_record() -> bool:
    """
    Review the record whose turn it is (Turns in agents/reviews.py). False when none can be reviewed now.

    The record stays in the queue, locked, until its review has ended. If the auditor stops before that, its connection
    closes, Postgres drops the lock, and the next start finds the record again. A record that has its result already is
    only taken out of the queue. After an error it is tried again later, 3 times in all; then it waits for a person.
    A first login on a new device is looked at again after 1 and 10 minutes, to see whether the user typed their code (D-074).
    """
    with connect() as conn:
        try:
            place_new_ones(conn, turns.rounds)
        except Exception as e:
            print(f" ROUNDS: {type(e).__name__}")  # those that have a round are reviewed all the same
        for lane in turns.order(conn.execute(APPS, {"most": MOST_PER_APP}).fetchall()):
            began = time.monotonic()
            try:
                claimed = next((found for claim in turns.claims(lane) if (found := conn.execute(claim, lane).fetchone())), None)
            except Exception:
                turns.took(lane, quick=False)  # else it would be first again, and nobody else would get a review
                raise
            if claimed is not None:
                turns.claimed(lane, claimed["round"])
                break
            turns.nothing_for(lane, time.monotonic() - began)
        else:
            return False
        quick, put_back = True, False
        try:
            with conn.transaction():
                record = conn.execute(LOCK, claimed).fetchone()
                if record is None:  # another auditor has finished it
                    return True
                if record["tries"] > MAX_TRIES and not record["has_result"]:
                    save_result(record, WAITS, f"The review was cut off {MAX_TRIES} times")
                elif not record["has_result"]:
                    if lane["full"] and not is_harmless(record["for_triage"]):
                        put_back = True
                        conn.execute(NO_ROOM, claimed)
                        return True
                    quick = False
                    try:
                        said = review(record)
                        quick = said in (WAIT, QUICK)
                        if said == WAIT:
                            put_back = True
                            conn.execute(WAIT_FOR_CODE, {"id": record["id"], "look": next(s for s in CODE_LOOKS if s > record["waited"])})
                            return True
                    except Exception as e:
                        print(f" REVIEW: {type(e).__name__}, try {record['tries']} of {MAX_TRIES}")
                        if record["tries"] < MAX_TRIES and not isinstance(e, NoLanguageModel):
                            conn.execute(LATER, {"id": record["id"], "seconds": PAUSE_BEFORE_RETRY * record["tries"]})
                            return True
                        save_result(record, WAITS, f"The review failed: {what_failed(e)}")
                conn.execute(REMOVE, claimed)
        finally:
            turns.took(lane, quick, put_back)
    return True


def review_new_records(stop: threading.Event) -> None:
    """Review records one after the other until told to stop."""
    while not stop.is_set():
        try:
            if not review_next_record():
                stop.wait(PAUSE_WHEN_EMPTY)
        except Exception as e:
            print(f" REVIEWS: {type(e).__name__}")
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
