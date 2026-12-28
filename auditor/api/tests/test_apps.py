"""Two apps in one queue (issue 44, FR-003): the auditor reviews for all, and mixes up none."""

import pytest

from conftest import query, verdict
from test_first_login import allowed, asked_for_a_code, later, outcome


@pytest.fixture
def review_all(fake_embeddings, provider):
    import main
    provider.answers = [verdict("BLOCK")]

    def run():
        while main.review_next_record():
            pass
    return run


def test_every_review_and_every_step_names_the_app_of_the_record(evaluate, review_all):
    """Also when the record itself says something else: an app chooses parts of it."""
    events = {evaluate(user="anna", app=app, says=says): app for app, says in (("shop", {}), ("bank", {"app": "shop"}))}
    quiet = evaluate(user="anna", risk=0.0, decision="ALLOW", signs=(), app="bank")
    review_all()
    assert dict(query("SELECT event_id, app FROM auditor.reviews")) == {**events, quiet: "bank"}
    assert set(query("SELECT event_id, app FROM auditor.agent_traces")) == set({**events, quiet: "bank"}.items())


def test_the_app_is_not_told_to_the_model(evaluate, review_all, provider):
    evaluate(app="a-secret-customer")
    review_all()
    assert provider.requests and "a-secret-customer" not in str(provider.requests)


def test_the_limit_per_user_is_counted_per_app(evaluate, review_all):
    """5 reviews of "anna" in one app don't make "anna" of another app wait."""
    for _ in range(7):
        evaluate(user="anna", app="shop")
    review_all()
    evaluate(user="anna", app="bank")
    review_all()
    assert query("SELECT app, count(*) FROM auditor.reviews GROUP BY 1 ORDER BY 1") == [("bank", 1), ("shop", 5)]
    assert query("SELECT app, count(*) FROM auditor.review_queue GROUP BY 1") == [("shop", 2)]


def test_a_proof_in_another_app_does_not_clear_a_login(evaluate, review_all):
    """The same names of user and session in both. As in test_first_login.py, where one app's proof clears its own login."""
    first, others = asked_for_a_code(app="bank"), asked_for_a_code(app="shop")
    allowed(app="shop")
    assert [query("SELECT auditor.new_device_proven(%s)", (e,), "auditor") for e in (first, others)] == [[(False,)], [(True,)]]
    later(60)
    review_all()
    assert (outcome(first), outcome(others)) == ("waits", "CLEARED")


def test_the_reason_of_a_block_is_only_told_for_a_record_of_the_same_app(evaluate):
    """Can't happen through the engine. The function runs with the owner's rights, so Postgres' rule doesn't check it (P-102)."""
    event = evaluate(app="bank")
    for app, reason in (("bank", "strikes"), ("shop", None)):
        query("TRUNCATE engine.blocks")
        query("""INSERT INTO engine.blocks (app, event_id, session_id, user_id, reason, created_at, ends_at)
                 VALUES (%s, %s, 's', 'maker', 'strikes', now(), now() + interval '1 hour')""", (app, event))
        assert query("SELECT auditor.block_reason(%s)", (event,), "auditor") == [(reason,)]
