"""PRIV-15, PRIV-16, PRIV-33, PRIV-34, on the test stack's dashboard. PRIV-33 opens the page in a real Firefox without a window."""
import pathlib, re, shutil, socket, tempfile, unittest
from datetime import datetime
from common import *

DASH = f"http://127.0.0.1:{3100 + PORTS}"
ANALYST = "analyst@example.com"  # invented, from the example data


def new_password():
    out = _run("docker", "exec", f"{PROJECT}-dashboard-1", "node", "scripts/set-password.mjs", ANALYST)
    return re.search(r": (\S+)\s*$", out).group(1)  # never printed


def _run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=60).stdout


def login(password, **extra):
    return requests.post(f"{DASH}/api/auth/sign-in/email", json={"email": ANALYST, "password": password, **extra}, headers={"Origin": DASH}, timeout=20)


class Firefox:
    """A Firefox without a window and with a new profile, driven through its own test port."""

    def __init__(self):
        self.dir = tempfile.mkdtemp()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        pathlib.Path(self.dir, "user.js").write_text(f'user_pref("marionette.port", {port});\nuser_pref("datareporting.policy.dataSubmissionEnabled", false);\n')
        self.p = subprocess.Popen(["firefox", "--headless", "--marionette", "--no-remote", "--profile", self.dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                self.s = socket.create_connection(("127.0.0.1", port), 90)
                break
            except OSError:
                time.sleep(0.3)
        self.n = 0
        self._read()
        self.do("WebDriver:NewSession", {})

    def _read(self):
        size = b""
        while (c := self.s.recv(1)) != b":":
            size += c
        data = b""
        while len(data) < int(size):
            data += self.s.recv(int(size) - len(data))
        return json.loads(data)

    def do(self, command, args):
        self.n += 1
        m = json.dumps([0, self.n, command, args])
        self.s.sendall(f"{len(m)}:{m}".encode())
        _, _, error, result = self._read()
        if error:
            raise RuntimeError(error["error"] + ": " + error["message"][:200])
        return result

    def text(self, url):
        self.do("WebDriver:Navigate", {"url": url})
        time.sleep(5)
        return self.do("WebDriver:ExecuteScript", {"script": "return document.body.innerText", "args": []})["value"]

    def close(self):
        self.p.terminate()
        self.p.wait(20)
        shutil.rmtree(self.dir, ignore_errors=True)


class Dashboard(unittest.TestCase):
    def setUp(self):
        time.sleep(11)  # the login limit counts per 10 seconds

    def hours(self, **extra):
        r = login(new_password(), **extra)
        self.assertEqual(r.status_code, 200, "setup: login")
        created, expires = sql("SELECT created_at, expires_at FROM dashboard.sessions ORDER BY created_at DESC LIMIT 1").split("|")
        parse = lambda t: datetime.fromisoformat(re.sub(r"\+00$", "+00:00", t))
        return round((parse(expires) - parse(created)).total_seconds() / 3600, 1)

    def test_priv34_control_login_lasts_12_hours(self):
        self.assertEqual(self.hours(), 12.0)

    def test_priv34_remember_me_false_is_not_longer(self):
        h = self.hours(rememberMe=False)
        show("login with rememberMe false lasts, hours", h)
        self.assertLessEqual(h, 12.0)

    def test_priv16_strangers_cannot_keep_analysts_out(self):
        password = new_password()
        wrong = [login("wrong password").status_code for _ in range(3)]
        right = login(password).status_code
        time.sleep(11)
        show("3 wrong logins by a stranger, the analyst's right one, the same after 11 seconds", [wrong, right, login(password).status_code])
        self.assertEqual(right, 200)

    def test_priv16_strangers_cannot_keep_a_known_browser_out(self):
        """Since issue 24: a browser that logged in before has a limit of its own. The test above, a new browser, still fails."""
        password = new_password()
        known = login(password).cookies  # the analyst's browser, an earlier day
        time.sleep(11)
        wrong = [login("wrong" + str(i)).status_code for i in range(3)]
        new = login(password).status_code
        right = requests.post(f"{DASH}/api/auth/sign-in/email", json={"email": ANALYST, "password": password},
                              headers={"Origin": DASH}, cookies=known, timeout=20).status_code
        show("3 wrong logins by a stranger, then the right one in a new browser, and in the analyst's own", [wrong, new, right])
        self.assertEqual(new, 429, "setup: the strangers' limit is used up")
        self.assertEqual(right, 200)
        time.sleep(11)

    def test_priv15_page_check_cannot_be_skipped(self):
        def look(path, **headers):
            r = requests.get(DASH + path, headers=headers, allow_redirects=False, timeout=20)
            text = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style|head)\b.*?</\1>", "", r.text, flags=re.S)).split())
            return "sent to login" if r.is_redirect else "access denied" if "ACCESS DENIED" in text.upper() else f"page shown: {text[:40]}"
        got = {"normal address": look("/investigate/x"), "ends in .png": look("/investigate/x.png"),
               "ends in .png, with header x-pathname": look("/investigate/x.png", **{"x-pathname": "/login"})}
        show("without a login", got)
        show("the data behind it", requests.get(DASH + "/api/logs/x.png", timeout=20).status_code)
        self.assertFalse([v for v in got.values() if v.startswith("page shown")])

    def test_priv33_a_strange_amount_does_not_break_the_case(self):
        cases = {}
        for name, amount in (("normal", 400), ("object", {"a": 1})):
            s, u = new_id("s"), new_id(name)
            stream("mouse", s, u, clicks(3, 0))
            body = {"session_id": s, "role": "seller", "mfa_status": "verified", "session_start_time": time.time() * 1000,
                    "request_context": {"ip_address": "203.0.113.10", "user_agent": "test", "endpoint": "/w", "method": "POST", "user_id": u},
                    "business_context": {"service": "payouts", "action_type": "withdraw", "resource_target": "demo_account",
                                         "transaction_details": {"amount": amount, "currency": "EUR"}}}
            self.assertEqual(requests.post(f"{ENGINE}/evaluate", json=body, timeout=20).json()["decision"], "BLOCK", "setup")
            time.sleep(1)
            cases[name] = u, sql(f"SELECT event_id FROM engine.audit_logs WHERE payload->'actor'->>'user_id'='{u}'")
        password, fox = new_password(), Firefox()
        try:
            fox.text(f"{DASH}/login")
            status = fox.do("WebDriver:ExecuteAsyncScript", {"script": "const d=arguments[arguments.length-1];fetch('/api/auth/sign-in/email',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:arguments[0],password:arguments[1]})}).then(r=>d(r.status))", "args": [ANALYST, password]})["value"]
            self.assertEqual(status, 200, "setup: login in Firefox")
            pages = {n: fox.text(f"{DASH}/investigate/{event}") for n, (_, event) in cases.items()}
        finally:
            fox.close()
        for n, t in pages.items():
            show(f"page with {n} amount shows", " ".join(t.split())[:150])
        self.assertIn(cases["normal"][0], pages["normal"], "control: the normal case opens")
        self.assertIn(cases["object"][0], pages["object"], "the case can't be opened")


if __name__ == "__main__":
    unittest.main(verbosity=2)
