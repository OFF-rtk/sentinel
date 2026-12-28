"""Asks both models one made-up case, with your key: `python setup/check_models.py` in auditor/api/. It costs a fraction of a cent."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agents import model  # noqa: E402
from agents.judge import BadAnswer, answer_form, prepare, read_answer  # noqa: E402

CASE = {
    "timestamp": "2026-11-04T11:06:00+00:00", "actor": {"role": "treasurer"}, "security_enforcement": {"mfa_status": "not_verified"},
    "action_context": {"action_type": "Payment Approval", "details": {"amount": 14200, "currency": "USD"}},
    "sentinel_analysis": {"decision": "CHALLENGE", "risk_score": 0.6, "anomaly_vectors": ["flight_time_mean_low"]},
}

if not model.GROQ_API_KEY:
    sys.exit("GROQ_API_KEY is not set")
request, failed = prepare(CASE, ["TRANSFER-02"]), False
for name in (model.SMALL, model.LARGE):
    try:
        text, finished = model.ask(name, request.instructions, request.record, answer_form(request.policies))
        print(f"{name}: {read_answer(text, request.policies) if finished else 'the answer was cut off'}")
        failed |= not finished
    except (BadAnswer, model.groq.GroqError) as e:
        print(f"{name}: failed. {e}")
        failed = True
sys.exit(failed)
