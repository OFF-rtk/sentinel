// @vitest-environment jsdom
/** The overview says when allowed actions ended without a review (issue 74), and nothing when there are none. */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import Home from "@/app/(analyst)/page";

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/components/dashboard/HoloGlobe", () => ({ default: () => null }));

let root: Root, answer: () => Response;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  root = createRoot(document.body.appendChild(document.createElement("div")));
  vi.stubGlobal("fetch", async (url: string) => url === "/api/unreviewed" ? answer() : Response.json([]));
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
});

async function shown(given: () => Response) {
  answer = given;
  await act(async () => root.render(<Home />));
  await act(async () => { await new Promise((done) => setTimeout(done, 50)); });
  return document.body.textContent!;
}

test.each([
  [1, "1 allowed action of the last 7 days was never reviewed"],
  [1234, "1,234 allowed actions of the last 7 days were never reviewed"],
])("%i of them", async (count, words) => {
  expect(await shown(() => Response.json({ count }))).toContain(words);
});

test.each([
  ["none", () => Response.json({ count: 0 })],
  ["no access", () => Response.json({ error: "x" }, { status: 403 })],
  ["no answer", () => new Response(null, { status: 500 })],
])("%s: no line", async (_, given) => {
  expect(await shown(given)).not.toContain("never reviewed");
});
