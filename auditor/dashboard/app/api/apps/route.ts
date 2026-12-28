import { changeWithKey, read } from "@/lib/apps";

/** All apps, for the admin. */
export const GET = (request: Request) => read(request, "list_apps");

/** A new app and its first key, which is only in this answer. */
export const POST = (request: Request) =>
  changeWithKey(request, "add_app", ({ app }, hash) => [typeof app === "string" ? app : "", hash]);
