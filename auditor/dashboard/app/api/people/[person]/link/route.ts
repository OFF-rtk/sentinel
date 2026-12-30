import { changeWithLink } from "@/lib/people";

/** Another link for somebody who hasn't used theirs. The one before stops working. */
export async function POST(request: Request, { params }: { params: Promise<{ person: string }> }) {
  const { person } = await params;
  return changeWithLink(request, "new_link", () => [person]);
}
