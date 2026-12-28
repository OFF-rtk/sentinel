import { lexer, type Token, type Tokens } from "marked";
import copies from "./docs.json";

/** The pages of "How to connect": /connect, and /connect/<doc>. Each shows one file of docs/, from the copy that scripts/copy-docs.mjs makes. */
export const DOCS = {
  quickstart: { file: "docs/quickstart.md", address: "/connect", name: "Quickstart" },
  contract: { file: "docs/api/README.md", address: "/connect/contract", name: "The contract" },
  settings: { file: "docs/api/settings.md", address: "/connect/settings", name: "Settings" },
  errors: { file: "docs/api/errors.md", address: "/connect/errors", name: "Errors" },
} as const;
export type DocName = keyof typeof DOCS;

export const isDoc = (name: string): name is Exclude<DocName, "quickstart"> => Object.hasOwn(DOCS, name) && name !== "quickstart";

const parsed = new Map<DocName, Token[]>();
export function tokensOf(doc: DocName): Token[] {
  if (!parsed.has(doc)) parsed.set(doc, lexer(copies[DOCS[doc].file].join("\n")));
  return parsed.get(doc)!;
}

export const headingsOf = (doc: DocName) => tokensOf(doc).filter((token): token is Tokens.Heading => token.type === "heading");

/** The name of a heading's place, as GitHub makes it, so that the links in the docs work on both. */
export const placeOf = (heading: string) => heading.toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, "").replaceAll(" ", "-");

const REPO = "https://github.com/OFF-rtk/sentinel/blob/main/";
/** Where a link in a doc leads: to our own page for it, else to the file on GitHub. */
export function addressOf(doc: DocName, href: string): string {
  const url = new URL(href, REPO + DOCS[doc].file);
  const ours = Object.values(DOCS).find(({ file }) => url.origin + url.pathname === REPO + file);
  return ours ? ours.address + url.hash : url.href;
}

/** Of all tables in a doc whose first column has a word in `code`: that word, and the last cell of its row. */
function lastCells(doc: DocName, header: string): Record<string, Token[]> {
  const table = tokensOf(doc).find((token): token is Tokens.Table => token.type === "table" && (token as Tokens.Table).header.at(-1)!.text === header);
  return Object.fromEntries((table?.rows ?? []).flatMap((row) => {
    const word = row[0].tokens.find((token): token is Tokens.Codespan => token.type === "codespan")?.text;
    return word ? [[word, row.at(-1)!.tokens]] : [];
  }));
}
/** What an app does after each answer, and after each error: the words of the contract. */
export const afterAnswer = () => lastCells("contract", "Do this");
export const afterError = () => lastCells("errors", "What to do");

/** The contract's own example of a question with a test key. */
export function testQuestion(): Record<string, unknown> {
  const example = tokensOf("contract").find((token) => token.type === "code" && token.lang === "json request POST /v1/decisions" && token.text.includes('"test_answer"'));
  return JSON.parse((example as Tokens.Code).text);
}
