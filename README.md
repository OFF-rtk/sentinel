# Sentinel

A behavioural security platform: it catches bots and account takeovers by *how* people type and move the mouse,
not only by which password they give.

**Status: being remastered in public.** This repo brings the earlier Sentinel repos together, with their full
history, so the remaster can measure, fix and prove what Sentinel does. Version 2.1 has no measured results yet.
They come from a baseline on a rebuilt real attack ([plan](docs/remaster-plan.md)).

| Folder | What | Came from |
|---|---|---|
| `engine/` | The real-time detection engine | [sentinel-core](https://github.com/OFF-rtk/sentinel-core) |
| `auditor/` | LLM review of flagged sessions, and the analyst dashboard | [sentinel-auditor](https://github.com/OFF-rtk/sentinel-auditor) |
| `attacks/` | Bots used to attack the demo | [sentinel-bot](https://github.com/OFF-rtk/sentinel-bot) (imported without history) |
| `db/` | Database tables as SQL migrations, one schema and login per service | new |
| `legacy/vault-treasury/` | The old demo app, kept until the new payouts app replaces it | [vault-treasury](https://github.com/OFF-rtk/vault-treasury) |

## Run it

You need Docker. No accounts and no keys. The first line is needed once; it makes local passwords.

```bash
bash scripts/create-env.sh
docker compose up --build --wait
curl http://127.0.0.1:8100/health
```

This starts Postgres (port 5433), Redis (6380) and the engine (8100), open to this computer only. The auditor and the
dashboard join them in issue 4. `docker compose down` stops everything and keeps the data;
`docker compose down --volumes` also deletes the data. More: [the engine](engine/README.md),
[storage](engine/docs/storage.md), [the optional location file](engine/assets/README.md).

How it is built: the [method](.claude/sdlc.md), the [decisions](.claude/decisions.md), the
[problems and fixes](docs/journal/problems.md), the [case study](docs/case-study-draftkings-2022.md) and the
[specs](specs/). Details of unfixed problems are held back until they are fixed.

License: MIT (see `engine/LICENSE`).
