import { change } from "@/lib/apps";

/** How much the app may send in a second. A limit that isn't named stays. */
export async function POST(request: Request, { params }: { params: Promise<{ app: string }> }) {
  const { app } = await params;
  return change(request, "set_limits", ({ behaviour, questions, sessions }) => [app, behaviour, questions, sessions]);
}
