"""P-011, PRIV-11, PRIV-19: what the auditor does with the AI's answer. The AI's answer is fixed by the test, no key needed.

Not tested: whether text in a log entry can talk the real model into that answer.
"""
import pathlib, unittest
from common import *

STACK = os.environ["SECTEST_STACK"]  # folder of the test clone
SCRIPT = pathlib.Path(__file__).with_name("auditor_inside.py").read_text()


def review(user, engine, **answer):
    case = json.dumps({"event": new_id("evt"), "user": user, "engine": engine, **answer})
    out = subprocess.run(["docker", "compose", "-p", PROJECT, "run", "--rm", "--no-deps", "-T", "auditor", "python", "-", case],
                         cwd=STACK, input=SCRIPT, capture_output=True, text=True, timeout=180)
    if out.returncode:
        raise RuntimeError(out.stderr[-600:])


class Auditor(unittest.TestCase):
    def test_ai_allow_does_not_lift_a_ban(self):
        u = new_id("u")
        redis("SET", f"blacklist:{u}", "provisional_sentinel_block", "EX", 300)
        review(u, "BLOCK", verdict="ALLOW")
        show("engine BLOCK, AI ALLOW: ban afterwards", ban(u))
        self.assertIsNotNone(ban(u), "the AI alone lifted the ban")

    def test_control_ai_allow_on_engine_allow_changes_nothing(self):
        u = new_id("u")
        review(u, "ALLOW", verdict="ALLOW")
        self.assertIsNone(ban(u))

    def test_ai_block_does_not_ban_when_engine_allowed(self):
        u = new_id("u")
        review(u, "ALLOW", verdict="BLOCK")
        show("engine ALLOW, AI BLOCK: ban afterwards", ban(u))
        self.assertIsNone(ban(u), "the AI alone banned a user the engine had allowed")

    def test_unreadable_ai_answer_does_not_ban(self):
        u = new_id("u")
        review(u, "CHALLENGE", unreadable_second_answer=True)
        show("engine CHALLENGE, second model's answer unreadable: ban afterwards", ban(u))
        self.assertIsNone(ban(u), "an unreadable answer became a ban")


if __name__ == "__main__":
    unittest.main(verbosity=2)
