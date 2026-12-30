"""PRIV-29, PRIV-31, PRIV-32 and A-2, with the AI's answers fixed by the test. Empties the TEST stack's review queue."""
import pathlib, unittest
from common import *
from test_p011_priv11_priv19_auditor import STACK, review

SCRIPT = pathlib.Path(__file__).with_name("auditor_queue_inside.py").read_text()


def review_queue(watch, answers, seconds=0):
    case = json.dumps({"watch": watch, "answers": answers, "seconds": seconds})
    out = subprocess.run(["docker", "compose", "-p", PROJECT, "run", "--rm", "--no-deps", "-T", "auditor", "python", "-", case],
                         cwd=STACK, input=SCRIPT, capture_output=True, text=True, timeout=400)
    if "RESULT" not in out.stdout:
        raise RuntimeError(out.stderr[-800:])
    return json.loads(out.stdout.split("RESULT")[1])


def attack(user):
    s = start_session(user)
    stream("mouse", s, user, robot_line())
    return evaluate(s, user).json()["decision"]


# Since issue 24 the auditor recommends and bans nobody. "Reviewed" means that the AI's answer is stored as a recommendation.
REVIEWED = ["RECOMMENDED", "BLOCK"]


class Queue(unittest.TestCase):
    def setUp(self):
        sql("DELETE FROM auditor.review_queue")

    def test_priv31_control_block_keeps_the_ban(self):
        u = new_id("u")
        block(u)
        review(u, "BLOCK", verdict="BLOCK")
        self.assertIsNotNone(ban(u))

    def test_priv31_other_words_do_not_lift_the_ban(self):
        got = {}
        for word in ("CHALLENGE", "block", ""):
            u = new_id("u")
            block(u)
            review(u, "BLOCK", verdict=word)
            got[word] = "ban kept" if ban(u) else "ban lifted"
        show("AI's word for an engine BLOCK", got)
        self.assertEqual(set(got.values()), {"ban kept"})

    def test_a2_control_attack_alone_is_reviewed(self):
        u = new_id("u")
        self.assertEqual(attack(u), "BLOCK", "setup")
        time.sleep(1)
        review_queue(u, [["", "BLOCK"]])
        self.assertEqual(reviews(u), [REVIEWED])

    def test_a2_five_harmless_records_do_not_hide_the_attack(self):
        u = trained(8)
        s = start_session(u)
        sql("DELETE FROM auditor.review_queue")
        stream("mouse", s, u, clicks(1, 12))
        harmless = [evaluate(s, u).json()["decision"] for _ in range(5)]
        self.assertEqual((harmless, attack(u)), (["ALLOW"] * 5, "BLOCK"), "setup")
        time.sleep(1)
        r = review_queue(u, [["", "BLOCK"]])
        show("5 harmless, then the attack: model calls, results of the reviews", [r["calls"], reviews(u)])
        self.assertEqual(reviews(u, "BLOCK"), [REVIEWED], "the attack was dropped without a review")

    def test_priv29_strangers_records_do_not_delay_an_attack(self):
        victim, flood = new_id("u"), 6
        for _ in range(flood):
            made_up = new_id("made_up_user")
            evaluate(start_session(made_up), made_up)
        self.assertEqual(attack(victim), "BLOCK", "setup")
        time.sleep(1)
        r = review_queue(victim, [["", "BLOCK"]], seconds=2)
        self.assertEqual(reviews(victim), [REVIEWED], "the attack had no real review")
        done = [x for x in r["steps"] if x[2]]
        turn = r["steps"].index(done[0])
        before = r["steps"][turn - 1] if turn else [0, 0]
        show(f"{flood} made-up records, then the attack; 2 s per model call",
             {"model calls": r["calls"], "calls before the attack's turn": before[1], "seconds before its turn": before[0], "attack done at": done[0][0] if done else None})
        self.assertEqual(before[1], 0, "every made-up record cost model calls before the attack had its turn")

    def test_priv29_a_blocked_session_cannot_fill_the_queue(self):
        """The part that needs a session of the app: get blocked, and ask on. Each try used to be a new BLOCK record for review."""
        flooder, victim = new_id("flooder"), new_id("u")
        s, codes = block(flooder), []
        for _ in range(3):
            codes += [evaluate(s, flooder).status_code for _ in range(10)]
            time.sleep(1)
        waiting = records(flooder)[1]
        self.assertEqual(attack(victim), "BLOCK", "setup")
        time.sleep(1)
        r = review_queue(victim, [["", "BLOCK"]])
        self.assertEqual(reviews(victim), [REVIEWED], "the attack had no real review")
        turn = next(i for i, x in enumerate(r["steps"]) if x[2])
        show("30 more tries in a blocked session: answered, refused", [codes.count(200), codes.count(429)])
        show("its records that wait for a review, reviews before the attack's turn", [waiting, turn])
        self.assertEqual((waiting, turn), (1, 1), "only the block itself is a case")

    def test_priv29_blocks_of_one_user_delay_a_review_and_lose_none(self):
        """What the limit of 5 reviews of blocks per user and minute costs: 6 blocked sessions, then the one that matters. An accepted price."""
        u = new_id("u")
        self.assertEqual([attack(u) for _ in range(6)], ["BLOCK"] * 6, "setup")
        s = block(u)
        start, first_look, took = time.time(), None, None
        while took is None and time.time() - start < 240:
            review_queue(u, [["", "BLOCK"]])
            done = int(sql(f"""SELECT count(*) FROM auditor.reviews r JOIN engine.audit_logs l USING (event_id)
                               WHERE l.payload->'actor'->>'session_id' = '{s}' AND r.outcome = 'RECOMMENDED'"""))
            if first_look is None:
                first_look = [len(reviews(u)), done, records(u)[1], evaluate(s, u).json().get("decision")]
            took = round(time.time() - start) if done else None
            time.sleep(0 if done else 5)
        show("first look: reviews of this user, of the real block, records that still wait, and the blocked session's answer", first_look)
        show("seconds until the real block was reviewed, reviews of this user then", [took, len(reviews(u))])
        self.assertEqual(first_look, [5, 0, 2, "BLOCK"], "5 now, and the block holds meanwhile")
        self.assertIsNotNone(took, "the review of the real block was lost")
        self.assertEqual(reviews(u), [REVIEWED] * 7, "nothing is lost")

    def until_reviewed(self, users, victim, most):
        """One blocked session for each name in `users`, then the one that matters. Gives the seconds and the reviews before its own."""
        self.assertEqual([attack(u) for u in users], ["BLOCK"] * len(users), "setup")
        s = block(victim)
        start, before = time.time(), None
        while before is None and time.time() - start < most:
            review_queue(victim, [["", "BLOCK"]])
            names = ", ".join(f"'{u}'" for u in {*users, victim})
            order = sql(f"""SELECT string_agg((l.payload->'actor'->>'session_id' = '{s}')::text, ' ' ORDER BY r.id)
                            FROM auditor.reviews r JOIN engine.audit_logs l USING (app, event_id) WHERE r.user_id IN ({names})""").split()
            before = order.index("true") if "true" in order else None
            time.sleep(5 if before is None else 0)
        took = round(time.time() - start)
        show(f"{len(users)} blocked sessions of {len(set(users))} user(s) before it: seconds until its review, reviews before it", [took, before])
        self.assertIsNotNone(before, "it wasn't reviewed in that time")
        self.assertLessEqual(before, 4 * len(users) + 4, "the bound in auditor/api/README.md, Whose turn it is (issue 76)")
        self.assertEqual(evaluate(s, victim).json().get("decision"), "BLOCK", "the block holds meanwhile")
        return before

    def test_priv29_thirty_blocked_sessions_of_the_same_user(self):
        """The thief's own blocks before the one that matters: 5 reviews of blocks a minute for each user, so some minutes (issue 74)."""
        u = new_id("u")
        self.until_reviewed([u] * 30, u, 600)

    def test_priv29_blocked_sessions_of_other_users_take_turns(self):
        """5 each of 4 others. Before issue 76 all 20 were reviewed first."""
        self.addCleanup(time.sleep, 61)  # 21 reviews use up the app's 20 of this minute (D-146), and the next test needs them
        others = [new_id("u") for _ in range(4)]
        self.assertLess(self.until_reviewed([u for u in others for _ in range(5)], new_id("u"), 120), 10)

    def test_priv32_retries_do_not_ban_again_after_a_pardon(self):
        u = new_id("u")
        s = block(u)
        retries = [r.json()["mode"] if r.ok else r.status_code for r in (evaluate(s, u, action="retry") for _ in range(2))]
        time.sleep(1)
        rows = json.loads(sql(f"SELECT json_agg(payload->'sentinel_analysis' ORDER BY id) FROM auditor.review_queue WHERE payload->'actor'->>'user_id'='{u}'"))
        show("the 2 tries while blocked", retries)
        show("records that wait for a review", len(rows))
        # The AI finds the block wrong, and would take a retry for a real attack. Neither may change the block.
        before = ban(u)
        review_queue(u, [['"action_type": "retry"', "BLOCK"], ["", "ALLOW"]])
        show("results of the reviews", reviews(u))
        show("block before and after them", [before, ban(u)])
        self.assertEqual(reviews(u), [["RECOMMENDED", "ALLOW"]], "a try while blocked became a case of its own")
        self.assertEqual(before[0], ban(u)[0], "a review changed the block")
        self.assertLessEqual(ban(u)[1], before[1], "a review made the block longer")


if __name__ == "__main__":
    unittest.main(verbosity=2, defaultTest="Queue")
