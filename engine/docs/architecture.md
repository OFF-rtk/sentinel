# Sentinel System Architecture

The API keeps nothing in memory between requests; all state is in Redis and Postgres. The aim is that more API
processes can be added. That is not tested under load yet.

## High-Level Layout

```mermaid
graph LR
    %% 1. Styling Definitions (High Contrast)
    classDef client fill:#333,stroke:#000,stroke-width:2px,color:#fff;
    classDef logic fill:#e3f2fd,stroke:#1565c0,stroke-width:2px,color:#000;
    classDef storage fill:#fff,stroke:#333,stroke-width:2px,color:#000;

    %% 2. Nodes & Structure
    Client["The app's backend"]:::client

    subgraph Orchestrator ["Sentinel Orchestrator (Stateless)"]
        direction TB
        %% Adding a non-visible spacer or just clear flow helps overlap
        API["Sentinel API"]:::logic
        
        %% Grouping logic components
        subgraph Logic [" "]
            direction TB
            Processor["Processors:<br/>Keyboard, Mouse, Context"]:::logic
            Models["Decision Engines:<br/>Physics, HST, Identity, Trust"]:::logic
        end
        
        API --> Processor
        Processor --> Models
    end

    %% 3. Connections
    %% Thick arrows for main traffic
    Client ==>|"POST /sessions"| API
    Client ==>|"POST /sessions/{id}/proof"| API
    Client ==>|"POST /stream/*"| API
    Client ==>|"POST /evaluate"| API
    Client ==>|"POST /v1/..."| API

    %% Dotted lines for persistence/state
    API -.- Redis[(Redis)]:::storage
    API -.- Postgres[(Postgres)]:::storage
    API -.- AuditLogger[(Audit Logger)]:::logic
    AuditLogger -.- Postgres
```

## Core Components
- **The contract for apps, `/v1`** (`v1/`, [explained here](../../docs/api/README.md)): translates into what `main.answer()` takes and its answer back. It decides nothing itself, so there is one decision path.
  `desk.py` is for real keys, `trial.py` for test keys, `forms.py` and `errors.py` hold every field and word, `routes.py` says who may call what
- **Client:** the backend of the app. It holds a key of its app, starts each session for one user and one device, passes on the events of its
  page, asks for decisions, and reports when the user passed its own second proof. A page never calls the engine itself (D-055). Not in this folder: today only the old demo app
  (`legacy/`) does it; an SDK comes in M2 ([how to send events](sentinel_middleware.md))
- **Orchestrator (FastAPI):** Ingests streams, fuses signals, computes dynamic risk
- **State Store (Redis):** sessions for 30 minutes after their last use, and for how long a device is strict
- **Blocks (Postgres):** one session each, saved together with the record (`engine.blocks`)
- **Audit Logger:** Writes structured evaluation results to Postgres (`engine.audit_logs`) with the place of the address, if the [location file](../assets/README.md) is there
- **Auditor (its own service):** Reviews flagged sessions against the policies and recommends. It can't set or lift a block

### Orchestrator Detail
The Orchestrator is the central controller. It:
*   Receives incoming event batches.
*   Hydrates the user's state from Redis.
*   Routes data to the appropriate ML models.
*   Updates the trust score based on model outputs.
*   Decides on an action (ALLOW, CHALLENGE, BLOCK).

### Models (Intelligence)
Statistical and ML models that analyze behavior.
*   **Mouse rules** (`PhysicsMouseModel`): fixed limits for straightness and regularity of a movement. No learning.
*   **Clicks without movement**: the Orchestrator counts MOVE events before each CLICK. Fewer than 3 counts as a jump.
    From the second click on, the share of such clicks is a risk of its own.
*   **Typing model** (`KeyboardAnomalyModel`): Half-Space Trees from River, which score how unusual a window of 50
    keystrokes is. Two per user, in Postgres: one for typing in general (HST), and one meant for the user's identity,
    whose effect is not proven (P-003).
*   **Navigator Policy Engine** (`NavigatorPolicyEngine`): Stateless rules about the context of the request, such as an unknown device or
    impossible travel. A device is known only after the app's own proof, the first one of an account too (D-066). An unknown user agent is noted
    in the audit log and adds no risk.

### Persistence Layer (Memory)
*   **Redis (Hot Storage)**: Stores session state, trust score, typing and mouse state, strikes, each device's last place and rate limits. Only the engine uses it. One lock per session and one transaction per change ([storage.md](storage.md#one-request-at-a-time-for-each-session)).
*   **Postgres (Cold Storage)**: Persists learned models, known devices, audit logs and blocks. One schema and one login per service, the app on every row, and a rule in Postgres that shows the engine only the app it serves; tables in `db/migrations/`. Details: [storage.md](storage.md).

## Scaling Strategy

Any engine process can answer for any user, as long as it reaches the shared Redis and Postgres. So more processes can
be added without sending a user to the same one each time. How many requests that carries is not measured (M5).

## When Redis or Postgres is away

A part that is stopped, hangs, refuses writes or fails once is never a way in (D-068):

| What fails | `/evaluate` | A batch, a new session, a proof |
|---|---|---|
| The app's part of Redis for sessions before a login is full, and none of them may end ([storage.md](storage.md#sessions-before-a-login)) | An answer as always | 429 for a new session or a batch before a login. Nothing changes for a session with a user |
| Any call to Redis | CHALLENGE, risk 0.5, sign `storage_unreachable`, recorded. BLOCK if this session is blocked: blocks are in Postgres | 503, nothing was kept |
| Reading a device or a model in Postgres, while the record can be saved | The same CHALLENGE | 503 |
| A stored model is damaged | The same CHALLENGE with the sign `damaged_model`, until the app reports a proof | 503 for typing. A proof replaces the model |
| Reading the block, or saving the record | 503, no answer | 503. A mouse batch needs no Postgres, for the first minute |
| Reading the app keys, for more than 60 seconds (D-081) | 503, no answer | 503, also for a mouse batch |
| Keeping the answer for a repeated question, or learning | Nothing: the answer is already decided and recorded | - |

What is written first decides what is true when a part goes away in the middle:

1. **A question**: the session in Redis, then the record with its block in Postgres, then the kept answer and the learning. So no ALLOW exists that isn't recorded.
   If the record can't be saved, the session and its strikes are put back as they were: a question that ends in a 503 changes nothing.
2. **A proof**: the typing from before it is dropped, then the device is saved in Postgres, then the session counts as proven. Only then comes the 204.
3. **A login or a proof reported at `/v1/outcomes`**: the session in Redis, then one statement in Postgres with the report, the known device and the damaged models that go. If that fails, the session is put back as it was.

Every request has its own thread (up to 40 at once), so one that waits doesn't hold up the others. One app gets at most 30 of them, so its waiting requests leave room for other apps. A request takes one only when its whole body is there. The time limits are in
[storage.md](storage.md#connections-and-when-postgres-is-down), the measured times in
[RESULT.md](../../attacks/security/RESULT.md). The engine needs Redis to start, and goes on by itself when a part is back.
