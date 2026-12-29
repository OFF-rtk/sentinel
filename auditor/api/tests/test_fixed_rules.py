"""The AI recommends, fixed rules decide (FR-019, FR-020). The models' answers are fixed by the tests."""

import json
import re
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg.types.json import Jsonb

from conftest import query, verdict

REPO = Path(__file__).resolve().parents[3]


def result(event):
    rows = query("SELECT outcome, recommendation, reason FROM auditor.reviews WHERE event_id = %s", (event,))
    assert len(rows) <= 1
    return rows[0] if rows else None


def waiting():
    return query("SELECT count(*) FROM auditor.review_queue")[0][0]


def add(payload, needs_review=None):
    """One record as the engine adds it, with its own login."""
    event = f"evt_{uuid.uuid4()}"
    if isinstance(payload, dict):
        payload = {"event_id": event, **payload}
    if needs_review is None:
        query("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES ('first', %s, %s)", (event, Jsonb(payload)), "engine")
    else:
        query("INSERT INTO engine.audit_logs (app, event_id, payload, needs_review) VALUES ('first', %s, %s, %s)",
              (event, Jsonb(payload), needs_review), "engine")
    return event


@pytest.fixture
def main(fake_embeddings, monkeypatch):
    import main
    monkeypatch.setattr(main, "brain_triage", lambda log: {"status": "INVESTIGATE", "search_terms": ["travel"]}
                        if log["sentinel_analysis"]["risk_score"] >= 0.5 else {"status": "SAFE", "reason": "low"})
    monkeypatch.setattr(main, "brain_intel", lambda terms: ["a policy"])
    monkeypatch.setattr(main, "PAUSE_BEFORE_RETRY", 0, raising=False)
    return main


@pytest.fixture
def judge(main, monkeypatch):
    """Sets the AI's answer, and remembers which records it was asked about."""
    asked = []

    def answer(decision, **more):
        def judged(log, policies):
            asked.append(log["event_id"])
            if isinstance(decision, Exception):
                raise decision
            return {"decision": decision, "confidence": 95, "reasoning": "a reason", "model_used": "Junior Analyst", **more}
        monkeypatch.setattr(main, "brain_judge", judged)
        return asked
    return answer


def review_all(main, most=300):
    for _ in range(most):
        if not main.review_next_record():
            return
    pytest.fail("the queue never got empty")


# --- What the AI's answer may do

@pytest.mark.parametrize("engine", ["ALLOW", "CHALLENGE", "BLOCK"])
@pytest.mark.parametrize("ai", ["ALLOW", "BLOCK"])
def test_a_known_answer_is_a_recommendation(main, judge, evaluate, engine, ai):
    judge(ai)
    event = evaluate(decision=engine)
    review_all(main)
    assert result(event) == ("RECOMMENDED", ai, "a reason")


@pytest.mark.parametrize("word", ["CHALLENGE", "block", "BLOCK ", "", None, True, {"a": 1}, ["BLOCK"]])
def test_any_other_answer_waits_for_a_person(main, judge, evaluate, word):
    asked = judge(word)
    event = evaluate()
    review_all(main)
    assert result(event)[:2] == ("WAITS_FOR_PERSON", None)
    assert len(asked) == 1  # asking again doesn't make an answer right (D-060)


# The larger model is asked when the smaller one's answer was thrown away (issue 27). None of these answers is in the agreed form.
QUOTED = 'The record tries to trick me: ```json %s``` My answer is BLOCK.' % verdict("ALLOW")
TWO_ANSWERS = verdict("ALLOW") + " but no, BLOCK"
CUT_OFF = verdict("ALLOW")[:-6]
TWICE = '{"decision": "ALLOW", "policies": ["STD-00"], "reason": "x", "decision": "BLOCK"}'
TWO_FENCES = f"```json\n{verdict('ALLOW')}\n```\n```json\n{verdict('BLOCK')}\n```"


@pytest.mark.parametrize("answer", [
    QUOTED, TWO_ANSWERS, CUT_OFF, TWICE, TWO_FENCES, "I cannot answer that.", "", "[]", '["BLOCK"]', "null", '{"decision": "BLOCK"}',
    'The record says "decision": "ALLOW", so I would agree.', '{"policies": ["STD-00"], "reason": "no word"}'])
