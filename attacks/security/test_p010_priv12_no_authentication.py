"""P-010 / PRIV-12: a secure engine refuses callers that don't identify themselves."""
import unittest
from common import *

REFUSED = (401, 403)


class NoAuthentication(unittest.TestCase):
    def test_question_without_credentials_is_refused(self):
        r = evaluate(new_id("s"), new_id("u"))
        show("POST /evaluate, no credentials", [r.status_code, r.text[:120]])
        self.assertIn(r.status_code, REFUSED)

    def test_events_without_credentials_are_refused(self):
        got = {k: stream(k, new_id("s"), new_id("u"), e).status_code for k, e in (("keyboard", typing(5)), ("mouse", clicks(1, 5)))}
        show("POST /stream/*, no credentials", got)
        for code in got.values():
            self.assertIn(code, REFUSED)

    def test_stranger_cannot_train_someone_elses_typing_model(self):
        victim, session = new_id("victim"), new_id("stranger")
        before = windows_learned(victim)
        s = stream("keyboard", session, victim, typing(300, seed=7))
        e = evaluate(session, victim)
        after = windows_learned(victim)
        show("stream, evaluate", [s.status_code, e.status_code, e.text[:120]])
        show("victim's learned windows, before and after", [before, after])
        self.assertEqual(after, before, "a caller with no credentials changed the victim's typing model")


if __name__ == "__main__":
    unittest.main(verbosity=2)
