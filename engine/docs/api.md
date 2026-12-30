# Sentinel API Reference

**Base URL**: `http://127.0.0.1:8100` on the local stack (inside its container the engine listens on port 8000)
**Version**: 2.1.0

> **New apps use [`/v1`](../../docs/api/README.md)**: settings per action, sessions that start before a login, reasons, fixed error words, test keys. This page describes the older addresses. They stay as they
> are for now and come to the same decisions through the same code. A session that started at `/v1` without a user doesn't exist here (404) until its login. A [test key](../../docs/api/README.md#try-it-with-a-test-key) gets a `403` here.

## Who may call

**Only the backend of your app calls the engine, never a page in a browser** (D-055). Every request except `GET /health` carries a
key of the app:

```http
Authorization: Bearer <the app's key>
```

The key also says which app asks. Everything a request reads or writes belongs to that app: the same user name, device or session in another app is another one, and
a session of another app doesn't exist (404).

`scripts/create-env.sh` makes the first app's key and writes it to `.env`. More apps and keys: [one command](storage.md#apps-keys-and-limits). A new key works while the old one
still does; a revoked one stops within 60 seconds. Without a key that counts every address answers `401 Unauthorized`, before the body is read, and
nothing is stored. If the keys can't be checked, because Postgres is away for more than a minute, it is `503`. That includes `/docs` and `/openapi.json`. There is no CORS rule, so a browser refuses to let a page read an answer.

**The app checks the login, the engine doesn't.** The engine believes the user and the device the app names. So the app must check its own login on
every request it passes on, and take the user, the device and the session from there, never from the page.

## Start a session
`POST /sessions`, after the user logged in to your app:

```json
{ "user_id": "string", "device_id": "string, or left out when you don't know it" }
```

**Response**: `201 Created` with `{ "session_id": "ses_..." }`. The engine chooses the ID. Keep it on your server, in your own login session.
It ends 30 minutes after its last use.

A session belongs to that user and that device. Every batch and question in it is checked before anything is stored:

*   `404 Not Found`: nobody started this session, or it has ended. Start a new one, and count its batches from 1.
*   `403 Forbidden`: the session belongs to another user, or the question names another device. Leaving the device out of a question
    also counts as another one, when the session has one.
