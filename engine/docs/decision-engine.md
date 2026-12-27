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
ALLOW, and the answer says mode `CHALLENGE`. Nothing else changes: the session keeps its own mode and trust, because both also set the limit for a
BLOCK, and the block may come from someone else's session.

### Trusted sessions
From a trust score of 0.75 on (`TRUSTED_THRESHOLD`), in either mode: the limits are wider, the typing risk counts ×0.8
and the identity weight ×0.6. An identity risk of 0.9 or more, or a BLOCK, sets the trust back to zero.

### Cold start
- While a user's typing model has learned fewer than 50 windows, an ALLOW becomes a CHALLENGE unless the session has new
  typing windows ([learning-safety.md](learning-safety.md)).
- **Typing risk counts only partly at first**: it is multiplied by `√(time × count)`, where time is seconds since the
  first typing window / 20 and count is windows / 15 (`KEYBOARD_TIME_MATURITY`, `KEYBOARD_COUNT_MATURITY`), each at
  most 1.

### Strikes
With 3 or more strikes the answer is BLOCK. Every 10 seconds take away 0.5, at most 3 per evaluation.

| What | Strikes |
|---|---|
| BLOCK | 2 |
| CHALLENGE with strange typing on an unknown device | 1 |
| Any other CHALLENGE: missing proof, one sign, or strange typing on a known device | 0 |
| More than 10 batch numbers skipped | 0.5 |

Only a session's own strikes can block it. They follow the user on one device in another way: until they have faded (20 seconds per
strike, at most 24 hours), a new session there gets CHALLENGE instead of ALLOW. Any session can name the owner's device, so what
happened in it must not block the owner. Sessions without a device share nothing.

A batch that the engine refused for the rate limit doesn't count as skipped.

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
*   **Mouse rules**: a stroke that breaks a fixed limit gives mouse risk 1.0 and a BLOCK, whatever the other signals say.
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

*   **Identity**: meant to notice typing that is not the user's. Its effect is not proven. It needs at least 3 typing
    windows in the session. Its confidence is what it learned:
    windows / 150 (`IDENTITY_MODEL_SAMPLES_REQUIRED`), at most 1. With a confidence of 0.6 or more, a risk of 0.95 or more
    is a BLOCK on an unknown device, and a CHALLENGE on a known one. With less, a risk of 0.98 or more is a CHALLENGE, once the session has had an ALLOW.

## Weighted SUM Fusion Formula

The final risk score uses a **Weighted SUM Fusion** approach. Each component's risk is multiplied by its weight, and the results are summed and clamped to [0.0, 1.0]. So several weak signals together can pass a limit that none passes alone.

```
final_risk = clamp(
    keyboard_risk × W_kb +
    mouse_risk × W_ms +
    navigator_risk × W_nav +
    identity_risk × confidence × W_id × √confidence,
    0.0, 1.0
)
```

| Component | Weight (NORMAL) | Weight (CHALLENGE) |
|-----------|-----------------|-------------------|
| Keyboard  | 0.70            | 0.85              |
| Mouse     | 0.90            | 1.00              |
| Navigator | 1.00            | 1.00              |
| Identity  | 0.65            | 0.85              |

*Keyboard risk is the typing risk after the reduction above. Mouse risk is `max(rules, share of clicks without
movement)`. In a trusted session, keyboard counts ×0.8 and identity ×0.6.*

## What it takes to BLOCK

The sum decides between ALLOW and CHALLENGE. **It alone never blocks** (FR-006): a person can cause one strange sign. `BLOCK` needs one
of these, and the first that applies is saved as the reason of the block:

| Reason | Blocks |
|---|---|
| `strikes` | Alone, from 3 strikes on |
| `robot_mouse` | Alone: a stroke no hand makes, such as a perfectly straight line. The mouse rules answer only yes or no |
| `forbidden_action` | Alone: the context rule |
| `typing` | Alone on an unknown device, when it contradicts the user's identity model, or its weighted risk passes the limit for BLOCK. On a known device never: the typing model is too strict with its own user (P-039) |
| `clicks_without_movement` | Only with another sign |
| `mouse_jump` | Only with another sign |
| `impossible_travel` | Only with another sign. A VPN looks the same |

Two signs agree when each has a weighted risk of 0.50 or more. Then both are the reason, as in `clicks_without_movement, typing`. An
unknown device is missing proof, no sign. These rules were chosen, not measured; the numbers come with M3.

## Risk Fusion & Decision Lifecycle

```mermaid
flowchart TD
    Start[Evaluate Request] --> Collect[Collect Latest Risks]
    
    Collect --> TeleportCheck[Share of clicks without movement]
    TeleportCheck --> KeyboardGate[Apply Keyboard Confidence Gating]
    KeyboardGate --> IdentityRisk[Compute Identity Risk]
    
    IdentityRisk --> Rules{Fixed rules below}
    Rules -- one applies --> Done[BLOCK or CHALLENGE]
    Rules -- none --> TrustAdjust[Trusted session: other limits and weights]
    TrustAdjust --> Fusion[Weighted SUM Fusion]
    
    Fusion --> RiskScore[Final Risk Score]
    
    RiskScore --> DecisionGate{Decision Thresholds}
    
    DecisionGate -- Low Risk --> Cold{"Typing model below 50 windows,<br/>and no new typing?"}
    Cold -- No --> Allow[ALLOW]
    Cold -- Yes --> Challenge
    DecisionGate -- Higher Risk --> Challenge[CHALLENGE]
    DecisionGate -- "Two signs agree, or one that is no accident" --> Block[BLOCK]
    
    Allow --> AllowPost["Learning, if allowed<br/>Audit log"]
    Challenge --> ChallengePost["Mode CHALLENGE, a strike only for strange typing on an unknown device<br/>Typing learned only below 50 windows<br/>Audit log"]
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
    NavCheck -- No --> IdentityCheck{"Identity Risk >= 0.95<br/>AND Confidence >= 0.6?"}
    
    IdentityCheck -- Yes --> BlockIdentity["Unknown device: BLOCK<br/>Known device: CHALLENGE"]
    IdentityCheck -- No --> ImmatureGuard{"Identity Risk >= 0.98<br/>AND Confidence < 0.6,<br/>after a first ALLOW?"}
    
    ImmatureGuard -- Yes --> ChallengeImmature["CHALLENGE<br/>Immature Identity Guard"]
    ImmatureGuard -- No --> SoftFusion[Proceed to Weighted SUM Fusion]
    
    SoftFusion --> MaxRisk[Compute Final Risk]
    
    MaxRisk --> DecisionGate{Final Risk}
    
    DecisionGate -- Low --> Allow[ALLOW]
    DecisionGate -- Higher --> Challenge[CHALLENGE]
    DecisionGate -- "Two signs agree, or one that is no accident" --> BlockSoft[BLOCK]
```

**Limits:**
The last column is only for `typing` on an unknown device; else a higher risk is a CHALLENGE too.

| Mode      | ALLOW         | CHALLENGE        | BLOCK        |
|-----------|---------------|------------------|--------------|
| NORMAL    | risk < 0.50   | 0.50 ≤ risk < 0.85 | risk ≥ 0.85 |
| CHALLENGE | risk < 0.40   | 0.40 ≤ risk < 0.75 | risk ≥ 0.75 |
| Trusted session, either mode | risk < 0.60   | 0.60 ≤ risk < 0.92 | risk ≥ 0.92 |
