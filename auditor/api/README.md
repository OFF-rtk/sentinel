# Sentinel Auditor API

**An Agentic RAG Security Platform for Behavioral Authentication Auditing**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.127-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)](https://python.org)
[![Redis](https://img.shields.io/badge/Redis-7.1-DC382D?logo=redis)](https://redis.io)
[![LangChain](https://img.shields.io/badge/LangChain-1.2-1C3C3C)](https://langchain.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## Problem Statement

Traditional fraud detection relies on static rules (e.g., "block > $10k") that generate high false positives. Sentinel Auditor replaces regex with reasoning. It utilizes a hierarchical LLM architecture—routing routine checks to fast models (Llama 8B) and escalating complex edge cases to reasoning models (Llama 70B)—to detect anomalies based on your organization's dynamic semantic policies.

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

| Component | Tech / Model | Role | Architecture Win |
|-----------|--------------|------|------------------|
| **Triage** | Llama 3.1 8B (Groq) | Extracts search vectors from raw logs & filters noise. | **Ultra-Low Latency**: <200ms inference via Groq LPU allows near real-time scoring. |
| **Intel** | MiniLM (Local) | Performs semantic search against policy database via pgvector. | **Privacy & Speed**: Embeddings generated locally within the container; no external API calls. |
| **Judge** | Llama 3.1 8B (Groq) | Makes initial ALLOW/BLOCK decisions based on policies. | **Cost Efficiency**: Handles 90% of traffic using a smaller, cheaper model. |
| **CISO** | Llama 3.3 70B (Groq) | Escalation path when Judge confidence is <90%. | **High Fidelity**: Reserves expensive SOTA reasoning only for complex edge cases. |
| **Enforcer**| Redis | Strike escalation, blacklisting, and false-positive pardons. Provisional bans (5 min, set by Sentinel ML) are escalated to confirmed bans (1h for strikes 1–2, 24h for strike 3+) with a 7-day strike window. | **Distributed State**: Shared `blacklist:{user_id}` and `global_strikes:{user_id}` keys are shared with the engine through one Redis. |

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
- **Provisional → Confirmed ban pipeline**: Sentinel ML sets a 5-minute provisional ban on BLOCK. The auditor's agent pipeline then reviews the audit record. If it confirms BLOCK, the Enforcer escalates to a confirmed ban that overwrites the provisional TTL.
- **Strike escalation**: Strikes 1–2 → 1-hour ban (TTL 3600s). Strike 3+ → 24-hour ban (TTL 86400s). Strike counter persists for 7 days.
- **False-positive pardons**: If the Judge/CISO overrides a BLOCK to ALLOW, the Enforcer deletes the `blacklist:{user_id}` key and optionally sends a pardon email via SMTP.
- **Rate limiting**: Redis-backed sliding window (5 requests/60s per user, prefixed `auditor:rate_limit:`).
- **Shared keyspace**: `blacklist:*` and `global_strikes:*` keys are global (no prefix) so both Sentinel ML and the Auditor read/write the same ban state in one Redis.

### RAG Policy Retrieval
- HuggingFace MiniLM embeddings. The model is in the image at a fixed version, so running it needs no download
- The policies are in `agents/policies.py`. At every start the auditor makes `auditor.documents` match them
- pgvector search: per search term, the nearest policy with a cosine similarity over 0.3
- Policy grounding prevents hallucinated decisions

### Resilience Patterns
- Graceful degradation when Redis is offline
- Fallback search terms when LLM parsing fails
- Error tracing stored for dashboard replay
- Without `GROQ_API_KEY` nothing is sent to a language model: a flagged record ends with the trace `JUDGE FAILED` and the reason, and no ban changes
- After an error, such as a database that is away, the worker waits 5 seconds and goes on

### Real-time Tracing
- Every agent thought is added to `auditor.agent_traces`
- The dashboard asks its own server for new steps every 2 seconds
- Full investigation replay from stored trace history

### Structured JSON Logging
Every agent decision is persisted as a structured trace record. No dashboard required to audit decisions:

```json
{
  "event_id": "evt_abc123",
  "agent_role": "JUDGE",
  "status": "COMPLETED",
  "output": {
    "verdict": "BLOCK",
    "confidence": 94,
    "reasoning": "Policy FIN-07 prohibits transfers to sanctioned regions."
  }
}
```

Query the `agent_traces` table directly for compliance audits, SIEM integration, or custom reporting pipelines.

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
They need the stack's Postgres and Redis, and use a database of their own. Python 3.13:

```bash
cd auditor/api
python3.13 -m venv venv && source venv/bin/activate
pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu   # the small build, without graphics cards
pip install -r requirements.dev.txt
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
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` | Optional: for pardon emails |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |

## Technology Stack

- **Runtime**: Python 3.13, FastAPI, Uvicorn
- **LLM Orchestration**: LangChain, LangGraph
- **Inference**: Groq (Llama 3.1 8B, Llama 3.3 70B)
- **Embeddings**: HuggingFace Transformers (MiniLM-L6-v2)
- **Vector Store**: Postgres with the pgvector extension
- **State**: Redis (shared with the engine)
- **Container**: Docker, Docker Compose
