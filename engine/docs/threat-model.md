# Threat Model

Which attacks the engine is aimed at, what the code does about each, and what is out of scope. **No detection rate is
measured yet**: "aimed at" is not "stops". The measured attacks come with M3 ([plan](../../docs/remaster-plan.md)).

## Threat Categories

### 1. Automated Bots (The "Script Kiddie")
*   **Attack**: Simple scripts using Selenium, Playwright, or PyAutoGUI to perform actions.
*   **Characteristics**: Perfect straight-line mouse movements, instant keystrokes (0ms dwell time), fixed timing intervals, cursor teleportation (click events with no preceding mouse movement).
*   **What the code does**:
    *   **Mouse rules** (`PhysicsMouseModel`): fixed limits for straightness and regularity of a stroke. A level or upright line is no sign of a robot,
        because the edge of the screen makes one too (D-073). **So the simplest bot, which moves level, pauses, and moves upright, reaches any target without being
        noticed by its mouse**, also with exactly even steps, unless its clock is nearly perfect (a spread under 0.02 ms). On an unknown device it still needs the app's proof. On the
        owner's known device, or with a copied number of it (below), it gets an ALLOW if it types nothing and makes no other sign.
    *   **Clicks without movement**: fewer than 3 MOVE events before a CLICK. The share of such clicks is a risk of its
        own, from the second click on. Alone it is no BLOCK, because the Enter key does the same.
    *   **Jump of the cursor**: a step faster than a hand can make. It is no BLOCK either, also not together with such clicks (D-073). A bot that does
        both is asked for proof until it has one.
    *   **Typing model** (`KeyboardAnomalyModel`): scores how much typing differs from what the user's model learned.

### 1a. Callers who are not the app
*   **Attack**: sending events or questions straight to the engine, for any user, in any session.
*   **What the code does**: without the key of an app every request but `/health` is refused, and nothing is stored. The app starts each session
    for one user and one device, and the engine refuses any other in it. No page in a browser may call.
*   **Someone who reads Redis** sees marks for the keys that are down. To find a key they would have to send key ups into that same session and see
    which one fits. That needs the app key, which is not in Redis, and the session's own user (D-063, D-064).
*   **A key for tests** gets fixed answers and reaches nothing real: no app is served, so a read or write of the storage is an error (`v1/trial.py`). Left in a real app it lets nobody in,
    because its usual answer is CHALLENGE; put in `.env` as the first app's key, it changes nothing (P-106).
