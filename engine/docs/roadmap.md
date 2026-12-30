# Roadmap & Future Work

Sentinel is currently in **v2.1.0**. What the remaster does next, and in which order, is in the
[remaster plan](../../docs/remaster-plan.md). This page keeps what 2.1 had, its known limits, and older ideas.

## Completed ✅

- [x] **Redis-backed Rate Limiting**: limits per session and second, counted in Redis.
- [x] **Blocks**: a BLOCK stops one session for an hour, never the user (issue 22). The Auditor recommends, and no longer confirms, lengthens or lifts one (issue 24). A person can lift one, with a reason (issue 54).
- [x] **Data has an end**: an hourly job, and an app can delete a user (issue 55).
- [x] **Proven devices**: a device is known only after the app's own second proof, and only proven sessions teach the models (issue 23).
- [x] **Parts that fail**: Redis or Postgres being down, slow or full gives a CHALLENGE or 503, never an ALLOW (issue 25).
- [x] **Many apps**: each app has its own keys, limits and data, checked twice (issue 44).
- [x] **Admin Dashboard**: a globe, a live feed, and a replay of each review.
- [x] **Audit Logging**: Every `/evaluate` call produces a structured audit log entry in Postgres.
- [x] **GeoIP Resolution**: IP → city/country via GeoLite2-City for audit logs and dashboard. Optional: the file is not in the repo.
- [x] **Bot Attack Demo**: a Playwright script against the hosted old demo app (`attacks/`).

## Known Limitations 🚧

*   **Mobile Support**: The mouse rules are written for a desktop mouse or trackpad. Touch is not handled.
*   **No measured results**: how often it is right or wrong, and how fast it is, come with the baseline (M3).
*   **Session Handoff**: Cross-device sessions are treated as separate sessions with separate trust scores.
*   **One proof per device**: every user passes the app's own second proof once on each device. An app without one leaves new devices at CHALLENGE.
*   **Someone at the owner's own device**: strange typing is noticed after about 145 keys in one session, and only from 100 learned windows on. Someone who types like
    people in general isn't noticed. The numbers rest on one recording (P-039); M3 measures.

## Older Ideas (not planned)

- [ ] **Touch Event Support**: Add `TouchStreamPayload` and gesture acceleration models.
- [ ] **WebSocket Streaming**: Replace HTTP polling (`POST /stream`) with bidirectional WebSocket.

- [ ] **Transformer Models**: Replace Half-Space Trees with a light Transformer for sequence-aware behavior analysis.
- [ ] **Federated Learning**: Train a global "Generic Human" model on client devices without sending raw data to the server.

## Production Hardening

Before deploying to a regulated environment:
1.  **Secret Rotation**: app keys can be replaced without a break (issue 44); the services' passwords can't yet.
2.  **Audit**: an outside review of the learning rules.

## Research Disclaimer
Some roadmap items may not be suitable for production without regulatory review.
