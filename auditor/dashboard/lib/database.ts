import { Pool } from "pg";

/** The dashboard's own login to Postgres. Only server code may import this. */
export const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  options: "-c search_path=dashboard", // where Better Auth looks for its tables
  max: 5,
  connectionTimeoutMillis: 3000,
  statement_timeout: 5000,
});
pool.on("error", (error) => console.error("Database connection lost:", error.message)); // the next query opens a new one
