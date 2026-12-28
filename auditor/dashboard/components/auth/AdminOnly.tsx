import { headers } from "next/headers";
import AccessDenied from "./AccessDenied";
import { getAdmin } from "@/lib/access";

/** The layout of the admin's pages. As in app/(analyst)/layout.tsx, it decides what is shown; the routes and the database protect the data. */
export default async function AdminOnly({ children }: { children: React.ReactNode }) {
  return await getAdmin(await headers()) instanceof Response ? <AccessDenied adminsOnly /> : children;
}
