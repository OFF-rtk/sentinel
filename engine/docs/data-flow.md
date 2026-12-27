# Data Flow Architecture

How an event gets from the user's hand to a decision.

## 1. Telemetry Ingestion
**File**: `main.py` (FastAPI)

The app's backend starts a session with `POST /sessions`. Data then enters via `POST /stream/mouse` or `POST /stream/keyboard`.
*   **Who asks**: without the app key a request gets a 401 before its body is read. A session nobody started gets a 404, and one that
    belongs to another user a 403.
*   **Validation**: Pydantic schemas (`KeyboardStreamPayload`, `MouseStreamPayload`) check types, sizes and
    characters. What is outside the [limits](api.md#3-limits) gets 422, a body over 1 MB gets 413, and nothing is stored.
*   **Batch order**: `batch_id` must be higher than the last one of the session. The same or an older one gets a 400.
    A gap of up to 10 is accepted; a larger one clears the typing or mouse state collected so far, and costs half a strike. Batches refused for the rate limit
    are not part of a gap.
*   **State**: the Orchestrator processes each batch against the state in Redis. What the next typing window or mouse stroke
    needs waits there.

## 2. Feature Extraction
**File**: `core/processors/`

*   **Keyboard**: windows of 50 keystrokes. After the first one, a new one follows every 5 keystrokes of the session. The
    size of a batch makes no difference: typing goes on from one batch to the next (P-037). A held key counts from its
    first key down. A key down without its key up is dropped after 50 keystrokes.
    A window counts only if at least 40 of its 50 keystrokes are complete key presses, down and up again (PRIV-23).
    Per window: mean and standard deviation of the dwell time
    (key down to key up) and of the flight time (key up to the next key down), and the share of corrections.
*   **What is kept of a key**: its times, and whether it is a correction (Backspace or Delete). While a key is down, a mark
    stands for it, so that its key up can be found. The mark is made with a random secret of the running engine, and is
    different in every session (D-063).
*   **Fading**: a bad typing score fades by the engine's clock. Only the time between two events comes from the client (PRIV-28).
*   **Mouse**: strokes. Per stroke: speed (mean, standard deviation, highest 95th percentile), angle, curvature,
    efficiency, path length, distance from a straight line, regularity of the timing, and the number of segments.

## 3. Model Scoring
**File**: `core/models/`

The feature vector is passed to multiple models:
*   **Mouse rules**: `PhysicsMouseModel.score_one()` compares a stroke with fixed limits. Tier 1 gives risk 1 at once
    (such as a long, perfectly straight stroke). Tier 2 adds up smaller signs, and tier 3 gives risk 1 from 0.7 on.
*   **Clicks without movement**: fewer than 3 MOVE events before a CLICK counts as a jump. From 2 clicks on, the share of
    such clicks is a risk.
*   **HST Anomaly**: River Half-Space Trees (`KeyboardAnomalyModel`) score each typing window against what the user's
    model learned. One per user, in Postgres.
*   **Identity**: a second model per user, meant to tell the user's typing from someone else's. Its effect is not proven
    (P-003). It scores the latest 3 to 5 typing windows of the session and takes the average. Its confidence is meant to
    grow with what it learned: windows / 150, at most 1.

## 4. Orchestration
**File**: `core/orchestrator.py`

The `SentinelOrchestrator` class manages the lifecycle:
*   Retrieves the current `SessionState` from Redis (optimistic locking via WATCH/MULTI/EXEC).
*   Computes `NavigatorPolicyEngine` risk from the context of the request (such as a new device).
*   Applies keyboard confidence gating (geometric mean of time and count maturity).
*   Evaluates hard-block priority chain: strikes ≥ 3 → mouse rule → navigator BLOCK → identity contradiction → immature identity guard (a CHALLENGE).
*   Fuses remaining signals using Weighted SUM (keyboard + mouse + navigator + identity, clamped to [0.0, 1.0]).
*   Updates trust score using the linear delta stabilizer.

## 5. Learning
**Files**: `persistence/model_store.py`, `core/orchestrator.py`

*   **HST, first 50 windows**: an action without new typing windows gets a CHALLENGE instead of an ALLOW. The model learns
    the session's windows after an ALLOW and after a CHALLENGE, in any mode. Until then every action needs a
    new window: 50 keystrokes for the first one of a session, then 5.
*   **HST after that**: learns only after an ALLOW in NORMAL mode.
*   **Identity**: has stricter conditions ([learning-safety.md](learning-safety.md)). Its effect is not proven (P-003).
*   After an ALLOW, neither learns while learning is suspended ([learning-safety.md](learning-safety.md)).
*   **Saving**: at once, with `learn_with_retry()`. A later BLOCK in the same session does not undo what was learned.

## 6. Decision Output

When `POST /evaluate` is called:
1.  Check the key, whose session it is, and the limit per second. A blocked session then gets BLOCK at once. A question already answered
    under its `eval_id` gets the same answer; another question with that `eval_id` gets a 409. Otherwise: read the session, typing and mouse state from Redis.
2.  Compute mouse teleportation ratio from click/move counters.
3.  Compute navigator risk via `NavigatorPolicyEngine.evaluate()`.
4.  Apply TOFU (Trust On First Use): a new device of a user without a remembered context adds no risk.
5.  Apply keyboard confidence gating (geometric mean).
6.  Check hard-block priority chain.
7.  Apply Weighted SUM Fusion across all four components.
8.  Compare **final risk** against mode-specific thresholds. A BLOCK also needs [the right signs](decision-engine.md#what-it-takes-to-block); without them a higher risk is a CHALLENGE:

    | Mode      | ALLOW         | CHALLENGE           | BLOCK        |
    |-----------|---------------|---------------------|--------------|
    | NORMAL    | risk < 0.50   | 0.50 ≤ risk < 0.85  | risk ≥ 0.85  |
    | CHALLENGE | risk < 0.40   | 0.40 ≤ risk < 0.75  | risk ≥ 0.75  |
    | Trusted*  | risk < 0.60   | 0.60 ≤ risk < 0.92  | risk ≥ 0.92  |

    *Trusted is not a mode: in either mode, a session with a trust score of 0.75 or more uses these limits.

9.  Apply HST cold start override (force CHALLENGE if <50 windows and no fresh typing data).
10. Update trust score, strikes, and mode.
11. Trigger selective learning (HST and identity) if conditions are met.
12. Save the audit record in the Postgres table `engine.audit_logs`. If that fails: 503, and no answer.
13. On BLOCK: the same statement adds the block of this session to `engine.blocks`, for an hour.
14. Return JSON: `{ "decision": "ALLOW|CHALLENGE|BLOCK", "risk": float, "mode": "NORMAL|CHALLENGE|BANNED", "ban_expires_in_seconds": int or null }`.
    The anomaly vectors are only in the audit log.
