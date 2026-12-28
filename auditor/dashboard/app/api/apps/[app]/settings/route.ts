import { change } from "@/lib/apps";

/** New settings, all of them. `based_on` is the number they were made from: when somebody saved others meanwhile, nothing is changed. */
export async function POST(request: Request, { params }: { params: Promise<{ app: string }> }) {
  const { app } = await params;
  return change(request, "save_settings", ({ settings, based_on }) => [app, JSON.stringify(settings), based_on]);
}
