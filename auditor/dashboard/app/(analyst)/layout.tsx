import { headers } from "next/headers";
import { redirect } from "next/navigation";
import AccessDenied from "@/components/auth/AccessDenied";
import { getAnalyst } from "@/lib/access";

/** Every page behind the login is in this folder. The check needs nothing that a visitor could send along (PRIV-15). */
export default async function AnalystLayout({ children }: { children: React.ReactNode }) {
  const analyst = await getAnalyst(await headers());
  if (!analyst) redirect("/login");
  return analyst.role === "admin" ? children : <AccessDenied />;
}
