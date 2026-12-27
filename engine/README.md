# Sentinel — Real-Time Behavioral Security Engine

Sentinel is a **real-time behavioral security engine** that detects bots and account takeovers by continuously verifying *how* a user interacts—not just which credentials they present.

Unlike CAPTCHAs and one-shot risk checks, Sentinel performs **continuous authentication** using a hybrid decision engine that combines deterministic physics with online machine learning. Trust is earned gradually, adapts over time, and makes account takeover increasingly expensive—without harming legitimate users.

---

## What Sentinel Is
- Continuous behavioral authentication engine
- Bot and account takeover (ATO) detection without CAPTCHAs
- Trust-based, time-aware risk orchestration

## What Sentinel Is Not
- A replacement for passwords or MFA
- Cross-device user tracking
- Surveillance or biometric identification

---

## 🏗 System Architecture

**Pattern:** Stateless API + Stateful Storage  
**Goal:** Horizontal scalability without sticky sessions

Sentinel scales horizontally without sticky sessions while preserving strict consistency guarantees using Redis transactions.

### Core Components
- **Client (Next.js):** Captures high-frequency telemetry (mouse, keyboard) via non-blocking beacons
- **Orchestrator (FastAPI):** Ingests streams, fuses signals, computes dynamic risk
- **State Store (Redis):** Ephemeral session context (<5ms latency)
- **Auditor (RAG Agent):** Reviews flagged sessions against security policy

> Redis transactions preserve consistency across stateless workers.

---

## Directory Structure

```text
sentinel-ml/
├── core/               # Detection & decision logic
│   ├── models/         # Physics + online ML models
│   ├── processors/     # Feature extraction
│   └── orchestrator.py # Risk fusion
├── persistence/        # State & model storage
├── main.py             # FastAPI entrypoint
└── tests/              # Unit & integration tests
```

## Threat Model

**Mitigates**
- Automated bots (mouse teleportation, scripted input)
- Replay attacks (batch monotonicity)
- Session hijacking (identity continuity mismatch)
- Low-and-slow mimicry attacks
- Model poisoning during active attacks

**Explicitly Out of Scope**
- Cross-device identification
- MFA or password replacement
- Surveillance or biometric tracking

> Full threat analysis: [docs/threat-model.md](docs/threat-model.md)

## Decision Engine (High-Level)
Sentinel uses a time-variant risk orchestration model.
Users are evaluated differently at second 1 vs minute 10.

**Key ideas**
- Zero-trust cold start
- Liveness before behavior
- Gradual trust stabilization
- Identity continuity checks
- Weighted MAX risk fusion

> Full lifecycle & flowcharts: [docs/decision-engine.md](docs/decision-engine.md)

## Tech Stack
- **Language**: Python 3.11
- **Web**: FastAPI (async)
- **ML**: River 0.23 (online learning), NumPy (physics)
- **Storage**: Redis (sessions and bans), Postgres (models, devices, audit log)
- **DevOps**: Docker, GitHub Actions

## Quick Start
⚠️ *Sentinel is a research-grade prototype, not a production authentication replacement.*

### Prerequisites
- Docker & Docker Compose. No accounts and no keys.

### Start it
From the top of the repo (the first line is needed once):

```bash
bash scripts/create-env.sh
docker compose up --build --wait
```
API available at `http://127.0.0.1:8100`, with its reference at `/docs`. Postgres is on port 5433 and Redis on 6380,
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
- `/stream/*` — High-frequency async telemetry ingestion
- `/evaluate` — Synchronous risk decision for sensitive actions

> Full API reference: [docs/api.md](docs/api.md)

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
For comprehensive documentation, including deep dives into the architecture, decision engine, and API contracts, please refer to the **[Documentation Hub](docs/README.md)**.

## Demo Video

📹 **[Watch the demo](https://youtu.be/WpPNUFyPTwM)** — A Playwright bot attempts to log into Vault Treasury with robotic typing patterns. Sentinel detects the anomalous behavior, escalates to a challenge, and terminates the session.

### Reproduce the Attack

Clone and run the [sentinel-bot](https://github.com/OFF-rtk/sentinel-bot) against the live deployment:

```bash
git clone https://github.com/OFF-rtk/sentinel-bot.git
cd sentinel-bot
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
python bot.py
```

The bot launches a visible Chromium window. It logs in, types the verification text with uniform 50ms inter-key timing (zero human jitter), gets re-challenged, and is ultimately blocked.

| Signal | Bot | Human |
|--------|-----|-------|
| Keystroke timing | Constant 50ms | Gaussian ±30ms |
| Mouse movement | Instant teleportation | Smooth curves |
| Typing accuracy | 100%, zero corrections | Occasional typos |

## License
Distributed under the MIT License. See LICENSE for details.
