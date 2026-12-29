# Sentinel: the engine

The engine watches *how* a user types and moves the mouse during a session, not only which password they gave. When the
app asks, it answers ALLOW, CHALLENGE or BLOCK. It combines fixed rules about mouse movement with models that learn how
each user types.

**No result is measured yet**: how often it is right, how often it is wrong and how fast it is come from the baseline
([plan](../docs/remaster-plan.md)). This page says what the code does.

---

## What Sentinel Is
- A risk check that goes on during the session, not only at the login
- Aimed at bots and account takeover, without CAPTCHAs
- One that trusts a session more or less over time

## What Sentinel Is Not
- A replacement for passwords or MFA
- Cross-device user tracking
- Surveillance or biometric identification

---

## System Architecture

**Pattern:** the API keeps nothing in memory between requests; everything is in Redis and Postgres.
**Goal:** more API processes without sticky sessions. Not tested under load yet.

### Core Components
- **Orchestrator (FastAPI):** takes in events, combines the signals, computes the risk
- **State (Redis):** sessions, typing and mouse state, strikes. One request at a time per session, saved in one Redis transaction
- **Storage (Postgres):** learned models, known devices, the audit log
- **Auditor** (its own service, [auditor/](../auditor/README.md)): reviews flagged sessions against the policies

The code that collects events in the browser is not here: it is in [`sdk/`](../sdk/README.md), and the [quickstart](../docs/quickstart.md) shows how to use it.
How a client of the older addresses sends events: [docs/sentinel_middleware.md](docs/sentinel_middleware.md).

---

## Directory Structure

```text
engine/
├── core/               # Detection and decision logic
│   ├── models/         # Mouse rules, typing model, context rules
│   ├── processors/     # Events to features
│   ├── schemas/        # What the API takes and returns
│   ├── orchestrator.py # Combines the risks and decides
│   └── version.py      # The version number, only here
├── v1/                 # The contract for apps: forms, errors, addresses, test keys
├── persistence/        # Redis and Postgres
├── assets/             # Place for the optional location file
├── docs/               # The documents listed below
├── main.py             # The API
└── tests/              # Unit and integration tests
```

## Threat Model

**Aimed at**
- Automated bots (clicks without mouse movement, scripted typing)
- The same batch of events sent twice
- Someone else taking over a session
- A model being taught bad behaviour

How far each defence goes, and what is not covered: [docs/threat-model.md](docs/threat-model.md)

## Decision Engine (High-Level)
The same behaviour is judged differently at second 1 than at minute 10.

**Key ideas**
- An unknown device gets a challenge until the app reports its own second proof. Nothing is learned before
- Fixed rules first (strikes, mouse, context), then the learned signals
- Trust changes slowly and fades when nothing happens
- Risks are added up: a weighted sum, never above 1

> Full lifecycle & flowcharts: [docs/decision-engine.md](docs/decision-engine.md)

## Tech Stack
- **Language**: Python 3.11
- **Web**: FastAPI (async)
- **ML**: River 0.23 (online learning), NumPy (physics)
- **Storage**: Redis (sessions), Postgres (blocks, models, devices, audit log)
- **Run and check**: Docker, GitHub Actions

## Quick Start
⚠️ *Sentinel is a research-grade prototype, not a production authentication replacement.*

### Prerequisites
- Docker & Docker Compose. No accounts. The script below makes the passwords and the app key.

### Start it
From the top of the repo (the first line is needed once):

```bash
bash scripts/create-env.sh
docker compose up --build --wait
```
API available at `http://127.0.0.1:8100`, for callers with the key of an app ([how](docs/api.md#who-may-call)). Postgres is on port 5433 and Redis on 6380,
all open to this computer only. Stop it with `docker compose down`; the data stays.

Locations are "unknown" until you [add the location file](assets/README.md).

### Work on the code
With [uv](https://docs.astral.sh/uv/) installed and the stack running, from `engine/`:

```bash
uv python install 3.11   # once
uv venv --python 3.11 && uv pip install -r requirements.txt
.venv/bin/uvicorn main:app --reload --port 8102 --env-file ../.env
```

## API Overview
Only the app's backend calls the engine, with a key of its app. The first app's key is in `.env`; [more apps and keys](docs/storage.md#apps-keys-and-limits).
- `/sessions` — Starts a session for one user and one device
- `/sessions/{id}/proof` — The user passed the app's own second proof: this device is known now
- `/stream/*` — High-frequency async telemetry ingestion
- `/evaluate` — Synchronous risk decision for sensitive actions
- `/v1/users/{user}` — An app deletes a user

> For new apps: [the contract `/v1`](../docs/api/README.md). The older addresses: [docs/api.md](docs/api.md)

## Testing
We use pytest for unit and integration testing.

```bash
.venv/bin/pytest   # from engine/, with the stack running
.venv/bin/mypy     # types
uvx ruff@0.17.8 check ..   # lint, for the whole repo
```
Every pull request runs the same three on GitHub.
> Testing strategy: [docs/testing.md](docs/testing.md)

## Documentation
Everything about the engine: **[docs/README.md](docs/README.md)**.

## Demo Video

**[Watch the demo](https://youtu.be/WpPNUFyPTwM)**: the bot in [`attacks/`](../attacks/README.md) logs in to the old demo
app, types with constant timing, is challenged, and its session is ended. One recording of an earlier version, not a
measurement. The bot is written for that hosted demo, not for the local stack; attacks on the local stack come with M3.

## License
Distributed under the MIT License. See LICENSE for details.
