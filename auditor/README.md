# Sentinel Auditor

The part of Sentinel that reviews what the engine decided, and shows it to an analyst.

| Service | What it does | Docs | Address |
|---|---|---|---|
| **API** (`api/`) | Reviews every new audit record: triage, policy search, a verdict by hosted language models | [api/README.md](api/README.md) | <http://127.0.0.1:8101> |
| **Dashboard** (`dashboard/`) | Where analysts log in, watch new records arrive and open an investigation | [dashboard/README.md](dashboard/README.md) | <http://127.0.0.1:3100> |

Both start with the rest of the stack: see [the README at the top](../README.md). No hosted database is needed.

```mermaid
flowchart LR
    E[Engine] -->|adds a record| L[(engine.audit_logs)]
    L -->|trigger copies it| Q[(auditor.review_queue)]
    Q -->|takes the oldest| A[Auditor API]
    A -->|each step| T[(auditor.agent_traces)]
    A <-->|bans, strikes| R[(Redis)]
    A -.->|only with your key| G[Groq]
    L --> D[Dashboard server]
    T --> D
    D -->|asked every 2 seconds| B[Analyst's browser]
```

The tables are in [`db/migrations/`](../db/migrations); each service has its own database login
([storage](../engine/docs/storage.md)).
