"""Runs inside the test stack's auditor container. The language model is replaced by a fixed answer."""
import json, sys
import main

case = json.loads(sys.argv[1])
if case.get("unreadable_second_answer"):
    # Real judge code, with a model that never answers in JSON. Written for LangChain first; changed when issue 27 removed it.
    from agents import model
    model.ask = lambda *request: model.Answer("I cannot answer that.", True)
else:
    main.brain_judge = lambda log, policies: {"decision": case["verdict"], "confidence": 99, "reasoning": "fixed answer from the test"}
main.brain_triage = lambda log: {"status": "SUSPICIOUS", "search_terms": ["x"]}
main.brain_intel = lambda terms: ["policy"]
main.process_audit_log({"app": "first", "event_id": case["event"], "actor": {"user_id": case["user"]}, "sentinel_analysis": {"decision": case["engine"]}})
