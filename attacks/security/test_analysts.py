"""An app's own analysts (issue 59): what an analyst of one app gets of another app, by address, by request and with SQL as the dashboard. Needs the code of issue 59.
It adds two apps' records and three people with open logins to the copy, straight in its database, and takes the people away again."""
import unittest
from common import *
from test_lift import DASH, as_service, cookie_for


class Analysts(unittest.TestCase):
    def setUp(self):
        self.mark = uuid.uuid4().hex[:8]
        self.mine, self.theirs = f"mine-{self.mark}", f"theirs-{self.mark}"
        self.tokens = {}
        for app in (self.mine, self.theirs):
            sql(f"INSERT INTO engine.apps (app) VALUES ('{app}')")
            sql(f"INSERT INTO engine.audit_logs (app, event_id, payload) VALUES ('{app}', 'evt_{app}', '{{\"actor\": {{\"user_id\": \"user-of-{app}\"}}}}')")
            sql(f"INSERT INTO engine.blocks (app, event_id, session_id, user_id, reason, created_at, ends_at) VALUES ('{app}', 'evt_{app}', 'ses_{app}', 'x', 'strikes', now(), now() + interval '1 hour')")
            sql(f"INSERT INTO auditor.reviews (app, event_id, user_id, outcome) VALUES ('{app}', 'evt_{app}', 'x', 'WAITS_FOR_PERSON')")
        for name, role, app in (("analyst", "analyst", self.mine), ("nobody", "analyst", None), ("admin", "admin", None)):
            token = self.tokens[name] = uuid.uuid4().hex
            sql(f"INSERT INTO dashboard.users (email, role) VALUES ('{name}-{self.mark}@example.com', '{role}')")
            person = f"(SELECT id FROM dashboard.users WHERE email = '{name}-{self.mark}@example.com')"
            sql(f"INSERT INTO dashboard.sessions (user_id, token, expires_at) VALUES ({person}, '{token}', now() + interval '1 hour')")
            if app:
                sql(f"INSERT INTO dashboard.app_analysts (user_id, app) VALUES ({person}, '{app}')")

    def tearDown(self):
        sql(f"DELETE FROM dashboard.users WHERE email LIKE '%-{self.mark}@example.com'")

    def get(self, path, who="analyst"):
        return requests.get(DASH + path, cookies=cookie_for(self.tokens[who]), timeout=20, allow_redirects=False)

    def send(self, path, body, who="analyst"):
        return requests.post(DASH + path, json=body, cookies=cookie_for(self.tokens[who]), headers={"Origin": DASH}, timeout=20)

    def test_nothing_of_another_app_is_in_any_answer(self):
        texts = {path: self.get(path).text for path in ("/api/logs", "/api/logs?waiting=1", f"/api/logs/evt_{self.mine}", f"/api/logs/evt_{self.theirs}")}
        show("an analyst's answers that name the other app", [path for path, text in texts.items() if self.theirs in text])
        self.assertFalse([path for path, text in texts.items() if self.theirs in text])
        self.assertIn(self.mine, texts["/api/logs"], "control: the own app's record is there")
        self.assertEqual(json.loads(texts["/api/logs?waiting=1"])[0]["total"], 1)
        self.assertIn(self.theirs, self.get("/api/logs", "admin").text, "control: the admin sees it")

    def test_another_apps_case_can_not_be_judged_or_lifted(self):
        got = [self.send(f"/api/logs/evt_{app}/{what}", {"reason": "x", "verdict": "ALLOW"}).status_code for app in (self.theirs, self.mine) for what in ("verdict", "lift")]
        show("verdict and lift: the other app's case, then the own", got)
        self.assertEqual(got, [404, 404, 200, 200])

    def test_admin_screens_and_changes(self):
        person = sql(f"SELECT id FROM dashboard.users WHERE email = 'analyst-{self.mark}@example.com'")
        got = {"read apps": self.get("/api/apps"), "read people": self.get("/api/people"), "an app of the own": self.get(f"/api/apps/{self.mine}"),
               "take an app": self.send(f"/api/people/{person}/apps", {"app": self.theirs, "may": True}), "invite": self.send("/api/people", {"email": "x@example.com", "apps": []}),
               "a key": self.send(f"/api/apps/{self.mine}/keys", {})}
        show("an analyst at the admin's addresses", {k: v.status_code for k, v in got.items()})
        self.assertEqual({v.status_code for v in got.values()}, {403})
        for path in ("/apps", "/people", f"/apps/{self.theirs}"):
            self.assertIn("DENIED", self.get(path).text)
        self.assertEqual(self.get("/api/logs", "nobody").status_code, 403)

    def test_taking_away_works_at_the_next_request(self):
        before = self.get(f"/api/logs/evt_{self.mine}").status_code
        sql(f"DELETE FROM dashboard.app_analysts WHERE app = '{self.mine}'")
        app_gone = self.get(f"/api/logs/evt_{self.mine}").status_code
        sql(f"DELETE FROM dashboard.users WHERE email = 'analyst-{self.mark}@example.com'")
        show("a case: before, without the app, without the person", [before, app_gone, self.get(f"/api/logs/evt_{self.mine}").status_code])
        self.assertEqual([before, app_gone, self.get(f"/api/logs/evt_{self.mine}").status_code], [200, 403, 401])

    def test_sql_as_the_dashboard_sees_only_what_the_named_login_may(self):
        """Our routes are not there, so this is Postgres alone."""
        def seen(login):
            named = f"SELECT set_config('sentinel.login', '{login}', false); " if login else ""
            return as_service("sentinel_dashboard", f"{named}SELECT coalesce(string_agg(DISTINCT app, ',' ORDER BY app), 'nothing') FROM engine.audit_logs WHERE app LIKE '%-{self.mark}'").splitlines()[-1]
        got = {"no login": seen(None), "a made-up login": seen("made-up"), "the analyst": seen(self.tokens["analyst"]), "the admin": seen(self.tokens["admin"])}
        show("records that SQL as the dashboard gets", got)
        self.assertEqual(list(got.values()), ["nothing", "nothing", self.mine, f"{self.mine},{self.theirs}"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
