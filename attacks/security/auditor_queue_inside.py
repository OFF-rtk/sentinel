"""Runs inside the test stack's auditor container: the real review loop and prompts, with a stand-in language model."""
import json, sys, time
import main
from agents import model
from agents.database import execute

case, calls, start = json.loads(sys.argv[1]), [], time.time()


def stand_in(name, instructions, record, form):
    calls.append(round(time.time() - start, 1))
    time.sleep(case.get("seconds", 0))
    for text, verdict in case["answers"]:  # first match wins
        if text in record:
            return model.Answer(json.dumps({"decision": verdict, "policies": ["STD-00"], "reason": "fixed answer from the test"}), True)


model.ask = stand_in
main.brain_intel = lambda terms: ["policy"]
steps = []
while main.review_next_record():
    w = case["watch"]
    done = execute("SELECT outcome, recommendation FROM auditor.reviews WHERE user_id = %(w)s ORDER BY id DESC LIMIT 1", {"w": w})
    steps.append([round(time.time() - start, 1), len(calls), done[0]["outcome"] if done else None])
print("RESULT" + json.dumps({"steps": steps, "calls": len(calls)}))
