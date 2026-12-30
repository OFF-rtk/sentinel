import { change } from "@/lib/apps";

/** Give an analyst one app (`may` is true) or take it away. */
export async function POST(request: Request, { params }: { params: Promise<{ person: string }> }) {
  const { person } = await params;
  return change(request, "assign_app", ({ app, may }) => [person, String(app), typeof may === "boolean" ? may : null]);
}
