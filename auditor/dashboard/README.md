# Sentinel Auditor Dashboard

**Real-time Security Operations Center for Threat Investigation**

[![Next.js](https://img.shields.io/badge/Next.js-16.1-000000?logo=next.js)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19.2-61DAFB?logo=react)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript)](https://typescriptlang.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## Overview

The Sentinel Dashboard provides visibility into the investigation pipeline. It serves as a Security Operations Center (SOC) interface for monitoring global threats and inspecting agent decision steps.

## System Architecture

```mermaid
flowchart LR
    %% --- Classes (High Contrast Neon) ---
    classDef lane fill:#09090b,stroke:#27272a,stroke-width:2px,color:#fff
    classDef externalLane fill:#000,stroke:#3f3f46,stroke-width:2px,stroke-dasharray: 5 5,color:#a1a1aa

    classDef logic fill:#1e1b4b,stroke:#818cf8,stroke-width:2px,color:#c7d2fe
    classDef router fill:#3f0c28,stroke:#f472b6,stroke-width:2px,color:#fbcfe8
    classDef component fill:#022c22,stroke:#2dd4bf,stroke-width:2px,color:#ccfbf1
    classDef db fill:#000,stroke:#84cc16,stroke-width:2px,color:#ecfccb,shape:cylinder
    classDef stream fill:#1a2e05,stroke:#bef264,stroke-width:2px,color:#ecfccb,shape:circle

    %% --- LANE 1: SECURITY & SESSION ---
    subgraph Sec ["1. SECURITY & SESSION"]
        direction TB
        MW[proxy.ts]:::logic
        SESS[Better Auth session]:::logic
        ROLE[Role: admin]:::logic
        
        MW --> SESS --> ROLE
    end

    %% --- LANE 2: ROUTING ---
    subgraph Pages ["2. PAGE ROUTING"]
        direction TB
        HOME[Main View]:::router
        INV[Investigate]:::router
    end

    %% --- LANE 3: UI COMPONENTS ---
    subgraph UI ["3. UI COMPOSITION"]
        direction TB
        GLOBE[HoloGlobe]:::component
        FEED[LogFeed]:::component
        FLOW[XYFlow Graph]:::component
        META[Metadata Panel]:::component
    end

    %% --- LANE 4: EXTERNAL DATA (Bottom) ---
    subgraph Data ["DASHBOARD SERVER"]
        direction LR
        SB[(Postgres)]:::db
        RT((/api/logs)):::stream
        SB ==> RT
    end

    %% --- MAIN FLOW CONNECTIONS ---
    ROLE ==> HOME
    ROLE ==> INV

    HOME -.-> GLOBE
    HOME -.-> FEED
    
    INV -.-> FLOW
    INV -.-> META

    %% --- DATA INJECTION CONNECTIONS ---
    RT -.->|Asked every 2 s| FEED
    RT -.->|Asked every 2 s| FLOW

    %% --- STYLING THE LANES ---
    style Sec fill:#0f172a,stroke:#1e293b,stroke-width:0px
    style Pages fill:#000000,stroke:#333,stroke-width:0px
    style UI fill:#0f172a,stroke:#1e293b,stroke-width:0px
    style Data fill:#000,stroke:#333,stroke-width:1px,stroke-dasharray: 5 5
```

## User Interface & Workflow

### 1. The HoloGlobe (Threat Map)

![HoloGlobe - Global Threat Visualization](assets/Holo-globe.png)

| | |
|---|---|
| **Tech** | `react-globe.gl` |
| **Function** | Visualizes the origin of authentication attempts using IP geolocation. |
| **UX** | Threats appear in Red, legitimate traffic in Green. Arcs show attack velocity. |
| **Map** | `public/earth.png`, drawn for Sentinel from the land outlines of [Natural Earth](https://www.naturalearthdata.com) 5.1.2 (1:50m), which are in the public domain |
| **Without it** | A browser that can't load or draw the globe shows a short message in its place. The feed and everything else keep working |

### 2. The Investigation Graph (Agent Replay)

![Investigation Graph - Agent Decision Timeline](assets/Investigate.png)

| | |
|---|---|
| **Tech** | XYFlow (React Flow) + Dagre Layout |
| **Function** | A temporal graph showing agent execution steps. |
| **UX** | Analysts can navigate the timeline to see when the Intel Agent retrieved a policy and why the Judge Agent issued a block. |

### 3. Log Feed

| | |
|---|---|
| **Tech** | Polling: the page asks `/api/logs` every 2 seconds |
| **Function** | The newest 25 audit records. |
| **UX** | New logs appear in the stack; clicking a log routes to the specific Investigation ID. |

## Core Features

### Login
- **Our own** (D-019, D-046), with the library [Better Auth](https://better-auth.com). Analysts, sessions and password
  hashes (scrypt) are in the `dashboard` schema. Nobody can sign up.
- **Sessions** last 12 hours, also when the page stays open, and end at sign-out or when the password is replaced. The
  cookie can't be read by scripts in the page.
- **Pages** need a session (`proxy.ts`) and the role `admin` (`app/layout.tsx`). **Data routes** check both themselves.
- **Guessing**: 3 login attempts per 10 seconds, for all visitors together, because nothing in front of the dashboard
  tells us a visitor's address reliably.
- The only login addresses open to the outside are `sign-in/email` and `sign-out`.

### Live feed
- The browser never talks to the database. It asks the dashboard's server, which reads with its own login
  (`sentinel_dashboard`: audit records and traces are read-only).
- `GET /api/logs`: the newest 25 records. `GET /api/logs/<event id>`: one record and the steps of its review.
- **Risk Scoring**: Color interpolation maps risk scores (0-100) to visual indicators (Teal → Orange → Crimson).

### Replay System
- **Trace Parsing**: The dashboard parses the linear JSON trace from the API and builds a DAG (Directed Acyclic Graph) for visualization.
- **Auto-Layout**: Uses Dagre algorithms to organize agent steps hierarchically.
- **Node Inspection**: Clicking a node opens the Inspector Panel, showing the context, retrieved policy text, and LLM confidence scores.

## Project Structure

```
dashboard/
├── app/
│   ├── page.tsx              # Main dashboard (globe + feed)
│   ├── login/page.tsx        # Login UI
│   ├── investigate/[id]/     # Investigation replay page
│   ├── api/auth/             # Sign in, sign out
│   ├── api/logs/             # The data: feed, and one investigation
│   └── layout.tsx            # Root layout with fonts, and the role check
├── components/               # Globe, feed, investigation graph, "Access denied"
├── lib/
│   ├── auth.ts               # Login settings
│   ├── access.ts             # Who is logged in, and may they see data?
│   ├── database.ts           # Postgres (server only)
│   ├── authClient.ts         # Login calls from the browser
│   └── usePolling.ts         # Asks for new data every 2 seconds
├── scripts/set-password.mjs  # Makes a new password for an analyst
├── tests/                    # Login and data routes, on the local stack
├── proxy.ts                  # Sends visitors without a session to the login page
└── Dockerfile
```

## Run it

It starts with the rest of the stack: [the README at the top](../../README.md). The commands below run there too.

**Make a password** (shown once; it also ends that analyst's open sessions):
```bash
docker compose exec dashboard node scripts/set-password.mjs analyst@example.com
```

**Add an analyst**, then make their password. The email in small letters; the role is `admin`, or `viewer` for someone who
may log in but not see anything yet:
```bash
docker compose exec postgres psql -U postgres sentinel \
  -c "INSERT INTO dashboard.users (email, role) VALUES ('new@example.com', 'admin')"
```

**Tests** need Node.js 22, and the stack's Postgres. They use a database of their own:
```bash
cd auditor/dashboard
npx pnpm@10.34.10 install
npx pnpm@10.34.10 test
npx eslint --max-warnings 0
npx tsc --noEmit   # the type check
```

Every pull request runs all three ([the checks](../../engine/docs/testing.md#required-checks)).

## Settings

`compose.yaml` sets them; [.env.example](.env.example) explains them for running it another way.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Postgres, with the login `sentinel_dashboard` |
| `BETTER_AUTH_SECRET` | Signs the login cookies |
| `BETTER_AUTH_URL` | The address analysts open |
| `BETTER_AUTH_TRUSTED_ORIGINS` | Other addresses that may log in |

## Container Architecture

The dashboard uses a **Multi-Stage Docker Build**:

1. **Builder Stage**: Uses `node:22-alpine` to install dependencies and compile the Next.js app.
2. **Standalone Output**: Leverages `output: 'standalone'` in `next.config.ts` to isolate necessary production `node_modules`.
3. **Runner Stage**: A minimal Alpine image that runs the server, reducing image size.

## Technology Stack

- **Framework**: Next.js 16 (App Router)
- **Runtime**: React 19, TypeScript 5
- **Styling**: Tailwind CSS 4, Framer Motion
- **Auth**: Better Auth, sessions in Postgres
- **Visualization**: react-globe.gl, XYFlow (React Flow)
- **State**: React Hooks + polling
- **Container**: Docker Multi-stage, pnpm
