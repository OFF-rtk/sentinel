/**
 * Sentinel in the page: how somebody types and moves the mouse, never what (FR-013).
 * It sends to the app's own server, which passes it on (sdk/server, D-080). One file without imports, so a page can load it as it is.
 */

type Kind = "letter" | "digit" | "space" | "punctuation" | "delete" | "enter" | "other";
interface Press { press: number; kind?: Kind; down?: number; up?: number }
interface Point { kind: "move" | "click"; x: number; y: number; at: number }

export interface Collector {
  /** Sends what is still here. Wait for it before you send an action to your server. It takes half a second at most and never fails. */
  flush(): Promise<void>;
  stop(): void;
}

const ADDRESS = "/sentinel/behaviour";
const EVERY = 1_000;
const FLUSH_WAITS = 500;
const BETWEEN_MOVES = 1_000 / 60;
const UNEVEN = 2; // frames come a little early or late. Without this every second one would be dropped
const MOST_KEYS = 500; // in one batch. Sentinel takes 1,000
const MOST_POINTS = 1_000;
const KEPT_KEYS = 2_000; // while the server is away
const KEPT_POINTS = 4_000;
const KEEPALIVE_BYTES = 60_000; // what a browser still sends for a page that is gone

let running: Collector | undefined;

/** Starts to collect in this page. Called again it gives the same collector. */
export function start(): Collector {
  return (running ??= collect());
}

function collect(): Collector {
  let keys: Press[] = [], points: Point[] = [];
  let waiting: string | undefined; // the batch that is under way or has to be sent again, exactly as it was
  let sending: Promise<void> | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let nextMove = -Infinity, failures = 0;
  let presses = 1 + Math.floor(Math.random() * 2 ** 40); // a session can have several pages: each has numbers of its own
  const held = new Map<string, { press: number; kind: Kind | undefined }>();
  const secrets = new WeakSet<EventTarget>(); // stays a secret when the page shows the password
  const off = new AbortController();

  const time = (event: Event) => Math.round((performance.timeOrigin + event.timeStamp) * 1_000) / 1_000;

  function noteSecrets(): void {
    for (const field of document.querySelectorAll("input[type=password]")) secrets.add(field);
  }

  /** The kind only where we can see that the field is an ordinary one. Everything else counts as a secret. */
  function mayTellKind(event: Event): boolean {
    const field = event.composedPath()[0];
    if (!(field instanceof HTMLElement) || field.closest("[data-sentinel-secret]")) return false;
    if (field instanceof HTMLInputElement) {
      if (field.type === "password") secrets.add(field);
      return !secrets.has(field) && !/password|one-time-code|\bcc-/i.test(field.getAttribute("autocomplete") ?? ""); // .autocomplete is empty in Firefox for words it doesn't know
    }
    return field instanceof HTMLTextAreaElement || field instanceof HTMLButtonElement || field instanceof HTMLAnchorElement || field.isContentEditable || field === document.body;
  }

  function onKey(event: KeyboardEvent): void {
    if (!event.isTrusted || event.repeat) return; // made by a script, or by holding the key
    const name = event.code || "no code"; // stays in the page, only to find the press again when it ends
    if (event.type === "keydown") {
      const kind = mayTellKind(event) ? kindOf(event.key) : undefined;
      const press = presses++;
      held.set(name, { press, kind });
      add({ press, ...(kind && { kind }), down: time(event) });
    } else {
      const began = held.get(name);
      if (!began) return;
      held.delete(name);
      const same = keys.find((k) => k.press === began.press);
      if (same) same.up = time(event);
      else add({ press: began.press, ...(began.kind && { kind: began.kind }), up: time(event) });
    }
  }

  function add(press: Press): void {
    keys.push(press);
    if (keys.length > KEPT_KEYS) keys.shift();
    plan();
  }

  function onMouse(event: MouseEvent): void {
    if (!event.isTrusted) return;
    const at = time(event), click = event.type === "click";
    if (click && event.detail === 0) return; // Enter or Space on a button is a click too, at no place
    if (!click) {
      if (at < nextMove - UNEVEN) return;
      nextMove = (nextMove < at - BETWEEN_MOVES ? at : nextMove) + BETWEEN_MOVES;
    }
    points.push({ kind: click ? "click" : "move", x: Math.round(event.clientX), y: Math.round(event.clientY), at });
    if (points.length > KEPT_POINTS) points.shift();
    plan();
  }

  function plan(): void {
    timer ??= setTimeout(() => { timer = undefined; void send(); }, EVERY * Math.min(2 ** failures, 30));
  }

  /** One batch after the other. */
  function send(): Promise<void> {
    return (sending ??= sendOne().finally(() => {
      sending = undefined;
      if (waiting || keys.length || points.length) plan();
    }));
  }

  async function sendOne(): Promise<void> {
    waiting ??= take();
    if (!waiting) return;
    const status = await post(waiting);
    // Refused for good: it would be refused again
    if (status === 0 || status === 429 || status >= 500) failures++;
    else { waiting = undefined; failures = 0; }
  }

  function take(): string | undefined {
    if (!keys.length && !points.length) return undefined;
    noteSecrets();
    return JSON.stringify({ keys: keys.splice(0, MOST_KEYS), pointer: points.splice(0, MOST_POINTS) });
  }

  async function post(body: string): Promise<number> {
    try {
      const reply = await fetch(ADDRESS, { method: "POST", headers: { "content-type": "application/json" }, body, keepalive: body.length < KEEPALIVE_BYTES, credentials: "same-origin" });
      return reply.status;
    } catch { return 0; }
  }

  async function flush(): Promise<void> {
    const all = async () => {
      await sending;
      if (waiting || keys.length || points.length) await send();
    };
    await Promise.race([all(), new Promise<void>((done) => setTimeout(done, FLUSH_WAITS))]);
  }

  /** The page may be gone in a moment, so this doesn't wait for the batch before it. */
  function leave(): void {
    const body = take();
    if (body) void post(body);
  }

  const options = { capture: true, passive: true, signal: off.signal };
  noteSecrets();
  addEventListener("keydown", onKey, options);
  addEventListener("keyup", onKey, options);
  addEventListener("mousemove", onMouse, options);
  addEventListener("click", onMouse, options);
  addEventListener("focusin", noteSecrets, options);
  addEventListener("blur", (event) => { if (event.target === window) held.clear(); }, options); // the end of these presses never comes
  addEventListener("submit", leave, options);
  addEventListener("pagehide", leave, options);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") leave(); }, options);

  return {
    flush,
    stop() {
      off.abort();
      clearTimeout(timer);
      keys = [];
      points = [];
      waiting = undefined;
      running = undefined;
    },
  };
}

function kindOf(key: string): Kind {
  if (key === " ") return "space";
  if (key === "Enter") return "enter";
  if (key === "Backspace" || key === "Delete") return "delete";
  if ([...key].length !== 1) return "other";
  return /\p{L}/u.test(key) ? "letter" : /\p{N}/u.test(key) ? "digit" : "punctuation";
}
