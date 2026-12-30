# Sentinel Auditor API

**Reviews what the engine decided: policy search, then a recommendation by language models. Fixed rules decide what follows**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.127-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)](https://python.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)

## What It Is For

A fixed rule such as "block above $10k" knows nothing about the case. The auditor looks up the policies that fit a flagged
record and lets a language model judge it: a small model for a plain case, a larger one for a hard case. Written rules decide which is which.

**How good the verdicts are is not measured yet**, and neither is whether a text in a record can still sway a real model. The cases and the tool
for it are in [`eval/auditor/`](../../eval/auditor/README.md); the numbers come with issue 28, which needs a Groq key.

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
        GW[Worker: one record at a time, in turns]:::security
        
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
    I -->|policies, plain case| J
    I -->|policies, hard case| C
    J -->|answer thrown away| C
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
| **Triage** | Python (`triage.py`) | Clears a quiet record of a customer, and a first login that was proven with a code, without a model ([when exactly](#what-is-cleared-without-a-review)). For the rest, search terms are made from the facts of the record. |
| **Intel** | MiniLM (local) | Searches the policies in Postgres (pgvector). The model runs in the container; nothing is sent out. |
| **Judge** | `openai/gpt-oss-20b` (Groq) | The answer for a plain case, ALLOW or BLOCK, with the policies found. |
| **CISO** | `openai/gpt-oss-120b` (Groq) | The answer for a hard case, or when the Judge's answer was thrown away. |
| **Fixed rules** | Python (`main.py`) | Turn the answer into one result in `auditor.reviews`. No result changes anybody's access (D-060). |

## Core Features

### What a review ends in
Every reviewed record gets exactly one row in `auditor.reviews`. The auditor's login can add a row, not change one.

| `outcome` | When |
|---|---|
| `RECOMMENDED` | The AI answered exactly `ALLOW` or `BLOCK`. That word is the `recommendation` |
| `NOT_REVIEWED` | Nobody looked at it: [too many of one user waited](#too-many-records-of-one-user), or the auditor was away for a day and the engine had allowed it without any sign. Never the same as cleared |
| `WAITS_FOR_PERSON` | An answer that was cut off; two answers in a row that aren't in the agreed form; 3 failed tries; no Groq key; or a record that is too large (over 64,000 characters) or has the wrong form |
| `CLEARED` | A quiet record of a customer in an ordinary situation, or their first login on a new device after they proved it, see below. No AI was asked |

**Nothing here sets, lengthens or lifts a block**: the engine keeps its blocks in `engine.blocks`, which the auditor's login can't read or
change. It may ask for the reason of one block, see below. A block ends by itself after an hour.

### What is cleared without a review
Most records are quiet, and asking a model about each would cost money and time. So a record is cleared when **all** of this is true (`is_harmless` in
`triage.py`, D-072):

| Fact | Cleared only when | Because |
|---|---|---|
| Engine | ALLOW or CHALLENGE, a risk from 0 to below 0.5, no signs | Every block gets its review |
| Role | exactly `customer` | Most policies are about staff |
| Country | known to be none that a policy names as sanctioned (`unknown` and `private` pass) | AML-03 forbids it whatever the engine says |
| Action | not one that a policy names, however it is written (`Payment Approval`, `payment_approval`) | Limits, roles, second proof and hours belong to these actions. A customer who does a staff action is forbidden too |
| Session | at most 8 hours old | SESSION-05 |

- **A fact that is missing or in another form means a review**, not a pass. A record that is too large for a model is checked in the same way, then waits for a person.
- Countries, actions and hours are read from the policies' own text (`policies.py`), so there is no second list. A policy that is worded differently can break
  that; a test checks what is found.
- **Checked** on 105,840 made-up quiet records: a policy forbids 68,304, and all of them reach a review; before, none did (`f0bf7eb`,
  `eval/auditor/tests/test_quiet_records.py`).
- **The price**: quiet records of staff reach a model too, and count towards the 5 reviews per user and minute. In the example cases, 5 of 156 were cleared before, and 1 is now.
  Real traffic was not measured.
- **An app that calls its customers something else than `customer`** gets every record reviewed.
- **A review is still only a recommendation.** No fixed rule forbids a sanctioned country: a model reads the policy, and may get it wrong.

### A first login on a new device
Every new device starts with a CHALLENGE, the sign `unknown_device` and a risk of 0.5. When the same session is allowed later, the device was proven with a code in
between, and the login ended well. Then no model is asked for the login (issue 45, D-074). All of this has to be true:

- **The action is `Login`**, in any spelling such as `login` or `LOG_IN`. What is done after it is reviewed as on any other day, also in the same session: a program with a stolen code clicks like a phone, and it is
  the withdrawal that matters. An app that calls its login something else gets each one reviewed. Neither the app nor the engine says which actions are sensitive, so every other name counts as one.
  **The other way round too: whatever an app sends as `Login` is cleared after a proof, a withdrawal as well.** Nothing here can notice it. So the app's server has to set the name, never the page.
- The only signs are `unknown_device` and `mouse_teleportation`, which every tap on a phone gives. The engine counts both as answered by the code. The login asked
  again after the code counts too, when the engine allowed it with a risk under 0.5.
- Role, country, action and age of the session are as in the table above. So what a policy may forbid is reviewed, however well it ended.
- The engine blocked nothing in the session.

**Without a code it is reviewed**: a stranger with the right password stops at exactly this place. The auditor looks at once, after 1 minute and after 10; then the record gets its
review as any other. Until then its case has no result. The auditor can't read the engine's records. It may ask the database one question about a session, and gets yes or no
(`db/migrations/0011_new_device_proven.sql`).

**At `/v1` only an ALLOW of the login itself counts**, not one of another action in the session: that one may take a weaker proof, such as an email code (`0016_contract.sql`). Nor one that was given for a typed sentence, which says nothing about who typed it (`0018_typed_sentence.sql`).

**A login with a name that the app doesn't know** (`"user": null` at `/v1`) comes under one fixed name, `sentinel:no-account`. Nobody can type a code for it, so it is reviewed at once, and all of an app's together get the
5 reviews per minute of one user. Anybody can cause such logins: 3,000 of them, one minute at an app's limit, delayed the case behind them by 0.9 seconds (172 before this rule; fixed answers instead of a model).
Those over the limit wait in the queue, until there are [too many](#too-many-records-of-one-user).

### Too many records of one user
5 reviews a minute, and anybody can cause more. The engine's hourly job gives the waiting records an end (`engine.end_waiting()` in `db/migrations/0020_data_has_an_end.sql`):

- **Blocks, challenges and allowed actions are counted apart**, here and in the 5 reviews a minute. So what was refused never pushes out what was let in.
- **It doesn't delay it either**, under the same name or under many others: [everybody takes turns](#whose-turn-it-is). After 10 failed logins for each of 40 names the withdrawal is the 2nd review by the AI; before issue 76 it was the 201st
  (`attacks/security/test_flood.py` on `3aa21a3`, fixed answers instead of a model).
- **Of one user of an app at most 300 of each wait**, an hour of reviews. Those with the highest risk stay, among equal ones the oldest. Of the allowed ones first those with a sign stay, then every action that isn't called `Login`: nothing here knows which of them move money.
- **The rest becomes one case for a person**, with the number of records: "2,700 records of this user could not be reviewed in time ... none was cleared". When they were allowed the case says that. Each of the others says `NOT_REVIEWED` and names that case. More of the same in the
  next hour adds to it, unless a person has judged it.
- **After 24 hours** without a review a record goes to a person by itself; more than 5 of one user are one case. Only what the engine allowed without any sign becomes `NOT_REVIEWED` without a case: every ordinary request waits here too, and after a day without the auditor
  nobody could find an attack between them. **So that is what an outage of a day costs**: an allowed action that a policy names, but that had no sign, is then marked and not shown to anybody. The dashboard says [how many there were](../dashboard/README.md#5-log-feed) in the last 7 days.

**What a real attack hidden in such a flood looks like to the analyst**:
- *It was let in*, say a withdrawal after a stolen code, behind hundreds of failed logins: it keeps its place and is reviewed among the first, whoever's name the logins were in (`attacks/security/test_flood.py`). It waits longer only when many allowed actions with a sign were there before it, [and never without end](#whose-turn-it-is).
- *It was refused like the flood*: with a higher risk it is among the 300. Otherwise it can be one of the rest: marked "NOT REVIEWED", with the engine's own answer, kept for its 90 days. The analyst sees one case that says how many there were and that an attack can hide among them.
- *The thief is inside and floods with allowed actions*: over 300 of them are one case that says so. The withdrawal can be one of its records.

The dashboard has no list of those records yet; each carries the case's number in its reason.

**Whose code it was is not known**: the engine also allows the session when *another* session of the same user proved the same device in between. The case says so, and names every sign the record had. To tell them apart the engine would have to
write down which session was proven.

**What ordinary use costs**, on 61 records that the real engine wrote (`eval/auditor/engine-records.json`; one person's recorded typing, made-up mouse and taps: examples, no rates).
Counted by `tests/test_first_login.py` with fixed answers. Each review was one call:

| Use | Records | Reviewed before | Now |
|---|---|---|---|
| First login with a code, on a laptop (2 people) | 6 | 2 | 0 |
| First login with a password manager | 3 | 1 | 0 |
| First login on a touch screen | 3 | 3 | 1 |
| Second visit, on a laptop or with a password manager | 4 | 0 | 0 |
| Visits 3 to 20 | 36 | 7 | 7 |
| Second visit on a touch screen | 3 | 3 | 3 |
| A VPN that moves the user to another continent | 3 | 2 | 2 |
| A device that is strict after somebody else's block | 3 | 1 | 1 |
| **All** | **61** | **19** | **14** |

The other 14 are left as they are: the withdrawal in a first visit on a phone is reviewed, the engine allowed the visits with a typing sign, and every later login on a touch screen still costs three calls. Whether to clear those is the developer's choice (D-074).

### The signs
`agents/signs.py` explains every word that the engine can write in `anomaly_vectors`: 23 today, and `infra_mismatch`, which only versions before M1 wrote and the policies still name. The model
gets the whole list. `eval/auditor/tests/test_signs.py` reads the engine's code and fails when a word is on one side only.

- **What was missing** (`unknown_device`, `strict_device`, `unreadable_typing`, `no_input`) and **Sentinel's own faults** (`damaged_model`, `storage_unreachable`) are no signs of an attack. They
  don't count as signs in the rules for hard cases, and no policy is searched for them.
- **Why the engine blocked** (`robot_mouse`, `strikes` or `forbidden_action`) is kept with the block, not in the record. The auditor asks the database for the reason of the block that
  was saved with this record (`db/migrations/0012_block_reason.sql`), and the model gets it as `block_reason`. No such block, or a word that isn't in our list, such as the pair of signs that blocked before issue 42: "not known". The same test compares these words.

### What a model gets
Two texts (`agents/judge.py`, `agents/record.py`). The first has our instructions and the policies, and nothing from the record. The second is one
block with the facts of the record, between `<record>` and `</record>`:

- **In it**: weekday and time, role, age of the session, second proof, country, the names of service and action, listed details such as amount,
  currency and the number of earlier payments, the engine's decision, risk and signs, and the reason of a block. The browser is told in our own words: a common browser, an
  automated program, or not known.
- **Not in it**: the network address, city, user ID, session and device numbers, the target of the action, and every free text, such as a note, a recipient
  or a reason. A detail that isn't in the list in `record.py` is left out, whatever it is called. **An app that sends other details needs them added there.**
- **Each value is checked**: a number is a number, a country has two letters, a name has at most 60 letters, digits, spaces, `_` or `-`. Anything else
  becomes "(left out: not in the expected form)". `<`, `>` and everything that isn't plain ASCII are written as codes, so nothing can end the block.
- **What it costs**: a note can also hold a clue, and the model doesn't get it. Issue 28 measures what that does to the answers.
- **What stays open**: the names of actions, roles and services come from the connected app as they are. Up to 60 characters of an order would fit in one.
  They stay inside the block, but whether a model obeys them is not tested. A person's name, a phone number or a street would get through there as well:
  **the connected app must not put personal data in these names.**

Open a case in the dashboard and click the first JUDGE step: it shows both texts, exactly as they are sent.

### What an answer must look like
One JSON object with exactly the keys `decision` (`ALLOW` or `BLOCK`), `policies` (at least one number of a policy that was shown, each once) and `reason`,
which names no policy that wasn't shown. Groq is asked to enforce that form, and `read_answer` checks it again. The model isn't asked how sure it is.
- In another form, or refused by Groq for its form: thrown away, and the larger model is asked, once. Then a person.
- Cut off (`finish_reason` is anything but `stop`): a person, at once, even when the text looks whole.

### Hard cases
The larger model is asked at once when one of these is true. They use only what the engine measured and the second proof (`why_hard` in `judge.py`):
- the engine blocked with fewer than two signs; what was only missing, such as a known device, is none
- a risk of 0.7 or more without any sign
- a strong sign (travel, network, broken policy, typing anomaly, clicks without movement, a jump of the cursor), but a risk below 0.5 or an ALLOW
- the engine blocked in spite of a second proof

### Taking new records
- A trigger on `engine.audit_logs` copies a new record into `auditor.review_queue` (`db/migrations/0005_review_queue.sql`,
  `0007_reviews.sql`). A record added with `needs_review = false` is not queued.
- **Order**: [in turns](#whose-turn-it-is).
- **Apps**: one auditor reviews for all apps. Each result and each trace gets the app of the record's row, never of what the record says. The model isn't told the app.
- **Limit**: per user of an app in 60 seconds, 5 reviews of blocks, 5 of challenges and 5 of allowed actions, so at most 15 with one auditor, as in `compose.yaml`. Several at once can go a few
  over it, because a review counts only when it has ended: two did 6 + 6 in a test, four did 8 + 8. What is over it stays in the queue until its turn; nothing is dropped.
  They are counted apart, so a user's other records can't delay the review of their block, and failed logins under the same name hardly delay that of a withdrawal. A 6th block in a minute does wait.
- **Upper end per app**: 20 records of one app in 60 seconds, or `AUDITOR_REVIEWS_PER_MINUTE`. **So an app costs at most 28,800 reviews by the AI a day**, and up to twice as many calls, because a hard case or a thrown-away answer asks the larger model. A review that fails and is tried again counts again.
  At the upper end the app's records wait, and other apps go on. Only the app's quiet ones are still looked at, because most of them need no AI. Two auditors that ask at the same moment can go a few over it.
  20 is more than the 15 that one user can cause, so one name alone can't use up an app's minute.
- **Errors**: a failed review is tried again after 30 and then 60 seconds, 3 tries in all. Then it waits for a person. A missing
  Groq key is not tried again. The case shows the kind of the error, not its text, which could quote the record or the model (P-059).
- During its review a record stays in the queue, locked, so a second auditor takes another one. Stopped during a review? The
  lock ends with the connection, and the review starts again from the beginning. Its trace then shows the first steps twice.
- Stopped after the result, but before the record left the queue? It is taken out without a second review.
- Records that arrive while the auditor is down wait for it. Empty queue: it looks again after 1 second.
- Nothing outside the database can start a review: the HTTP API has only a health check.

### Whose turn it is
One line for all let failed logins with many invented names go before the withdrawal that mattered (issue 76, D-145). Now three things take turns (`Turns`, `PLACE` and `CLAIM` in `agents/reviews.py`):

1. **Apps.** The one whose last turn is longest ago.
2. **In an app, four lanes**: blocks, challenges, allowed actions with a sign, and allowed ones without. Every second turn is for a block, because that is what a person most wants to see explained. The others go to the lane whose last turn is longest ago.
3. **In a lane, users, by rounds.** Before each look the new records get the number of their round. A user has one record in each round, the oldest first, and whoever comes joins the round after the one that is on. So a round that has begun gets no longer, and a new name doesn't get before somebody who was there first.
   One exception: the round that is on is known only to the auditor that works on it. After a restart, or with several auditors, new names can come before others for a while. The bound below still holds.
   **Every 4th review of a lane is for the record that is there longest** and wasn't tried yet, whatever its round.

- **How long a record can wait** (`tests/test_waiting_ends.py` plays random queues with attackers in them and checks it for every record):
  - Once it has its round, a record gets its first review after at most **4 times as many reviews of its lane as older records wait there, and 4 more**. Nothing that comes later changes that: no other name, no other app, and no later record of the same user.
  - The oldest record of a user is much closer: at most two of each other user who waits already, and a third more for the 4th ones.
  - A lane gets at least every 6th turn of its app while other lanes have records, a block every 2nd. With n apps that have records, each gets every n-th turn.
  - These are reviews, not minutes. A user who had 5 in the last minute is passed over until that is over, an app at its upper end waits for its next minute, and a try that failed counts as a review. A quick look that only puts a record back, to wait for a code or for room, doesn't count. What waits for 24 hours still ends [as before](#too-many-records-of-one-user).
- **What a block waits**: behind 100 names with one record in each kind it is the 201st review, 10 minutes at 20 a minute. With equal turns it was the 301st, 15 minutes. Before issue 76 it was the 101st, with no upper end.
- **Behind blocks of the same user** the limit of 5 a minute counts: 30 blocked sessions made the real one wait 6 to 8 minutes (`4e204f0`, [measured](../../attacks/security/RESULT.md#priv-29-junk-requests-hold-up-real-reviews)). The block itself holds meanwhile.
- **What a withdrawal with a sign waits** there: all of them, because it has only every 6th turn. Behind 60 names in each kind 180 reviews came before it, 9 minutes; before a block it would be 120.
- **A turn** is one review by the AI, or 20 records that needed none, about a second. With one record per turn the ordinary requests would pile up during a flood; without an end they would hold up everybody else.
- **Rounds are numbers, not times**, so a clock that is set right changes no order. Where a time counts (5 per user, the upper end, when a record is due), one that lies in the future is not believed.
- **At the upper end** a quiet record that needs the AI is marked and passed over. It keeps its round, so it comes first when there is room again.
- **Whose turn it is among apps and lanes stays in memory.** After a restart everybody is equal again. The rounds are in the queue.
- **When a choice fails**, that lane has had its turn, so the others go on. When giving out the rounds fails, the records that have one are still reviewed. A lane that took long to find nothing rests for ten times as long: when one user at the limit has 800,000 records there, one look takes 0.6 seconds.
- **What it costs**, with 800,000 waiting records of 1,200 users, on a laptop with other work: 5 ms for a choice in the middle, 43 ms at most. Giving out the rounds took at most 1.8 seconds before a review, and 129 to 185 such looks for all 800,000. Measured once more on the joined code (issue 74, `b079c0b`, load of about 6): 3 ms in the middle and 35 ms at most, but 188 ms once in 150 while rounds were given out. What caused that one is not known. Giving out the rounds took at most 0.83 seconds, in 150 looks.
- **The update that brings the rounds** (0022) keeps the engine from adding records while it builds indexes: up to 5.8 seconds with 800,000 waiting records. The engine gives up after 2, so decisions get `503 not_kept` for some seconds. That is safe, but **update at a quiet time**.

### RAG Policy Retrieval
- HuggingFace MiniLM embeddings. The model is in the image at a fixed version, so running it needs no download
- The policies are in `agents/policies.py`. At every start the auditor makes `auditor.documents` match them
- pgvector search: per search term, the two nearest policies with a cosine similarity over 0.3. With one, the rule about sanctioned countries was missed (P-057)
- The search terms come from the facts above, not from a model. A high risk together with a sign that policies name has a term of its own (P-058)
- This holds for records that reach the search, which a cleared one doesn't. In 151,200 made-up combinations of these facts, 192 were cleared, and no policy forbids those. For the
  other 151,008, every policy that forbids the record was found (`f0bf7eb`, `eval/auditor/tests/test_policy_search.py`; needs the embedding model, not run on GitHub)
- **The names of the action and the role go into the search as the app sends them.** A text in such a name decides what its own two terms find. It can't take away what the other facts find
- STD-00, which every review gets too, is for cases that no other policy decides: weigh the facts as a whole
- The policies are always shown in the same order, so the same record gives the same request (P-047)

### Resilience Patterns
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
    "reason": "TRANSFER-02: More than $10,000 without a second proof.",
    "policies": ["TRANSFER-02"],
    "answers": [{"model": "openai/gpt-oss-20b", "text": "...", "thrown_away": null}]
  }
}
```

They are rows in `auditor.agent_traces`, so any tool that reads Postgres can use them.

## Project Structure

```
api/
├── main.py              # FastAPI app, the worker that takes new records, orchestrator
├── agents/
│   ├── triage.py        # What is cleared without a review, search terms
│   ├── record.py        # The facts a model gets, and the marked block
│   ├── signs.py         # Every word the engine writes as a sign, and what it means
│   ├── intel.py         # Policy search with pgvector
│   ├── policies.py      # The policies, and storing them at the start
│   ├── judge.py         # The instructions, hard cases, the checked answer
│   ├── model.py         # The only place that talks to Groq, and the choice of models
│   ├── reviews.py       # The queue, and the one result of each record
│   ├── utils.py         # Embeddings, traces
│   └── database.py      # Postgres connection
├── setup/               # By hand: made-up audit logs, and a check of the key and the models
├── tests/               # On the local stack, without a Groq key
├── Dockerfile           # Python 3.13 slim image, with the embedding model
├── mypy.ini             # Rules of the type check
├── requirements.txt
└── requirements.dev.txt # The same, plus the tests and the type check
```

## Run it

It starts with the rest of the stack: [the README at the top](../../README.md). To have flagged records reviewed, put your
own Groq key in `.env` as `GROQ_API_KEY` and run `docker compose up --wait` again. The facts above are then sent to Groq.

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

`compose.yaml` sets the first five, all but the first of them from the `.env` at the top.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Postgres, with the login `sentinel_auditor` |
| `GROQ_API_KEY` | Optional: your key for the hosted language models |
| `AUDITOR_SMALL_MODEL`, `AUDITOR_LARGE_MODEL` | Optional: other models. They have to support Groq's [structured outputs](https://console.groq.com/docs/structured-outputs) in strict mode. The defaults are in `agents/model.py`: what Groq named as replacements when it ended the Llama models (P-046, D-070) |
| `AUDITOR_REVIEWS_PER_MINUTE` | Optional: how many records of one app the AI gets in a minute, a whole number from 1 on. The default is 20. With anything else the auditor doesn't start |
| `EMBEDDING_MODEL` | Folder of the embedding model; set in the image. Without it, the model is downloaded at the first start |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |

## Technology Stack

- **Runtime**: Python 3.13, FastAPI, Uvicorn
- **Inference**: Groq, with its own Python package
- **Embeddings**: sentence-transformers (MiniLM-L6-v2)
- **Vector Store**: Postgres with the pgvector extension
- **Container**: Docker, Docker Compose
