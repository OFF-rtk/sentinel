# Sentinel Auditor API

**Reviews what the engine decided: policy search, then a verdict by language models**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.127-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)](https://python.org)
[![Redis](https://img.shields.io/badge/Redis-8-DC382D?logo=redis)](https://redis.io)
[![LangChain](https://img.shields.io/badge/LangChain-1.2-1C3C3C)](https://langchain.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## What It Is For

A fixed rule such as "block above $10k" knows nothing about the case. The auditor looks up the policies that fit a flagged
record and lets a language model judge it: a small model first (Llama 3.1 8B), and a larger one (Llama 3.3 70B) when
the small one is less than 90% sure of itself.

**How good the verdicts are is not measured yet.** That comes with M4 ([plan](../../docs/remaster-plan.md)).

## System Architecture

```mermaid
flowchart LR
    %% --- Classes Definition ---
    classDef plain fill:#1e1e1e,stroke:#fff,stroke-width:1px,color:#fff
    
    classDef input fill:#052e16,stroke:#4ade80,stroke-width:2px,color:#4ade80
    classDef security fill:#172554,stroke:#60a5fa,stroke-width:2px,color:#e0f2fe
    classDef agent fill:#312e81,stroke:#a78bfa,stroke-width:2px,color:#ede9fe
    classDef danger fill:#450a0a,stroke:#f87171,stroke-width:3px,color:#fef2f2
    classDef db fill:#2e1065,stroke:#f472b6,stroke-width:2px,color:#fce7f3,shape:cylinder

    %% --- Graph ---
    subgraph External["Postgres"]
        WH[(review_queue)]:::db
    end
    
    subgraph API["Sentinel API"]
        GW[Worker: one record at a time]:::security
        ENF1[Rate Limiter]:::security
        ENF2[Blacklist Check]:::security
        
        subgraph Agents["Agent Pipeline"]
            direction TB
            T[Triage Agent]:::agent
            I[Intel Agent]:::agent
            J[Judge Agent]:::agent
            C[CISO Escalation]:::danger
        end
        
        ENF3[Enforcer]:::danger
    end
    
    subgraph State["State Layer"]
        RD[(Redis)]:::db
        SB[(Postgres pgvector)]:::db
    end
    
    %% --- Connections ---
    WH ==> GW
    GW ==> ENF1 ==> ENF2 ==> T
    T -->|search terms| I
    I -->|policies| J
    J -->|low confidence| C
    J -->|BLOCK| ENF3
    C -->|BLOCK| ENF3
    
    ENF1 -.-> RD
    ENF2 -.-> RD
    ENF3 -.-> RD
    I -.-> SB

    %% --- Subgraph Styling ---
    style API fill:#111,stroke:#333,stroke-width:1px,color:#fff
    style Agents fill:#000,stroke:#6366f1,stroke-width:1px,stroke-dasharray: 5 5,color:#fff
    style State fill:#000,stroke:#f472b6,stroke-width:1px,stroke-dasharray: 5 5,color:#fff
    style External fill:transparent,stroke:none,color:#fff
```

### Agent Pipeline

| Component | Tech / Model | Role |
|-----------|--------------|------|
| **Triage** | Llama 3.1 8B (Groq) | A risk below 0.5 without anomalies ends here, without a model. For the rest the model makes search terms. |
| **Intel** | MiniLM (local) | Searches the policies in Postgres (pgvector). The model runs in the container; nothing is sent out. |
| **Judge** | Llama 3.1 8B (Groq) | The first verdict, ALLOW or BLOCK, with the policies found. |
| **CISO** | Llama 3.3 70B (Groq) | The final verdict, when the Judge's own confidence is below 90%. |
| **Enforcer**| Redis | Turns the engine's provisional ban (5 minutes) into a confirmed one: 1 hour for strikes 1–2, 24 hours from strike 3, counted over 7 days. Lifts it when the verdict is ALLOW. |

## Core Features

### Taking new records
- A trigger on `engine.audit_logs` copies every new record into `auditor.review_queue` (`db/migrations/0005_review_queue.sql`).
- One worker reviews the oldest record, removes it from the queue, then goes to the next. Empty queue: it looks again after 1 second.
- During its review a record stays in the queue, locked, so a second auditor skips it. If the database connection breaks during a review, the lock is gone and the record can be reviewed a second time, by another auditor or by the same one.
- Stopped during a review? The lock ends with the connection, and the next start does that review again from the beginning. Its trace then shows the first steps twice.
- Stopped after the ban, but before the record left the queue? The record is looked at again. While the confirmed ban lasts, that ends at "User Blacklisted (confirmed)" and adds no second strike.
- Records that arrive while the auditor is down wait for it.
- Nothing outside the database can start a review: the HTTP API has only a health check.

### Enforcement & Strike System
- **Provisional → Confirmed ban pipeline**: the engine sets a 5-minute provisional ban on BLOCK. The auditor's agent pipeline then reviews the audit record. If it confirms BLOCK, the Enforcer escalates to a confirmed ban that overwrites the provisional TTL.
- **Strike escalation**: Strikes 1–2 → 1-hour ban (TTL 3600s). Strike 3+ → 24-hour ban (TTL 86400s). Strike counter persists for 7 days.
- **False-positive pardons**: If the Judge/CISO overrides a BLOCK to ALLOW, the Enforcer deletes the `blacklist:{user_id}` key. The code can also send a pardon email, but only if the record has an email address. The engine's records have none, so today none is sent.
- **Rate limiting**: 5 reviews per user in a window of 60 seconds that starts with the first one (Redis key `auditor:rate_limit:`).
- **Shared keyspace**: `blacklist:*` and `global_strikes:*` keys are global (no prefix) so both the engine and the Auditor read/write the same ban state in one Redis.

### RAG Policy Retrieval
- HuggingFace MiniLM embeddings. The model is in the image at a fixed version, so running it needs no download
- The policies are in `agents/policies.py`. At every start the auditor makes `auditor.documents` match them
- pgvector search: per search term, the nearest policy with a cosine similarity over 0.3
- When no policy is near enough, a built-in one is used: block suspicious behaviour unless something exempts it
- The first model is told to judge by these policies, the second to weigh all the signs together as well

### Resilience Patterns
- Graceful degradation when Redis is offline
- Fallback search terms when LLM parsing fails
- Error tracing stored for dashboard replay
- Without `GROQ_API_KEY` nothing is sent to a language model: a flagged record ends with the trace `JUDGE FAILED` and the reason, and no ban changes
- After an error, such as a database that is away, the worker waits 5 seconds and goes on

### Real-time Tracing
- Every step of a review is added to `auditor.agent_traces`
- The dashboard asks its own server for new steps every 2 seconds
- Full investigation replay from stored trace history

### Structured JSON Logging
Every agent decision is persisted as a structured trace record. The dashboard is not needed to read them:

```json
{
  "event_id": "evt_abc123",
  "agent_role": "JUDGE",
  "status": "COMPLETED",
  "output": {
    "verdict": "BLOCK",
    "confidence": 94,
    "reason": "Policy FIN-07 prohibits transfers to sanctioned regions."
  }
}
```

They are rows in `auditor.agent_traces`, so any tool that reads Postgres can use them.

## Project Structure

```
api/
├── main.py              # FastAPI app, the worker that takes new records, orchestrator
├── agents/
│   ├── triage.py        # Risk scoring, search term extraction
│   ├── intel.py         # Policy search with pgvector
│   ├── policies.py      # The policies, and storing them at the start
│   ├── judge.py         # Junior/Senior LLM decision chain
│   ├── enforcer.py      # Redis blacklist, rate limiting, kill switch
│   ├── utils.py         # LLM clients, embeddings, traces
│   └── database.py      # Postgres connection
├── setup/               # By hand: made-up audit logs, and a check of the Groq key
├── tests/               # On the local stack, without a Groq key
├── Dockerfile           # Python 3.13 slim image, with the embedding model
├── mypy.ini             # Rules of the type check
├── requirements.txt
└── requirements.dev.txt # The same, plus the tests and the type check
```

## Run it

It starts with the rest of the stack: [the README at the top](../../README.md). To have flagged records reviewed, put your
own Groq key in `.env` as `GROQ_API_KEY` and run `docker compose up --wait` again. The records are then sent to Groq.

### Tests
They need the stack's Postgres and Redis, and use a database of their own. With [uv](https://docs.astral.sh/uv/)
installed:

```bash
cd auditor/api
uv python install 3.13   # once
uv venv --python 3.13 venv && source venv/bin/activate
uv pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu   # the small build, without graphics cards
uv pip install -r requirements.dev.txt
python -m pytest
mypy   # the type check; rules in mypy.ini
```

Lint runs from the top of the repo: `uvx ruff@0.17.8 check`. Every pull request runs all three
([the checks](../../engine/docs/testing.md#required-checks)).

## Settings

`compose.yaml` sets the first three.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Postgres, with the login `sentinel_auditor` |
| `REDIS_URL` | The same Redis as the engine |
| `GROQ_API_KEY` | Optional: your key for the hosted language models |
| `EMBEDDING_MODEL` | Folder of the embedding model; set in the image. Without it, the model is downloaded at the first start |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` | For pardon emails. Not used today: the records have no email address |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |

## Technology Stack

- **Runtime**: Python 3.13, FastAPI, Uvicorn
- **Calls to the language models**: LangChain
- **Inference**: Groq (Llama 3.1 8B, Llama 3.3 70B)
- **Embeddings**: HuggingFace Transformers (MiniLM-L6-v2)
- **Vector Store**: Postgres with the pgvector extension
- **State**: Redis (shared with the engine)
- **Container**: Docker, Docker Compose
