# Learning Safety & Anti-Poisoning

The engine's models learn while they are used. Whoever can feed them bad data can teach them that an attack is normal
(poisoning). This page says when the engine learns and when it doesn't. How well this holds against an attacker is not
measured yet.

## The Poisoning Problem

In a naive online system, every new data point updates the model.
*   *Attack scenario*: a bot types like the user at first, then changes its timing a little with every action. A model
    that learns from everything drifts along.

## The Rules

The engine learns only from a person who has proven to be the owner, and only from typing that looks ordinary. The price: it gets to know some users
more slowly.

### 1. When it learns
All of this must be true:

- the device is known, or this session has the app's proof ([decision-engine.md](decision-engine.md#proof-how-a-device-becomes-known));
- the answer is an ALLOW without any bad sign: nothing missing, and the risk under the limit. **An ALLOW given only because of a fresh proof teaches
  nothing**, and neither does a CHALLENGE (PRIV-24);
- the session is in `NORMAL` mode. A young model, with fewer than 50 windows, may also learn in mode `CHALLENGE`;
- learning is not suspended (point 4).

**Typing from before a proof is dropped.** Else someone could type first, let the owner prove, and have their own typing learned.

**Windows that look strange wait.** While a run of high scores is open, its windows are not learned. An ordinary window ends the run, and then they are
learned with it. So nobody teaches the first part of a run before it is long enough to count.

At `/v1` the ALLOW also has to be a full one: not given for a typed sentence, no proof that only some actions take, and a full proof or a risk under 0.40 ([why](decision-engine.md#three-levels-for-v1)).

### 2. Two models, the same samples
The typing model (Half-Space Trees) and the identity model learn the same new windows, each once (FR-009, FR-011). Until issue 23 the identity model never
learned anything (PRIV-4). The effect of the identity model is not proven: no test or number shows it yet (P-003).

The risk of a window is its place among the scores learned before. The first 50 windows have no scores that count (PRIV-1), and a model judges
only from 100 on.

**Models from before these rules don't count.** Migration `0010` moved them to `engine.user_behavior_models_before_proof`, because some of them were taught by a
stranger, and then the owner looks strange and can't correct it (P-073). Every user's models start again with their first proven session.

**What stays open**: a model with fewer than 100 windows judges nobody, so whoever uses the owner's proven device, or a copy of its number, teaches it (P-072).
**After the update that is every user**, until they have typed about 550 keys. Someone there who types like people in general is allowed and learned
too. A bot there gets 2 answers per session before it is noticed, and is never noticed when it logs in again before about 145 keys; in our test it taught
the model nothing then ([threat-model.md](threat-model.md)).

### 3. Concurrent Safety
Model updates use a version check and retries (`learn_with_retry`):
1. Load model from Postgres with its current `feature_window_count` and version.
2. Apply `learn_one()` for each feature window.
3. Save back with an incremented count, using a conditional update that fails if another worker changed the model concurrently.
4. On conflict, start again from step 1, at most 3 tries in all.

An update that fails 3 times is not made. One that starts while the same model is being updated waits for it, up to 3 seconds. A model that can't be read
is never replaced by a new one, and the question it was needed for gets no ALLOW. A damaged one is replaced only after the app reported a proof
([storage.md](storage.md#when-models-are-read-and-written)).

### 4. Learning Suspension
A navigator risk of 0.85 or more suspends learning after an ALLOW for 30 seconds. Each new one starts the 30
seconds again.

## The Same Batch Sent Again

The API refuses it with a 400 (`batch_id` must rise), so it is not scored and not learned.
That is not a BLOCK; the session goes on.
