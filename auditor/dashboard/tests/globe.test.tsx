// @vitest-environment jsdom
/** The globe is decoration: a browser that can't show it still gets the feed. jsdom has no WebGPU and no WebGL. */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import Home from "@/app/(analyst)/page";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: () => {}, refresh: () => {} }) }));

const record = {
  id: "1", event_id: "evt_1", created_at: "2026-12-27T10:00:00Z",
  payload: {
    event_id: "evt_1", actor: { user_id: "maker", role: "seller" }, action_context: { service: "payouts", action_type: "withdraw" },
    network_context: { ip_address: "203.0.113.5" }, sentinel_analysis: { decision: "BLOCK", risk_score: 1, anomaly_vectors: [] },
  },
};

let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", async () => Response.json([record]));
  root = createRoot(document.body.appendChild(document.createElement("div")));
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

test("the globe's code loads in a browser without WebGPU", async () => {
  expect("GPUShaderStage" in globalThis).toBe(false);
  await import("@/components/dashboard/HoloGlobe");
}, 30_000);

test("when the globe can't draw, a message takes its place and the rest stays", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {}); // React reports the error it caught
  await act(async () => root.render(<Home />));
  await vi.waitFor(async () => {
    await act(async () => {});
    expect(document.body.textContent).toContain("The globe can't be shown in this browser");
  }, 20_000);
  expect(document.body.textContent).toContain("maker");
  expect(document.body.textContent).toContain("SIGN OUT");
  expect(document.querySelector("a[href='/investigate/evt_1']")).not.toBeNull();
}, 30_000);
