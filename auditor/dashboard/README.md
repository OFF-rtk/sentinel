# Sentinel Auditor Dashboard

**Where analysts watch new records and open an investigation**

[![Next.js](https://img.shields.io/badge/Next.js-16.5-000000?logo=next.js)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19.2-61DAFB?logo=react)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript)](https://typescriptlang.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## Overview

Analysts log in, see the newest audit records in a feed and on a globe, and open one to see each step of its review.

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
| **Function** | Shows where the addresses in the feed are. Needs the [location file](../../engine/assets/README.md); without it every place is unknown and the globe shows only its fixed point. |
| **UX** | A record with a risk above 0.5 is red, any other green. Arcs run from each place to one fixed point, "HQ" (Mumbai); they carry no other meaning. |
| **Map** | `public/earth.png`, drawn for Sentinel from the land outlines of [Natural Earth](https://www.naturalearthdata.com) 5.1.2 (1:50m), which are in the public domain |
| **Without it** | A browser that can't load or draw the globe shows a short message in its place. The feed and everything else keep working |

### 2. The Investigation Graph (Agent Replay)

![Investigation Graph - Agent Decision Timeline](assets/Investigate.png)

| | |
|---|---|
| **Tech** | XYFlow (React Flow), one fixed column per agent |
| **Function** | The steps of a review, in the order they were made. A line above it says what the review ended in: a recommendation, or "Waits for a person" with the reason. |
| **UX** | **RUN SIMULATION** plays the steps again, one every 0.6 seconds. It only replays what is stored; no review runs. |

**What a person can do there** (issue 54), in the strip above the graph:
- **Lift this block**, with a reason: the session goes on at its next question ([what the engine forgets](../../engine/docs/decision-engine.md#after-a-person-lifted-a-block)). Possible for 24 hours, because that long the block makes the device strict. The record of
  a try during a block links to the case where the block began.
- **Judge the case**, allow or block, with a reason. It stands beside the AI's recommendation and changes nothing else. The first verdict stays; whoever comes second is told so. A judged case no longer waits for a person.
- **See who looked**: every case that is opened notes the person and the time, once per half hour while the page stays open. If that can't be noted, the case isn't shown.

### 3. Apps (issue 58)
**APPS** in the header, only for the admin. What was a command on the server until now ([`db/apps.py`](../../engine/docs/storage.md#apps-keys-and-limits), which still works):

| Screen | What the admin does there |
|---|---|
| `/apps` | Sees all apps, and adds one. Its first key is shown once |
| `/apps/<app>` | **Keys**: one more, one for tests, or revoke one, which asks once more. **Limits** per second. **What each action needs**: a menu for how strict, and one text with [all settings](../../docs/api/settings.md). **Who changed what** and when; a change by the command says so |

- **A key is shown once.** The dashboard's server makes it, gives the database its hash and the browser the key, and forgets it. The page keeps it only in its memory, until "I have saved it" or until the page is left.
- **What is allowed in the settings is said by the database only.** The page has no list of its own: a setting that it doesn't know is shown in the text and kept. The one exception is the menu with the three words for how strict.
- **At most 100 KB** in one save, about 1,300 actions. The command has no such limit, so larger settings can only be loaded with it.
- **Two people at once**: settings are saved only when nobody saved others since you began. Of the limits only the one you changed is sent.

### 4. Log Feed

| | |
|---|---|
| **Tech** | Polling: the page asks `/api/logs` every 2 seconds |
| **Function** | Summaries of the newest 25 audit records, or of 25 that wait for a person, blocks first. |
| **UX** | New logs appear in the stack; clicking one opens its investigation. |

## Core Features

### Login
- **Our own** (D-019, D-046), with the library [Better Auth](https://better-auth.com). Analysts, sessions and password
  hashes (scrypt) are in the `dashboard` schema. Nobody can sign up.
- **Sessions** last 12 hours, also when the page stays open or "remember me" is off, and end at sign-out or when the password is replaced. The
  cookie can't be read by scripts in the page.
- **Pages** need a session (`proxy.ts`) and the role `admin`. `app/(analyst)/layout.tsx` shows "Access denied" to
  other roles; a viewer can get around that, but then sees an empty page. **Data routes** check both themselves: they protect the data.
- **Guessing**: 3 login attempts per 10 seconds, for all visitors together, because nothing in front of the dashboard
  tells us a visitor's address reliably. A browser that has logged in before carries a signed mark for 180 days and has 3 attempts
  of its own at that account, so strangers can't use them up. At any other account it counts as a stranger. **Limit**: an analyst on a new browser still shares the attempts with strangers.
- The only login addresses open to the outside are `sign-in/email` and `sign-out`.

### Live feed
The admin sees the cases of all apps (D-083); the feed and each case name the app, because the same user name in two apps is two people.

- The browser never talks to the database. It asks the dashboard's server, which reads with its own login
  (`sentinel_dashboard`: audit records, traces and blocks are read-only).
- `POST /api/logs/<event id>/verdict` and `/lift` take only JSON that an admin sent from the dashboard's own address (`BETTER_AUTH_URL`, `BETTER_AUTH_TRUSTED_ORIGINS`). `liftBlock()` in `lib/person.ts` is the one place that lifts: it calls a function in
  Postgres that checks the login again (D-086).
- `/api/apps...` (list and add; one app; its keys, limits and settings) goes through `lib/apps.ts`, the one place that reads or changes apps. It calls functions in Postgres that check the admin's login again; the dashboard's database login can't read or change those tables
  itself. Changes are taken only from the dashboard's own address, like a verdict.
- **No other page can show the dashboard in a frame** (`next.config.ts`, for every path): in an invisible one, the clicks of a logged-in admin could change an app (P-128).
- **Who is an admin** is decided in two places that check each other: `getAdmin()` in `lib/access.ts` for the routes, and `dashboard.admin_of()` in the database, which every function there asks.
- `GET /api/logs`: summaries of the newest 25 records, each text cut to 200 characters; with `?waiting=1`, 25 of those that
  wait for a person, the engine's blocks first and then the newest, with the total. `GET /api/logs/<event id>`: one record, the steps of its review, its result, and what people did. A record over 100,000 characters
  is sent as its summary and its first 20,000 characters.
- **Any value can be shown**: one that isn't a text appears as JSON. If a page still fails, an error page takes its place.
- **Risk**: from 0 to 1. Above 0.5 a record is marked in red.

### Replay System
- **The graph**: the record first, then each step linked to the one before it.
- **Details**: a click on a step opens a panel with its status, its time, and everything it stored as JSON. A recommendation says that the AI saw no free text, such as a note. The first JUDGE step also shows the text that
  goes to the language model, line by line.

## Project Structure

```
dashboard/
├── app/
│   ├── (analyst)/            # Pages behind the login; its layout.tsx checks the role
│   │   ├── page.tsx          # Main dashboard (globe + feed)
│   │   ├── investigate/[id]/ # Investigation replay page
│   │   ├── apps/             # Apps, keys, limits and settings
│   │   └── error.tsx         # Takes the place of a page that fails
│   ├── login/page.tsx        # Login UI
│   ├── api/auth/             # Sign in, sign out
│   ├── api/logs/             # The data: feed, and one investigation
│   ├── api/apps/             # Apps: list, add, keys, limits, settings
│   └── layout.tsx            # Root layout with fonts
├── components/               # Globe, feed, investigation graph, "Access denied"
├── lib/
│   ├── auth.ts               # Login settings
│   ├── access.ts             # Who is logged in, and may they see data?
│   ├── browser.ts            # The mark and the login limit of a known browser
│   ├── person.ts             # What a person sends: verdict and lift. Which pages may send at all
│   ├── apps.ts               # The one place that reads and changes apps (server only)
│   ├── settings.ts           # An app's settings as a text, and the menu for how strict
│   ├── records.ts            # What a record looks like, and the SQL of its summary
│   ├── text.ts               # Any value as a text that can be shown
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
3. **Runner Stage**: An Alpine image with only the built server.

## Technology Stack

- **Framework**: Next.js 16 (App Router)
- **Runtime**: React 19, TypeScript 5
- **Styling**: Tailwind CSS 4, Framer Motion
- **Auth**: Better Auth, sessions in Postgres
- **Visualization**: react-globe.gl, XYFlow (React Flow)
- **State**: React Hooks + polling
- **Container**: Docker Multi-stage, pnpm
