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

`/evaluate` answers `BANNED` as mode for a user with an active ban.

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
A CHALLENGE adds 1 strike to the session and a BLOCK 2. Every 10 seconds take away 0.5, at most 3 per evaluation. With 3
or more strikes the answer is BLOCK.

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
*   **Mouse rules**: a stroke that breaks a fixed limit, or only clicks without movement, gives mouse risk 1.0 and a
    BLOCK, whatever the other signals say.
*   **Clicks without movement**: fewer than 3 MOVE events before a CLICK. The share of such clicks counts from the second
    click on.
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
    is a BLOCK. With less, a risk of 0.98 or more is a CHALLENGE, once the session has had an ALLOW.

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
    DecisionGate -- Medium Risk --> Challenge[CHALLENGE]
    DecisionGate -- High Risk --> Block[BLOCK]
    
    Allow --> AllowPost["Learning, if allowed<br/>Audit log"]
    Challenge --> ChallengePost["Mode CHALLENGE, 1 strike<br/>Typing learned only below 50 windows<br/>Audit log"]
    Block --> BlockPost["2 strikes, trust to zero<br/>5-minute ban<br/>Audit log"]
```

## Override & Priority Rules

```mermaid 
flowchart TD
    Start[Evaluate Request] --> StrikeCheck{"Strikes >= 3?"}
    
    StrikeCheck -- Yes --> BlockStrikes["BLOCK<br/>Strike Limit"]
    StrikeCheck -- No --> PhysicsCheck{"Mouse Risk >= 0.999?"}
    
    PhysicsCheck -- Yes --> BlockPhysics["BLOCK<br/>Mouse rule"]
    PhysicsCheck -- No --> NavCheck{"Navigator Decision == BLOCK?"}
    
    NavCheck -- Yes --> BlockNav["BLOCK<br/>Context rule"]
    NavCheck -- No --> IdentityCheck{"Identity Risk >= 0.95<br/>AND Confidence >= 0.6?"}
    
    IdentityCheck -- Yes --> BlockIdentity["BLOCK<br/>Identity Contradiction"]
    IdentityCheck -- No --> ImmatureGuard{"Identity Risk >= 0.98<br/>AND Confidence < 0.6,<br/>after a first ALLOW?"}
    
    ImmatureGuard -- Yes --> ChallengeImmature["CHALLENGE<br/>Immature Identity Guard"]
    ImmatureGuard -- No --> SoftFusion[Proceed to Weighted SUM Fusion]
    
    SoftFusion --> MaxRisk[Compute Final Risk]
    
    MaxRisk --> DecisionGate{Final Risk}
    
    DecisionGate -- Low --> Allow[ALLOW]
    DecisionGate -- Medium --> Challenge[CHALLENGE]
    DecisionGate -- High --> BlockSoft[BLOCK]
```

**Limits:**
| Mode      | ALLOW         | CHALLENGE        | BLOCK        |
|-----------|---------------|------------------|--------------|
| NORMAL    | risk < 0.50   | 0.50 ≤ risk < 0.85 | risk ≥ 0.85 |
| CHALLENGE | risk < 0.40   | 0.40 ≤ risk < 0.75 | risk ≥ 0.75 |
| Trusted session, either mode | risk < 0.60   | 0.60 ≤ risk < 0.92 | risk ≥ 0.92 |
