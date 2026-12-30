# Sentinel Auditor Dashboard

**Where analysts watch new records and open an investigation**

[![Next.js](https://img.shields.io/badge/Next.js-16.5-000000?logo=next.js)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19.2-61DAFB?logo=react)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript)](https://typescriptlang.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## Overview

Analysts log in, see the newest audit records of their apps in a feed and on a globe, and open one to see each step of its review. An admin sees all apps.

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
        ROLE[Admin, or analyst with an app]:::logic
        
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
| **Function** | The steps of a review, in the order they were made. A line above it says what the review ended in: a recommendation, "Waits for a person" with the reason, or that nobody reviewed it. |
| **UX** | **RUN SIMULATION** plays the steps again, one every 0.6 seconds. It only replays what is stored; no review runs. |

**What a person can do there** (issue 54), in the strip above the graph:
- **Lift this block**, with a reason: the session goes on at its next question ([what the engine forgets](../../engine/docs/decision-engine.md#after-a-person-lifted-a-block)). If the session has ended meanwhile, the visitor starts a new one; the page says so after each lift, because only the engine knows. Possible for 24 hours, because that long the block makes the device strict. The record of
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

### 4. People (issue 59)
**PEOPLE** in the header, only for the admin:
- **Invite an analyst**: their email and their apps. No email is sent. The page shows a link once, and the admin passes it on. The link works once, for 3 days; the person chooses a password there. The database has only the link's hash, and drops it 90 days after the link has ended.
- **Their apps**: a box per app. It counts at the person's next click, and within about 2 seconds on a page that is open.
- **Remove**: they are logged out at once. Their looks, verdicts and lifts stay, with their email.
- **Not here**: an admin is added with a command (below) and can't be removed here, so nobody locks everybody out by mistake. Somebody who forgot their password gets a new one with the command, or is removed and invited again.

### 5. Log Feed

| | |
|---|---|
| **Tech** | Polling: the page asks `/api/logs` every 2 seconds |
| **Function** | Summaries of the newest 25 audit records, or of 25 that wait for a person, blocks first. |
| **UX** | New logs appear in the stack; clicking one opens its investigation. |

**Above the feed, one line when allowed actions were never reviewed** (issue 74): how many of the last 7 days the auditor didn't get to [within 24 hours](../api/README.md#too-many-records-of-one-user), though the engine saw nothing strange. An analyst's line counts only their apps. The page
asks `/api/unreviewed` once a minute. Records of a flood are not in the number, because they are a case of their own. The line says how many, not which: there is no list of them yet. With 1,000,000 made-up reviews, 130,000 of them of these 7 days and never reviewed, one count took about 1 second.

### 6. How to connect (issue 60)
`/connect`, open to everybody, linked from the login page and from the keys of an app:

| Address | Shows |
|---|---|
| `/connect` | [docs/quickstart.md](../../docs/quickstart.md), and the console |
| `/connect/contract`, `/connect/settings`, `/connect/errors` | The three docs of [docs/api/](../../docs/api/README.md) |

- **The text is that of `docs/`**, from a copy in `lib/docs.json`, because the image is built from this folder alone. After a change in one of the four files: `npx pnpm@10.34.10 run docs`. A test fails while the copy is old. Other parts of the page come from there too: the console's example, and what to do after each answer and error.
- **A doc may use** headings, lists, tables, code, links and bold. Anything else, such as a picture, is an error in the test until `components/connect/Doc.tsx` can show it.
- **The console** sends one question with a test key, and shows the answer and the same question as a command for a terminal, with `$SENTINEL_KEY` where the key goes.

**What keeps the console harmless** (`lib/console.ts`, D-141):
1. The page and then the server refuse a key that doesn't look like a test key. Neither sends it on, and the page empties the field, because it may be a real one.
2. The server sends only questions with a `test_answer`. The engine, which alone knows whether a key is for tests, refuses that from a real key before it judges anything. So nothing real can be asked, whatever a key looks like.
3. It reaches one address, `POST /v1/decisions`, and follows no redirect.
4. Until a key has worked once, everybody shares 10 tries in 10 seconds. A key that worked has 20 of its own. *Limit*: strangers can use up the shared ones, and then a new key has to wait.
5. The key is in the field and in the one request, nowhere else: not in the address, a log or the browser's storage. It is gone when the page is left or loaded again.

### 7. The landing page (issue 61)
`/welcome`, open to everybody, linked from the login page and from "How to connect": what Sentinel is, how it decides, what was measured and what isn't solved. `/` stays the start page of whoever is logged in; anybody else is sent to the login (D-150).

![The landing page on a wide window](assets/welcome-1440.png)

Also on [a phone](assets/welcome-360.png) and [a tablet](assets/welcome-768.png).

- **Its numbers** come from one table, "Numbers on the landing page" in [attacks/security/RESULT.md](../../attacks/security/RESULT.md#numbers-on-the-landing-page), and the lists of open holes and of failed tests from the two tables under it. After a newer run change them there, then `npx pnpm@10.34.10 run docs`, which writes `lib/measured.json`. A test counts each number again in its raw output, compares its commit and day with the study, and fails on a number that isn't in the table.
- **What Sentinel looks at**, step 3, has to name every word in the contract's list of `reasons`. A new reason fails a test until the page says it.
- **It reads nothing** from the database and runs no script of its own, so it says the same without scripts. The bars in the opening grow once, each as long as its key was down, and stand still for people who asked for less movement.
- **Its look and words**: [DESIGN.md](DESIGN.md), the proposal for the redesign of the other pages.

## Core Features

### Login
- **Our own** (D-019, D-046), with the library [Better Auth](https://better-auth.com). Analysts, sessions and password
  hashes (scrypt) are in the `dashboard` schema. Nobody can sign up: an analyst needs an invitation.
- **Sessions** last 12 hours, also when the page stays open or "remember me" is off, and end at sign-out or when the password is replaced. The
  cookie can't be read by scripts in the page.
- **Pages** need a session (`proxy.ts`), except `/login`, `/invitation`, `/connect` and `/welcome`, and the licence of the fonts, `/font-licences.txt`. `app/(analyst)/layout.tsx` shows "Access denied" to an analyst without an app, and the pages for apps and people show it to everybody but an admin.
  Somebody who is logged in can get around that, but then sees an empty page. **Data routes** check the person themselves: they protect the data.
- **Guessing**: 3 login attempts per 10 seconds, for all visitors together, because nothing in front of the dashboard
  tells us a visitor's address reliably. A browser that has logged in before carries a signed mark for 180 days and has 3 attempts
  of its own at that account, so strangers can't use them up. At any other account it counts as a stranger. **Limit**: an analyst on a new browser still shares the attempts with strangers.
- The only login addresses open to the outside are `sign-in/email` and `sign-out`. Two other routes need no login: `/api/invitation`, where the link is the proof, and `/api/console`, which needs a test key.

### Live feed
**Whose cases somebody sees** (D-037, D-124): an admin those of all apps, an analyst those of their apps. That holds for the feed, the waiting list and its total, each case with its steps, looks, verdict and block, and for judging and lifting. It is checked twice:
1. **Our code**: `getPerson()` in `lib/access.ts` reads the person and their apps again for every request, and each query asks only for those apps.
2. **Postgres**: `asPerson()` names the person's open login to the database, whose own rules then show and take only rows of their apps, and only in their name. A query without it gets no case at all.

A case of another app gets the same answer as one that doesn't exist. No answer holds a number that counts the records of all apps, such as a row's own number.

The feed and each case name the app, because the same user name in two apps is two people.

- The browser never talks to the database. It asks the dashboard's server, which reads with its own login
  (`sentinel_dashboard`: audit records, traces and blocks are read-only).
- `POST /api/logs/<event id>/verdict` and `/lift` take only JSON that somebody who may see the case sent from the dashboard's own address (`BETTER_AUTH_URL`, `BETTER_AUTH_TRUSTED_ORIGINS`). `liftBlock()` in `lib/person.ts` is the one place that lifts: it calls a function in
  Postgres that checks the login again (D-086).
- `/api/apps...` (list and add; one app; its keys, limits and settings) goes through `lib/apps.ts`, the one place that reads or changes apps. It calls functions in Postgres that check the admin's login again; the dashboard's database login can't read or change those tables
  itself. Changes are taken only from the dashboard's own address, like a verdict.
- **No other page can show the dashboard in a frame** (`lib/rule.ts`, for every path): in an invisible one, the clicks of a logged-in admin could change an app (P-128).
- `/api/people...` works in the same way, through the same function.
- **Who somebody is** is said in one place, `dashboard.who_is()` in the database. `getPerson()` and `getAdmin()` ask it for the routes; the row rules and every function in the database ask it again themselves.
- `GET /api/logs`: summaries of the newest 25 records, each text cut to 200 characters; with `?waiting=1`, 25 of those that
  wait for a person, the engine's blocks first and then the newest, with the total. `GET /api/logs/<event id>`: one record, the steps of its review, its result, and what people did. A record over 100,000 characters
  is sent as its summary and its first 20,000 characters.
- **Any value can be shown**: one that isn't a text appears as JSON. If a page still fails, an error page takes its place.
- **Risk**: from 0 to 1. Above 0.5 a record is marked in red.

### Only our own files
No page asks another website for anything, and the browser would refuse it (issue 67). One rule says so, `contentRule()` in [`lib/rule.ts`](lib/rule.ts), sent as the header `Content-Security-Policy`:

| What | Allowed |
|---|---|
| Scripts | Our own files, and scripts inside the page that carry the number of this one page. A new number for every page, made in `proxy.ts`; Next.js puts it on its own scripts |
| Styles | Our own files, and styles inside the page: the globe, the graph and the animations write some. A style can't run anything |
| Pictures, fonts, data, frames | Our own address only |

- `next.config.ts` sends the rule for every path, without a number. Only Next.js's own redirects, such as `/login/` to `/login`, and its bare error for a `TRACE` request come without it; they show no page. For pages `proxy.ts` sends it with one, in its place. So a path that `proxy.ts` doesn't see is stricter, never looser.
- **What the number costs**: every page is made for its visit, `/login` and `/invitation` too, which used to be made while building. On the laptop, half of 200 requests for `/login` were answered within 15 ms instead of 7 (D-129).
- **What the rule doesn't stop**: if somebody got HTML into a page, a style in it could hide the form and show other text, and a `<meta http-equiv="refresh">` could lead the page to another address. We know of no way to get HTML into a page today: React shows every value as text. The rule is the second line, not the first.
- The fonts come from Google while the dashboard is built, and are our own files from then on.
- With `next dev`, scripts may also build code from texts (`unsafe-eval`), which Next.js needs to show errors.

**A new page keeps to the rule like this:**
1. **Files**: pictures, icons, fonts and videos go into `public/` or are imported, never named with another address. A font comes through `next/font`.
2. **Scripts**: write components as usual. No `<script>` in the page, no `onclick="..."` as text, no script of another website: the browser runs none of them.
3. **Data**: the browser asks only `/api/...` of the dashboard. When a page needs the engine or another service, such as a console that tries out the API, a route of ours asks it. Don't add an address to the rule for it.
4. **Without a login**: a page that everybody may see, like `/invitation`, `/connect` or `/welcome`, is named in `isOpen()` in `proxy.ts` and ends there with `show(request)`, not with `NextResponse.next()`, or its scripts get no number.
5. **Never "static"**: `app/layout.tsx` makes every page for its visit. A page that sets `dynamic = "force-static"` stays without a number, and nothing on it works.
6. **Test**: add a line to `PAGES` in [`tests/browser/pages.browser.ts`](tests/browser/pages.browser.ts): the address, who opens it, and a text that is there when it works. A page without a line fails the test.

Links to other websites are fine: the rule is about what a page loads, not where a person goes.

### Replay System
- **The graph**: the record first, then each step linked to the one before it.
- **Details**: a click on a step opens a panel with its status, its time, and everything it stored as JSON. A recommendation says that the AI saw no free text, such as a note. The first JUDGE step also shows the text that
  goes to the language model, line by line.

## Project Structure

```
dashboard/
├── app/
│   ├── (analyst)/            # Pages behind the login; its layout.tsx checks the person
│   │   ├── page.tsx          # Main dashboard (globe + feed)
│   │   ├── investigate/[id]/ # Investigation replay page
│   │   ├── apps/             # Apps, keys, limits and settings. Only for the admin
│   │   ├── people/           # Analysts, their apps, invitations. Only for the admin
│   │   └── error.tsx         # Takes the place of a page that fails
│   ├── login/page.tsx        # Login UI
│   ├── invitation/page.tsx   # Where the link of an invitation leads
│   ├── welcome/              # The landing page and its styles. Without a login
│   ├── connect/              # How to connect: the quickstart with the console, and [doc]/ for docs/api/. Without a login
│   ├── api/invitation/       # The same, without a login
│   ├── api/console/          # A question to the engine with a test key, without a login
│   ├── api/people/           # People: list, invite, new link, apps, remove
│   ├── api/auth/             # Sign in, sign out
│   ├── api/logs/             # The data: feed, and one investigation
│   ├── api/unreviewed/       # How many allowed actions were never reviewed
│   ├── api/apps/             # Apps: list, add, keys, limits, settings
│   └── layout.tsx            # Root layout with fonts
├── components/               # Globe, feed, investigation graph, "Access denied"; connect/: docs as pages, and the console
├── lib/
│   ├── auth.ts               # Login settings
│   ├── access.ts             # Who is logged in, what may they see, and the one way to the cases
│   ├── browser.ts            # The mark and the login limit of a known browser
│   ├── limit.ts              # So many tries in 10 seconds
│   ├── console.ts            # The one way from the dashboard to the engine: test keys only
│   ├── testKey.ts            # What a test key looks like
│   ├── docs.ts, docs.json    # The docs of "How to connect", and their copy
│   ├── measured.json         # The landing page's numbers, copied from the attack study
│   ├── rule.ts               # What a browser may load for a page: our own files
│   ├── person.ts             # What a person sends: verdict and lift. Which pages may send at all
│   ├── apps.ts               # The one place that reads and changes apps and people (server only)
│   ├── people.ts             # Invitations: makes the link, and takes its password
│   ├── settings.ts           # An app's settings as a text, and the menu for how strict
│   ├── records.ts            # What a record looks like, and the SQL of its summary
│   ├── text.ts               # Any value as a text that can be shown
│   ├── database.ts           # Postgres (server only)
│   ├── authClient.ts         # Login calls from the browser
│   └── usePolling.ts         # Asks for new data every 2 seconds, or less often
├── scripts/set-password.mjs  # Makes a new password for an analyst
├── scripts/copy-docs.mjs     # Makes lib/docs.json from docs/, and lib/measured.json from the attack study
├── tests/                    # Login and data routes, on the local stack. browser/: the built pages in Firefox and Chromium
├── DESIGN.md                 # The look and the words of the landing page
├── public/font-licences.txt  # The licence of the three fonts (SIL Open Font License 1.1)
├── proxy.ts                  # Sends visitors without a session to the login page, and gives each page its number
└── Dockerfile
```

## Run it

It starts with the rest of the stack: [the README at the top](../../README.md). The commands below run there too.

**Make a password** (shown once; it also ends that analyst's open sessions):
```bash
docker compose exec dashboard node scripts/set-password.mjs analyst@example.com
```

**Add an analyst**: on the page **PEOPLE**. **Add an admin** with this command, then make their password. The email in small letters:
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

**The built pages in Firefox and Chromium** (about a minute): opens every page, lists what it asks for, logs in, and watches the feed. It builds the dashboard first, and Playwright's own browsers are needed once:
```bash
npx playwright install chromium firefox
npx pnpm@10.34.10 run test:browser
```

Every pull request runs all of this ([the checks](../../engine/docs/testing.md#required-checks)).

## Settings

`compose.yaml` sets them; [.env.example](.env.example) explains them for running it another way.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Postgres, with the login `sentinel_dashboard` |
| `BETTER_AUTH_SECRET` | Signs the login cookies |
| `BETTER_AUTH_URL` | The address analysts open |
| `BETTER_AUTH_TRUSTED_ORIGINS` | Other addresses that may log in |
| `SENTINEL_ENGINE_URL` | The engine, for the console only. Without it the console says that Sentinel gave no answer |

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
