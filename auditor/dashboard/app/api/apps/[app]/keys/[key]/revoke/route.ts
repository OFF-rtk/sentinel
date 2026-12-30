import { change } from "@/lib/apps";

/** Stop a key for good. The engine stops taking it within 60 seconds. */
export async function POST(request: Request, { params }: { params: Promise<{ app: string; key: string }> }) {
  const { app, key } = await params;
  return change(request, "revoke_key", () => [app, key]);
}
