// @vitest-environment jsdom
/** The admin sees the cases of all apps, and which app each one is from (issue 44, D-083). */
import { act } from "react";
import { createRoot } from "react-dom/client";
import { expect, test, vi } from "vitest";
import LogFeed from "@/components/dashboard/LogFeed";
import MetadataPanel from "@/components/dashboard/investigate/MetadataPanel";

const entry = (app: string) => ({
  id: app, app, event_id: `evt_${app}`, created_at: "2026-12-28T10:00:00Z", payload: { actor: { user_id: "anna" } },
});

test("two people with one name are told apart by their app", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const root = createRoot(document.body.appendChild(document.createElement("div")));
  await act(async () => root.render(<LogFeed logs={[entry("shop"), entry("bank")]} waiting={false} onWaiting={() => {}} />));
  expect(document.body.textContent).toMatch(/shop.*anna.*bank.*anna/);
  await act(async () => root.render(<MetadataPanel log={entry("bank")} />));
  expect(document.body.textContent).toContain("App: bank");
  await act(async () => root.unmount());
  vi.unstubAllGlobals();
});
