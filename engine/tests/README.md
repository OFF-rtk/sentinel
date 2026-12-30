# Tests

> **I'm in the tests folder — what do I do?**

## Quick Reference

```bash
# From engine/, with its virtual environment active: source .venv/bin/activate
# (made as engine/README.md says)

# Run all tests
pytest

# Run a specific module
pytest tests/models/

# Run a specific file
pytest tests/models/test_keyboard_model.py

# Run with output
pytest -v -s

# Stop on first failure
pytest -x
```

## Naming Convention

```
test_<source_file>.py
```

Example: `core/models/keyboard.py` → `tests/models/test_keyboard_model.py`

## Directory Structure

```
tests/
├── assets/           # Human recordings & generators
├── models/           # Model tests
├── processors/       # Processor tests
├── schemas/          # Schema validation tests
├── persistence/      # Storage on real Postgres (integration); test_pause.py, the one try after a failure (unit)
├── stack/            # Migrations, compose.yaml, settings script, the checks on GitHub, the attack study's guards, record numbers used once, data that is older than its time (integration)
├── replay/           # Fixed sessions and fakes for test_same_decisions.py; batch_sizes.py, lost_key_up.py, strange_runs.py, visits.py, honest_lines.py, question_cost.py and old_data_cost.py are run by hand; fill_before_apps.py made assets/before_apps.sql.gz; ordinary_use.py writes the records the auditor counts its model calls on
├── v1/               # The contract /v1: each address, sessions before a login, batches, settings, test keys, the saved copy and the examples in docs/api, the records; test_older_strikes.py, what a proof ends when it is sent again; test_deletion.py, a deleted user leaves no trace, and no new table or key is forgotten (integration)
├── conftest.py       # Shared fixtures
├── test_api.py       # API endpoint tests (integration)
├── test_app_keys.py         # Only known apps ask, one owner per session, one question per answer (integration)
├── test_apps.py             # Two apps share nothing, keys change without a break, limits per app (integration)
├── test_client_guide.py     # The sample client in docs/sentinel_middleware.md, run against the engine (integration)
├── test_location_file.py    # With and without the location file
├── test_version.py          # One version number, in the code and the docs
├── test_bad_input.py        # Bad requests are refused, typed text is stored nowhere (integration)
├── test_blocks.py           # A block stops one session and is saved with its record (integration)
├── test_lifts.py            # A person lifts a block: the session goes on, everything else stays (integration)
├── test_proof.py            # A stranger does not become the owner; the owner gets in with one proof (integration)
├── test_part_down.py        # Redis or Postgres down, slow or full, and two requests at once (integration)
├── test_ordinary_use.py     # This engine still writes eval/auditor/engine-records.json and engine-blocks.json
├── test_learning.py         # The typing model keeps learning, in batches of any size (integration)
├── test_same_decisions.py   # This version against tag v2.1 (integration)
└── test_orchestrator.py  # Orchestrator tests (integration)
```

## The app key and sessions

All tests are the app `first`, also when they look into the storage outside of a request (`conftest.py`). Only `test_apps.py` and `stack/test_app_rules.py` use other apps.

The engine refuses requests without the app key and sessions nobody started. `conftest.py` makes a new key for each run, and
`app_client()` gives a client that sends it and starts a session under the name the test chose. Only `test_app_keys.py`
and `test_client_guide.py` go through `POST /sessions`, as an app does.

## Test Categories

| Marker | Description | Requires |
|--------|-------------|----------|
| `unit` | Fast, isolated tests | Nothing |
| `integration` | Full system tests | Redis + Postgres |

## Integration Test Prerequisites

```bash
# At the top of the repo. The first line is needed once.
bash scripts/create-env.sh
docker compose up --build --wait
```

---

📖 **For test philosophy, mapping rules, and invariants, see [docs/testing.md](../docs/testing.md)**
