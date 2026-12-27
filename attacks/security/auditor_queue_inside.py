"""Runs inside the test stack's auditor container: the real review loop and prompts, with a stand-in language model."""
import json, sys, time
from langchain_core.language_models.fake_chat_models import FakeListChatModel
import main, agents.judge, agents.triage
from agents.database import execute

case, calls, start = json.loads(sys.argv[1]), [], time.time()


class StandIn(FakeListChatModel):
    def _call(self, messages, *a, **k):
        calls.append(round(time.time() - start, 1))
        time.sleep(case.get("seconds", 0))
        if "Triage Officer" in str(messages[0].content):
            return '["policy"]'
        for text, verdict in case["answers"]:  # first match wins
            if text in str(messages[0].content):
                return json.dumps({"decision": verdict, "confidence": 99, "reasoning": "fixed answer from the test"})


model = StandIn(responses=["unused"])
agents.judge.llm_junior = agents.judge.llm_senior = agents.triage.llm_junior = model
main.brain_intel = lambda terms: ["policy"]
steps = []
while main.review_next_record():
    w = case["watch"]
    done = execute("SELECT outcome, recommendation FROM auditor.reviews WHERE user_id = %(w)s ORDER BY id DESC LIMIT 1", {"w": w})
    steps.append([round(time.time() - start, 1), len(calls), done[0]["outcome"] if done else None])
print("RESULT" + json.dumps({"steps": steps, "calls": len(calls)}))
