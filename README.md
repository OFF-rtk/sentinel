# Sentinel

A behavioural security platform: it judges *how* people type and move the mouse, not only which password they give, to
tell bots and account takeovers from the real user.

**Status: being remastered in public.** This repo brings the earlier Sentinel repos together, with their full
history, so the remaster can measure, fix and prove what Sentinel does. Version 2.1 has no measured results yet.
They come from a baseline on a rebuilt real attack ([plan](docs/remaster-plan.md)).

| Folder | What | Came from |
|---|---|---|
| `engine/` | The real-time detection engine | [sentinel-core](https://github.com/OFF-rtk/sentinel-core) |
| `auditor/` | LLM review of flagged sessions, and the analyst dashboard | [sentinel-auditor](https://github.com/OFF-rtk/sentinel-auditor) |
| `attacks/` | Bots used to attack the demo | [sentinel-bot](https://github.com/OFF-rtk/sentinel-bot) (imported without history) |
| `eval/auditor/` | Made-up cases, and the tool that measures the auditor's review | new |
| `sdk/` | Ready-made code for an app that asks Sentinel: its page and its server | new |
| `db/` | Database tables as SQL migrations, one schema and login per service | new |
| `legacy/vault-treasury/` | The old demo app, kept until the new payouts app replaces it | [vault-treasury](https://github.com/OFF-rtk/vault-treasury) |

## Run it

You need Docker. No accounts. The first line makes local passwords and the app key. It is needed once, and again when an
update adds a setting; it then keeps what is there.

```bash
bash scripts/create-env.sh
docker compose up --build --wait
curl http://127.0.0.1:8100/health
```

This starts Postgres (port 5433), Redis (6380), the engine (8100), the auditor (8101) and the analyst dashboard (3100),
open to this computer only. To open the dashboard, make a password for the example analyst, then log in at
<http://127.0.0.1:3100>:

```bash
docker compose exec dashboard node scripts/set-password.mjs analyst@example.com
```

Without your own Groq key the AI doesn't review flagged records; they wait for a person, and the dashboard says so
([the auditor](auditor/README.md)). Do you have a `.env` from before? Run the first line again: it adds what is missing.

That key belongs to the first app. Each further app gets its own key, limits and data:

```bash
docker compose run --rm migrate python /db/apps.py add shop
```

The key is shown once. The dashboard can do the same under **APPS**. [All commands](engine/docs/storage.md#apps-keys-and-limits). **To protect a first action in a page, follow the [quickstart](docs/quickstart.md)**, or open <http://127.0.0.1:3100/connect>: the same text, with a console to try a test key. What Sentinel is, for somebody new, with what was measured and what isn't solved: <http://127.0.0.1:3100/welcome>.

`docker compose down` stops everything and keeps the data;
`docker compose down --volumes` also deletes the data. More: [the engine](engine/README.md),
[storage](engine/docs/storage.md), [the optional location file](engine/assets/README.md).

How it is built: the [method](.claude/sdlc.md), the [decisions](.claude/decisions.md), the
[problems and fixes](docs/journal/problems.md), the [case study](docs/case-study-draftkings-2022.md) and the
[specs](specs/). Security holes that are still open are listed there too,
and the [attack study](attacks/security/README.md) shows how each was found.

License: MIT (see `engine/LICENSE`).
