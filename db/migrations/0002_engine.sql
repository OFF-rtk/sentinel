-- The engine's tables. Where each column comes from: specs/001-foundation/trace-engine-storage.md
-- User IDs are text: the engine accepts any string, and doesn't own the list of users.

-- Devices and place a user was allowed from.
CREATE TABLE engine.user_context (
    user_id        text PRIMARY KEY,
    known_devices  text[] NOT NULL DEFAULT '{}',
    last_ip        text,
    last_geo_data  jsonb NOT NULL DEFAULT '{}',
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);

-- What the engine learned about how a user types. model_blob is base64 text of a compressed model.
CREATE TABLE engine.user_behavior_models (
    user_id               text NOT NULL,
    model_type            text NOT NULL CHECK (model_type IN ('keyboard_hst', 'keyboard_identity')),
    model_blob            text NOT NULL,
    feature_window_count  integer NOT NULL,
    model_version         integer NOT NULL,
    checksum              text,
    last_trained_at       timestamptz NOT NULL DEFAULT now(),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, model_type)
);

-- One record for every /evaluate. The dashboard reads the newest first.
CREATE TABLE engine.audit_logs (
    event_id    text PRIMARY KEY,
    id          bigint GENERATED ALWAYS AS IDENTITY,
    payload     jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX audit_logs_newest ON engine.audit_logs (created_at DESC);

GRANT SELECT, INSERT, UPDATE ON engine.user_context TO sentinel_engine;
GRANT SELECT, INSERT, UPDATE, DELETE ON engine.user_behavior_models TO sentinel_engine;
GRANT INSERT ON engine.audit_logs TO sentinel_engine; -- it can add records, not read or change them
