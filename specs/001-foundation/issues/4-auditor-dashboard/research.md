# Trace Brief: the auditor and the dashboard on the hosted service

**Spec**: `specs/001-foundation/spec.md` | **Traced at commit**: `52602bc` (`auditor/` is unchanged since `v2.1`) | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27, before any code changed. The line numbers are that commit's.

## Scope traced

- FR-003, FR-005, FR-006, US1: every place where the auditor and the dashboard use the hosted service, and what each one
  must still do afterwards.
- Not traced: how a review reaches its verdict. M0 doesn't change it.

## Entry points

- `POST /webhook/audit`: the hosted database calls it for every new row of `audit_logs` (`auditor/api/main.py:203-215`).
- The dashboard's pages, each through the proxy first (`auditor/dashboard/proxy.ts:37`, `auditor/dashboard/proxy.ts:142-153`).
- `auditor/api/setup/setup_rag.py:142`: run by hand, once, to store the policies.

## Behaviour today

- **Start**: the auditor stops when the hosted database's address or key is missing (`auditor/api/agents/utils.py:13-14`).
  It loads the embedding model by name, which downloads it when it is not on the disk (`auditor/api/agents/utils.py:19`).
- **Language models**: both are made at the start with the Groq key (`auditor/api/agents/utils.py:23-35`).
- **A review starts** from the webhook: it checks the secret (`auditor/api/main.py:221-240`), takes the record's payload
  (`auditor/api/main.py:248-254`) and answers before the review runs (`auditor/api/main.py:256-258`).
- **Reviews run one after the other**: the function is `async` but never waits for anything (`auditor/api/main.py:78-196`).
- **Trace**: each step adds one row with event, role, status and output; a failure is printed and the review goes on
  (`auditor/api/agents/utils.py:42-52`).
- **Policy search**: per search term, at most 1 policy with a similarity over 0.3, from the database function
  `match_documents` (`auditor/api/agents/intel.py:13-20`). The text gets its policy number added
  (`auditor/api/agents/intel.py:24`), doubles are removed, and nothing found gives one standard policy
  (`auditor/api/agents/intel.py:27-33`).
- **Policies**: 12 texts with a number and a category, added again on every run (`auditor/api/setup/setup_rag.py:77-136`).
- **Bans and rate limit** use `REDIS_URL` already (`auditor/api/agents/enforcer.py:38-43`).
- **Login**: email and password go from the browser to the hosted service, whose error text is shown
  (`auditor/dashboard/app/login/page.tsx:25-34`); then the main page opens (`auditor/dashboard/app/login/page.tsx:38-42`).
- **Every page** asks the hosted service who is logged in; nobody means the login page
  (`auditor/dashboard/proxy.ts:63-71`), and a logged-in analyst doesn't see the login page
  (`auditor/dashboard/proxy.ts:129-133`).
- **Role**: only `admin` sees the pages, anyone else "Access denied" (`auditor/dashboard/app/layout.tsx:29-46`).
- **Main page**: the browser reads the newest 25 records (`auditor/dashboard/app/page.tsx:91-110`), then gets each new one
  pushed (`auditor/dashboard/app/page.tsx:112-128`). It shows the newest 25 (`auditor/dashboard/app/page.tsx:78-82`).
- **Investigation**: the browser reads one record and its steps in order (`auditor/dashboard/app/investigate/[id]/page.tsx:41-48`),
  then gets new steps pushed; they show at once unless a replay is running
  (`auditor/dashboard/app/investigate/[id]/page.tsx:52-60`).
- **Sign out**: from the main page (`auditor/dashboard/app/page.tsx:84-88`) and from "Access denied"
  (`auditor/dashboard/components/auth/AccessDenied.tsx:11-14`).
- **The dashboard's image can't be built as it is**: it copies the standalone build (`auditor/dashboard/Dockerfile:40`),
  which is switched off (`auditor/dashboard/next.config.ts:4`).

## Completeness claims

- These are all the places with the hosted service: `git grep -il supabase -- auditor` returned 24 files: the ones cited above
  and `lib/supabaseClient.ts`, `lib/supabaseServer.ts`, `agents/__init__.py`; the READMEs, example settings and compose
  file; `package.json` with its lockfile, `requirements.txt`; and `auditor/api/backup/sentinel_agent.py`, which nothing
  imports.
- Only `setup_rag.py` writes policies: `git grep -n documents -- 'auditor/api/*.py'` returned that file, and calls to
  `match_documents` in `intel.py` and the unused backup.

## Not verifiable locally

- The text of `match_documents`. Assumed to be the hosted service's published example: similarity is 1 minus the cosine
  distance, over the threshold, nearest first.
- That the webhook was set for every new row, not a selection. The code says "whenever a new row is inserted"
  (`auditor/api/main.py:212`).

## Open questions

- none
