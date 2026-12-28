# Data Flow Architecture

How an event gets from the user's hand to a decision.

## 1. Telemetry Ingestion
**File**: `main.py` (FastAPI)

The app's backend starts a session with `POST /sessions`. Data then enters via `POST /stream/mouse` or `POST /stream/keyboard`.
*   **Who asks**: without the key of an app a request gets a 401 before its body is read. A session nobody started gets a 404, and one that
    belongs to another user a 403.
*   **Validation**: Pydantic schemas (`KeyboardStreamPayload`, `MouseStreamPayload`) check types, sizes and
    characters. What is outside the [limits](api.md#3-limits) gets 422, a body over 1 MB gets 413, one that takes over 10 seconds gets 408, and nothing is stored.
*   **Batch order**: `batch_id` must be higher than the last one of the session. The same or an older one gets a 400.
    A gap of up to 10 is accepted; a larger one clears the typing or mouse state collected so far, and costs half a strike. Batches refused for the rate limit
    are not part of a gap.
*   **Through `/v1`** one batch holds keys and mouse, and is saved in one step: whole or not at all. The same batch again counts once. The number of a press stands in for the key's name and `Backspace` for a deletion,
    so the engine never hears which key it was, and a capital letter pairs its two events (D-088). Before a login no user's model is asked.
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
*   **Strange run**: how many windows in a row had a score of 0.75 or more. It counts windows, not time, so it neither fades nor depends on the size of
    the batches. The session's typing score, shown in the record, fades by the engine's clock (PRIV-28), once for the time that passed (P-071).
*   **Typing that can't be read**: when 50 keys bring no usable window, the session remembers it, and the next question asks for proof (P-041).
*   **Mouse**: strokes. Per stroke: speed (mean, standard deviation, highest 95th percentile), angle, curvature,
    efficiency, path length, distance from a straight line, whether it is level or upright (within 3 pixels), regularity of the timing, and the number of segments.

## 3. Model Scoring
**File**: `core/models/`

The feature vector is passed to multiple models:
*   **Mouse rules**: `PhysicsMouseModel.score_one()` compares a stroke with fixed limits. Tier 1 gives risk 1 at once
    (such as a long, perfectly straight stroke that is neither level nor upright, as the edge of the screen makes those). Tier 2 adds up smaller signs, and tier 3 gives risk 1 from 0.7 on.
*   **Clicks without movement**: fewer than 3 MOVE events before a CLICK counts as a jump. From 2 clicks on, the share of
    such clicks is a risk.
*   **HST Anomaly**: River Half-Space Trees (`KeyboardAnomalyModel`) score each typing window against what the user's
    model learned. One per user, in Postgres.
*   **Identity**: a second model per user, meant to tell the user's typing from someone else's. Its effect is not proven
    (P-003). It scores the windows that wait to be learned, by the same rule: 20 in a row are strange, from 100 learned windows on.

## 4. Orchestration
**File**: `core/orchestrator.py`

The `SentinelOrchestrator` class manages the lifecycle:
*   Retrieves the current `SessionState` from Redis, after taking the session's lock.
*   Computes `NavigatorPolicyEngine` risk from the context of the request (such as a new device).
*   Checks whether the device is known or this session has a proof. Without either there is no trust and no ALLOW.
*   Evaluates hard-block priority chain: strikes ≥ 3 → mouse rule → forbidden action.
*   Fuses remaining signals using Weighted SUM (strange typing + mouse + navigator, clamped to [0.0, 1.0]).
*   Updates trust score using the linear delta stabilizer.

## 5. Learning
**Files**: `persistence/model_store.py`, `core/orchestrator.py`

*   **When**: after an ALLOW without any bad sign, on a known device or in a proven session, and never before a login. What was typed before one is dropped at the login. Never after a CHALLENGE, and never from an open run of
    strange windows ([learning-safety.md](learning-safety.md)).
*   **What**: the typing model and the identity model learn the same new windows, each once.
*   **Saving**: right after the answer is recorded, with `learn_with_retry()`. If that fails, the answer stays and these windows are not learned. A later BLOCK in the same session does not undo what was learned.

## 6. Decision Output

When `POST /evaluate` or `POST /v1/decisions` is called (the second first takes the app's settings for the action, and the start of the session and its proofs from the session itself):
1.  Find the app of the key, then check the app's limit, whose session it is, and the limits of the session and the user. A blocked session then gets BLOCK at once. A question already answered
    under its `eval_id` gets the same answer; another question with that `eval_id` gets a 409. Otherwise: read the session, typing and mouse state from Redis.
2.  Compute mouse teleportation ratio from click/move counters.
3.  Compute navigator risk via `NavigatorPolicyEngine.evaluate()`.
4.  Look up whether the device is known. A proof in this session counts too.
5.  See whether the typing is strange: a run of 20 windows, by either model.
6.  Check hard-block priority chain.
7.  Apply Weighted SUM Fusion. What is missing (a known device, readable typing, any input) sets the risk to at least 0.50.
8.  Compare **final risk** against mode-specific thresholds. No risk alone is a BLOCK: that needs [the right signs](decision-engine.md#what-it-takes-to-block).

    | Mode      | ALLOW         | CHALLENGE    |
    |-----------|---------------|--------------|
    | NORMAL    | risk < 0.50   | risk ≥ 0.50  |
    | CHALLENGE | risk < 0.40   | risk ≥ 0.40  |
    | Trusted*  | risk < 0.60   | risk ≥ 0.60  |

    *Trusted is not a mode: in either mode, a session on a known device with a trust score of 0.75 or more uses these limits.

9.  A CHALLENGE becomes an ALLOW when the app reported a proof for this session in the last 5 minutes.
10. Update trust score, strikes, and mode.
11. Save the session in Redis, in one transaction. After any ALLOW with it: the device's place. If that fails: CHALLENGE, except for a BLOCK.
12. Save the audit record in the Postgres table `engine.audit_logs`. If that fails: 503, and no answer.
13. On BLOCK: the same statement adds the block of this session to `engine.blocks`, for an hour, unless a [person lifts it](storage.md#a-block-from-start-to-end) earlier.
14. After an ALLOW without a bad sign: both models learn the new windows.
15. Return JSON: `{ "decision": "ALLOW|CHALLENGE|BLOCK", "risk": float, "mode": "NORMAL|CHALLENGE|BANNED", "ban_expires_in_seconds": int or null }`.
    The anomaly vectors are only in the audit log.
