import { change } from "@/lib/apps";

/** Take the login away for good. What the person did keeps their name. */
export async function POST(request: Request, { params }: { params: Promise<{ person: string }> }) {
  const { person } = await params;
  return change(request, "remove_person", () => [person]);
}
