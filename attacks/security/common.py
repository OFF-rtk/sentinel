"""Shared helpers. Local test stack only: the address is fixed to this computer on purpose."""
import hashlib, json, os, pathlib, random, re, subprocess, time, uuid
import requests

COMMIT = "026b149"
PROJECT = os.environ.get("SECTEST_PROJECT", "sentinel-sectest")
PORTS = int(os.environ.get("SECTEST_PORTS", "10000"))  # added to the normal stack's ports, as in setup.sh
if not re.fullmatch(r"sentinel-sectest(-[a-z0-9]+)?", PROJECT) or PORTS < 1000:
    raise SystemExit("Only a test copy may be attacked: SECTEST_PROJECT must start with sentinel-sectest, SECTEST_PORTS must be 1000 or more")
STACK = os.environ.get("SECTEST_STACK")
if STACK and f"name: {PROJECT}" not in pathlib.Path(STACK, "compose.yaml").read_text().splitlines():
    raise SystemExit(f"SECTEST_STACK is not the folder of {PROJECT}, stopping")


def address(service, inside, normal):
    """The service's address, but only if that port belongs to the copy: else a test talks to another program and may pass wrongly."""
    ours = f"127.0.0.1:{normal + PORTS}"
    got = subprocess.run(["docker", "port", f"{PROJECT}-{service}-1", str(inside)], capture_output=True, text=True, timeout=60).stdout.split()
    if ours not in got:
        raise SystemExit(f"{ours} doesn't belong to {PROJECT}-{service}-1. Is the copy running, and is SECTEST_PORTS the one from setup.sh?")
    return f"http://{ours}"


ENGINE = address("engine", 8000, 8100)


def _app_key():
    """The copy's app key, from its .env. None for a version before issue 21, which has none."""
    env = pathlib.Path(STACK, ".env") if STACK else None
    lines = env.read_text().splitlines() if env and env.exists() else []
    return next((line.split("=", 1)[1] for line in lines if line.startswith("SENTINEL_APP_KEY=")), None)


KEY = _app_key()


def post(path, body, key=KEY, timeout=60):
    """Asks the engine as the app does, with its key. key=None asks as a stranger."""
    return requests.post(ENGINE + path, json=body, timeout=timeout, headers={"Authorization": f"Bearer {key}"} if key else {})


def start_session(user, device="demo_laptop"):
    """The app starts a session for this user and device. A version before issue 21 can't, there the caller invents the ID."""
    for _ in range(10):
        r = post("/sessions", {"user_id": user, "device_id": device})
        if r.status_code != 429:  # since issue 44 an app starts 20 a second; this one waits, as an app has to
            break
        time.sleep(0.5)
    if r.status_code == 404:
        return new_id("s")
    if r.status_code != 201:
        raise SystemExit(f"No session (HTTP {r.status_code}). Is SECTEST_STACK set? The app key is in its .env.")
    return r.json()["session_id"]


def prove(session, user):
    """The app says that this user passed its second proof. A version before issue 23 can't be told: there an ALLOW was enough."""
    r = post(f"/sessions/{session}/proof", {"user_id": user})
    if r.status_code not in (204, 404):
        raise SystemExit(f"No proof (HTTP {r.status_code})")


def own_session(user, device="demo_laptop"):
    """A session of the real owner, who passed the second proof on this device."""
    s = start_session(user, device)
    prove(s, user)
    return s


def known_devices(user):
    """The devices the engine trusts for this user."""
    if sql("SELECT count(*) FROM information_schema.columns WHERE table_schema='engine' AND column_name='proven_devices'") == "0":
        return redis("SMEMBERS", f"PROFILE:{user}:devices").split()
    return sql(f"SELECT unnest(proven_devices) FROM engine.user_context WHERE user_id='{user}'").splitlines()


def decision(r):
    """The engine's decision, or how it refused to give one."""
    return r.json()["decision"] if r.ok else f"refused, HTTP {r.status_code}"


