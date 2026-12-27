import { betterAuth } from "better-auth";
import { hasMark } from "./browser";
import { pool } from "./database";

const HOUR = 60 * 60; // seconds
const times = { createdAt: "created_at", updatedAt: "updated_at" };

/**
 * The analysts' login (D-019, D-046). Tables: db/migrations/0004_dashboard.sql and 0006_dashboard_login.sql.
 * It reads BETTER_AUTH_SECRET and BETTER_AUTH_URL itself. Only the routes in app/api/auth/ can be called from outside.
 */
export const auth = betterAuth({
  database: pool,
  emailAndPassword: { enabled: true, disableSignUp: true }, // scripts/set-password.mjs makes the passwords
  user: {
    modelName: "users",
    fields: { ...times, emailVerified: "email_verified" },
    additionalFields: { role: { type: "string", input: false } },
  },
  session: {
    modelName: "sessions",
    fields: { ...times, userId: "user_id", expiresAt: "expires_at", ipAddress: "ip_address", userAgent: "user_agent" },
    expiresIn: 12 * HOUR,
    disableSessionRefresh: true, // the live feed asks every 2 seconds, so an open page would never be logged out
  },
  databaseHooks: {
    session: {
      create: {
        // Without this, a login with "rememberMe": false lasts 24 hours instead of 12 (PRIV-34)
        before: async (session) => ({ data: { ...session, expiresAt: new Date(Date.now() + 12 * HOUR * 1000) } }),
      },
    },
  },
  account: {
    modelName: "accounts",
    fields: {
      ...times, userId: "user_id", accountId: "account_id", providerId: "provider_id", accessToken: "access_token",
      refreshToken: "refresh_token", idToken: "id_token", accessTokenExpiresAt: "access_token_expires_at",
      refreshTokenExpiresAt: "refresh_token_expires_at",
    },
  },
  verification: { modelName: "verifications", fields: { ...times, expiresAt: "expires_at" } },
  rateLimit: {
    enabled: true,
    // 3 login attempts per 10 seconds, for all strangers together. A browser that logged in to the account before has its
    // own limit, in app/api/auth/sign-in/email/route.ts, which removes every mark that isn't right (PRIV-16).
    customRules: {
      "/sign-in/email": (request: Request) => hasMark(request.headers) ? false : { window: 10, max: 3 },
    },
  },
  advanced: {
    database: { generateId: "uuid" },
    // No proxy in front of the dashboard sets an address we could trust, so visitors share one limit.
    ipAddress: { ipAddressHeaders: [] },
  },
});