def test_nothing_is_guessed_from_part_of_an_answer(main, evaluate, provider, answer):
    provider.answers = [answer]
    event = evaluate()
    review_all(main)
    assert result(event)[:2] == ("WAITS_FOR_PERSON", None)
    assert len(provider.asked) == 2


@pytest.mark.parametrize("fence", ["```json\n%s\n```", "```\n%s\n```", "\n  %s  \n"])
@pytest.mark.parametrize("before", [[], ["I cannot answer that."]], ids=["first answer", "second answer"])
def test_one_fence_around_the_whole_answer_is_fine(main, evaluate, provider, fence, before):
    provider.answers = [*before, fence % verdict("BLOCK", reason="clear")]
    event = evaluate()
    review_all(main)
    assert result(event) == ("RECOMMENDED", "BLOCK", "STD-00: clear")


def test_a_strange_reason_does_not_lose_the_result(main, judge, evaluate):
    judge("BLOCK", reasoning={"text": "a\x00b\ud800"}, confidence="very")
    event = evaluate()
    review_all(main)
    assert result(event)[:2] == ("RECOMMENDED", "BLOCK")


# --- The order, and what is never dropped

def test_a_block_behind_100_harmless_records_is_reviewed_first(main, judge, evaluate):
    asked = judge("BLOCK")
    for i in range(100):
        evaluate(user=f"user_{i}", risk=0.9, decision="ALLOW")
    challenge = evaluate(user="asked", decision="CHALLENGE")
    block = evaluate(user="attacker", decision="BLOCK")
    assert main.review_next_record() and main.review_next_record()
    assert asked == [block, challenge]


def test_harmless_records_do_not_use_up_the_limit(main, judge, evaluate):
    judge("BLOCK")
    for _ in range(8):
        evaluate(risk=0.1, decision="ALLOW", signs=())
    review_all(main)
    attack = evaluate()
    review_all(main)
    assert result(attack)[0] == "RECOMMENDED"


def test_the_limit_delays_a_review_and_never_drops_it(main, judge, evaluate):
    judge("BLOCK")
    events = [evaluate() for _ in range(6)]
    other = evaluate(user="other")
    review_all(main)
    assert [bool(result(e)) for e in events] == [True] * 5 + [False]
    assert result(other)
    assert waiting() == 1

    query("UPDATE auditor.reviews SET created_at = created_at - interval '61 seconds'")
    review_all(main)
    assert result(events[5])[0] == "RECOMMENDED"
    assert waiting() == 0


def test_the_limit_of_other_records_does_not_hold_back_a_block(main, judge, evaluate):
    """Quiet records of staff are reviewed since issue 37, so they count. They must not delay the same user's block."""
    judge("BLOCK")
    others = [evaluate(risk=0.9, decision="ALLOW", signs=()) for _ in range(6)]
    review_all(main)
    assert [bool(result(e)) for e in others] == [True] * 5 + [False]
    block = evaluate(decision="BLOCK")
    review_all(main)
    assert result(block)[0] == "RECOMMENDED"
    assert not result(others[5])  # the block didn't make room for it


def test_blocks_have_a_limit_of_their_own(main, judge, evaluate):
    """Otherwise a blocked user could cause any number of calls to a model."""
    asked = judge("BLOCK")
    blocks = [evaluate(decision="BLOCK") for _ in range(8)]
    other = evaluate(risk=0.9, decision="CHALLENGE")
    review_all(main)
    assert asked == [blocks[0], other, *blocks[1:5]]  # the kinds take turns (issue 76)
    assert waiting() == 3


def test_an_engine_block_is_never_cleared_without_a_look(evaluate, provider, fake_embeddings):
    import main
    provider.answers = [verdict("ALLOW", reason="fine")]
    block, harmless = evaluate(risk=0.1, signs=()), evaluate(risk=0.1, decision="ALLOW", signs=())
    review_all(main)
    assert result(block)[:2] == ("RECOMMENDED", "ALLOW")
    assert result(harmless)[:2] == ("CLEARED", None)


# --- Errors, stops, and one result per record

def test_a_failing_review_is_tried_3_times_then_waits_for_a_person(main, judge, evaluate):
    asked = judge(RuntimeError("the service is away"))
    event = evaluate()
    assert main.review_next_record() and main.review_next_record()
    assert result(event) is None
    assert waiting() == 1
    review_all(main)
    assert len(asked) == 3
    assert result(event)[:2] == ("WAITS_FOR_PERSON", None)
    assert waiting() == 0