*   `503 Service Unavailable`: the storage can't be reached, or another request of this session takes too long. Nothing was kept. For batches and `POST /sessions` only.
*   `429 Too Many Requests` for `POST /sessions`: the app started more than 20 sessions in this second. Try again in the next one. The admin can change
    [an app's limits](storage.md#apps-keys-and-limits).

A user has at most 20 sessions. One more ends the one that wasn't used for the longest time; it then gets a 404 like any session that ended.

## Report the app's own proof
`POST /sessions/{session_id}/proof`, right after the user passed your app's own second proof, such as a one-time code:

```json
{ "user_id": "string" }
```

**Response**: `204 No Content`. The session's device is known from then on, and for 5 minutes the proof answers every CHALLENGE of this session
([what it does](decision-engine.md#proof-how-a-device-becomes-known)). Typing from before it is dropped, so it is never learned.

**Ask again with a new `eval_id`** after a proof. The old one gets its old answer, the CHALLENGE, for 60 seconds.

*   `404` and `403`: as above.
*   `409 Conflict`: the session is blocked. A proof doesn't end a block.
*   `429 Too Many Requests`: the app sent more than 20 proofs in this second, as many as it may start sessions. Send it again in the next one.
*   `503 Service Unavailable`: it could not be saved completely. Send it again. Until it worked, don't count on it: the session is not proven, but the device
    may be known already, when Postgres saved it and Redis then failed. That does no harm, because the user did pass the proof.

**Never report the password as a proof**, or that someone is logged in: whoever stole the password would then be the owner to the engine. The engine can't
check this.

## 1. Biometric Streaming

The app sends the events here while the user works. The engine processes each batch before it answers, and never returns
a decision here.

### 1.1 Keyboard Stream
`POST /stream/keyboard`

**Payload**:
```json
{
  "session_id": "ses_...",
  "user_id": "string",
  "batch_id": 1,
  "events": [
    { "key": "a", "event_type": "DOWN", "timestamp": 167888.12 },
    { "key": "a", "event_type": "UP", "timestamp": 167938.12 }
  ]
}
```

### 1.2 Mouse Stream
`POST /stream/mouse`

**Payload**:
```json
{
  "session_id": "ses_...",
  "user_id": "string",
  "batch_id": 1,
  "events": [
    { "x": 100, "y": 200, "event_type": "MOVE", "timestamp": 167899.22 },
    { "x": 150, "y": 250, "event_type": "CLICK", "timestamp": 167999.22 }
  ]
}
```

**Responses**:
*   `204 No Content`: Batch accepted.
*   `400 Bad Request`: `batch_id` is not higher than the last one of the session.
*   `413` and `422`: the request is refused, see [Limits](#3-limits).
*   `429 Too Many Requests`: more than 20 batches in a second for this session, keyboard and mouse together, 60 for the user, or 300 for the whole app.
*   `500 Internal Server Error`: the batch could not be processed.
*   `503 Service Unavailable`: the batch was not kept. A 204 means that it was.

> **Note**: `batch_id` starts at 1 or more and must rise, counted separately for keyboard and mouse. A gap of up to 10 is
> accepted; a larger one clears the state collected so far.

---

## 2. Risk Evaluation

Used synchronously at decision points (login, payment approval, admin actions).

### 2.1 Evaluate Risk
`POST /evaluate`

**Payload**:
```json
{
  "session_id": "ses_...",
  "request_context": {
    "ip_address": "203.0.113.45",
    "user_agent": "Mozilla/5.0 ...",
    "endpoint": "/api/payments/approve",
    "method": "POST",
    "user_id": "user-uuid"
  },
  "business_context": {
    "service": "vault_treasury",
    "action_type": "approve_payment",
    "resource_target": "payment-uuid",
    "transaction_details": { "amount": 5000, "currency": "USD" }
  },
  "role": "treasury_admin",
  "mfa_status": "verified",
  "session_start_time": 1708500000000,
  "client_fingerprint": { "device_id": "fp-uuid" },
  "eval_id": "eval-uuid"
}
```

**Response**:
```json
{
  "decision": "ALLOW | CHALLENGE | BLOCK",
  "risk": 0.15,
  "mode": "NORMAL | CHALLENGE | BANNED",
  "ban_expires_in_seconds": null
}
```

- A `BLOCK` stops this session for an hour. Other sessions of the user go on. A try in a blocked session gets `BLOCK` with risk 1.0, mode
  `BANNED`, and the seconds left in `ban_expires_in_seconds`, once per 10 seconds; the tries in between get a 429. In every other
  answer that field is `null`. A blocked session that has ended (30 minutes after its last use) still gets this answer instead of a 404,
  and its batches a 403, so that no app starts a new session for it by itself.
- The same question with the same `eval_id` gets the same answer again, for 60 seconds. Every field counts as part of the question, also the
  session and the time in it. Another question with that `eval_id` gets a `409 Conflict`, so an answer can't be used for something else.

**Side Effects**:
- For every new answer: one record in the Postgres table `engine.audit_logs`, saved before the answer is given. The anomaly vectors (why
  the risk is what it is) are only there, not in the answer. A repeated question gets its old answer and no second record.
- On `BLOCK`: a block of this session in `engine.blocks`, saved together with its record ([storage.md](storage.md#a-block-from-start-to-end)).

---

## 3. Limits

A request outside these limits is refused before anything is stored (D-063). They are far above what a normal client sends. Without the app key the answer is always 401: the body isn't read, so no limit is checked.

| What | Limit | Answer |
|---|---|---|
| The whole body | 1 MB (1,048,576 bytes) | 413 |
| The time until the whole body has arrived | 10 seconds | 408, and the connection is closed |
| Events in a batch | 2,000 for the keyboard, 5,000 for the mouse | 422 |
| `user_agent`, `endpoint`, `resource_target` | 2,048 characters | 422 |
| `key` | 64 characters | 422 |
| Every other text | 256 characters. In a batch and in `POST /sessions`, `session_id` and `user_id` may not be empty | 422 |
| `transaction_details` | 20,000 characters as JSON, 5 levels, numbers up to 10^30 | 422 |
| `timestamp`, `session_start_time` | 0 to 4,102,444,800,000 ms (the year 2100) | 422 |
| `batch_id` | 1 to 2^53 - 1 | 422 |
| `x`, `y` | -100,000 to 100,000 | 422 |
| Characters | No control characters and no half characters (lone surrogates). In `transaction_details`, tabs and line breaks are fine | 422 |

A 422 lists at most 20 problems, each with `type`, `loc` and `msg`. It never repeats what was sent, because that can be typed text.
A body that isn't readable JSON gets 422 too.

The client's clock may be wrong: only the time between two events is used.

---

## Error Handling

For `/evaluate`, besides the answers under [Who may call](#who-may-call) and [Start a session](#start-a-session):

*   `409 Conflict`: this `eval_id` was used for another question.
*   `413` and `422`: the request is refused, see [Limits](#3-limits).
*   `429 Too Many Requests`: more than 10 evaluations in a second for this session, 30 for all sessions of the user, or 50 for the whole app. Also a try in a
    blocked session less than 10 seconds after the last answer; that one has a `Retry-After` header. Requests that were refused with a
    401, 403, 404, 413 or 422 don't count.
*   `503 Service Unavailable`: Postgres can't be reached, so the answer could not be recorded, and there is none.
*   `500 Internal Server Error`: the evaluation failed. After a 503 or a 500 the app decides what to do.

When Redis is away, or anything else the engine needs can't be read, it answers `CHALLENGE` with risk 0.5
([architecture.md](architecture.md#when-redis-or-postgres-is-away)).

The OpenAPI description is at `/openapi.json`, with the key: `curl -H "Authorization: Bearer $SENTINEL_APP_KEY" http://127.0.0.1:8100/openapi.json`.
