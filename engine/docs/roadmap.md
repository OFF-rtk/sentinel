# Roadmap & Future Work

Sentinel is currently in **v2.1.0**. What the remaster does next, and in which order, is in the
[remaster plan](../../docs/remaster-plan.md). This page keeps what 2.1 had, its known limits, and older ideas.

## Completed ✅

- [x] **Redis-backed Rate Limiting**: limits per session and second, counted in Redis.
- [x] **Strike Escalation System**: Strikes 1–2 → 1h ban, Strike 3+ → 24h ban, 7-day strike window.
- [x] **Provisional → Confirmed Ban Pipeline**: the engine sets 5-min provisional bans; Auditor confirms or pardons.
- [x] **Admin Dashboard**: a globe, a live feed, and a replay of each review.
- [x] **Audit Logging**: Every `/evaluate` call produces a structured audit log entry in Postgres.
- [x] **GeoIP Resolution**: IP → city/country via GeoLite2-City for audit logs and dashboard. Optional: the file is not in the repo.
- [x] **Bot Attack Demo**: a Playwright script against the hosted old demo app (`attacks/`).

## Known Limitations 🚧

*   **Mobile Support**: The mouse rules are written for a desktop mouse or trackpad. Touch is not handled.
*   **No measured results**: how often it is right or wrong, and how fast it is, come with the baseline (M3).
*   **Session Handoff**: Cross-device sessions are treated as separate sessions with separate trust scores.
*   **Cold start**: until 50 typing windows are learned, a user is challenged on every action without new typing.
    That is about 300 keystrokes in one session.
*   **Strict with its own user**: once a typing model has 50 windows, it often gives its own user a high risk (P-039).

## Older Ideas (not planned)

- [ ] **Touch Event Support**: Add `TouchStreamPayload` and gesture acceleration models.
- [ ] **WebSocket Streaming**: Replace HTTP polling (`POST /stream`) with bidirectional WebSocket.

- [ ] **Transformer Models**: Replace Half-Space Trees with a light Transformer for sequence-aware behavior analysis.
- [ ] **Federated Learning**: Train a global "Generic Human" model on client devices without sending raw data to the server.

## Production Hardening

Before deploying to a regulated environment:
1.  **Secret Rotation**: a way to replace keys and passwords regularly.
2.  **Audit**: an outside review of the learning rules.

## Research Disclaimer
Some roadmap items may not be suitable for production without regulatory review.
