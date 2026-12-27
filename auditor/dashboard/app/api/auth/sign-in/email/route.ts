import { auth } from "@/lib/auth";

export const POST = (request: Request) => auth.handler(request);
