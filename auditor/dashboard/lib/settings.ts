/** An app's settings, as the pages change them. What is allowed is said by the database only (`engine.settings_problem`), so a setting that comes later is shown and kept. */
export type Settings = { actions: Record<string, Record<string, unknown>> };

/** The one setting with a menu of its own; everything else is changed as text. The database refuses any other word. */
export const STRICTNESS = ["strict", "normal", "relaxed"];

/** What the page starts with for an app that has none. docs/api/settings.md explains it. */
export const EXAMPLE: Settings = { actions: { login: { strictness: "normal", without_answer: "ask_for_proof", proofs: ["code", "passkey"] } } };

export const asText = (settings: unknown) => JSON.stringify(settings, null, 2);

/** The settings in a text, or null while it is no JSON. */
export function fromText(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);

/** The actions that can be shown with a menu. A text that is only half right has fewer, or none. */
export function actionsIn(settings: unknown): [string, Record<string, unknown>][] {
  if (!isObject(settings) || !isObject(settings.actions)) return [];
  return Object.entries(settings.actions).filter((entry): entry is [string, Record<string, unknown>] => isObject(entry[1]));
}

/** The same settings with another strictness for one action. */
export function withStrictness(settings: unknown, action: string, strictness: string): Settings {
  const { actions } = settings as Settings;
  return { ...(settings as Settings), actions: { ...actions, [action]: { ...actions[action], strictness } } };
}
