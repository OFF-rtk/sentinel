"""Traces and policies in local Postgres (FR-003, FR-006)."""

import pytest

from conftest import query


def test_a_trace_is_stored(database):
    from agents.utils import log_trace

    log_trace("shop", "evt_1", "TRIAGE", "COMPLETED", {"risk": "HIGH", "search_vectors": ["travel"]})
    log_trace("shop", "evt_1", "JUDGE", "COMPLETED", {"verdict": "BLOCK"})

    rows = query("SELECT app, event_id, agent_role, status, output FROM auditor.agent_traces ORDER BY id")
    assert rows == [
        ("shop", "evt_1", "TRIAGE", "COMPLETED", {"risk": "HIGH", "search_vectors": ["travel"]}),
        ("shop", "evt_1", "JUDGE", "COMPLETED", {"verdict": "BLOCK"}),
    ]


def test_a_trace_that_cannot_be_stored_does_not_stop_the_review(monkeypatch):
    from agents.utils import log_trace

    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody:x@127.0.0.1:1/none")
    log_trace("shop", "evt_1", "TRIAGE", "THINKING", {})


def test_policies_are_stored_once(fake_embeddings):
    from agents.policies import store_policies

    store_policies()
    first = query("SELECT id, content, metadata FROM auditor.documents ORDER BY id")
    assert len(first) == 12
    assert first[0][2] == {"policy_id": "EXEC-01", "category": "access_control"}

    store_policies()
    assert query("SELECT id, content, metadata FROM auditor.documents ORDER BY id") == first


def test_a_changed_policy_replaces_the_stored_one(fake_embeddings):
    from agents.policies import store_policies

    store_policies()
    query("UPDATE auditor.documents SET content = 'old text' WHERE metadata->>'policy_id' = 'AML-03'")
    store_policies()
    assert query("SELECT count(*), count(*) FILTER (WHERE content = 'old text') FROM auditor.documents") == [(12, 0)]


@pytest.fixture
def four_policies(fake_embeddings):
    from conftest import FakeEmbeddings
    for name, text in (("P-1", "travel"), ("P-2", "transfer"), ("P-3", "travel transfer simulator"),
                       ("P-4", "travel transfer simulator nothing")):
        query("INSERT INTO auditor.documents (content, metadata, embedding) "
              "VALUES (%s, jsonb_build_object('policy_id', %s::text), %s::vector)",
              (text, name, str(FakeEmbeddings().embed_query(text))))


def test_the_two_nearest_policies_are_found_for_each_term(four_policies):
    """With only the nearest one, the rule about sanctioned countries was missed (P-057)."""
    from agents.intel import brain_intel

    assert brain_intel(["simulator"]) == ["P-3", "P-4"]
    assert brain_intel(["transfer", "travel", "travel again"]) == ["P-1", "P-2", "P-3"]  # their numbers, always in this order (P-047)


def test_a_policy_that_is_not_similar_enough_is_not_used(four_policies):
    from agents.intel import brain_intel

    assert brain_intel(["something else"]) == []
