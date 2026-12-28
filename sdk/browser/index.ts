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
const ONE_TRY = 10_000; // your server needs a second at most. Without an end, one lost request would hold up all batches after it
const BETWEEN_MOVES = 1_000 / 60;
const UNEVEN = 2; // frames come a little early or late. Without this every second one would be dropped
const MOST_KEYS = 500; // in one batch. Sentinel takes 1,000
const MOST_POINTS = 1_000;
const MOST_BATCHES = 5; // that were sent and not taken yet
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
  const batches: { body: string; trip?: Promise<void> | undefined }[] = []; // under way, or to be sent again exactly as they were
  let sending: Promise<void> | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let nextMove = -Infinity, failures = 0;
  let presses = 1 + Math.floor(Math.random() * 2 ** 40); // a session can have several pages: each has numbers of its own
  const held = new Map<string, { press: number; kind: Kind | undefined }>();
  const secrets = new WeakSet<EventTarget>(); // stays a secret when the page shows the password
  const off = new AbortController();

  const time = (event: Event) => Math.round((performance.timeOrigin + event.timeStamp) * 1_000) / 1_000;

  /** Password fields as they are now, also inside of open components: one that is shown later stays a secret. */
  function noteSecrets(root: Document | ShadowRoot = document): void {
    for (const element of root.querySelectorAll("*")) {
      if (element instanceof HTMLInputElement && element.type === "password") secrets.add(element);
      if (element.shadowRoot) noteSecrets(element.shadowRoot);
    }
  }

  /** The whole way up, out of open components too. */
  const isMarked = (event: Event) => event.composedPath().some((node) => node instanceof Element && node.hasAttribute("data-sentinel-secret"));

  /** No kind from what is marked, looks like a secret, or can't be seen into. A code or card field that looks like any other has to be marked. */
  function mayTellKind(event: Event): boolean {
    const field = event.composedPath()[0];
    if (!(field instanceof HTMLElement) || isMarked(event)) return false;
    const dots = getComputedStyle(field).getPropertyValue("-webkit-text-security");
    if (dots && dots !== "none") secrets.add(field);
    if (secrets.has(field)) return false;
    if (field instanceof HTMLInputElement) {
      if (field.type === "password") secrets.add(field);
      return !secrets.has(field) && !/password|one-time-code|\bcc-/i.test(field.getAttribute("autocomplete") ?? ""); // .autocomplete is empty in Firefox for words it doesn't know
    }
    return field instanceof HTMLTextAreaElement || field instanceof HTMLButtonElement || field instanceof HTMLAnchorElement || field === document.body
      // Only the editable element itself: something inside of it that gets keys of its own can be a closed component
      || (field.isContentEditable && field.hasAttribute("contenteditable") && !field.localName.includes("-"));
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
    if (click) noteSecrets(); // this one may show a password
    if (isMarked(event)) return; // the place on a PIN pad is the digit. A move tells it as well as a click: each tap has one too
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
      if (batches.length || keys.length || points.length) plan();
    }));
  }

  async function sendOne(): Promise<void> {
    const batch = batches[0] ?? take();
    if (batch) await deliver(batch);
  }

  /** Sends it, or waits for it when it is under way. It stays in `batches` until it was taken. */
  function deliver(batch: (typeof batches)[number]): Promise<void> {
    return (batch.trip ??= post(batch.body).then((status) => {
      batch.trip = undefined;
      if (status === 0 || status === 429 || status >= 500) return void failures++;
      failures = 0;
      if (batches.includes(batch)) batches.splice(batches.indexOf(batch), 1); // taken, or refused for good: it would be refused again
    }));
  }

  function take(): (typeof batches)[number] | undefined {
    if ((!keys.length && !points.length) || batches.length >= MOST_BATCHES) return undefined;
    noteSecrets();
    // A number for this batch: when only the answer gets lost, your server knows it when it comes again. It says nothing about anybody
    const number = Array.from({ length: 2 }, () => Math.random().toString(36).slice(2, 12).padEnd(10, "0")).join("");
    const batch = { body: JSON.stringify({ batch: number, keys: keys.splice(0, MOST_KEYS), pointer: points.splice(0, MOST_POINTS) }) };
    batches.push(batch);
    return batch;
  }

  async function post(body: string): Promise<number> {
    try {
      const reply = await fetch(ADDRESS, { method: "POST", headers: { "content-type": "application/json" }, body, keepalive: body.length < KEEPALIVE_BYTES, credentials: "same-origin", signal: AbortSignal.timeout(ONE_TRY) });
      return reply.status;
    } catch { return 0; }
  }

  async function flush(): Promise<void> {
    const all = async () => {
      await sending;
      for (const batch of [...batches]) await deliver(batch); // one after the other: the first answer brings a new visitor's cookies
      // As many as there are now. Not "until nothing is left": while the mouse moves there is always something
      for (let more = Math.ceil(Math.max(keys.length / MOST_KEYS, points.length / MOST_POINTS)); more > 0 && !batches.length; more--) await send();
    };
    await Promise.race([all(), new Promise<void>((done) => setTimeout(done, FLUSH_WAITS))]);
  }

  /** The page may be gone in a moment, so this doesn't wait for the batch before it. When the page stays after all, it is sent until it is taken. */
  function leave(): void {
    const batch = take();
    if (batch) void deliver(batch).then(() => { if (batches.length) plan(); });
  }

  const options = { capture: true, passive: true, signal: off.signal };
  noteSecrets();
  addEventListener("keydown", onKey, options);
  addEventListener("keyup", onKey, options);
  addEventListener("mousemove", onMouse, options);
  addEventListener("click", onMouse, options);
  addEventListener("focusin", () => noteSecrets(), options);
  addEventListener("blur", (event) => { if (event.target === window) held.clear(); }, options); // the end of these presses never comes
  // After the page's own code: a form that it handles itself doesn't leave the page, and there flush() is what counts
  addEventListener("submit", (event) => { if (!event.defaultPrevented) leave(); }, { passive: true, signal: off.signal });
  addEventListener("pagehide", leave, options);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") leave(); }, options);

  return {
    flush,
    stop() {
      off.abort();
      clearTimeout(timer);
      keys = [];
      points = [];
      batches.length = 0;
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
