/** The words of the contract /v1 (docs/api/README.md), and the settings of an app (docs/api/settings.md). */

export type Decision = "allow" | "challenge" | "block";
export type Proof = "code" | "email" | "passkey";
export type Role = "customer" | "staff" | "admin";
export type WithoutAnswer = "ask_for_proof" | "hold" | "go_on";
export interface Action { strictness: "strict" | "normal" | "relaxed"; without_answer: WithoutAnswer; proofs: Proof[]; sentence?: boolean }
export interface Settings { actions: Record<string, Action> }

const ALLOWED = { strictness: ["strict", "normal", "relaxed"], without_answer: ["ask_for_proof", "hold", "go_on"], proofs: ["code", "email", "passkey"] };

/** The same file that the admin loads into Sentinel. A mistake in it is noticed when the app starts, not when Sentinel is away. */
export function checkSettings(settings: Settings): void {
  const actions = Object.entries(settings?.actions ?? {});
  if (!actions.length) throw new Error("Sentinel: the settings have no actions (docs/api/settings.md)");
  for (const [name, action] of actions) {
    for (const [field, allowed] of Object.entries(ALLOWED)) {
      const value: unknown = action?.[field as keyof Action];
      const values = field === "proofs" ? value : [value];
      if (!Array.isArray(values) || !values.length || !values.every((v) => allowed.includes(v))) {
        throw new Error(`Sentinel: the settings of the action "${name}" need ${field}: ${allowed.join(", ")}`);
      }
    }
    if (![undefined, true, false].includes(action.sentence)) throw new Error(`Sentinel: the settings of the action "${name}" need for sentence: true or false`);
  }
}

/** What Sentinel says about one action. */
export interface Said { decision: Decision; reasons: string[]; missing: string[]; proofs: Proof[]; sentence?: string | null; reference: string; counts_until: string; test: boolean }

/** Only a whole answer counts. Something else that also says "allow", such as a proxy's page, is none. */
export function isAnswer(body: unknown, test: boolean): body is Said {
  const said = body as Said | null;
  const texts = (value: unknown) => Array.isArray(value) && value.every((v) => typeof v === "string");
  return typeof said === "object" && said !== null && typeof said.decision === "string" && ["allow", "challenge", "block"].includes(said.decision)
    && texts(said.reasons) && texts(said.missing) && texts(said.proofs) && ["string", "undefined"].includes(typeof (said.sentence ?? undefined)) && typeof said.reference === "string"
    && typeof said.counts_until === "string" && !Number.isNaN(Date.parse(said.counts_until)) && said.test === test;
}
