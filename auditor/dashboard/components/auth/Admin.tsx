"use client";

import { createContext, useContext } from "react";

const Admin = createContext(false);

/** Tells the pages whether an admin looks, only so that they leave out links that lead nowhere. What is allowed is checked by the server. */
export const AdminProvider = ({ admin, children }: { admin: boolean; children: React.ReactNode }) => <Admin value={admin}>{children}</Admin>;
export const useIsAdmin = () => useContext(Admin);
