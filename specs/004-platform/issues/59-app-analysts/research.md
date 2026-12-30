# Trace Brief: Each app's own analysts

**Spec**: issue 59, `specs/004-platform/spec.md`, system spec FR-019 | **Traced at commit**: `5bcc667` (`58-admin-screens`) | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29

## Scope traced
- Who gets data from the dashboard today, and every place where data of more than one app comes together. Not traced: the engine and the auditor, which have no analysts.

## Entry points
- Pages: `proxy.ts` asks for a login (`auditor/dashboard/proxy.ts:7-15`), the layout for the role (`auditor/dashboard/app/(analyst)/layout.tsx:11-15`)
- The feed, asked every 2 seconds (`auditor/dashboard/app/api/logs/route.ts:23-30`), one case (`auditor/dashboard/app/api/logs/[id]/route.ts:32-53`), a verdict (`auditor/dashboard/app/api/logs/[id]/verdict/route.ts:5-17`), a lift (`auditor/dashboard/app/api/logs/[id]/lift/route.ts:6-11`)
- Apps, keys, limits and settings (`auditor/dashboard/lib/apps.ts:43-61`)

## Behaviour today
- Data routes let in the role `admin` and nobody else (`auditor/dashboard/lib/access.ts:10-15`)
- The database gives the dashboard's login the rows of all apps, whoever asks (`db/migrations/0014_app_on_every_row.sql:28-30`), and the blocks too (`db/migrations/0017_lifts.sql:42`)
- `verdicts`, `looks` and `lifts` have no row rule at all (`db/migrations/0017_lifts.sql:5-38`). The name in a look or a verdict is what the route sends (`auditor/dashboard/app/api/logs/[id]/route.ts:26-28`)
- A lift asks the database for an open admin login (`db/migrations/0019_admin_screens.sql:16`)
- The dashboard's login may add and change people, their role included (`db/migrations/0004_dashboard.sql:11`)
- The number of waiting cases counts all apps (`auditor/dashboard/app/api/logs/route.ts:17-19`)
- **A hidden count**: the feed and the case send `id` (`auditor/dashboard/app/api/logs/route.ts:6`, `auditor/dashboard/app/api/logs/[id]/route.ts:7`), and each step of a review sends its own (`auditor/dashboard/app/api/logs/[id]/route.ts:42`). These numbers run through all apps (`db/migrations/0002_engine.sql:33`, `db/migrations/0003_auditor.sql:4`): two of them say how many records all apps had in between
- An open page ignores a 403 (`auditor/dashboard/lib/usePolling.ts:25-27`), and a case that was shown stays on the screen after a 404 (`auditor/dashboard/app/(analyst)/investigate/[id]/page.tsx:78`)
- Whether somebody is logged in is read from the database for every request, so a closed login ends at once (`auditor/dashboard/lib/access.ts:5`)

## Completeness claims
- The dashboard reaches the database in four of its own files besides the login library: `grep -rln "pool.query" auditor/dashboard/app auditor/dashboard/lib` returned the feed, the case, the verdict, `lib/apps.ts` and `lib/person.ts` (five with the lift)
- `dashboard_all_apps` is the only rule for the dashboard's login: `grep -rn "TO sentinel_dashboard USING" db/migrations` returned 2 matches, for 4 tables

## Not verifiable locally
- none

## Open questions
- How an invitation reaches the person (non-blocking; default: a link shown once to the admin; the developer)
