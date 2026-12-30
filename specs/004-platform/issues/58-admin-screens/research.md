# Trace Brief: Admin screens for apps, keys and settings

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `39917b9` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28

## Scope traced
- FR-001, FR-005, US1.1, US1.6, and FR-033 of the system spec: how the admin changes apps today, and how the dashboard checks an admin. Not traced: what the engine does with settings (issue 52), and analysts (issue 59).

## Entry points
- The admin's command, run by hand as the database's owner (`db/apps.py:111`)
- A person lifts a block: the one place where the dashboard changes something of the engine (`auditor/dashboard/app/api/logs/[id]/lift/route.ts:6`)

## Behaviour today
- Each change is one database function: `add_app`, `add_key`, `revoke_key`, `set_limits` (`db/migrations/0013_apps.sql:24-52`), `add_test_key` (`db/migrations/0016_contract.sql:7`), `add_settings` (`db/migrations/0016_contract.sql:83`). Nobody but the owner may call them.
- `revoke_key` takes the number of a key and no app (`db/migrations/0013_apps.sql:35`).
- When something was done is kept for a key, the limits and each version of the settings. **Who did it is kept nowhere** (`db/migrations/0013_apps.sql:4-20`).
- `add_settings` gives the next number to whoever comes; it doesn't know which version they started from (`db/migrations/0016_contract.sql:83`). So of two people who edit at once, the second undoes the first without a word.
- What is wrong with settings is said by one function, in words for a person (`db/migrations/0016_contract.sql:29`).
- The command makes the key, hands its hash to the database and prints it once, after the commit (`db/apps.py:39`).
- The engine reads all keys, limits and settings again after 30 seconds and trusts them for 60 (`engine/persistence/app_keys.py:44-45`).
- `lift_block` finds the open login of an admin itself (`db/migrations/0017_lifts.sql:47`). In the dashboard `getAdmin` asks first (`auditor/dashboard/lib/access.ts:10`), and `readAction` also checks from which page a request comes, but demands a reason (`auditor/dashboard/lib/person.ts:12`).
- An open page asks every 2 seconds, and goes to the login page when the login has ended (`auditor/dashboard/lib/usePolling.ts:10`).

## Completeness claims
- The dashboard's database login can't read or change a table of apps: `grep -n "sentinel_dashboard" db/migrations/*.sql` returned no grant on `engine.apps`, `engine.app_keys` or `engine.app_settings`.
- The rules for settings are in one place: `grep -rn "without_answer is" db engine/core engine/v1 engine/persistence auditor` returned 1 match, in `0016_contract.sql`.

## Not verifiable locally
- none

## Open questions
- D-085: whether the dashboard should ask the engine on a second, closed port instead (non-blocking; the developer). The calls are in one file, so only that file and the check of the login would move.
