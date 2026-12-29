# The Sentinel Decision Engine 

How the engine turns signals into ALLOW, CHALLENGE or BLOCK. All numbers here were set by hand; none is backed by data
yet ([plan](../../docs/remaster-plan.md)). They are the constants at the top of `core/orchestrator.py`.

## Risk Philosophy: Time-Variant Trust

A good login 10 minutes ago doesn't show that it is still the same person. So each session has a trust score from 0.0
(no trust) to 1.0. It starts at zero, rises with low risk, falls with high risk, and fades while nothing is evaluated:
`trust × e^(−idle seconds / 300)`.

## Modes

A session is in one of two modes. They are not steps of trust; they say how strict the limits are.

| Mode | Entered | Left |
|---|---|---|
| `NORMAL` | At the start | On the first CHALLENGE |
| `CHALLENGE` | On a CHALLENGE | After 5 ALLOWs in a row and at least 20 seconds. In a trusted session: 3 ALLOWs and 10 seconds |

`/evaluate` answers `BANNED` as mode for a try in a blocked session.

**A strict device**: for 24 hours after a block, every session of the same user on the same device gets CHALLENGE where it would get
ALLOW, and the answer says mode `CHALLENGE`. Nothing else changes: the session keeps its own mode and trust, because
the block may come from someone else's session. A block that a person lifted no longer counts here. A proof answers it for the whole login, so one code is enough; the next login there is asked again.

### Trusted sessions
From a trust score of 0.75 on (`TRUSTED_THRESHOLD`), in either mode, and only on a known device: the limits are wider. Strange typing or a
BLOCK sets the trust back to zero. Trust grows only when there was new typing that looked ordinary, and is zero on a device nobody has proven.

