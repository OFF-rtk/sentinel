"""Every new audit record gets its review, without a webhook from outside (FR-003, FR-006)."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from conftest import query


def steps(event):
    return query("SELECT agent_role, status, output FROM auditor.agent_traces WHERE event_id = %s ORDER BY id", (event,))


def wait_for(check, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.05)
    pytest.fail("nothing happened in time")


def finished(event):
    return lambda: [s for s in steps(event) if s[1] not in ("THINKING", "COMPLETED")] or \
        [s for s in steps(event) if s[2].get("risk") == "LOW"]


@pytest.fixture
def main(fake_embeddings, monkeypatch):
    import main
    monkeypatch.setattr(main, "brain_triage", lambda log: {"status": "INVESTIGATE", "search_terms": ["travel"]}
                        if log["sentinel_analysis"]["risk_score"] >= 0.5 else {"status": "SAFE", "reason": "low"})
    monkeypatch.setattr(main, "brain_judge", lambda log, policies: {
        "decision": "BLOCK", "confidence": 95, "reasoning": "a reason", "model_used": "Junior Analyst"})
    return main


@pytest.fixture
def auditor(main):
    """The service as it runs: started, reviewing in the background."""
    with TestClient(main.app) as client:
        yield client


def test_it_starts_with_its_policies_and_answers(auditor):
    assert auditor.get("/").json() == {"status": "active", "service": "Sentinel Auditor"}
    assert query("SELECT count(*) FROM auditor.documents") == [(12,)]


def test_a_new_audit_record_is_reviewed(auditor, evaluate):
    event = evaluate()
    wait_for(finished(event))
    assert [(role, status) for role, status, _ in steps(event)] == [
        ("TRIAGE", "THINKING"), ("TRIAGE", "COMPLETED"),
        ("INTEL", "THINKING"), ("INTEL", "COMPLETED"),
        ("JUDGE", "THINKING"), ("JUDGE", "COMPLETED"),
        ("ENFORCER", "THINKING"), ("ENFORCER", "BLOCK_CONFIRMED"),
    ]
    assert query("SELECT count(*) FROM auditor.review_queue") == [(0,)]


def test_records_from_before_the_start_are_reviewed_in_order(main, evaluate):
    events = [evaluate(user=f"user_{i}", risk=0.1, signs=()) for i in range(3)]
    with TestClient(main.app):
        wait_for(finished(events[-1]))
    assert [r[0] for r in query("SELECT DISTINCT ON (event_id) event_id, id FROM auditor.agent_traces "
                                "ORDER BY event_id, id")] == sorted(events)
    first_steps = query("SELECT event_id FROM auditor.agent_traces WHERE status = 'THINKING' ORDER BY id")
    assert [e for (e,) in first_steps] == events


def test_one_failing_review_does_not_stop_the_next(main, evaluate, monkeypatch):
    review, seen = main.process_audit_log, []

    def sometimes(log):
        seen.append(log["event_id"])
        if len(seen) == 1:
            raise RuntimeError("broken")
        review(log)

    monkeypatch.setattr(main, "process_audit_log", sometimes)
    with TestClient(main.app):
        first, second = evaluate(), evaluate()
        wait_for(finished(second))
    assert seen == [first, second]


def test_it_goes_on_after_the_database_was_away(main, evaluate, monkeypatch):
    take, calls = main.take_next_record, []

    def away_at_first():
        calls.append(1)
        if len(calls) == 1:
            import psycopg
            raise psycopg.OperationalError("away")
        return take()

    monkeypatch.setattr(main, "take_next_record", away_at_first)
    monkeypatch.setattr(main, "PAUSE_AFTER_ERROR", 0.1)
    with TestClient(main.app):
        event = evaluate()
        wait_for(finished(event))


def test_two_auditors_never_take_the_same_record(main, evaluate):
    events, taken, lock = [evaluate() for _ in range(20)], [], threading.Lock()

    def take_all():
        while record := main.take_next_record():
            with lock:
                taken.append(record["event_id"])

    workers = [threading.Thread(target=take_all) for _ in range(4)]
    [w.start() for w in workers]
    [w.join() for w in workers]
    assert sorted(taken) == sorted(events)


def test_without_a_key_the_review_says_so_and_calls_nobody(fake_embeddings, evaluate, monkeypatch):
    import socket

    import main
    connect = socket.socket.connect

    def only_here(self, address):
        assert self.family == socket.AF_UNIX or address[0] in ("127.0.0.1", "::1"), f"connected to {address}"
        return connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", only_here)
    with TestClient(main.app):
        event = evaluate()
        failed = wait_for(finished(event))
    assert failed[-1][:2] == ("JUDGE", "FAILED")
    assert "GROQ_API_KEY" in failed[-1][2]["error"]
