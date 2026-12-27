"""PRIV-30, the auditor's side: 10 records of 6 MB in its queue, with fixed answers. Empties the TEST stack's review queue."""
import unittest
from common import *
from test_priv29_31_32_a2_auditor import attack, review_queue

MB = 1024 * 1024


class BigRecords(unittest.TestCase):
    def test_big_records_do_not_stop_the_reviews(self):
        sql("DELETE FROM auditor.review_queue")
        big, normal = new_id("big"), new_id("u")
        try:
            for _ in range(10):
                body = {"session_id": new_id("none"), "role": "seller", "mfa_status": "verified", "session_start_time": time.time() * 1000,
                        "request_context": {"ip_address": "203.0.113.10", "user_agent": "t", "endpoint": "/w", "method": "POST", "user_id": big},
                        "business_context": {"service": "payouts", "action_type": "withdraw", "resource_target": "demo",
                                             "transaction_details": {"note": "x" * (6 * MB)}}}
                requests.post(f"{ENGINE}/evaluate", json=body, timeout=60)
            self.assertEqual(attack(normal), "BLOCK", "setup")
            time.sleep(1)
            self.assertEqual(records(big), [10, 10], "setup: the big records wait")
            r = review_queue(normal, [["", "BLOCK"]])
            show("10 records of 6 MB, then an attack: model calls, seconds for all, results for the attack", [r["calls"], r["steps"][-1][0], reviews(normal)])
            show("results of the big ones", reviews(big))
            self.assertEqual(reviews(normal), [["RECOMMENDED", "BLOCK"]])
            self.assertEqual(r["calls"], 2, "the big records were sent to the model")
            # 5 a minute per user: the others still wait, none is dropped
            self.assertEqual(len(reviews(big)) + records(big)[1], 10)
        finally:
            for t in ("engine.audit_logs", "auditor.review_queue"):
                sql(f"DELETE FROM {t} WHERE payload->'actor'->>'user_id'='{big}'")


if __name__ == "__main__":
    unittest.main(verbosity=2, defaultTest="BigRecords")
