/** The line to Sentinel: one request, one of three results. It never throws, and it never waits longer than it may. */

export type Result =
  | { kind: "ok"; body: unknown } // undefined: a 204
  | { kind: "refused"; word: string; where?: string } // Sentinel works and said no
  | { kind: "none"; word: string }; // away, too slow or broken

export const ONE_TRY = 500; // milliseconds for one request (D-103)

export class Line {
  private readonly address: string;
  constructor(url: string, private readonly key: string) {
    this.address = new URL(url).href.replace(/\/+$/, "") + "/v1/";
  }

  /** `until`: when the whole step has to be over, on the clock of performance.now(). */
  async send(path: string, body: object, until: number): Promise<Result> {
    const time = Math.min(ONE_TRY, until - performance.now());
    if (time <= 0) return { kind: "none", word: "no time left" };
    try {
      const reply = await fetch(this.address + path, {
        method: "POST",
        headers: { authorization: `Bearer ${this.key}`, "content-type": "application/json" },
        body: JSON.stringify(body),
        redirect: "manual", // the key goes to Sentinel and nowhere else
        signal: AbortSignal.timeout(Math.ceil(time)),
      });
      const text = await reply.text();
      if (reply.status === 204) return { kind: "ok", body: undefined };
      const read = readable(text);
      if (reply.ok) return { kind: "ok", body: read };
      const { word, where } = (read as { error?: { word?: unknown; where?: unknown } } | null)?.error ?? {};
      const known = typeof word === "string" && /^[a-z_]{1,40}$/.test(word) ? word : `HTTP ${reply.status}`;
      if (reply.status >= 500) return { kind: "none", word: known };
      const fields = Array.isArray(where) ? where.filter((f) => typeof f === "string" && /^[\w.?]{1,60}$/.test(f)).join(", ") : "";
      return { kind: "refused", word: known, ...(fields && { where: fields }) };
    } catch (error) {
      return { kind: "none", word: (error as Error)?.name === "TimeoutError" ? "too slow" : "not reachable" };
    }
  }
}

function readable(text: string): unknown {
  try { return JSON.parse(text); } catch { return null; }
}
