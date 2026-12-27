-- The dashboard's analysts, and what it may read from the other services.
-- How analysts prove who they are (D-019) comes with the dashboard's own login, in issue 4.

CREATE TABLE dashboard.users (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email       text NOT NULL UNIQUE,
    role        text NOT NULL DEFAULT 'viewer', -- the dashboard only lets 'admin' in
    created_at  timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON dashboard.users TO sentinel_dashboard;

GRANT USAGE ON SCHEMA engine, auditor TO sentinel_dashboard;
GRANT SELECT ON engine.audit_logs, auditor.agent_traces TO sentinel_dashboard;