*   **What the app must do**: check its own login on every request it passes on, and take the user, the device and the session from there, never
    from the page. The engine can't check this: it believes the user and the device the app names. An app that passes on a user name from the page
    lets anyone act as anyone. It must also never treat a refusal as "Sentinel is down" ([why](sentinel_middleware.md#a-refusal-is-not-a-missing-answer)).
*   **What stays**: someone who is logged in to the app can still send invented events *through* it. The key shows which app asks, not that a
    person typed (P-012, #89). *A limit*: whoever has the key can speak for every user of that app, so it stays on the app's server.

### 1b. One app reaching another one's data
*   **Attack**: an app uses its own good key and another app's user, device or session names; or our own code forgets to ask for the right app.
*   **What the code does**: the key decides the app, never the request. Every row and every name in Redis carries it, and Postgres checks a second time
    ([how](storage.md#two-apps-in-one-database)). Each app has its own limits per second and at most 30 of the engine's 40 threads. The engine
    is one process, though: an app that floods it, also with refused requests, makes the others' answers slower.
*   **What stays**: two apps that both wait on a part that hangs can use up all threads (#91). A flood of one app slows the others (#95). All apps share one
    Redis: one that keeps starting sessions for new users can still fill it, more slowly. That is #84. Sessions without a user can't: each app has a part of its own for them (D-133). *A limit*: someone who runs their own code as the engine can name any app.
*   **A stolen key** works until the admin revokes it, and up to 60 seconds longer. While Postgres is away nobody can revoke one, but then no key works for longer than 60 seconds either.

### 2. Replay Attacks
*   **Attack**: Recording a real human's session and replaying it later to bypass behavioral checks.
*   **Characteristics**: Valid "human" data, but identical to a previous session.
*   **What the code does**:
    *   **Batch order**: `batch_id` must rise within a session. A repeated or older batch is refused with a 400.
    *   **Repeated evaluation**: an `eval_id` that was already answered is not evaluated again, for 60 seconds. Its answer is only given to the same
        question; another one gets a 409.

### 3. Mimicry / Generative Bots
*   **Attack**: Advanced AI (e.g., generative adversarial networks) treating mouse generation as a pathfinding problem to "look human."
*   **Characteristics**: Smooth curves, variable timing.
*   **What the code does**: both models compare the typing with that user's, and a long strange run asks for proof. How well that tells
    people apart is not proven (P-003).

### 4. Model Poisoning
*   **Attack**: teaching the owner's model someone else's typing, at once or slowly.
*   **What the code does**: it learns only on a proven device or in a proven session, only after an ALLOW without a bad sign, and never from a run of
    strange typing ([learning-safety.md](learning-safety.md)).

### 5. Taking over an account
*   **Attack**: someone logged in as the owner, for example with a stolen password, on their own device, tries to move money or to become trusted.
*   **What the code does**: a device is known only after the app's own second proof. Until then the answer is never ALLOW, whatever is typed, left out or asked
    before, and nothing is learned. Measured on 10 test accounts, all taught from one recording:
    [RESULT.md](../../attacks/security/RESULT.md).
*   **What the app must do**: report only a real second proof, never the password. The engine believes it.
*   **The user is exchanged after the login** (`/v1`): a session that starts before a login belongs to the first user who logs in or passes a proof in it, and to no other after that. Before it only
    the login can be asked about, nothing is learned, and a block counts whatever name is tried next.
*   **A thief with the mailbox** (`/v1`): a proof that only some actions take opens only those. The device becomes known only by a proof that every action of the app takes.
*   **A typed sentence instead of a code** (`/v1`): anybody can type it, also a thief or a program that reads the page. So it opens one harmless action once, and no big one gets easier by it. *Left*: an app that marks a harmful action as harmless; the database refuses only names that sound like money, a payout method, email or a login.
*   **What stays**:
    *   *A limit*: whoever also gets the second proof (a stolen code, a tricked owner) is the owner to the engine. So is whoever sits at the owner's known device
        and types like people in general.
    *   Someone who uses the same session within 5 minutes after the owner's proof is answered by it (#93). After that they are judged as on any known device, also
        when the device is strict.
    *   **Impossible travel is easy to avoid** (#90). With a copied number, 20 steps of 95 miles, a second apart, got 20 ALLOWs (reviewer of PR 40, `81fe86b`): each is
        under the 100 miles that don't count, and each moves the last place. From 3,000 miles away, 12 hours without the owner are enough. A VPN near the
        owner does it at once, and that is a limit. Far away *and* clicking without movement was a BLOCK for a while and is a CHALLENGE now, because the owner can cause both.
    *   **A copied device number.** With the password and that number, someone is at the owner's device as far as the engine can tell: ALLOW on the first
        question, and a young model learns from them (P-072, #88). A bot with that number passes as well, if it moves level and upright (D-073, #89). So the number must be random, made by the app's server, and out of reach of scripts in the page
        ([guide](sentinel_middleware.md#41a-start-a-session)). *A limit*: the engine can't see whether the app does that, nor whether a code was used twice, was
        made for another login, or came from a second factor that the thief set up a minute ago.
    *   A bot on the owner's own device is allowed until about 145 keys look strange **in one session** (#89). Whoever logs in again before that is never stopped
        by typing: 64 of 64 sessions with 100 or 140 keys were allowed, 0 of 64 with 300
        ([how measured](../../specs/002-security-fixes/issues/23-proof/results.md#logging-in-again-before-the-run-is-long-enough)). A bot that only moves the
        mouse is always allowed there.
    *   An unknown user agent is only noted in the audit log.

### 6. Bad Input
*   **Attack**: requests made to break something: hidden characters, nonsense dates, huge texts or batches.
*   **What the code does**: refuses them before anything is stored ([limits](api.md#3-limits)). A user has at most 20
    sessions at a time. An app may start 20 sessions a second (chosen, not measured), so very many accounts can still fill Redis, only more slowly (#84). Then
    nobody gets an ALLOW, attackers and owners alike. Without an account nobody can (D-133): sessions before a login share a fixed part for each app. Under a flood honest visitors can lose a session that they
    didn't use for a while, or have to try again; [how many](storage.md#sessions-before-a-login). Refused requests don't count for the rate limit: it belongs to a
    session, and a refused request has none that can be trusted. Counting them would let someone use up another's limit.

### 6a. A part that is down
*   **Attack**: asking while Redis or Postgres is stopped, slow, full, or fails for a moment; or sending two requests at the same moment.
*   **What the code does**: no ALLOW without everything it rests on, and one request at a time for each session
    ([how](architecture.md#when-redis-or-postgres-is-away)).
*   **What stays**: while Redis is away no speed limit counts, so whoever has the app key can add records without one (#95). *A limit, and chosen*: while a part is down, owners are asked for
    a proof or get no answer.

### 7. Locking the owner out
*   **Attack**: getting blocked on purpose under someone else's user ID.
*   **What the code does**: a block stops only its own session. The limit per user never refuses the first request of a session in a second.
    Strikes and blocks of other sessions only turn ALLOW into CHALLENGE. Batches refused because someone else used up the limit give no strikes. Only a proof adds a
    device, so sessions on other devices can't push out the owner's. Typing and travel never block. A question before a login doesn't count for the user it names, because anybody can name anybody.
*   **What stays**:
    *   Whoever is logged in as the owner *and* knows the name of the owner's device can make that device strict for 24 hours (#94).
        The owner's sessions there then get CHALLENGE instead of ALLOW until a code is typed: one code per login, no BLOCK. A login that already has a proof isn't asked.
    *   The same person can move the device's last place (#90). The owner at home may then be asked for a code, never blocked for it: at
        most one per visit in the try of the reviewer of PR 40 (`81fe86b`), none while the owner logs in every 20 minutes.
    *   With several sessions sending all the time, someone logged in as the owner can use up the limit per user (#94). The owner's app then loses
        typing data: 188 of 390 batches in the test of the reviewer of PR 38 (`9822a91`). The owner was still allowed.

### 8. Getting around a block
*   **Attack**: starting a new session after a BLOCK.
*   **What the code does**: on the same device, CHALLENGE instead of ALLOW for 24 hours. On any other device, a proof as always. After a BLOCK, with
    good typing (before: reviewer of PR 38, `9822a91`; now: `test_after_a_block_another_device_name_or_none_never_gets_an_allow`):

    | New session | New user, before → now | User with a known device, before → now |
    |---|---|---|
    | Same device | CHALLENGE → CHALLENGE | CHALLENGE → CHALLENGE |
    | Another device name | **ALLOW** → CHALLENGE | CHALLENGE → CHALLENGE |
    | No device | **ALLOW** → CHALLENGE | **ALLOW** → CHALLENGE |

*   **What stays**: whoever names another device that the *user has proven* is not strict there. That takes a copy of its number, see 5.
*   **Filling the memory so that the blocked session ends**: gives nothing. The block is read from Postgres, so the old number stays refused and the device strict (issue 78, `engine/tests/v1/test_room_before_login.py`).
*   **With Redis away** a blocked session stays BLOCK: the block is read from Postgres (issue 25, `engine/tests/test_part_down.py`).

### 9. A false name for an action
*   **Attack**: a withdrawal that reaches Sentinel as `Login`. After a code, also a stolen one, the Auditor clears a login without a review, clicks without movement included ([when](../../auditor/api/README.md#a-first-login-on-a-new-device)).
*   **At `/v1`**: only the names in the app's settings count, `login` can't be asked about after the login, and no other name may look like it. An app can still call its withdrawal by the name of another action of its own.
*   **At `/evaluate`**: nothing against it, until it is taken away (#97). `action_type` is a text of the app, which the engine only stores. The engine's own answer doesn't depend on it.
*   **What the app has to do**: its server sets the name from what it is about to do, and never takes it from the page.

### 10. Learning from the answers
*   **Attack**: finding out which accounts exist, or what to change to be let in.
*   **What the code does** (`/v1`): a login with a name that the app doesn't know gets the same form of answer as a real one on a new device. Reasons and errors are fixed words and never repeat what was sent.
*   **What the app has to do**: not show the reasons, and take as long for an unknown name as for a real one.
*   **What stays**: *a limit*: a real name whose device is known, or strict, gets another answer; that takes the owner's device number. Anybody can cause logins with invented names: 5 of an app's are reviewed per minute. Of the rest at most 300 wait, and the others become one case for a person ([what an attack hidden there looks like](../../auditor/api/README.md#too-many-records-of-one-user)).

### 11. A model written into the database
*   **Attack**: somebody who can write to `engine.user_behavior_models` puts a pickled object there that runs their code in the engine, or gives a user another one's typing.
*   **What the code does**: the engine opens only what it signed itself, for this app and this user (D-087). Anything else is a damaged model: its user is asked for a proof.
*   **What stays**: an older model of the same user, put back with its signature, is opened (#96). It is one that this user taught. *A limit*: whoever has the engine's environment has the key.

### 12. Deleting an account to wipe the trace
*   **Attack**: a thief who took over an account lets the app delete it.
*   **What the code does**: the records stay 90 days without the person, with the answer and the reasons, and a block runs to its end.
*   **What stays**: *a limit, and what deleting means*: nobody can say any more *whose* account it was, except the app with the `reference` it kept. The devices are gone too, so a new account of that name is asked for a proof.

## What stays, with a date

What someone could still fix has an issue and a day by which we want it done. The days are targets, not promises (D-156). What is marked *a limit* above has none: no code of ours can remove it, or it was chosen.

| Issue | What stays | By |
|---|---|---|
| #83 | The payouts app must not repeat the old demo app's holes (P-006 to P-009) | 2027-01-08 |
| #84 | Many accounts together fill the memory (PRIV-22) | 2027-01-15 |
| #85 | Strangers' wrong passwords keep staff out of the dashboard (PRIV-16), and use up the tries of the console | 2027-01-15 |
| #86 | One visitor's largest batches slow everybody (P-143) | 2027-01-15 |
| #91 | Two apps that wait use up all threads | 2027-01-15 |
| #93 | The 5 minutes after a proof belong to whoever uses the session | 2027-01-15 |
| #95 | No speed limit while Redis is away, and one app's flood slows the others | 2027-01-15 |
| #97 | `/evaluate` and the other old addresses, after the payouts app uses `/v1` | 2027-01-15 |
| #87 | Honest mouse movements that still block (P-091, P-084) | 2027-02-19 |
| #88 | A young model learns from a stranger (P-072) | 2027-02-19 |
| #89 | Made-up and replayed behaviour (P-012), a robot that moves level and upright, and logging in again before 145 strange keys. Can only get harder | 2027-02-19 |
| #90 | An impossible journey in small steps, and the last place moved by someone else | 2027-02-19 |
| #94 | Someone logged in as the owner makes the owner's device strict, or uses up the limit per user | 2027-02-19 |
| #92 | The dashboard's server can act as an admin | 2027-03-12 |
| #96 | An older signed model of the same user, put back | 2027-03-12 |

## Enforcement Pipeline

When Sentinel issues a BLOCK:
1.  **Block**: this session is blocked for an hour, in `engine.blocks`. Other sessions of the user go on; those on the same device are
    strict for 24 hours.
2.  **Audit log**: The evaluation result is written to Postgres in the same statement, for the Auditor (a trigger copies it into the queue `auditor.review_queue`).
3.  **Agent review**: The Auditor's pipeline (Triage → Intel → Judge or CISO) reviews the event against the policies and recommends ALLOW or BLOCK. The language model gets listed facts in a marked block, no free text, address, name or email ([what a model gets](../../auditor/api/README.md#what-a-model-gets)). Whether a real model can still be swayed is not measured. Without a Groq key, or with an answer that isn't in the agreed form, the case waits for a person.
4.  **No effect on the block**: whatever the AI answers, the block stays as the engine set it and ends after an hour.
5.  **Only a person lifts it earlier**: an admin with an open login, through one function in Postgres that checks the login itself. The logins of the engine and the auditor can't call it.
    *   **What stays**: whoever controls the dashboard's server, or has its database password, can use or make an admin's login, and lift blocks in that name (D-086, #92). Since issue 58 they can also make and revoke keys of every app and change its limits and settings (D-115). Each change is written down, under the name whose login was used.
    *   A user who talks an admin into a lift gets a session that starts over: trust 0, no proof, and every rule holds again.

## Non-Goals

*   **Malware Detection**: Sentinel cannot detect if the user's machine is infected with malware that does not touch the input.
*   **Pixel-Perfect Botting**: If a bot creates a hardware-level USB signal that perfectly replicates a specific human's physical hand motion, Sentinel can't be expected to notice it.

## Assumptions

*   **Secure Transport**: We assume TLS between the app's backend and the engine. The app key crosses that connection.
*   **Client Integrity**: We assume the client-side JavaScript is not fully reverse-engineered to suppress all events.

## Failure Modes

*   **False Positive (Type I)**: A legitimate user is challenged or blocked.
    *   A medium risk gives a CHALLENGE, not a BLOCK. What the challenge is, is up to the app: its own second proof. Every user meets it once per
        device.
*   **False Negative (Type II)**: An attacker is ALLOWED.
    *   Sentinel is one layer, next to passwords, a second factor and limits of the app. The Auditor also reviews allowed
        records with a risk of 0.5 or more or with anomalies, except a login on a new device that a code has proven.
