-- The dashboard's own login (D-019, D-046). The columns are what Better Auth stores; auditor/dashboard/lib/auth.ts
-- maps its names to these.

ALTER TABLE dashboard.users
    ADD COLUMN name            text NOT NULL DEFAULT '',
    ADD COLUMN email_verified  boolean NOT NULL DEFAULT false,
    ADD COLUMN image           text,
    ADD COLUMN updated_at      timestamptz NOT NULL DEFAULT now();

CREATE TABLE dashboard.sessions (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid NOT NULL REFERENCES dashboard.users ON DELETE CASCADE,
    token       text NOT NULL UNIQUE,
    expires_at  timestamptz NOT NULL,
    ip_address  text,
    user_agent  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sessions_user ON dashboard.sessions (user_id);

-- One row per way to log in. For a password: provider_id is 'credential' and password is a scrypt hash.
-- The token columns are for an outside login provider, which could come later.
CREATE TABLE dashboard.accounts (
    id                        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                   uuid NOT NULL REFERENCES dashboard.users ON DELETE CASCADE,
    account_id                text NOT NULL,
    provider_id               text NOT NULL,
    password                  text,
    access_token              text,
    refresh_token             text,
    id_token                  text,
    access_token_expires_at   timestamptz,
    refresh_token_expires_at  timestamptz,
    scope                     text,
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider_id, account_id)
);
CREATE INDEX accounts_user ON dashboard.accounts (user_id);

-- One-time codes, for a password reset by email or an outside login provider. Neither is used yet, but Better Auth
-- doesn't start without the table.
CREATE TABLE dashboard.verifications (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    identifier  text NOT NULL,
    value       text NOT NULL,
    expires_at  timestamptz NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX verifications_identifier ON dashboard.verifications (identifier);

GRANT SELECT, INSERT, UPDATE, DELETE ON dashboard.sessions, dashboard.accounts, dashboard.verifications
    TO sentinel_dashboard;
