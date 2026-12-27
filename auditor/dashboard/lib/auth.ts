import { betterAuth } from "better-auth";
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
  account: {
    modelName: "accounts",
    fields: {
      ...times, userId: "user_id", accountId: "account_id", providerId: "provider_id", accessToken: "access_token",
      refreshToken: "refresh_token", idToken: "id_token", accessTokenExpiresAt: "access_token_expires_at",
      refreshTokenExpiresAt: "refresh_token_expires_at",
    },
  },
  verification: { modelName: "verifications", fields: { ...times, expiresAt: "expires_at" } },
  rateLimit: { enabled: true }, // 3 login attempts per 10 seconds
  advanced: {
    database: { generateId: "uuid" },
    // No proxy in front of the dashboard sets an address we could trust, so all visitors share one limit.
    ipAddress: { ipAddressHeaders: [] },
  },
});
