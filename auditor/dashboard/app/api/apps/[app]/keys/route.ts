import { changeWithKey } from "@/lib/apps";

/** One more key, real or for tests. It is only in this answer. */
export async function POST(request: Request, { params }: { params: Promise<{ app: string }> }) {
  const { app } = await params;
  return changeWithKey(request, "add_key", ({ test }, hash) => [app, hash, test === true]);
}
