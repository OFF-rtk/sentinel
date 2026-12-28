/** Firefox and Chromium as they are installed on this computer. Both are needed: P-032 was a fault of one of them. */
import { existsSync, readdirSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import puppeteer, { type Browser } from "puppeteer-core";

function find(name: string, places: string[]): string {
  const given = process.env[name.toUpperCase()];
  const found = given ?? places.find((place) => existsSync(place));
  if (!found) throw new Error(`No ${name} found. Install it, or set ${name.toUpperCase()} to its path`);
  return found;
}

function playwrights(): string[] {
  const folder = join(homedir(), ".cache/ms-playwright");
  if (!existsSync(folder)) return [];
  return readdirSync(folder).filter((n) => n.startsWith("chromium")).flatMap((n) =>
    ["chrome-headless-shell-linux64/chrome-headless-shell", "chrome-linux64/chrome", "chrome-linux/chrome"].map((p) => join(folder, n, p)));
}

export const BROWSERS = ["firefox", "chromium"] as const;

export function open(name: (typeof BROWSERS)[number]): Promise<Browser> {
  if (name === "firefox") return puppeteer.launch({ browser: "firefox", executablePath: find("firefox", ["/usr/bin/firefox"]), headless: true });
  const executablePath = find("chromium", ["/usr/bin/google-chrome", "/usr/bin/chromium", ...playwrights()]);
  // GitHub's machines don't allow Chromium's own sandbox. The page is ours
  return puppeteer.launch({ browser: "chrome", executablePath, headless: executablePath.includes("headless-shell") ? "shell" : true, args: process.env.CI ? ["--no-sandbox"] : [] });
}
