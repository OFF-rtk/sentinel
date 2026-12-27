# Sentinel API Reference

**Base URL**: `http://127.0.0.1:8100` on the local stack (inside its container the engine listens on port 8000)
**Version**: 2.1.0

## 1. Biometric Streaming

The app sends the events here while the user works. The engine processes each batch before it answers, and never returns
a decision here.

### 1.1 Keyboard Stream
`POST /stream/keyboard`

**Payload**:
```json
{
  "session_id": "uuid",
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
  "session_id": "uuid",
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
*   `429 Too Many Requests`: more than 20 batches in a second for this session, keyboard and mouse together.
*   `500 Internal Server Error`: the batch could not be processed.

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
  "session_id": "uuid",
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

- A user with an active ban gets `BLOCK` with risk 1.0, mode `BANNED`, and the seconds left in `ban_expires_in_seconds`.
  In every other answer that field is `null`.
- A `session_id` without any stored batch gets `CHALLENGE` with risk 0.5.
- The same `eval_id` within 60 seconds is not evaluated again.

**Side Effects**:
- On `BLOCK`: Sets a provisional 5-minute ban in Redis (`blacklist:{user_id}`).
- On every call: Writes a structured audit log to the Postgres table `engine.audit_logs`. The anomaly vectors (why
  the risk is what it is) are only there, not in the answer.

---

## 3. Limits

A request outside these limits is refused before anything is stored (D-063). They are far above what a normal client sends.

| What | Limit | Answer |
|---|---|---|
| The whole body | 1 MB (1,048,576 bytes) | 413 |
| Events in a batch | 2,000 for the keyboard, 5,000 for the mouse | 422 |
| `user_agent`, `endpoint`, `resource_target` | 2,048 characters | 422 |
| `key` | 64 characters | 422 |
| Every other text | 256 characters. For a stream, `session_id` and `user_id` may not be empty | 422 |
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

For `/evaluate`:

*   `413` and `422`: the request is refused, see [Limits](#3-limits).
*   `429 Too Many Requests`: more than 10 evaluations in a second for this session.
*   `500 Internal Server Error`: the evaluation failed. The app decides what to do then.

When Redis is away, the engine answers `CHALLENGE` with risk 0.5 after a few seconds
([architecture.md](architecture.md#when-redis-is-away)).

For full OpenAPI specifications, visit `/docs` on the running API instance.
