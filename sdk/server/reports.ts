/** What the app did or learned, told to Sentinel when it can hear it. Kept in this process only: a restart loses what waits. */
import { randomUUID } from "node:crypto";
import { type Line, ONE_TRY } from "./line.js";

const AGAIN_AFTER = 5_000;
const MOST = 1_000;

export class Reports {
  private readonly waiting: object[] = [];
  private busy = false;
  private timer: NodeJS.Timeout | undefined;
  constructor(private readonly line: Line, private readonly problem: (text: string) => void) {}

  /** `now` false: Sentinel has just been away, so it isn't asked again at once. */
  add(report: object, now: boolean): void {
    this.waiting.push({ report: randomUUID(), ...report });
    if (this.waiting.length > MOST) {
      this.waiting.shift();
      this.problem(`more than ${MOST} reports wait, the oldest is dropped`);
    }
    if (now) void this.send(); else this.later();
  }

  async send(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    while (this.waiting.length) {
      const report = this.waiting[0]!;
      const result = await this.line.send("outcomes", report, performance.now() + ONE_TRY);
      if (result.kind === "none" || (result.kind === "refused" && result.word === "too_many")) { this.later(); break; }
      if (result.kind === "refused") this.problem(`a report was refused: ${result.word}`);
      if (this.waiting[0] === report) this.waiting.shift(); // else it was dropped meanwhile
    }
    this.busy = false;
  }

  private later(): void {
    if (this.timer) return;
    this.timer = setTimeout(() => { this.timer = undefined; void this.send(); }, AGAIN_AFTER);
    this.timer.unref(); // it doesn't keep the app running
  }
}
