"""Records one scene on a separate, virtual desktop. Usage: SECTEST_STACK=<test clone> python3 -B record.py lockout|takeover <output.mp4>

Starts its own KWin, X server and Firefox in throwaway folders, and stops only those. Never touches the real desktop.
"""
import ctypes, http.server, json, math, os, pathlib, random, shutil, subprocess, sys, tempfile, threading, time

HERE = pathlib.Path(__file__).resolve().parent
SCENE, OUT = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
if "SECTEST_INNER" not in os.environ:  # own message bus, home and runtime folder
    base = tempfile.mkdtemp(prefix="rec-", dir=os.environ.get("REC_TMP"))
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "SECTEST_STACK", "SECTEST_PROJECT", "SECTEST_PORTS", "SECTEST_RECORDING", "DOCKER_HOST")}
    for name in ("HOME", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        env[name] = f"{base}/{name[-12:].lower()}"
        os.makedirs(env[name], mode=0o700)
    env.update(SECTEST_INNER=base, DOCKER_CONFIG=os.path.expanduser("~/.docker"))
    code = subprocess.run(["dbus-run-session", "--", sys.executable, "-B", __file__, SCENE, str(OUT)], env=env).returncode
    shutil.rmtree(base, ignore_errors=True)
    sys.exit(code)

sys.path.insert(0, str(HERE.parent))
BASE, W, H, BAR = os.environ["SECTEST_INNER"], 1280, 720, 92
children = []


def run(*cmd, **env):
    log = open(f"{BASE}/{os.path.basename(cmd[0])}.log", "w")
    children.append(subprocess.Popen(cmd, env={**os.environ, **env}, stdout=log, stderr=log, stdin=subprocess.PIPE))
    return children[-1]


def wait_for(what, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(0.2)
    raise SystemExit("timed out: " + " / ".join(p.read_text()[-300:] for p in pathlib.Path(BASE).glob("*.log")))


class Screen:
    """Real X input (XTEST): the browser can't tell it from a mouse and keyboard."""

    def __init__(self, name):
        self.x, self.t = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXtst.so.6")
        self.x.XOpenDisplay.restype = ctypes.c_void_p
        self.x.XDefaultRootWindow.restype = ctypes.c_ulong
        self.x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.d = ctypes.c_void_p(wait_for(lambda: self.x.XOpenDisplay(name.encode())))
        self.root = ctypes.c_ulong(self.x.XDefaultRootWindow(self.d))
        self.at, self.rng = (W // 2, H - 60), random.Random(4)
        self.jump(*self.at)

    def windows(self):
        """Big top-level windows: the browser's."""
        r, p, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
        self.x.XQueryTree(self.d, self.root, ctypes.byref(r), ctypes.byref(p), ctypes.byref(kids), ctypes.byref(n))
        found = []
        for i in range(n.value):
            q, n4 = ctypes.c_ulong(), [ctypes.c_int(), ctypes.c_int(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()]
            self.x.XGetGeometry(self.d, ctypes.c_ulong(kids[i]), ctypes.byref(q), *map(ctypes.byref, n4))
            if n4[2].value > 400 and n4[3].value > 300:
                found.append(kids[i])
        return found

    def place(self, win, x, y, w, h):
        self.x.XMoveResizeWindow(self.d, ctypes.c_ulong(win), x, y, w, h)
        self.x.XSync(self.d, 0)

    def focus(self, win):
        self.x.XSetInputFocus(self.d, ctypes.c_ulong(win), 2, ctypes.c_ulong(0))
        self.x.XSync(self.d, 0)

    def jump(self, x, y):
        self.t.XTestFakeMotionEvent(self.d, -1, int(x), int(y), ctypes.c_ulong(0))
        self.x.XSync(self.d, 0)
        self.at = (x, y)

    def move(self, x, y, seconds=0.9):
        """A curved, uneven movement, like a hand."""
        (x0, y0), steps, bend = self.at, int(seconds / 0.012), self.rng.uniform(25, 55)
        dx, dy = x - x0, y - y0
        length = math.hypot(dx, dy) or 1
        for i in range(1, steps + 1):
            p = i / steps
            e, b = p * p * (3 - 2 * p), math.sin(p * math.pi) * bend
            shake = 0 if i == steps else self.rng.uniform(-1.2, 1.2)
            self.jump(x0 + dx * e - dy / length * b + shake, y0 + dy * e + dx / length * b + shake)
            time.sleep(self.rng.uniform(0.009, 0.016))

    def click(self):
        for down in (1, 0):
            self.t.XTestFakeButtonEvent(self.d, 1, down, ctypes.c_ulong(0))
            self.x.XSync(self.d, 0)
            time.sleep(0.07)

    def type(self, text):
        for c in text:
            code = self.x.XKeysymToKeycode(self.d, 0x20 if c == " " else ord(c))
            for down, pause in ((1, self.rng.uniform(0.06, 0.1)), (0, self.rng.uniform(0.04, 0.09))):
                self.t.XTestFakeKeyEvent(self.d, code, down, ctypes.c_ulong(0))
                self.x.XSync(self.d, 0)
                time.sleep(pause)


config = {}
sides, answers, refused = {}, [], []  # session -> window; what the engine answered, as [window, action, answer]; batches it didn't take


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps(config).encode() if self.path == "/config" else (HERE / "page.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/json" if self.path == "/config" else "text/html")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """The app's backend, as small as it can be: it starts sessions and passes the page's requests on with the app key."""
        from common import post, start_session
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/start":
            session = start_session(config["user"], body["device"])
            sides[session] = body["side"]
            status, content = 200, json.dumps({"session_id": session}).encode()
        elif self.path in ("/evaluate", "/stream/keyboard", "/stream/mouse"):
            r = post(self.path, body)
            status, content = r.status_code, r.content
            if self.path == "/evaluate":
                answers.append([sides[body["session_id"]], body["business_context"]["action_type"], r.json()["decision"] if r.ok else r.status_code])
            elif not r.ok:
                refused.append(r.status_code)
        else:
            status, content = 404, b""
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *a):
        pass


def main():
    from common import PORTS, STACK, ban, known_devices, session, trained
    commit = subprocess.run(["git", "-C", STACK, "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    page = 8200 + PORTS
    if SCENE in ("takeover", "look"):
        from test_priv20_priv35_takeover import owner_account
        config.update(scene=2, user=owner_account(), ownerDevice="owners_device", otherDevice="strangers_device")
    else:
        config.update(scene=1, user=trained(9), ownerDevice="demo_laptop", otherDevice="other_device")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", page), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    run("kwin_wayland", "--virtual", "--width", str(W), "--height", str(H), "--socket", "rec-wl", "--no-lockscreen", "--no-global-shortcuts", "--no-kactivities")
    wait_for(lambda: os.path.exists(os.environ["XDG_RUNTIME_DIR"] + "/rec-wl"))
    display = ":77"
    if os.path.exists("/tmp/.X11-unix/X77"):
        raise SystemExit("display :77 is in use")
    run("Xwayland", display, "-geometry", f"{W}x{H}", "-nolisten", "tcp", WAYLAND_DISPLAY="rec-wl")
    screen = Screen(display)
    profile = pathlib.Path(BASE, "firefox")
    profile.mkdir()
    prefs = {"browser.aboutwelcome.enabled": False, "browser.startup.homepage_override.mstone": "ignore", "datareporting.policy.dataSubmissionEnabled": False,
             "browser.toolbars.bookmarks.visibility": "never", "browser.shell.checkDefaultBrowser": False, "toolkit.telemetry.reportingpolicy.firstRun": False,
             "app.update.enabled": False, "browser.tabs.firefox-view": False, "signon.rememberSignons": False, "browser.translations.enable": False,
             "network.captive-portal-service.enabled": False, "network.connectivity-service.enabled": False, "browser.sessionstore.resume_from_crash": False,
             "termsofuse.bypassNotification": True, "browser.preonboarding.enabled": False, "app.normandy.enabled": False}
    (profile / "user.js").write_text("".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in prefs.items()))
    fox = dict(DISPLAY=display, MOZ_ENABLE_WAYLAND="0", GDK_BACKEND="x11", WAYLAND_DISPLAY="")
    run("firefox", "--no-remote", "--profile", str(profile), f"http://127.0.0.1:{page}/owner", **fox)
    left = wait_for(screen.windows, 60)[0]
    screen.place(left, 0, 0, W // 2 - 4, H - BAR)
    time.sleep(3)
    subprocess.run(["firefox", "--profile", str(profile), "--new-window", f"http://127.0.0.1:{page}/other"], env={**os.environ, **fox}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    right = wait_for(lambda: [w for w in screen.windows() if w != left], 40)[0]
    screen.place(right, W // 2 + 4, 0, W // 2 - 4, H - BAR)
    time.sleep(4)

    raw = f"{BASE}/raw.mkv"
    grab = run("ffmpeg", "-y", "-f", "x11grab", "-framerate", "25", "-video_size", f"{W}x{H}", "-i", display, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", raw)
    wait_for(lambda: os.path.exists(raw) and os.path.getsize(raw) > 0)
    began, captions = time.time(), []

    def say(text):
        captions.append((time.time() - began, text))

    scene = json.loads((HERE / "positions.json").read_text())
    spot = lambda side, name: (scene[name][0] + (0 if side == "left" else W // 2 + 4), scene[name][1])

    def press(side, name, seconds=0.9):
        screen.focus(left if side == "left" else right)
        screen.move(*spot(side, name), seconds)
        screen.click()

    def snap(name):  # for finding positions
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size", f"{W}x{H}", "-i", display, "-frames:v", "1", str(OUT.with_name(name))])

    first = f"After the fixes, commit {commit}.\nThe owner withdraws money. The engine allows it."
    if SCENE == "look":
        snap("look.png")
    elif SCENE == "lockout":
        say(first)
        time.sleep(1.5)
        press("left", "pay", 1.4)
        time.sleep(4)
        say("Someone else, on another computer, uses the same account.\nTheir mouse jumps from button to button, like a bot.")
        time.sleep(3)
        screen.focus(right)
        for name in ("orders", "messages", "pay"):
            screen.jump(*spot("right", name))
            time.sleep(0.25)
            screen.click()
            time.sleep(0.9)
        time.sleep(1.5)
        say("The engine doesn't let them in. It asks for proof.")
        time.sleep(4)
        say("They try again, with a perfectly straight mouse movement.\nThis time the engine blocks them.")
        time.sleep(1)
        x, y = spot("right", "pay")
        screen.jump(x - 280, y + 280)
        time.sleep(1)
        for i in range(27, -1, -1):  # under 0.4 seconds: a longer stroke would be cut in pieces (P-084)
            screen.jump(x - 10 * i, y + 10 * i)
            time.sleep(0.01)
        screen.click()
        time.sleep(5)
        say("The owner tries again. Nothing about them has changed.")
        press("left", "note_area", 0.8)
        time.sleep(1.2)
        press("left", "pay", 1.2)
        time.sleep(2)
        say("The owner still gets in:\nthe block is on the stranger's session, not on the account.")
        time.sleep(7)
        expected = [["owner", "withdraw", "ALLOW"], ["other", "withdraw", "CHALLENGE"], ["other", "withdraw", "BLOCK"], ["owner", "withdraw", "ALLOW"]]
        print("the stranger's block:", ban(config["user"]))
        as_captioned = answers == expected and ban(config["user"]) is not None
    elif SCENE == "takeover":
        say(first)
        time.sleep(1.2)
        press("left", "pay2", 1.2)
        time.sleep(3)
        say("Someone else tries it on their own computer.\nUnknown device: the engine asks for proof.")
        press("right", "pay2_other", 1.4)
        time.sleep(3.6)
        say("They leave out the device ID, in a new session.\nBefore the fixes, this was the way in.")
        press("right", "hide", 0.8)  # first the box: a session keeps the device it starts with (issue 21)
        time.sleep(0.8)
        press("right", "new", 0.7)
        time.sleep(1.6)
        say("They open 15 pages. Not one is allowed,\nand the engine doesn't start to trust this session.")
        press("right", "browse", 0.8)
        time.sleep(5)
        say("Device ID back on, still their own unknown computer.\nThey type something, and ask again.")
        press("right", "hide", 0.7)
        press("right", "note", 0.6)
        screen.type("please send this to my new bank account as soon as you can")
        press("right", "pay2_other", 0.7)
        time.sleep(1.5)
        say("Refused: this session was started without a device.")
        time.sleep(4)
        say("So they leave it out again, and ask once more.")
        press("right", "hide", 0.9)
        time.sleep(0.8)
        press("right", "pay2_other", 0.8)
        time.sleep(1.5)
        say("Still asked for proof. The stranger didn't get in,\nand their computer doesn't count as the owner's.")
        time.sleep(7)
        expected = [["owner", "withdraw", "ALLOW"], ["other", "withdraw", "CHALLENGE"], *[["other", "view_page", "CHALLENGE"]] * 15,
                    ["other", "withdraw", 403], ["other", "withdraw", "CHALLENGE"]]
        known, trust = known_devices(config["user"]), [session(s).get("trust_score") for s, side in sides.items() if side == "other"]
        print("devices now known for the owner:", known, "| trust in the stranger's sessions:", trust)
        as_captioned = answers == expected and known == ["owners_device"] and trust == [0, 0]
    length = time.time() - began
    grab.communicate(b"q", timeout=20)
    if captions:
        print("the engine's answers:", answers, "| batches it didn't take:", refused)
    if captions and (not as_captioned or refused):
        snap("not-as-captioned.png")
        raise SystemExit("NOT SAVED: the engine's answer doesn't match the captions")
    if captions:
        # The recorder started earlier than our clock: cut that part off
        total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", raw], capture_output=True, text=True).stdout)
        filters = [f"drawbox=x=0:y={H - BAR}:w={W}:h={BAR}:color=0x111827:t=fill"]
        for i, (at, text) in enumerate(captions):
            end = captions[i + 1][0] if i + 1 < len(captions) else length + 5
            lines = text.split("\n")
            for j, line in enumerate(lines):
                f = pathlib.Path(BASE, f"caption{i}_{j}.txt")
                f.write_text(line)
                y = H - BAR + (28 if len(lines) == 1 else 9 + j * 38)
                filters.append(f"drawtext=fontfile=/usr/share/fonts/google-noto/NotoSans-Bold.ttf:textfile={f}:fontsize=28:fontcolor=white:x=(w-text_w)/2:y={y}:enable='between(t,{at:.2f},{end - 0.01:.2f})'")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0, total - length):.2f}", "-i", raw, "-vf", ",".join(filters), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", str(OUT)], check=True)
        print("recorded", OUT.name, round(length, 1), "seconds")


try:
    main()
finally:
    for p in reversed(children):
        p.terminate()
    for p in children:
        try:
            p.wait(8)
        except subprocess.TimeoutExpired:
            p.kill()
