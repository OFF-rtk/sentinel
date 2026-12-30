import { headers } from "next/headers";
import { redirect } from "next/navigation";
import AccessDenied from "@/components/auth/AccessDenied";
import { AdminProvider } from "@/components/auth/Admin";
import { getPerson } from "@/lib/access";

/**
 * Every page behind the login is in this folder. This only decides what is shown: with a header of its own (Next-Router-State-Tree) a
 * visitor who is logged in can make Next.js leave a layout out, and gets the empty page. The data is protected by the routes
 * under /api, which check the person themselves, and proxy.ts demands a login for every page (PRIV-15).
 */
export default async function AnalystLayout({ children }: { children: React.ReactNode }) {
  const person = await getPerson(await headers());
  if (person instanceof Response) {
    if (person.status === 401) redirect("/login");
    return <AccessDenied />;
  }
  return <AdminProvider admin={person.admin}>{children}</AdminProvider>;
}
