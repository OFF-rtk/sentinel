# Trace Brief: How to connect, and a console to try the API

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `df10183` | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29

## Scope traced
- FR-022, US9: what a page without a login needs, what the engine does with a test key and with a real key that asks for a test answer, and what the dashboard's server can reach. Not traced: how decisions are made.

## Entry points
- Every page of the dashboard goes through one function, which asks for a login except at `/invitation` (`auditor/dashboard/proxy.ts:17-26`)
- The one route that a stranger may use to send something, besides the login (`auditor/dashboard/app/api/invitation/route.ts:4`)
- A question to the engine (`engine/v1/routes.py:86-89`)

## Behaviour today
- `readFromAnybody` takes a body from our own pages only, at most 100,000 bytes (`auditor/dashboard/lib/person.ts:14`, `auditor/dashboard/lib/person.ts:41`).
- The engine finds the app by the hash of the key, and an unknown key gets 401 (`engine/main.py:258-260`).
- A test key gets the code without an app, so nothing can be read from the storage or written to it (`engine/main.py:264-268`, `engine/v1/trial.py:21`). Test keys have no limit per second there.
- A test key gets the answer that `test_answer` names, else `challenge`, and the answer says `test: true` (`engine/v1/trial.py:28-40`).
- A session of a test key only has to begin with `ses_test_`, so the example `ses_test_...` in the contract works as it stands (`engine/v1/trial.py:53-55`).
- **A real key with a `test_answer`** is refused with `test_only` after the values and the action were checked, and before the question is judged (`engine/v1/desk.py:95-98`). Without `test_answer`, or with `null` in it, the same request is a real question.
- A key for tests begins with `sentinel_test_`, any other with `sentinel_`, and 43 characters follow (`db/apps.py:40`, `auditor/dashboard/lib/apps.ts:67`). The first app's key is made in another form by `scripts/create-env.sh:13`.
- The dashboard's container is told nothing about the engine's address (`compose.yaml:110-114`), and it is built from its own folder only, so `docs/` isn't there (`compose.yaml:109`).
- A limit of 3 tries in 10 seconds, in memory, exists for known browsers (`auditor/dashboard/lib/browser.ts:44-51`).
- The example in the contract that asks for a test answer is sent to the real engine by a test, as it stands (`engine/tests/v1/test_written_contract.py:61-73`).

## Completeness claims
- The dashboard's server asks no other service today: `grep -rn "fetch(" auditor/dashboard/lib auditor/dashboard/app/api` returned 1 match, in `lib/usePolling.ts`, which runs in the browser.
- The dashboard checks run also when only `docs/` changes: `grep -n "paths" .github/workflows/checks.yml` returned nothing.

## Not verifiable locally
- What a browser other than Firefox and Chromium does with a field that is marked `autocomplete="off"`.

## Open questions
- none that block. Who may use the console is decided in D-141 (non-blocking; the developer).
