import { headers } from "next/headers";
import { redirect } from "next/navigation";
import AccessDenied from "@/components/auth/AccessDenied";
import { getAnalyst } from "@/lib/access";

/**
 * Every page behind the login is in this folder. This only decides what is shown: with a header of its own (Next-Router-State-Tree) a
 * visitor who is logged in can make Next.js leave a layout out, and gets the empty page. The data is protected by the routes
 * under /api, which check the role themselves, and proxy.ts demands a login for every page (PRIV-15).
 */
export default async function AnalystLayout({ children }: { children: React.ReactNode }) {
  const analyst = await getAnalyst(await headers());
  if (!analyst) redirect("/login");
  return analyst.role === "admin" ? children : <AccessDenied />;
}
