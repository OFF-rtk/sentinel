# Sentinel Auditor

The part of Sentinel that reviews what the engine decided, and shows it to an analyst.

| Service | What it does | Docs | Address |
|---|---|---|---|
| **API** (`api/`) | Reviews new audit records, kinds, users and apps in turn: triage, policy search, a recommendation by hosted language models | [api/README.md](api/README.md) | <http://127.0.0.1:8101> |
| **Dashboard** (`dashboard/`) | Where analysts log in, watch new records arrive and open an investigation. Also [how to connect an app](dashboard/README.md#6-how-to-connect-issue-60), without a login | [dashboard/README.md](dashboard/README.md) | <http://127.0.0.1:3100> |

Both start with the rest of the stack: see [the README at the top](../README.md). No hosted database is needed.

```mermaid
flowchart LR
    E[Engine] -->|adds a record| L[(engine.audit_logs)]
    L -->|trigger copies it| Q[(auditor.review_queue)]
    Q -->|in turns| A[Auditor API]
    A -->|each step| T[(auditor.agent_traces)]
    A -->|one result per record| V[(auditor.reviews)]
    A -.->|only with your key| G[Groq]
    L --> D[Dashboard server]
    T --> D
    V --> D
    D -->|asked every 2 seconds| B[Analyst's browser]
    D -.->|console, test keys only| E
```

The auditor recommends and changes nobody's access: the engine keeps its blocks in `engine.blocks`, which the auditor's login can't read or change. A person can lift one on the case page of the dashboard.

The tables are in [`db/migrations/`](../db/migrations); each service has its own database login
([storage](../engine/docs/storage.md)).
