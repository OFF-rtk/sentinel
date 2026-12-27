-- The auditor's tables: the steps of each review, and the policies it searches.

CREATE TABLE auditor.agent_traces (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id    text NOT NULL, -- of engine.audit_logs; no foreign key, so the services stay independent
    agent_role  text NOT NULL,
    status      text NOT NULL,
    output      jsonb NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX agent_traces_event ON auditor.agent_traces (event_id, id);

-- A dozen policies: Postgres compares them all in no time, so there is no index on the embedding.
CREATE TABLE auditor.documents (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    content    text NOT NULL,
    metadata   jsonb NOT NULL DEFAULT '{}',
    embedding  vector(384) -- all-MiniLM-L6-v2 gives 384 numbers
);

GRANT SELECT, INSERT ON auditor.agent_traces TO sentinel_auditor;
GRANT SELECT, INSERT, UPDATE, DELETE ON auditor.documents TO sentinel_auditor;
