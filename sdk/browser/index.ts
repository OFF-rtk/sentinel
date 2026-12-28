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
const SENTENCE_ADDRESS = "/sentinel/sentence";
const EVERY = 1_000;
const FLUSH_WAITS = 500;
const KEY_ENDS = 2_000; // the end of a key can get lost, for instance to another window
const ONE_TRY = 10_000; // your server needs a second at most. Without an end, one lost request would hold up all batches after it
const BETWEEN_MOVES = 1_000 / 60;
const UNEVEN = 2; // frames come a little early or late. Without this every second one would be dropped
const MOST_KEYS = 500; // in one batch. Sentinel takes 1,000
const MOST_POINTS = 1_000;
const MOST_BATCHES = 5; // that were sent and not taken yet
const KEPT_KEYS = 2_000; // while the server is away
const KEPT_POINTS = 4_000;
const KEEPALIVE_BYTES = 60_000; // what a browser still sends for a page that is gone

const time = (event: Event): number => Math.round((performance.timeOrigin + event.timeStamp) * 1_000) / 1_000;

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
    // Typing Sentinel's sentence teaches it nothing. But a key that went down before the box came still ends here
    if (event.type === "keydown" && (event.composedPath()[0] as Element).closest?.("[data-sentinel-sentence]")) return;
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

/**
 * Shows a box in `place` where they type Sentinel's sentence, the `sentence` of your server's answer. true: it was right, so send the action again.
 * false: they can't type it, or no try is left. Then ask for your own proof. A character leaves the page only where it is the sentence's own (D-042).
 */
export function typeSentence(place: HTMLElement, sentence: string): Promise<boolean> {
  const make = <T extends keyof HTMLElementTagNameMap>(tag: T, text: string, more: Record<string, string> = {}) => {
    const element = document.createElement(tag);
    element.textContent = text;
    for (const [name, value] of Object.entries(more)) element.setAttribute(name, value);
    return element;
  };
  const box = make("div", "", { "data-sentinel-sentence": "", lang: "en" }); // the sentences are English too, whatever the page is in
  const label = make("label", "Type this sentence: ");
  const field = make("input", "", { type: "text", autocomplete: "off", autocapitalize: "none", autocorrect: "off", spellcheck: "false" });
  const send = make("button", "Done", { type: "button" }), other = make("button", "I can't type this", { type: "button" });
  const status = make("p", "", { role: "status" });
  label.append(make("strong", sentence), document.createElement("br"), field);
  box.append(label, " ", send, " ", other, status);
  const before = focused();
  place.replaceChildren(box);
  if (!before || before.matches(PRESSED)) field.focus(); // your server's answer took a while: they may be typing into another field by now

  // Whether a key is down. When the box goes with Enter still down, its repeats would press whatever gets the keyboard next
  let down = false, keyIsUp: (() => void) | undefined;
  const listening = new AbortController(), options = { capture: true, passive: true, signal: listening.signal };
  const up = () => { down = false; keyIsUp?.(); };
  addEventListener("keydown", (event) => { if (event.isTrusted) { if (!event.repeat) up(); down = true; } }, options); // a script's key may never end
  addEventListener("keyup", (event) => { if (event.isTrusted) up(); }, options);
  addEventListener("blur", (event) => { if (event.target === window) up(); }, options); // the end of this press never comes

  let value: string[] = []; // what is in the field now, each character with when it was typed
  let typed: { at: number; one: boolean }[] = []; // one: it came alone, as a key gives it

  const refuse = (event: Event) => { event.preventDefault(); status.textContent = "Please type it. Pasting doesn't count."; };
  field.addEventListener("paste", refuse);
  field.addEventListener("drop", refuse);

  field.addEventListener("input", (event) => {
    const now = [...field.value];
    let start = 0, end = 0;
    while (start < Math.min(now.length, value.length) && now[start] === value[start]) start++;
    while (end < Math.min(now.length, value.length) - start && now.at(-1 - end) === value.at(-1 - end)) end++;
    const added = now.length - start - end;
    const one = event.isTrusted && added === 1;
    typed.splice(start, value.length - start - end, ...Array.from({ length: added }, () => ({ at: time(event), one })));
    value = now;
  });

  return new Promise((resolve) => {
    let busy = false; // the button stays on: a focused one that is switched off loses the keyboard
    let over = false;
    const finish = async (passed: boolean) => {
      if (over) return;
      over = true;
      const inside = box.contains(document.activeElement);
      box.remove();
      if (down) await new Promise<void>((done) => { keyIsUp = () => setTimeout(done); setTimeout(done, KEY_ENDS); }); // after the page has seen the end of the key
      listening.abort();
      if (inside && !down && !focused()) before?.focus(); // not when they went on to something else meanwhile, or the key would press it
      resolve(passed);
    };
    const check = async () => {
      if (busy) return;
      busy = true;
      const right = [...sentence], now = [...field.value];
      const body = JSON.stringify({ typed: now.slice(0, 200).map((c, i) => ({ character: typed[i]?.one && c === right[i] ? c : null, at: typed[i]?.at ?? 0 })) });
      let answer: { passed?: unknown; tries_left?: unknown } | undefined;
      try {
        const reply = await fetch(SENTENCE_ADDRESS, { method: "POST", headers: { "content-type": "application/json" }, body, credentials: "same-origin", signal: AbortSignal.timeout(ONE_TRY) });
        if (reply.ok) answer = await reply.json();
      } catch { /* said below */ }
      busy = false;
      if (answer?.passed === true) return finish(true);
      if (answer?.tries_left === 0) return finish(false);
      if (!focused() || focused() === send) field.focus(); // only from "Done" or from nowhere: else what they type somewhere else would land here, in plain sight
      status.textContent = answer ? "That is not the whole sentence yet. Please compare it, and type it key by key." : "That didn't work. Please try again.";
    };
    send.addEventListener("click", () => void check());
    other.addEventListener("click", () => finish(false));
    field.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.isComposing) return;
      event.preventDefault(); // else it sends the app's form
      if (!event.repeat) void check(); // the Enter that brought the box may still be down
    });
  });
}

const PRESSED = "button, [role=button], a, summary, input:is([type=submit], [type=button], [type=reset], [type=image], [type=checkbox], [type=radio])"; // nobody types into these

/** What has the keyboard, or nothing. For a component or a frame it is the whole component or frame. */
const focused = (): HTMLElement | undefined =>
  document.activeElement instanceof HTMLElement && document.activeElement !== document.body ? document.activeElement : undefined;

function kindOf(key: string): Kind {
  if (key === " ") return "space";
  if (key === "Enter") return "enter";
  if (key === "Backspace" || key === "Delete") return "delete";
  if ([...key].length !== 1) return "other";
  return /\p{L}/u.test(key) ? "letter" : /\p{N}/u.test(key) ? "digit" : "punctuation";
}
