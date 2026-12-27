# Learning Safety & Anti-Poisoning

The engine's models learn while they are used. Whoever can feed them bad data can teach them that an attack is normal
(poisoning). This page says when the engine learns and when it doesn't. How well this holds against an attacker is not
measured yet.

## The Poisoning Problem

In a naive online system, every new data point updates the model.
*   *Attack scenario*: a bot types like the user at first, then changes its timing a little with every action. A model
    that learns from everything drifts along.

## The Rules

The engine learns only from windows of typing that belong to an accepted decision, with one exception at the start. The
price: it gets to know some users more slowly.

### 1. HST Learning (Anomaly Baseline)
The HST (Half-Space Trees) model learns what "normal" typing looks like. It has a **cold-start-aware mode gate**:

```
Fewer than 50 windows learned: after ALLOW or CHALLENGE, in any mode
After that:                    after ALLOW, in NORMAL mode
```

At the start, an action without a new window of typing gets a CHALLENGE, so that there is typing to learn from. This goes
on until the model has learned 50 windows, which takes about 300 keystrokes in one session, in batches of any size (P-037).

The risk of a window is its place among the scores of the windows learned before. The first 50 windows have no scores that
count, so until window 51 is learned the raw score is the risk (PRIV-1). The model then judges its own user strictly
(P-039).

After an ALLOW, nothing is learned while learning is suspended (point 4).

### 2. Identity Learning (Per-User Profile)
This model is meant to learn how one user types. Its effect is not proven: no test or number shows it yet (P-003). It may
learn only when all of this is true:

```
ShouldLearn = (Mode == "NORMAL") ∧
              (LearningNotSuspended) ∧
              (NavigatorRisk < 0.5) ∧
              (TrustScore ≥ 0.65) ∧
              (ConsecutiveAllows ≥ 5) ∧
              (ContextStable for 30s)
```

It learns at most the latest 5 windows.

### 3. Concurrent Safety
Model updates use a version check and retries (`learn_with_retry`):
1. Load model from Postgres with its current `feature_window_count` and version.
2. Apply `learn_one()` for each feature window.
3. Save back with an incremented count, using a conditional update that fails if another worker changed the model concurrently.
4. On conflict, start again from step 1, at most 3 tries in all.

An update that fails 3 times is not made. The same goes for one that starts while the same model is being updated.

### 4. Learning Suspension
A navigator risk of 0.85 or more suspends learning after an ALLOW for 30 seconds. Each new one starts the 30
seconds again.

## The Same Batch Sent Again

The API refuses it with a 400 (`batch_id` must rise), so it is not scored and not learned.
That is not a BLOCK; the session goes on.