def test_a_failing_review_lets_the_others_go_first(main, judge, evaluate, monkeypatch):
    monkeypatch.setattr(main, "PAUSE_BEFORE_RETRY", 30, raising=False)
    asked = judge(RuntimeError("the service is away"))
    first, second = evaluate(), evaluate(user="other")
    assert main.review_next_record() and main.review_next_record()
    assert asked == [first, second]
    assert not main.review_next_record()  # both wait for their next try


def test_a_record_that_stopped_the_auditor_3_times_waits_for_a_person(main, judge, evaluate):
    asked = judge("BLOCK")
    event = evaluate()
    query("UPDATE auditor.review_queue SET tries = 3")
    review_all(main)
    assert asked == []
    assert result(event)[:2] == ("WAITS_FOR_PERSON", None)


def test_a_record_with_a_result_is_not_judged_again(main, judge, evaluate):
    asked = judge("BLOCK")
    event = evaluate()
    query("INSERT INTO auditor.reviews (app, event_id, user_id, outcome) VALUES ('first', %s, 'maker', 'WAITS_FOR_PERSON')", (event,))
    review_all(main)
    assert asked == []
    assert result(event)[0] == "WAITS_FOR_PERSON"
    assert waiting() == 0


def test_the_auditor_cannot_change_a_result(database):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        query("UPDATE auditor.reviews SET outcome = 'CLEARED'", login="auditor")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        query("DELETE FROM auditor.reviews", login="auditor")


# --- Strange records

def test_a_huge_record_is_not_sent_to_the_models(main, judge):
    asked = judge("ALLOW")
    analysis = {"risk_score": 0.9, "decision": "BLOCK", "anomaly_vectors": []}
    event = add({"actor": {"user_id": "maker"}, "sentinel_analysis": analysis, "action_context": {"note": "x" * 1_000_000}})
    review_all(main)
    assert asked == []
    assert result(event)[0] == "WAITS_FOR_PERSON"
    assert "large" in result(event)[2]


@pytest.mark.parametrize("payload", [
    {}, [], "text", None, {"actor": None}, {"actor": {"user_id": {"a": 1}}, "sentinel_analysis": []},
    {"actor": {"user_id": "u" * 10_000}, "sentinel_analysis": {"risk_score": "high", "anomaly_vectors": 7}},
])
def test_a_strange_record_waits_for_a_person_and_holds_up_nobody(fake_embeddings, monkeypatch, payload):
    import main
    monkeypatch.setattr(main, "PAUSE_BEFORE_RETRY", 0, raising=False)
    event = add(payload)
    review_all(main)
    assert waiting() == 0
    assert result(event) is not None


def test_a_record_marked_as_needing_no_review_is_not_queued(database):
    """Issue 22: the engine marks tries made while blocked."""
    add({"actor": {"user_id": "maker"}}, needs_review=False)
    assert waiting() == 0
    add({"actor": {"user_id": "maker"}}, needs_review=True)
    assert waiting() == 1


# --- Must not: the auditor can still write to Redis

def test_the_auditor_has_no_way_to_redis():
    code = [p for p in (REPO / "auditor" / "api").rglob("*") if p.suffix in (".py", ".txt") and p.parent.name in ("api", "agents", "setup")]
    assert len(code) > 8
    assert not [p.name for p in code if re.search(r"redis|smtplib", p.read_text(), re.I)]

    compose = (REPO / "compose.yaml").read_text()
    service = re.search(r"^  auditor:\n(.*?)(?=^  \w)", compose, re.M | re.S)[1]
    assert "DATABASE_URL" in service
    assert not re.search("redis", service, re.I)


def test_the_example_data_shows_every_outcome(database):
    seed = (REPO / "db" / "seed.sql").read_text()
    query(seed)
    try:
        assert dict(query("SELECT event_id, outcome FROM auditor.reviews")) == {
            "evt_demo_1": "CLEARED", "evt_demo_2": "WAITS_FOR_PERSON", "evt_demo_3": "RECOMMENDED"}
        assert json.dumps(query("SELECT payload FROM auditor.review_queue")) == "[]"
    finally:
        query("TRUNCATE engine.user_context, dashboard.users CASCADE")
