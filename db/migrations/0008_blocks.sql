-- A block stops one session, never a user (issue 22, D-057, D-065). The engine saves it together with its record.

CREATE TABLE engine.blocks (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id        text NOT NULL UNIQUE REFERENCES engine.audit_logs, -- no block without its record
    session_id      text NOT NULL,
    user_id         text NOT NULL,
    device_id       text, -- NULL: the app named none, so nothing follows into another session
    reason          text NOT NULL, -- the signs that led to it, see engine/docs/decision-engine.md
    created_at      timestamptz NOT NULL,
    ends_at         timestamptz NOT NULL,
    last_answer_at  timestamptz, -- when a try during the block was last answered and recorded
    CHECK (ends_at > created_at)
);
CREATE INDEX blocks_session ON engine.blocks (session_id);
CREATE INDEX blocks_device ON engine.blocks (user_id, device_id, created_at);

-- The engine can't lengthen, shorten or remove a block. A person can lift one from M2a on.
GRANT SELECT, INSERT, UPDATE (last_answer_at) ON engine.blocks TO sentinel_engine;
