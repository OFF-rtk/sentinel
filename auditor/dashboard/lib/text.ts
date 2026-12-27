/** Any value of a record as a short text. React can't draw an object, and records can contain anything (PRIV-33). */
export function text(value: unknown, instead = ""): string {
  if (value === null || value === undefined || value === "") return instead;
  const shown = typeof value === "string" ? value : JSON.stringify(value) ?? instead;
  return shown.length > 500 ? `${shown.slice(0, 500)}…` : shown;
}

/** The value when it is a number, or 0. */
export const number = (value: unknown) => typeof value === "number" && Number.isFinite(value) ? value : 0;
export const list = (value: unknown): unknown[] => Array.isArray(value) ? value : [];