def _exec(service, *cmd):
    name = f"{PROJECT}-{service}-1"
    out = subprocess.run(["docker", "exec", name, *cmd], capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise RuntimeError(f"{service}: {out.stderr.strip()[:300]}")
    return out.stdout.strip()


def redis(*args):
    return _exec("redis", "redis-cli", "--raw", *map(str, args))


def sql(query):
    return _exec("postgres", "psql", "-U", "postgres", "-d", "sentinel", "-qAtc", query)


def _has_apps():
    """Since issue 44 every row and every name in Redis has its app. The copy's own is "first"."""
    global _apps
    if _apps is None:
        _apps = sql("SELECT to_regclass('engine.apps') IS NOT NULL") == "t"
    return _apps


_apps = None


def kept(kind, of):
    """The name in the copy's Redis of what is kept about a session."""
    return f"first:{kind}:{of}" if _has_apps() else f"{kind}:{of}"


def of_device(kind, user, device):
    """The names of what is kept about a user's device, in this version and before issue 44."""
    one = lambda text: hashlib.sha256(text.encode()).hexdigest()
    return [f"first:{kind}:{one(user)}:{one(device)}", f"{kind}:{one(json.dumps([user, device]))}"]


def new_id(kind):
    return f"sectest_{kind}_{uuid.uuid4().hex[:8]}"


def windows_learned(user):
    """How many typing windows the user's stored model has learned."""
    n = sql(f"SELECT feature_window_count FROM engine.user_behavior_models WHERE user_id='{user}' AND model_type='keyboard_hst'")
    return int(n) if n else 0


def _has_blocks():
    return sql("SELECT to_regclass('engine.blocks') IS NOT NULL") == "t"


def ban(user):
    """(reason, seconds left), or None. Since issue 22: of the newest block of one of the user's sessions, no longer of the user."""
    if _has_blocks():
        row = sql(f"SELECT reason, ceil(extract(epoch FROM ends_at - now())) FROM engine.blocks WHERE user_id='{user}' AND ends_at > now() ORDER BY id DESC LIMIT 1")
        return (row.split("|")[0], int(row.split("|")[1])) if row else None
    reason = redis("GET", f"blacklist:{user}")
    return (reason, int(redis("TTL", f"blacklist:{user}"))) if reason else None


def forget_blocks(user):
    """Clears what an earlier step of a test left behind, so that it can't decide the next step."""
    redis("DEL", f"blacklist:{user}", *(name for kind in ("STRICT", "STRIKES")  # its name before the review of PR 38
                                        for d in ("demo_laptop", "owners_device", "strangers_device", "other_device")
                                        for name in of_device(kind, user, d)))
    if _has_blocks():
        sql(f"DELETE FROM engine.blocks WHERE user_id='{user}'")


def typing(keys=300, seed=1, start=None):
    """Made-up typing with human-like variation."""
    rng = random.Random(seed)
    t = start or time.time() * 1000 - keys * 200
    events = []
    for _ in range(keys):
        k = rng.choice("abcdefghijklmnopqrstuvwxyz ")
        hold = max(40, rng.gauss(95, 18))
        events += [{"key": k, "event_type": "DOWN", "timestamp": t}, {"key": k, "event_type": "UP", "timestamp": t + hold}]
        t += hold + max(20, rng.gauss(110, 40))
    return events


def clicks(n=2, moves_before=0):
    t, x, y, events = time.time() * 1000 - 5000, 200, 200, []
    for i in range(n):
        for m in range(moves_before):
            x, y, t = x + 3 + m % 3, y + 2 + m % 2, t + 17 + m % 4
            events.append({"x": x, "y": y, "event_type": "MOVE", "timestamp": t})
        t += 400
        events.append({"x": x, "y": y, "event_type": "CLICK", "timestamp": t})
    return events


def robot_line():
    """A perfectly straight line, then a click: no hand can do that. The engine blocks it, before and after issue 22."""
    at = time.time() * 1000 - 5000
    events = [{"x": 100 + i * 10, "y": 100 + i * 10, "event_type": "MOVE", "timestamp": at + i * 10} for i in range(60)]
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": at + 1000}]


def block(user):
    """Gets one session of this user blocked, and returns its ID."""
    s = start_session(user)
    stream("mouse", s, user, robot_line())
    got = decision(evaluate(s, user))
    if got != "BLOCK" or not ban(user):
        raise AssertionError(f"setup: no block, but {got}")
    return s


def stream(kind, session, user, events, batch=1, key=KEY):
    return post(f"/stream/{kind}", {"session_id": session, "user_id": user, "batch_id": batch, "events": events}, key)


def evaluate(session, user, device="demo_laptop", agent="Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0", eval_id=None, action="withdraw", resource="demo_account", start=None, key=KEY, **ctx):
    body = {"session_id": session, "role": "seller", "mfa_status": "verified",
            "session_start_time": start or time.time() * 1000 - 60000, "client_fingerprint": {"device_id": device} if device else None, "eval_id": eval_id,
            "request_context": {"ip_address": "203.0.113.10", "user_agent": agent, "endpoint": "/withdraw", "method": "POST", "user_id": user, **ctx},
            "business_context": {"service": "payouts", "action_type": action, "resource_target": resource}}
    return post("/evaluate", body, key)


def reviews(user, engine=None):
    """The results of the reviews of this user's records, first one first: [outcome, recommendation] (issue 24).
    With engine="BLOCK": only of the records that the engine blocked."""
    only = f"AND engine_decision='{engine}'" if engine else ""
    rows = sql(f"SELECT outcome, coalesce(recommendation, '-') FROM auditor.reviews WHERE user_id='{user}' {only} ORDER BY id")
    return [row.split("|") for row in rows.splitlines()]


def show(label, value):
    print(f"    {label}: {json.dumps(value) if not isinstance(value, str) else value}")


def records(user):
    """[audit records, records waiting for the auditor] of this user."""
    where = f"WHERE payload->'actor'->>'user_id'='{user}'"
    return [int(sql(f"SELECT count(*) FROM {t} {where}")) for t in ("engine.audit_logs", "auditor.review_queue")]


def session(s):
    return json.loads(redis("GET", kept("SESSION", s)) or "{}")


def trained(seed=1, times=4):
    """A user with a known device and a typing model past 50 windows."""
    u = new_id("trained")
    for i in range(times):
        s = start_session(u) if i else own_session(u)
        stream("keyboard", s, u, typing(145, seed=seed * 1000 + i))
        evaluate(s, u)
    return u


def recording():
    """A real person's typing: your own file in SECTEST_RECORDING, or the one in the attacked version."""
    own = os.environ.get("SECTEST_RECORDING")
    return pathlib.Path(own) if own else pathlib.Path(os.environ["SECTEST_STACK"], "engine/tests/assets/human_keyboard_recording.csv")
