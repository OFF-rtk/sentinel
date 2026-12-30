# Sentinel Client Middleware Integration Guide

> **Purpose**: How an app sends typing and mouse events to the engine, asks for a decision and acts on it.
> The code here is an example to start from, not a library.

> **Connecting a new app? Follow the [quickstart](../../docs/quickstart.md)**: [ready-made code](../../sdk/README.md) for the contract [`/v1`](../../docs/api/README.md). This guide is only about the older addresses,
> which send the name of each key. The ready-made code never does.

## Table of Contents
1. [Architecture Overview](#1-architecture-overview)
2. [Integration Flow](#2-integration-flow)
3. [Biometric Event Collection](#3-biometric-event-collection)
4. [API Endpoints](#4-api-endpoints)
5. [Data Schemas](#5-data-schemas)
6. [Implementation Guide](#6-implementation-guide)
7. [Error Handling](#7-error-handling)
8. [Security Considerations](#8-security-considerations)
9. [Example Implementations](#9-example-implementations)
10. [Testing Your Integration](#10-testing-your-integration)

---

## 1. Architecture Overview

Sentinel operates as a **stateless API** that maintains user session state in Redis. **Only your backend calls it**, with the app key
([api.md](api.md#who-may-call)). Your page sends its events to your backend, which adds the session and passes them on. Nothing the page says
about who the user is, or which session it is in, counts.

> **Your app checks the login. Sentinel doesn't.** It believes the user and the device your backend names. So on every request from the page,
> check your own login first, and take the user, the device and the session from there, never from the page.

The page and your backend together are responsible for:

1. **Collecting** keyboard and mouse events from the user
2. **Batching** events (every 100-200ms recommended)
3. **Streaming** batches to Sentinel asynchronously
4. **Requesting** evaluation at decision points (login, checkout, sensitive actions)
5. **Enforcing** the returned decision (ALLOW, CHALLENGE, BLOCK)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                             CLIENT APPLICATION                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────┐    ┌──────────────────┐    ┌─────────────────────┐   │
│  │  Event Listener  │───▶│  Event Buffer    │───▶│  Your backend       │   │
│  │  (in the page)   │    │  (100-200ms)     │    │  (has the app key)  │   │
│  └──────────────────┘    └──────────────────┘    └──────────┬──────────┘   │
│                                                              │              │
└──────────────────────────────────────────────────────────────┼──────────────┘
                                                               │
                                              POST /stream/*   │   POST /evaluate
                                                               ▼
                                        ┌──────────────────────────────────────┐
                                        │           SENTINEL API               │
                                        │         (Port 8100)                  │
                                        └──────────────────────────────────────┘
```

---

## 2. Integration Flow

### Session Lifecycle

```mermaid
sequenceDiagram
    participant User
    participant Client as Your page and backend
    participant Sentinel
    
    User->>Client: Login
    Client->>Sentinel: POST /sessions (user, device)
    Sentinel-->>Client: 201 {session_id}, kept on your backend
    
    loop Every 100-200ms
        User->>Client: Keyboard/Mouse Events
        Client->>Sentinel: POST /stream/keyboard (async, fire-and-forget)
        Client->>Sentinel: POST /stream/mouse (async, fire-and-forget)
        Sentinel-->>Client: 204 No Content
    end
    
    User->>Client: Sensitive Action (transfer, purchase)
    Client->>Sentinel: POST /evaluate
    Sentinel-->>Client: {decision, risk, mode}
    
    alt decision == ALLOW
        Client->>User: Proceed with action
    else decision == CHALLENGE
        Client->>User: Require MFA/verification
    else decision == BLOCK
        Client->>User: Deny action, log out
    end
```

### Key Principles

| Principle | Description |
|-----------|-------------|
| **Async Streaming** | Stream endpoints never return a decision, so the page does not wait for them |
| **Sync Evaluation** | Evaluate endpoint returns decision synchronously |
| **Session Isolation** | Each session belongs to one user and one device; user_id links identity |
| **Anti-Replay** | batch_id must rise within a session, for keyboard and mouse separately |
| **Rate Limiting** | 20 batches/sec (keyboard and mouse together), 10 evals/sec, per session. Also per user and per app: [8.3](#83-rate-limiting) |

---

## 3. Biometric Event Collection

### Keyboard Events

Capture both keydown and keyup events with high-resolution timestamps.

```javascript
// Browser JavaScript Example
const eventBuffer = [];
let batchId = 1;

document.addEventListener('keydown', (e) => {
    eventBuffer.push({
        key: e.key,
        event_type: 'DOWN',
        timestamp: performance.now() + performance.timeOrigin  // ms since epoch
    });
});

document.addEventListener('keyup', (e) => {
    eventBuffer.push({
        key: e.key,
        event_type: 'UP',
        timestamp: performance.now() + performance.timeOrigin
    });
});
```

### Mouse Events

Capture move and click events. Sample moves at reasonable intervals (every 10-20ms).

```javascript
let lastMoveTime = 0;
const MOVE_SAMPLE_RATE = 16; // ~60fps

document.addEventListener('mousemove', (e) => {
    const now = performance.now() + performance.timeOrigin;
    if (now - lastMoveTime >= MOVE_SAMPLE_RATE) {
        eventBuffer.push({
            x: e.clientX,
            y: e.clientY,
            event_type: 'MOVE',
            timestamp: now
        });
        lastMoveTime = now;
    }
});

document.addEventListener('click', (e) => {
    eventBuffer.push({
        x: e.clientX,
        y: e.clientY,
        event_type: 'CLICK',
        timestamp: performance.now() + performance.timeOrigin
    });
});
```

### Timestamp Requirements

> **CRITICAL**: All timestamps must be in **milliseconds since Unix epoch**.

| Source | Format | Example |
|--------|--------|---------|
| JavaScript | `performance.now() + performance.timeOrigin` | `1707244800123.456` |
| Python | `time.time() * 1000` | `1707244800123.456` |
| Kotlin | `System.currentTimeMillis().toDouble()` | `1707244800123.0` |

---

## 4. API Endpoints

### Base URL
```
http://<sentinel-host>:8100
```

### 4.1 Health Check

```http
GET /health
```

**Response** (200 OK):
```json
{
  "status": "healthy",
  "version": "2.1.0"
}
```

---

### 4.1a Start a Session

Every request from here on needs the header `Authorization: Bearer <your app's key>`. On a laptop that is `SENTINEL_APP_KEY`
in `.env`. The admin makes more apps and keys with [one command](storage.md#apps-keys-and-limits) or in the dashboard. To change a key, get a second one, use it everywhere, then have the first one revoked.

```http
POST /sessions
Content-Type: application/json
```

**Request Body**: `{"user_id": "user_123", "device_id": "device_abc123"}`. Leave `device_id` out if you don't know it; every question of the
session must then leave it out too.

**The device number is a key, so treat it like one.** The engine trusts it more than anything the user types.

- Your **server** makes it: long and random, for example `secrets.token_urlsafe(32)`, once per browser.
- It lives in a cookie that scripts in the page can't read: `HttpOnly`, `Secure`, `SameSite=Lax`.
- **Never** a browser fingerprint, a user agent, a counter, or a value the page sends: others can guess or repeat those.
- **What a stolen one does**: with the password *and* a copy of the number, someone gets ALLOW on the first question, and while the user's typing model is young
  (under 100 windows) it learns from them. The engine can't see that a number was copied. It may notice strange typing after about 145 keys in one
  session, and a sudden change of place if the [location file](../assets/README.md) is there. Someone careful avoids both, so protect the number.

**Response** (201 Created): `{"session_id": "ses_..."}`

---

### 4.2 Keyboard Stream

```http
POST /stream/keyboard
Content-Type: application/json
```

**Request Body**:
```json
{
  "session_id": "ses_...",
  "user_id": "user_123",
  "batch_id": 1,
  "events": [
    {"key": "h", "event_type": "DOWN", "timestamp": 1707244800100.5},
    {"key": "h", "event_type": "UP", "timestamp": 1707244800200.3},
    {"key": "e", "event_type": "DOWN", "timestamp": 1707244800250.7},
    {"key": "e", "event_type": "UP", "timestamp": 1707244800350.1}
  ]
}
```

**Response**: `204 No Content` (success, no body)

---

### 4.3 Mouse Stream

```http
POST /stream/mouse
Content-Type: application/json
```

**Request Body**:
```json
{
  "session_id": "ses_...",
  "user_id": "user_123",
  "batch_id": 1,
  "events": [
    {"x": 100, "y": 100, "event_type": "MOVE", "timestamp": 1707244800100.0},
    {"x": 115, "y": 108, "event_type": "MOVE", "timestamp": 1707244800116.0},
    {"x": 130, "y": 115, "event_type": "MOVE", "timestamp": 1707244800132.0},
    {"x": 145, "y": 122, "event_type": "CLICK", "timestamp": 1707244800200.0}
  ]
}
```

**Response**: `204 No Content` (success, no body)

---

### 4.3a Report the App's Own Proof

```http
POST /sessions/{session_id}/proof
Content-Type: application/json
```

**Request Body**: `{"user_id": "user_123"}`. Send it after your own second proof passed, see [6.2](#62-on-your-backend-ask-and-act-on-the-answer).

**Response**: `204 No Content`. In a blocked session: 409, and the block stays.

---

### 4.4 Evaluate Risk

```http
POST /evaluate
Content-Type: application/json
```

**Request Body**:
```json
{
  "session_id": "ses_...",
  "request_context": {
    "ip_address": "192.168.1.100",
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0",
    "endpoint": "/api/transfer",
    "method": "POST",
    "user_id": "user_123"
  },
  "business_context": {
    "service": "banking_service",
    "action_type": "wire_transfer",
    "resource_target": "account_456",
    "transaction_details": {
      "amount": 5000.00,
      "currency": "USD",
      "recipient": "external_account"
    }
  },
  "role": "customer",
  "mfa_status": "verified",
  "session_start_time": 1707244800000,
  "client_fingerprint": {
    "device_id": "device_abc123",
    "ja3_hash": "e7c2a3..."
  },
  "eval_id": "eval_unique_123"
}
```

**Response** (200 OK):
```json
{
  "decision": "ALLOW",
  "risk": 0.23,
  "mode": "NORMAL",
  "ban_expires_in_seconds": null
}
```

---

## 5. Data Schemas

### 5.1 Keyboard Event

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `key` | string | ✅ | Key pressed (e.g., "a", "Enter", "Shift") |
| `event_type` | enum | ✅ | `"DOWN"` or `"UP"` |
| `timestamp` | float | ✅ | Milliseconds since Unix epoch |

### 5.2 Mouse Event

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `x` | int | ✅ | X coordinate on screen |
| `y` | int | ✅ | Y coordinate on screen |
| `event_type` | enum | ✅ | `"MOVE"` or `"CLICK"` |
| `timestamp` | float | ✅ | Milliseconds since Unix epoch |

### 5.3 Stream Payload

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `session_id` | string | ✅ | The ID that `POST /sessions` gave |
| `user_id` | string | ✅ | Authenticated user identifier |
| `batch_id` | int | ✅ | Batch number, 1 or more, higher than the last one |
| `events` | array | ✅ | Array of keyboard or mouse events |

### 5.4 Evaluate Payload

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `session_id` | string | ✅ | Active session identifier |
| `request_context` | object | ✅ | Request metadata (see below) |
| `business_context` | object | ✅ | Action context (see below) |
| `role` | string | ✅ | User role (e.g., "admin", "customer"). Send exactly `customer` for customers: only their quiet records can be [cleared without a review](../../auditor/api/README.md#what-is-cleared-without-a-review); with any other word, every record is reviewed |
| `mfa_status` | string | ✅ | MFA status ("verified", "not_verified") |
| `session_start_time` | float | ✅ | Session start timestamp (ms) |
| `client_fingerprint` | object | ❌ | Holds `device_id`: your server's [device number](#41a-start-a-session), no fingerprint. Needed when the session has one |
| `eval_id` | string | ❌ | Optional ID for idempotency |

### 5.5 Request Context

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `ip_address` | string | ✅ | Client IP address |
| `user_agent` | string | ✅ | Browser user agent |
| `endpoint` | string | ✅ | API endpoint accessed |
| `method` | string | ✅ | HTTP method (GET, POST, etc.) |
| `user_id` | string | ✅ | User ID making the request |

### 5.6 Business Context

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `service` | string | ✅ | Service name (e.g., "banking") |
| `action_type` | string | ✅ | Action type (e.g., "transfer"). Your server sets it, never the page. Call the login, and nothing else, `Login`: [why](threat-model.md#9-a-false-name-for-an-action) |
| `resource_target` | string | ✅ | Target resource. Some pairs of role and resource give a BLOCK: [the context rule](decision-engine.md#gating-rules) |
| `transaction_details` | object | ❌ | Optional transaction metadata |

### 5.7 Evaluate Response

| Field | Type | Description |
|-------|------|-------------|
| `decision` | enum | `"ALLOW"`, `"CHALLENGE"`, or `"BLOCK"` |
| `risk` | float | Risk score 0.0 (safe) to 1.0 (high risk) |
| `mode` | string | Session mode: `"NORMAL"` or `"CHALLENGE"`; `"BANNED"` for a try in a blocked session |
| `ban_expires_in_seconds` | int or null | Seconds until the block of this session ends; null in every other answer |

---

## 6. Implementation Guide

### 6.1 In the page: collect, and send to your own backend

`baseUrl` is an address of your backend, not the engine. Your backend knows the user and the session from its own login
([9.2](#92-python-backend-middleware)).

```javascript
class SentinelMiddleware {
    constructor(config) {
        this.baseUrl = config.baseUrl || '/api/sentinel'; // your backend
        this.keyboardBuffer = [];
        this.mouseBuffer = [];
        this.flushInterval = config.flushInterval || 150; // ms
        
        this.startCollection();
    }
    
    startCollection() {
        // Your listeners from section 3, filling this.keyboardBuffer and this.mouseBuffer
        
        // Start flush timer
        this.flushLoop();
    }

    async flushLoop() {
        for (;;) { // one after the other, so that your backend gets the batches in order
            await new Promise((done) => setTimeout(done, this.flushInterval));
            await this.flushBuffers();
        }
    }
    
    async flushBuffers() {
        await Promise.all([
            this.flushKeyboard(),
            this.flushMouse()
        ]);
    }
    
    async flushKeyboard() {
        if (this.keyboardBuffer.length === 0) return;
        
        const events = [...this.keyboardBuffer];
        this.keyboardBuffer = [];
        
        try {
            await fetch(`${this.baseUrl}/stream/keyboard`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ events })
            });
        } catch (error) {
            console.warn('Sentinel keyboard stream failed:', error);
            // Don't retry - fire and forget
        }
    }
    
    // flushMouse() is the same, with mouseBuffer and /stream/mouse
}
```

The page sends no session and no batch number. Your backend adds both, so the page doesn't notice when a session ends and a new one starts.

### 6.2 On your backend: ask, and act on the answer

`client` is this login's `SentinelClient` from [9.2](#92-python-backend-middleware), and `decide` is there too.

```python
def withdraw(request, client):
    decision = decide(client, action_type="withdraw", **details_of(request))
    if decision == "ALLOW":
        return do_withdrawal(request)
    if decision == "CHALLENGE":
        # Your own second proof, such as a one-time code. Tell the engine when it passed, then ask again.
        if not own_check_passed(request):
            return "Not confirmed"
        client.prove()
        decision = decide(client, action_type="withdraw", **details_of(request))
        if decision == "ALLOW":
            return do_withdrawal(request)
    if decision == "BLOCK":
        end_login(request)
        return "Blocked"
    return "This isn't possible right now. Please try again later."  # HOLD, and anything unexpected
```

**What the proof does** (`POST /sessions/{session_id}/proof`): the session's device is known from then on, and for 5 minutes the proof answers every
CHALLENGE of this session. So one code is enough for several actions. A missing proof never becomes an ALLOW: when `prove` fails, the second question
gets CHALLENGE again and the withdrawal is not done. A proof never answers a BLOCK.

- **Report only a real second proof**, made just now: a code, a passkey, an authenticator app. Never the password alone, and never "they are logged in":
  whoever has the password would be trusted as the owner.
- **Setting up a second factor is no proof.** A thief with the password can set up their own. Only a factor the owner had *before this login* counts. The same
  goes for a phone number or email that was changed in this login.
- **A code works once**, only for the user and the login it was made for, and only for a few minutes. Else someone's own code could prove a login as somebody else.
  The engine sees none of this: it believes your `POST`.
- **Ask again with a new `eval_id`** after the proof. The old one still gets its CHALLENGE for 60 seconds.
- **Every user proves once per device**, the first device of a new account too. After that, normal work on that device needs none.
- **Without a second proof in your app**, a new device stays at CHALLENGE. Let it look, but not move money.

---

### 6.3 After a BLOCK

The block belongs to this session and lasts an hour. The user's other sessions go on.

- **End the login**, as `withdraw` does. The user may log in again: that starts a new session. On the same device it gets CHALLENGE instead of ALLOW
  for 24 hours; one code from your own check is enough for that login. What happened in the old session can't block the new one by itself.
- **Tell the user** what happened and what to do, for example: "For your security we signed you out. Log in again. We may ask you to confirm it's you. If that
  doesn't work, contact support." Don't show the reason or a countdown: they help whoever was meant to be stopped.
- **How long**: always an hour from the BLOCK. The first BLOCK answer has no `ban_expires_in_seconds` (it is `null`); later ones, with mode `BANNED`, have it.
- **Never start a new session for the same login.** A new one isn't blocked. The engine helps: until the block is over, a blocked
  session that has ended gets BLOCK or a 403, never a 404. The client in [9.2](#92-python-backend-middleware) remembers the BLOCK, starts no new session and answers BLOCK from then on.
- **A client that asks on** gets BLOCK with mode `BANNED` once per 10 seconds, and a 429 with `Retry-After` in between.

---

## 7. Error Handling

### HTTP Status Codes

| Code | Meaning | Action |
|------|---------|--------|
| `204` | Success (stream) | Continue normally |
| `200` | Success (evaluate) | Process decision |
| `401` | No valid app key, or a revoked one | Check the setting; nothing was stored |
| `403` | The session belongs to another user or device, or a blocked session has ended ("This session is blocked", for a batch) | Don't send it again. Blocked: see [6.3](#63-after-a-block). Else find out why your app mixed them up, or who tried |
| `404` | No such session, or it has ended | After a BLOCK: nothing, see [6.3](#63-after-a-block). Else start a new one with `POST /sessions`, count its batches from 1, and send the request once more |
| `409` | This `eval_id` was used for another question, or a proof for a blocked session | Use a new `eval_id` for each question. A block stays: see [6.3](#63-after-a-block) |
| `400` | Bad Request | `batch_id` is not higher than the last one: see [Sending again](#sending-again) |
| `408` | The body took longer than 10 seconds to arrive | Read the whole body on your server first, then send it to Sentinel |
| `413` | Body over 1 MB | Send smaller batches |
| `422` | Validation Error | Fix the payload: a field is missing or outside the [limits](api.md#3-limits). Do not send it again |
| `429` | Rate limited (the session, the user, or your whole app), or a try in a blocked session | Reduce request frequency. With a `Retry-After` header: the session is blocked, see [6.3](#63-after-a-block) |
| `500` | Server Error | There is no answer, see below |
| `503` | A session or batch can't be stored, an answer can't be recorded, or your key can't be checked | There is no answer, see below |
| Nothing | Sentinel is down, or too slow | There is no answer, see below |

### A refusal is not a missing answer

**A refusal never becomes an ALLOW.** Every 4xx means that the engine works and said no to this request: a wrong key, someone else's session, a
question that was changed. If your app treated that as "Sentinel is down", an attacker could cause a refusal to get around the check. The
action is not done, and the refusal goes to your log. The one exception is a 404: start a new session and ask once more, but not after a BLOCK. If that is refused too, it stays a no.

**Only when there is no answer** (the connection fails or takes too long, 500, 503), your app decides by its own rule, one per action (D-034):

| Rule | For | Then |
|---|---|---|
| Allow | Only actions that can't do harm, such as looking at a balance | Do it |
| Own proof | Logging in | Your own check, such as a one-time code |
| Hold | Everything else: withdrawals, payout methods, password, email, limits | Don't do it now |

An answer that can't be read, or has no known decision, is held too, for every action.

An action nobody thought of is held. So a new money action is never allowed by accident.

`decide` in [9.2](#92-python-backend-middleware) does all this. A test runs that code against the engine (`engine/tests/test_client_guide.py`).

### When a session ends while someone is working

A session ends 30 minutes after its last use, for example during a long phone call, or when the same user has 20 others that were used later. The next batch or question then gets a 404. The client in 9.2:

1. starts a new session for the same login,
2. counts its batches from 1 again. The old numbers would look like a gap, which clears the typing collected so far,
3. sends the refused batch or question once more, so nothing typed is lost.

The page doesn't have to know. The new session starts without the trust and the proof of the old one, so the next answer may be a CHALLENGE. A known
device stays known. Do this only while your own
login is still valid, and never after a BLOCK: then the user logs in again.

### Sending again

Don't send a batch again after an error: the next one goes on, with the number of the lost one. Numbers used up during an outage would look like
skipped batches. If the next one gets a 400, the lost one did arrive: send it once more with the number after that. Ask a question again at most once, and never in a loop: 10 a second is the limit.

---

## 8. Security Considerations

### 8.1 Anti-Replay Protection

The `batch_id` must **rise** for each session, for keyboard and mouse separately:

```
batch_id: 1 → 2 → 3 → 4 → ...
```

- Sending `batch_id: 3` after `batch_id: 5` returns `400 Bad Request`
- Gaps of up to 10 are accepted
- A larger gap clears the typing or mouse state collected so far, and costs half a strike
- A new session counts from 1 again. That is no gap

### 8.2 Session Isolation

- Each `session_id` maintains independent state
- The engine makes the ID, 32 random bytes. An ID of your own is refused
- A session serves the user and device it was started for, no other. A new login needs a new session
- Keep the ID and the app key on your server. Never put the key in a page, an app on a phone, an address or a log

### 8.3 Rate Limiting

| Endpoint | Limit | Scope |
|----------|-------|-------|
| `/stream/keyboard` and `/stream/mouse` together | 20/sec, 60/sec, 300/sec | Per session, per user, per app |
| `POST /sessions` | 20/sec | Per app. A login that gets a 429 can try again a second later |
| `POST /sessions/{id}/proof` | 20/sec | Per app, the same number as for new sessions. After a 429, send the proof again a second later |
| `/evaluate` | 10/sec, 30/sec, 50/sec | Per session, per user, per app. The first of a session in a second is never refused for the user's limit |

### 8.4 Data Minimization

Only send required data:
- Do NOT send password characters in key events
- Filter sensitive input fields (password, SSN, card numbers)

```javascript
function isKeyAllowed(key, activeElement) {
    const sensitiveTypes = ['password', 'tel', 'number'];
    if (sensitiveTypes.includes(activeElement.type)) {
        return false; // Don't capture keys in sensitive fields
    }
    return true;
}
```

---

## 9. Example Implementations

### 9.1 JavaScript/TypeScript (Browser)

The class in [6.1](#61-in-the-page-collect-and-send-to-your-own-backend), with your listeners from section 3.

### 9.2 Python (Backend Middleware)

One `SentinelClient` per login. Make it after your app has checked the login, and take `user_id` and `device_id` from there.

```python
import logging
import os
import threading
import time

import httpx

# Your app's own rule for each action when there is no answer. What isn't listed is held: money never moves unchecked.
WITHOUT_AN_ANSWER = {"view_balance": "ALLOW", "login": "CHALLENGE"}


class NoAnswer(Exception):
    """The engine is away, too slow or broken."""


class Refused(Exception):
    """The engine works and said no to this request."""


class OldBatch(Refused):
    """The engine has a batch with this number already."""


class SessionEnded(Refused):
    """Nobody started this session, or it has ended."""


def read(reply: httpx.Response, name: str) -> str:
    """One text of an answer. An answer that can't be read, such as a web page of a proxy, counts as a refusal."""
    try:
        value = reply.json()[name]
    except (ValueError, KeyError, TypeError) as error:
        raise Refused("an answer that can't be read") from error
    if not isinstance(value, str) or not value:
        raise Refused(f"an answer without a {name}")
    return value


class SentinelClient:
    def __init__(self, sentinel_url: str, user_id: str, device_id: str) -> None:
        self.url, self.user_id, self.device_id = sentinel_url, user_id, device_id
        self.session_id = ""  # started with the first request
        self.blocked = False  # after a BLOCK, until the user logs in again
        self.session_start_time = time.time() * 1000
        self._last_batch = {"keyboard": 0, "mouse": 0}
        self._lock = threading.Lock()  # one request at a time for each login, so the batches stay in order
        self._http = httpx.Client(headers={"Authorization": f"Bearer {os.environ['SENTINEL_APP_KEY']}"})

    def _post(self, path: str, body: dict) -> httpx.Response:
        try:
            reply = self._http.post(self.url + path, json=body)
        except httpx.RequestError as error:
            raise NoAnswer(type(error).__name__) from error
        if reply.status_code >= 500:
            raise NoAnswer(f"HTTP {reply.status_code}")
        if reply.status_code == 404:
            raise SessionEnded("HTTP 404")
        if reply.status_code == 400:
            raise OldBatch("HTTP 400")
        if not reply.is_success:
            raise Refused(f"HTTP {reply.status_code}")
        return reply

    def _start_session(self) -> None:
        reply = self._post("/sessions", {"user_id": self.user_id, "device_id": self.device_id})
        self.session_id = read(reply, "session_id")
        self._last_batch = {"keyboard": 0, "mouse": 0}  # a new session counts from 1

    def _in_session(self, send) -> httpx.Response:
        with self._lock:
            if not self.session_id:
                self._start_session()
            try:
                return send()
            except SessionEnded:
                if self.blocked:
                    raise  # a new session would get around the block
                self._start_session()
                return send()  # once more, not in a loop

    def stream(self, kind: str, events: list) -> bool:
        """Pass on a batch of the page. `kind` is "keyboard" or "mouse". A lost batch is no reason to stop the user."""
        def post() -> httpx.Response:
            return self._post(f"/stream/{kind}", {"session_id": self.session_id, "user_id": self.user_id,
                                                  "batch_id": self._last_batch[kind] + 1, "events": events})

        def send() -> httpx.Response:
            try:
                reply = post()
            except OldBatch:  # the last batch did arrive, only its answer got lost
                self._last_batch[kind] += 1
                reply = post()
            self._last_batch[kind] += 1  # only now: numbers used up in an outage would look like skipped batches
            return reply
        try:
            return self._in_session(send).status_code == 204
        except (NoAnswer, Refused) as error:
            logging.warning("Sentinel did not take a batch: %s", error)
            return False

    def prove(self) -> bool:
        """The user has just passed your app's own second proof. If the engine doesn't take it, the next answer is still a CHALLENGE."""
        try:
            return self._in_session(lambda: self._post(f"/sessions/{self.session_id}/proof", {"user_id": self.user_id})).status_code == 204
        except (NoAnswer, Refused) as error:
            logging.warning("Sentinel did not take the proof: %s", error)
            return False

    def evaluate(self, *, ip_address: str, user_agent: str, endpoint: str, method: str, service: str, action_type: str,
                 resource_target: str, role: str = "customer", mfa_status: str = "not_verified") -> str:
        def send() -> httpx.Response:
            return self._post("/evaluate", {
                "session_id": self.session_id,
                "request_context": {"ip_address": ip_address, "user_agent": user_agent, "endpoint": endpoint, "method": method,
                                    "user_id": self.user_id},
                "business_context": {"service": service, "action_type": action_type, "resource_target": resource_target},
                "role": role,
                "mfa_status": mfa_status,
                "session_start_time": self.session_start_time,
                "client_fingerprint": {"device_id": self.device_id},
            })
        decision = read(self._in_session(send), "decision")
        if decision not in ("ALLOW", "CHALLENGE", "BLOCK"):
            raise Refused("an answer with an unknown decision")
        self.blocked = self.blocked or decision == "BLOCK"
        return decision


def decide(client: SentinelClient, **question) -> str:
    """ALLOW, CHALLENGE, BLOCK, or HOLD: don't do it now."""
    if client.blocked:
        return "BLOCK"
    try:
        return client.evaluate(**question)
    except NoAnswer as error:
        logging.error("No answer from Sentinel: %s", error)
        return WITHOUT_AN_ANSWER.get(question["action_type"], "HOLD")
    except Refused as error:
        logging.error("Sentinel refused a question: %s", error)
        return "HOLD"
```

This works in one process. When your backend runs in several, keep the session's ID, its batch numbers and `blocked` in the storage of your logins.

---

## 10. Testing Your Integration

### 10.1 Manual Testing

```bash
# 1. Check health
curl http://127.0.0.1:8100/health

# 2. Start a session, from the top of the repo. The key goes into a variable, not onto the screen
KEY=$(sed -n 's/^SENTINEL_APP_KEY=//p' .env)
SESSION=$(curl -s -X POST http://127.0.0.1:8100/sessions -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{"user_id": "user_1"}' | jq -r .session_id)

# 3. Send keyboard stream
curl -X POST http://127.0.0.1:8100/stream/keyboard -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "'"$SESSION"'",
    "user_id": "user_1",
    "batch_id": 1,
    "events": [
      {"key": "h", "event_type": "DOWN", "timestamp": 1707244800100},
      {"key": "h", "event_type": "UP", "timestamp": 1707244800200}
    ]
  }'
# Expected: 204 No Content

# 4. Evaluate
curl -X POST http://127.0.0.1:8100/evaluate -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "'"$SESSION"'",
    "request_context": {
      "ip_address": "192.168.1.1",
      "user_agent": "Mozilla/5.0",
      "endpoint": "/api/test",
      "method": "POST",
      "user_id": "user_1"
    },
    "business_context": {
      "service": "test",
      "action_type": "test",
      "resource_target": "test"
    },
    "role": "customer",
    "mfa_status": "verified",
    "session_start_time": 1707244800000
  }' | jq .
# Expected: "decision": "CHALLENGE", because nobody has proven this session

# 5. Say that the user passed your own second proof, then ask again: ALLOW
curl -X POST "http://127.0.0.1:8100/sessions/$SESSION/proof" -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{"user_id": "user_1"}'
```

### 10.2 Integration Test Checklist

| Test Case | Expected Result |
|-----------|-----------------|
| Health check | 200 with version |
| Any request but the health check, without the key | 401 Unauthorized |
| Start a session | 201 with a `session_id` |
| A batch or question in a session of your own making | 404 Not Found |
| Another user or device in a session | 403 Forbidden |
| Another question with an old `eval_id` | 409 Conflict |
| Your app, when the engine refuses a question (401, 403, 409, 422) | The action is not done |
| Your app, when the engine is stopped | Its own rule: a withdrawal is held |
| Your app, after 30 minutes without a request | Goes on in a new session |
| Your app, after a BLOCK and 30 minutes | Still blocked, no new session |
| Valid keyboard stream | 204 No Content |
| Valid mouse stream | 204 No Content |
| Evaluate in a session without proof, on a device that isn't known | CHALLENGE, risk 0.5 or more, whatever was typed |
| The same after `POST /sessions/{id}/proof` | ALLOW for 5 minutes, unless something else is wrong |
| Your app, when its own second proof fails | No proof is sent, and the action is not done |
| Invalid batch_id (replay) | 400 Bad Request |
| Missing required field, or a value outside the [limits](api.md#3-limits) | 422 Unprocessable Entity |
| Rate limit exceeded | 429 Too Many Requests |
| Evaluate on a known device, after ordinary use | ALLOW when the risk is under 0.5 |

### 10.3 Load Testing

No load test exists yet; it comes with M5. Sending the same request many times only shows the limits: each batch needs a
`batch_id` of its own, and one session may send 20 a second.

---

## Appendix A: Decision Thresholds

| Mode | ALLOW | CHALLENGE |
|------|-------|-----------|
| NORMAL | risk < 0.50 | risk ≥ 0.50 |
| CHALLENGE | risk < 0.40 | risk ≥ 0.40 |
| Known device and trust score 0.75 or more, either mode | risk < 0.60 | risk ≥ 0.60 |

No risk alone gives a BLOCK. [What does](decision-engine.md#what-it-takes-to-block).

## Appendix B: Warm-Up Requirements

| Metric | Needed | Description |
|--------|---------|-------------|
| The app's own proof | Once per device | Until then every action gets a CHALLENGE, and nothing is learned |
| Typing windows learned for this user | 100 | Before that, typing is learned but not judged |
| Strange typing windows in a row | 20 | About 145 keys in one session. Fewer have no effect |

The first window of a session is ready after 50 keystrokes, then one every 5. The size of the batches makes no difference
(P-037). Learning 100 windows takes about 550 keystrokes in one session.

## Appendix C: API reference

- **API**: [api.md](api.md)
- **OpenAPI Spec**: `http://<sentinel-host>:8100/openapi.json`, with the app key
