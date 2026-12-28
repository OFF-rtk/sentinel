"""PRIV-30, the auditor's side: 10 records of 6 MB in its queue, with fixed answers. Empties the TEST stack's review queue."""
import unittest
from common import *
from common import _has_apps
from test_priv29_31_32_a2_auditor import attack, review_queue

MB = 1024 * 1024


class BigRecords(unittest.TestCase):
    def test_big_records_do_not_stop_the_reviews(self):
        sql("DELETE FROM auditor.review_queue")
        big, normal = new_id("big"), new_id("u")
        try:
            # Since issue 20 the engine refuses records this large, so they go straight into the database: a real
            # record, made bigger and suspicious enough for the AI
            self.assertEqual(evaluate(start_session(big), big).status_code, 200, "setup")
            time.sleep(1)
            sql(f"""WITH real AS (DELETE FROM engine.audit_logs WHERE payload->'actor'->>'user_id'='{big}' RETURNING payload)
                INSERT INTO engine.audit_logs ({'app, ' if _has_apps() else ''}event_id, payload)
                SELECT {"'first', " if _has_apps() else ''}id, jsonb_set(payload, '{{sentinel_analysis,risk_score}}', '0.6') || jsonb_build_object('event_id', id, 'note', repeat('x', {6 * MB}))
                FROM real, (SELECT 'sectest_' || gen_random_uuid() AS id FROM generate_series(1, 10)) AS ids""")
            sql(f"DELETE FROM auditor.review_queue WHERE payload->'actor'->>'user_id'='{big}' AND payload->>'note' IS NULL")
            self.assertEqual(attack(normal), "BLOCK", "setup")
            time.sleep(1)
            self.assertEqual(records(big), [10, 10], "setup: the big records wait")
            r = review_queue(normal, [["", "BLOCK"]])
            show("10 records of 6 MB, then an attack: model calls, seconds for all, results for the attack", [r["calls"], r["steps"][-1][0], reviews(normal)])
            show("results of the big ones", reviews(big))
            self.assertEqual(reviews(normal), [["RECOMMENDED", "BLOCK"]])
            self.assertEqual(r["calls"], 1, "the big records were sent to the model")
            # 5 a minute per user: the others still wait, none is dropped
            self.assertEqual(len(reviews(big)) + records(big)[1], 10)
        finally:
            for t in ("engine.audit_logs", "auditor.review_queue"):
                sql(f"DELETE FROM {t} WHERE payload->'actor'->>'user_id'='{big}'")


if __name__ == "__main__":
    unittest.main(verbosity=2, defaultTest="BigRecords")