### Proof: how a device becomes known
The app says that the user passed its own second proof ([api.md](api.md#report-the-apps-own-proof)). Nothing else makes a device known: not trust, not time,
and not being the first one of an account (D-066).

- **For 5 minutes** the proof answers every CHALLENGE of its session (`PROOF_ANSWERS_FOR`), so one code covers several actions. It never
  answers a BLOCK. A jump of the cursor that it answered is forgotten, else that one jump would ask for a code every 5 minutes (P-074). A robot's
  stroke is not forgotten.
- **For the whole session** it answers what comes from the device itself and would only ask again and again: clicks without movement
  (touch, the Enter key), typing that can't be read, and no input at all. It also answers that the device is strict.
  A BLOCK ends the proof: if the app keeps the session after the hour, it needs a new code.
- **From then on** the device is known. Later sessions there need no proof.

**At `/v1` the app says which proof it was**, and its settings which ones each action takes. A proof answers only for the actions that take it. It does all of the above only when **every** action of the app takes it;
otherwise it makes no device known, forgives no strike and teaches nothing, or somebody with the owner's mailbox could withdraw money after an email code (D-096).

**A typed sentence (`/v1`, D-107 to D-109)** turns one CHALLENGE into an ALLOW, for the same action and details, within 5 minutes after it was shown, and only for an action whose settings have `sentence`. It never overrides a BLOCK. Such an ALLOW is never a
full one: the session doesn't count as proven, the device stays unknown, nothing is learned, and the last place, the pause in learning, strict devices and missing batches stay as they were. The check is in `core/sentences.py`, the record says so in `typed_sentence`.

**At `/v1` only a full allow changes what counts later**: one with a full proof in the last 5 minutes, or with a risk under 0.40, and without a proof that only some actions take. One function says so, `Rules.every_action` in
`core/rules.py`; the place, trust, the end of the mode CHALLENGE, learning, jumps and missing batches all ask it ([the table](../../docs/api/settings.md#what-a-small-action-changes-for-a-big-one-nothing-that-makes-it-milder)).

### Three levels, for `/v1`
From which risk a proof is asked. Only this changes with a level: what is missing always asks for one, and what blocks always blocks (D-085, `core/rules.py`). `/evaluate` is always `normal`.

| Session | `strict` | `normal` | `relaxed` |
|---|---|---|---|
| Mode NORMAL, known device | 0.40 | 0.50 | 0.60 |
| Mode NORMAL, only a proof in this session | 0.40 | 0.50 | 0.50 |
| Mode CHALLENGE | 0.40 | 0.40 | 0.40 |
| Trusted, in either mode | 0.40 | 0.60 | 0.60 |

### What is missing asks for proof
Missing information never counts as good (FR-007). Each of these sets the risk to at least 0.50 and gives a CHALLENGE. The name is in the
record's anomaly vectors:

| Name | When |
|---|---|
| `unknown_device` | The device isn't known, or the session has none, and this session has no proof |
| `strict_device` | The device had a block in the last 24 hours, and this session has no proof |
| `unreadable_typing` | 50 keys or more came since the last usable window, but too few were complete presses for one (P-041) |
| `no_input` | Not one key or mouse event of this session arrived: there is no page, or its script is blocked |
| `damaged_model` | The user's stored model is damaged, and the app hasn't reported a proof since |
| `storage_unreachable` | Something the decision rests on couldn't be read or saved ([what then](architecture.md#when-redis-or-postgres-is-away)) |

The auditor explains every word of the anomaly vectors to its model. **A new word needs a line in `auditor/api/agents/signs.py`**; a test compares both.

Mouse events without typing on a known device are fine: a password manager looks like that. They earn no trust and teach nothing.

### Strange typing
The typing model gives each window a score, its place among the scores learned before. **A single high score says nothing**: an owner's own windows are above 0.75
about one time in four, by definition (P-039). What counts is a run:

- 20 windows in a row with 0.75 or more (`STRANGE_RUN`, `STRANGE_SCORE`), about 145 keys. One ordinary window ends the run.
- The run doesn't fade. Asking quickly or waiting doesn't change it (PRIV-35).
- A model judges only from 100 learned windows on (`JUDGES_FROM`).
- The same rule holds for the identity model, over the windows that wait to be learned. Its effect is not proven (P-003).

Typing risk is then 1, else 0. In our one recording of a person the longest such run of the owner is 16 windows, so the margin is thin;
16 of 16 made-up other typists reached 20 against a model that had learned the whole recording. That is the best case: over 20 models that knew less it was 60%
([research](../../specs/002-security-fixes/issues/23-proof/research.md)). Neither is a rate for real people. M3 measures.

The run belongs to one session. Whoever logs in again before about 145 keys starts a new one and is never stopped by typing
([numbers](../../specs/002-security-fixes/issues/23-proof/results.md#logging-in-again-before-the-run-is-long-enough)).

### Strikes
With 3 or more strikes the answer is BLOCK. Every 10 seconds take away 0.5, at most 3 per evaluation.

| What | Strikes |
|---|---|
| BLOCK | 2 |
| Any CHALLENGE: missing proof, strange typing, or one sign | 0 |
| More than 10 batch numbers skipped | 0.5 |

Only a session's own strikes can block it. They follow the user on one device in another way: until they have faded (20 seconds per
strike, at most 24 hours), a new session there gets CHALLENGE instead of ALLOW. Any session can name the owner's device, so what
happened in it must not block the owner. Sessions without a device share nothing.

A batch that the engine refused for the rate limit doesn't count as skipped.

**A full proof ends all strikes from before it**, and those of other sessions that make the device strict. When the app sends the same report again because the first try failed, only strikes from before that first try end (D-136). If some have faded in between, those were the oldest.
Three limits: a first try that the engine never knew of counts as new ([the same cases as after a lift](../../.claude/decisions.md#d-099-to-d-101-a-person-judges-a-case-and-lifts-a-block-as-built)); once more than 20 reports of a session were unsettled at the same time, every new code there ends only
strikes from before that moment, for as long as the session lasts, also when all reports are settled by then, so newer strikes can add up to a BLOCK; and only strikes are compared: a late repeat still ends the mode CHALLENGE and a jump of the cursor, whenever they came.

### After a person lifted a block
Ignoring the block is not enough: what led to it is still in the session, and the next question would block again (P-092). So once for each lifted block the session starts over (D-099):

| Forgotten | Stays |
|---|---|
| Strikes, mode, trust, ALLOWs in a row, proofs | Whose session it is, on which device, and whether its login worked |
| Typing and mouse from before the lift. The typing is never learned | Batch numbers, so an old batch can't be sent again. That some input had come, so `no_input` isn't asked |
| This session's part in making the device strict, in Redis and in Postgres, also for sessions that began meanwhile | Blocks and strikes of other sessions on the device, each until it ends or is lifted |
| Every kept answer from before the lift, 60 seconds at `/evaluate` and 5 minutes at `/v1`: the same question is judged anew | All records, the block's row, the models, the known devices, other apps |

- **A forbidden action stays forbidden**: asked again, it blocks again. A lift frees the session, not the action.
- **A lift is no proof**: on a device that nobody has proven, the user is asked for a new one.
- **What comes after the lift counts**: a new robot's line blocks again at once.
- **Limits**: a session that wasn't used for 30 minutes has ended, and a blocked one before a login sooner when [room is needed](storage.md#sessions-before-a-login). So after a later lift the user starts a new one; its device is no longer strict because of the lifted block. If Redis failed at the moment of the block, what comes between
  the lift and the next question is forgotten too, once.
- **An old proof that the app sends again after a lift stays ended**, wherever its first try failed: it is noted when it comes, before anything can fail, for as long as the session lasts. [The table of every case](../../.claude/decisions.md#d-099-to-d-101-a-person-judges-a-case-and-lifts-a-block-as-built).
  It counts as a new one only when the engine never knew of its first try: Redis was away or full, the report didn't reach this code, or it came through the older address, where a proof has no number.
- **A new code can be taken for an old one**, when its first report after the lift fails before the engine saw the lift (Postgres away, the session busy, the app's limit). Then the user is asked for another, which counts.

## Logic & Gating

### Trust Stabilizer
One evaluation moves the trust score only a little:

```
trust_delta = 0.12 × (0.5 - final_risk)
trust_score = clamp(trust_score + trust_delta, 0.0, 1.0)
```

This pushes trust up when risk is low (< 0.5) and down when risk is high (> 0.5). The step is at most 0.06.

### Gating Rules
Not all signals are equal.
*   **Mouse rules**: a stroke that breaks a fixed limit gives mouse risk 1.0 and a BLOCK, whatever the other signals say. Longer than 300 pixels and on
    average less than 0.2 pixels from a straight line is such a stroke, **unless it stays within 3 pixels of level or upright**: the edge of the
    screen holds the cursor, so there a hand makes such a line too (D-073). Then only 20 or more
    even steps on a nearly perfect clock (a spread under 0.02 ms) are a robot's. **So a simple robot that moves level, pauses, and moves upright isn't noticed by its
    mouse**: CHALLENGE on an unknown device, but ALLOW on the owner's device or with a copied number of it, if it shows no other sign. A stroke that ends on the pixel
    it began on is measured from that pixel.
*   **Jump of the cursor**: a step faster than 120 pixels per millisecond, the width of a full screen in one frame, is mouse risk
    1.0, but alone no BLOCK. In our recording of a real person the fastest step is 111.
*   **Clicks without movement**: fewer than 3 MOVE events before a CLICK. The share of such clicks counts from the second
    click on. Alone they are no BLOCK: the Enter key on a button makes such a click too (P-013).
*   **Context rule**: these pairs of `role` and `resource_target` give a BLOCK. The app chooses both texts; upper and lower
    case make no difference.

    | `role` is | and `resource_target` contains |
    |---|---|
    | `intern` | `prod` |
    | `viewer` | `admin` |
    | `analyst` | `secret` |

*   **Impossible travel**: the speed between this device's last allowed place and this one, 500 mph = risk 1.0. Under 100 miles it doesn't
    count, because the place of an address is often that wrong. The last place is kept for 25 hours. It asks for proof and never blocks. Needs the [location file](../assets/README.md).

## Weighted SUM Fusion Formula

The final risk score uses a **Weighted SUM Fusion** approach. Each component's risk is multiplied by its weight, and the results are summed and clamped to [0.0, 1.0]. So several weak signals together can pass a limit that none passes alone.

```
final_risk = clamp(
    keyboard_risk × W_kb +
    mouse_risk × W_ms +
    navigator_risk × W_nav,
    0.0, 1.0
)
```

| Component | Weight (NORMAL) | Weight (CHALLENGE) |
|-----------|-----------------|-------------------|
| Keyboard  | 0.70            | 0.85              |
| Mouse     | 0.90            | 1.00              |
| Navigator | 1.00            | 1.00              |

*Keyboard risk is 1 for strange typing of either model, else 0. Mouse risk is `max(rules, share of clicks without movement)`.*

## What it takes to BLOCK

The sum decides between ALLOW and CHALLENGE. **It never blocks** (FR-006, D-073), however many signs it adds up: a person can cause each of them. `BLOCK`
needs one of these, and the first that applies is saved as the reason of the block:

| Reason | Blocks |
|---|---|
| `strikes` | From 3 strikes on |
| `robot_mouse` | A stroke no hand makes, such as a perfectly straight line that is neither level nor upright. The mouse rules answer only yes or no |
| `forbidden_action` | The context rule |

**Clicks without movement, a jump of the cursor, strange typing and impossible travel never block**, on any device and in any combination. They ask for
proof. The owner may use a touch screen or the Enter key while a page hangs (P-078), have another keyboard, a phone or an injured hand (P-075), or a VPN (P-077).
Blocks from before issue 42 can still have the reason `clicks_without_movement, mouse_jump`.

**A person can still cause a BLOCK** by a few rare lines that count as a robot's: exactly 45 degrees, as the number pad as a mouse makes, or the edge of the
screen with one bump of 4 pixels up to about 0.2 pixels times the number of points: 4 to 7 pixels in a line of 40 points, 4 to 19 in one of 100 (P-091). These rules were chosen, not measured; the numbers come with M3.

## Risk Fusion & Decision Lifecycle

```mermaid
flowchart TD
    Start[Evaluate Request] --> Collect[Read the session, typing and mouse state]
    Collect --> Known{"Device known, or a proof in this session?"}
    Known -- No --> NoTrust["Trust 0, missing: unknown_device"] --> Rules
    Known -- Yes --> Rules{Fixed rules below}
    Rules -- one applies --> Block[BLOCK]
    Rules -- none --> Fusion["Weighted sum: strange typing, mouse, context"]
    Fusion --> Clean{"Nothing missing,<br/>and risk under the limit?"}
    Clean -- Yes --> Allow[ALLOW]
    Clean -- No --> Proof{"A proof in the last 5 minutes?"}
    Proof -- Yes --> AllowProof[ALLOW, nothing learned]
    Proof -- No --> Challenge[CHALLENGE]

    Allow --> AllowPost["Both models learn the new ordinary windows<br/>The last place is saved<br/>Audit log"]
    Challenge --> ChallengePost["Mode CHALLENGE, nothing learned, no strike<br/>Audit log"]
    Block --> BlockPost["2 strikes, trust to zero<br/>This session is blocked for an hour<br/>Block and audit log, saved together"]
```

## Override & Priority Rules

```mermaid 
flowchart TD
    Start[Evaluate Request] --> StrikeCheck{"Strikes >= 3?"}
    
    StrikeCheck -- Yes --> BlockStrikes["BLOCK<br/>Strike Limit"]
    StrikeCheck -- No --> PhysicsCheck{"Mouse rules >= 0.999, not by a jump alone?"}
    
    PhysicsCheck -- Yes --> BlockPhysics["BLOCK<br/>Mouse rule"]
    PhysicsCheck -- No --> NavCheck{"Navigator Decision == BLOCK?"}
    
    NavCheck -- Yes --> BlockNav["BLOCK<br/>Context rule"]
    NavCheck -- No --> SoftFusion["Weighted sum, and what is missing (above)"]
```

**Limits.** No risk is high enough for a BLOCK by itself.

| Mode      | ALLOW         | CHALLENGE    |
|-----------|---------------|--------------|
| NORMAL    | risk < 0.50   | risk ≥ 0.50  |
| CHALLENGE | risk < 0.40   | risk ≥ 0.40  |
| Trusted session on a known device, either mode | risk < 0.60   | risk ≥ 0.60 |
