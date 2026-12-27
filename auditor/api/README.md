# Sentinel Auditor API

**Reviews what the engine decided: policy search, then a recommendation by language models. Fixed rules decide what follows**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.127-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)](https://python.org)
[![LangChain](https://img.shields.io/badge/LangChain-1.2-1C3C3C)](https://langchain.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## What It Is For

A fixed rule such as "block above $10k" knows nothing about the case. The auditor looks up the policies that fit a flagged
record and lets a language model judge it: a small model first (Llama 3.1 8B), and a larger one (Llama 3.3 70B) when
the small one is less than 90% sure of itself.

**How good the verdicts are is not measured yet.** The cases and the tool for it are in [`eval/auditor/`](../../eval/auditor/README.md); the
numbers come with M1b.

**Both models have ended**: since 2026-08-16 Groq offers them only to companies with a contract
([its list](https://console.groq.com/docs/deprecations)). With a normal key the reviews are expected to fail and wait for a person (P-046).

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
        GW[Worker: one record at a time, blocks first]:::security
        
        subgraph Agents["Agent Pipeline"]
            direction TB
            T[Triage Agent]:::agent
            I[Intel Agent]:::agent
            J[Judge Agent]:::agent
            C[CISO Escalation]:::danger
        end
        
        RULES[Fixed rules]:::security
    end
    
    subgraph State["State Layer"]
        RV[(auditor.reviews)]:::db
        SB[(Postgres pgvector)]:::db
    end
    
    %% --- Connections ---
    WH ==> GW
    GW ==> T
    T -->|search terms| I
    I -->|policies| J
    J -->|low confidence| C
    J -->|any answer| RULES
    C -->|any answer| RULES
    
    RULES -->|one result| RV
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
| **Triage** | Llama 3.1 8B (Groq) | A risk below 0.5 without anomalies ends here, without a model, unless the engine decided BLOCK. For the rest the model makes search terms. |
| **Intel** | MiniLM (local) | Searches the policies in Postgres (pgvector). The model runs in the container; nothing is sent out. |
| **Judge** | Llama 3.1 8B (Groq) | The first answer, ALLOW or BLOCK, with the policies found. |
| **CISO** | Llama 3.3 70B (Groq) | The final answer, when the Judge's own confidence is below 90%. |
| **Fixed rules** | Python (`main.py`) | Turn the answer into one result in `auditor.reviews`. No result changes anybody's access (D-060). |

## Core Features

### What a review ends in
Every reviewed record gets exactly one row in `auditor.reviews`. The auditor's login can add a row, not change one.

| `outcome` | When |
|---|---|
| `RECOMMENDED` | The AI answered exactly `ALLOW` or `BLOCK`. That word is the `recommendation` |
| `WAITS_FOR_PERSON` | Any other word, an answer that isn't one whole JSON object and nothing else (a code fence around it is fine), 3 failed tries, no Groq key, or a record that is too large (over 64,000 characters) or has the wrong form |
| `CLEARED` | Low risk and no signs, and the engine didn't block. No AI was asked |

**Nothing here sets, lengthens or lifts a ban**, and the auditor has no address or password for Redis, where the engine keeps
its bans. The engine's own ban ends after 5 minutes.

### Taking new records
- A trigger on `engine.audit_logs` copies a new record into `auditor.review_queue` (`db/migrations/0005_review_queue.sql`,
  `0007_reviews.sql`). A record added with `needs_review = false` is not queued.
- **Order**: records the engine blocked, then challenges, then the rest; the oldest first in each group.
- **Limit**: 5 reviews by the AI per user in 60 seconds. What is over it stays in the queue until its turn; nothing is dropped.
- **Errors**: a failed review is tried again after 30 and then 60 seconds, 3 tries in all. Then it waits for a person. A missing
  Groq key is not tried again.
- During its review a record stays in the queue, locked, so a second auditor takes another one. Stopped during a review? The
  lock ends with the connection, and the review starts again from the beginning. Its trace then shows the first steps twice.
- Stopped after the result, but before the record left the queue? It is taken out without a second review.
- Records that arrive while the auditor is down wait for it. Empty queue: it looks again after 1 second.
- Nothing outside the database can start a review: the HTTP API has only a health check.

### RAG Policy Retrieval
- HuggingFace MiniLM embeddings. The model is in the image at a fixed version, so running it needs no download
- The policies are in `agents/policies.py`. At every start the auditor makes `auditor.documents` match them
- pgvector search: per search term, the nearest policy with a cosine similarity over 0.3
- When no policy is near enough, a built-in one is used: block suspicious behaviour unless something exempts it
- The first model is told to judge by these policies, the second to weigh all the signs together as well

### Resilience Patterns
- Fallback search terms when LLM parsing fails
- Error tracing stored for dashboard replay
- Without `GROQ_API_KEY` nothing is sent to a language model: a flagged record ends with the trace `JUDGE FAILED` and the reason, and waits for a person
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
│   ├── reviews.py       # The queue, and the one result of each record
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
They need the stack's Postgres, and use a database of their own. With [uv](https://docs.astral.sh/uv/)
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

`compose.yaml` sets the first two.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Postgres, with the login `sentinel_auditor` |
| `GROQ_API_KEY` | Optional: your key for the hosted language models |
| `EMBEDDING_MODEL` | Folder of the embedding model; set in the image. Without it, the model is downloaded at the first start |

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
- **Container**: Docker, Docker Compose
