/** The line to Sentinel: one request, one of three results. It never throws, and it never waits longer than it may. */

export type Result =
  | { kind: "ok"; body: unknown } // undefined: a 204
  | { kind: "refused"; word: string; where?: string; content: boolean } // Sentinel works and said no. `content`: because of what is in this request
  | { kind: "none"; word: string }; // away, too slow or broken

export const ONE_TRY = 500; // milliseconds for one request (D-103)
const isAway = (status: number) => status >= 502; // Sentinel's not_kept and keys_away, or a proxy that can't reach it (502 to 504, 520 to 524)
// Not among them: too_many. Anybody can use up the questions of a second, and then a stolen code would be enough (P-118)
const OF_THE_APP = /^(key_needed|no_such_address|unknown_action|proof_does_not_count|test_only|no_session|HTTP (401|404))$/;

const SLOW = 250; // milliseconds. On a laptop a question or a small batch takes about 20, the largest batch 80 (D-103)

export class Line {
  private ended: { at: number; took: number }[] = [];
  private readonly address: string;
  constructor(url: string, private readonly key: string) {
    this.address = new URL(url).href.replace(/\/+$/, "") + "/v1/";
  }

  /** Are single requests slow? Half of those that ended since then, or none ended at all. Else time went by because there were many. */
  isSlow(since: number): boolean {
    const took = this.ended.filter((e) => e.at >= since).map((e) => e.took).sort((a, b) => a - b);
    return !took.length || took[took.length >> 1]! >= SLOW;
  }

  async send(path: string, body: object, until: number): Promise<Result> {
    const from = performance.now();
    const result = await this.sendOnce(path, body, until);
    const at = performance.now();
    this.ended = this.ended.filter((e) => e.at > at - 1_000);
    this.ended.push({ at, took: at - from });
    return result;
  }

  /** `until`: when the whole step has to be over, on the clock of performance.now(). */
  private async sendOnce(path: string, body: object, until: number): Promise<Result> {
    const time = Math.min(ONE_TRY, until - performance.now());
    if (time <= 0) return { kind: "none", word: "no time left" };
    let text: string; // made first: values from a page can be such that this fails, and that is no outage
    try { text = JSON.stringify(body); } catch { return { kind: "refused", word: "it can't be written as JSON", content: true }; }
    try {
      const reply = await fetch(this.address + path, {
        method: "POST",
        headers: { authorization: `Bearer ${this.key}`, "content-type": "application/json" },
        body: text,
        redirect: "manual", // the key goes to Sentinel and nowhere else
        signal: AbortSignal.timeout(Math.ceil(time)),
      });
      const got = await reply.text();
      if (reply.status === 204) return { kind: "ok", body: undefined };
      const read = readable(got);
      if (reply.ok) return { kind: "ok", body: read };
      const { word, where } = (read as { error?: { word?: unknown; where?: unknown } } | null)?.error ?? {};
      const known = typeof word === "string" && /^[a-z_]{1,40}$/.test(word) ? word : `HTTP ${reply.status}`;
      if (isAway(reply.status)) return { kind: "none", word: known };
      const fields = Array.isArray(where) ? where.filter((f) => typeof f === "string" && /^[\w.?]{1,60}$/.test(f)).join(", ") : "";
      return { kind: "refused", word: known, content: reply.status >= 400 && !OF_THE_APP.test(known), ...(fields && { where: fields }) };
    } catch (error) {
      return { kind: "none", word: (error as Error)?.name === "TimeoutError" ? "too slow" : "not reachable" };
    }
  }
}

function readable(text: string): unknown {
  try { return JSON.parse(text); } catch { return null; }
}
