"""Lifting a block (issue 54): who can do it without being an admin who is logged in, and what a lift gives a robot. Needs the code of issue 54.
It adds an analyst and a viewer with open logins to the copy, straight in its database, and takes them away again."""
import base64, concurrent.futures, hashlib, hmac, unittest, urllib.parse
from common import *
from common import _exec

DASH = address("dashboard", 3000, 3100)


def cookie_for(token):
    """The login's cookie as the dashboard signs it, with the copy's own secret."""
    secret = next(line.split("=", 1)[1] for line in pathlib.Path(STACK, ".env").read_text().splitlines() if line.startswith("DASHBOARD_AUTH_SECRET="))
    signed = base64.b64encode(hmac.new(secret.encode(), token.encode(), hashlib.sha256).digest()).decode()
    return {"better-auth.session_token": urllib.parse.quote(f"{token}.{signed}", safe="")}


def as_service(login, statement):
    """SQL with a service's own database login. Gives its answer, or the last line of the error."""
    out = subprocess.run(["docker", "exec", f"{PROJECT}-postgres-1", "psql", "-U", "postgres", "-d", "sentinel", "-qAt", "-c", f"SET ROLE {login}", "-c", statement],
                         capture_output=True, text=True, timeout=60)
    return out.stdout.strip() or out.stderr.strip().splitlines()[0]


class Lift(unittest.TestCase):
    def setUp(self):
        self.people = {}
        for name, role, lasts in (("admin", "admin", "1 hour"), ("viewer", "viewer", "1 hour"), ("ended", "admin", "-1 second")):
            token = uuid.uuid4().hex
            sql(f"WITH p AS (INSERT INTO dashboard.users (email, role) VALUES ('{new_id(name)}@example.com', '{role}') RETURNING id) "
                f"INSERT INTO dashboard.sessions (user_id, token, expires_at) SELECT id, '{token}', now() + interval '{lasts}' FROM p")
            self.people[name] = token
        self.user = new_id("owner")
        own_session(self.user)
        self.session = block(self.user)
        self.event = sql(f"SELECT event_id FROM engine.blocks WHERE session_id='{self.session}'")

    def tearDown(self):
        sql("DELETE FROM dashboard.users WHERE email LIKE 'sectest%'")

    def lift(self, person="admin", origin=DASH, cookies=None):
        cookies = cookies if cookies is not None else cookie_for(self.people[person])
        return requests.post(f"{DASH}/api/logs/{self.event}/lift", json={"reason": "an attack test"}, cookies=cookies, timeout=20,
                             headers={"Origin": origin} if origin else {}).status_code

    def is_blocked(self):
        return sql(f"SELECT lifted_at IS NULL FROM engine.blocks WHERE event_id='{self.event}'") == "t"

    def test_only_an_admin_who_is_logged_in_lifts(self):
        got = {"nobody": self.lift(cookies={}), "a viewer": self.lift("viewer"), "a made-up cookie": self.lift(cookies={"better-auth.session_token": "made.up"}),
               "an admin, from another page on this computer": self.lift(origin="http://127.0.0.1:9999"), "an admin, from no page": self.lift(origin=None),
               "the engine's address, with the app's key": post(f"/api/logs/{self.event}/lift", {"reason": "x"}).status_code,
               "an admin whose login has ended": self.lift("ended")}
        show("tries to lift", got)
        self.assertEqual(list(got.values()), [401, 403, 401, 403, 403, 404, 401])
        self.assertTrue(self.is_blocked())
        control = self.lift()
        show("control, the admin", control)
        self.assertEqual((control, self.is_blocked()), (200, False))

    def test_the_services_own_database_logins_can_not_lift(self):
        """Somebody who can run SQL as a service: our routes are not there."""
        mark = f"UPDATE engine.blocks SET lifted_at = now() WHERE event_id = '{self.event}'"
        call = f"SELECT dashboard.lift_block('x', '{self.event}', 'x')"
        got = {f"{who}, {how}": as_service(f"sentinel_{who}", statement) for who in ("engine", "auditor", "dashboard") for how, statement in (("the row", mark), ("the function", call))}
        show("SQL as each service", got)
        self.assertTrue(self.is_blocked())
        self.assertEqual(got.pop("dashboard, the function"), "no_login")
        self.assertTrue(all("permission denied" in answer for answer in got.values()))

    def test_the_known_limit_whoever_has_the_dashboards_database_login_makes_an_admin(self):
        """Not closed: D-086 says so. This shows that the limit is real."""
        # Since issue 59 it can't add a person or change a role any more, but it still writes the logins, so it can open one for an admin who exists
        person = as_service("sentinel_dashboard", f"INSERT INTO dashboard.users (email, role) VALUES ('{new_id('made')}@example.com', 'admin')")
        self.assertIn("permission denied", person)
        made = as_service("sentinel_dashboard", f"""INSERT INTO dashboard.sessions (user_id, token, expires_at)
            SELECT id, '{self.event}', now() + interval '1 hour' FROM dashboard.users WHERE role = 'admin' LIMIT 1 RETURNING 'made'""")
        got = as_service("sentinel_dashboard", f"SELECT dashboard.lift_block('{self.event}', '{self.event}', 'x')")
        show("an admin made with the dashboard's database login, then the lift", [made, got])
        self.assertEqual(got, "lifted")

    def test_a_robot_gets_one_new_start_and_no_more(self):
        self.assertEqual(self.lift(), 200)
        first = decision(evaluate(self.session, self.user))
        stream("mouse", self.session, self.user, robot_line(), batch=2)
        again = decision(evaluate(self.session, self.user))
        show("the session after the lift, then after a new robot's line", [first, again])
        self.assertEqual((first, again), ("ALLOW", "BLOCK"))
        old = stream("mouse", self.session, self.user, clicks(2, 12), batch=1).status_code
        show("a batch from before the lift, sent again", old)
        self.assertEqual(old, 400)

    def test_ten_lifts_at_once_are_one(self):
        with concurrent.futures.ThreadPoolExecutor(10) as pool:
            got = sorted(pool.map(lambda _: self.lift(), range(10)))
        show("ten lifts at once", got)
        self.assertEqual(got, [200] + [409] * 9)
        self.assertEqual(sql(f"SELECT count(*) FROM dashboard.lifts WHERE event_id='{self.event}'"), "1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
