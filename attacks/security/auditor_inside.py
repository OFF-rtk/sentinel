"""Runs inside the test stack's auditor container. The language model is replaced by a fixed answer."""
import json, sys
import main

case = json.loads(sys.argv[1])
if case.get("unreadable_second_answer"):
    # Real judge code, with models that answer: first one unsure, second one not JSON.
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
    import agents.judge as j
    j.llm_junior = FakeListChatModel(responses=['{"decision":"ALLOW","confidence":50,"reasoning":"unsure"}'])
    j.llm_senior = FakeListChatModel(responses=["I cannot answer that."])
else:
    main.brain_judge = lambda log, policies: {"decision": case["verdict"], "confidence": 99, "reasoning": "fixed answer from the test"}
main.brain_triage = lambda log: {"status": "SUSPICIOUS", "search_terms": ["x"]}
main.brain_intel = lambda terms: ["policy"]
main.process_audit_log({"event_id": case["event"], "actor": {"user_id": case["user"]}, "sentinel_analysis": {"decision": case["engine"]}})
