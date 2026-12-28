import { read } from "@/lib/apps";
import { changeWithLink } from "@/lib/people";

/** Everybody who may use the dashboard, and the apps there are. For the admin. */
export const GET = (request: Request) => read(request, "list_people");

/** Invite an analyst. The link is only in this answer; no email is sent. */
export const POST = (request: Request) => changeWithLink(request, "invite",
  ({ email, apps }) => [typeof email === "string" ? email : "", Array.isArray(apps) ? apps.map(String) : []]);
