import { read } from "@/lib/apps";

/** One app: its limits, keys (never the key itself or its hash), newest settings, and who changed what. */
export async function GET(request: Request, { params }: { params: Promise<{ app: string }> }) {
  return read(request, "show_app", (await params).app);
}
