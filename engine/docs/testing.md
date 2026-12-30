# Testing Philosophy & Standards

How the engine is tested, what the tests show, and what must always hold.

> **This file answers:** "How do I know the system is correctly verified?"

---

## Test Philosophy

The engine has four kinds of tests:

### 1. Unit Tests (Fast, Isolated)

- **Scope**: Individual functions, classes, and methods
- **Dependencies**: None external (no Redis, no Postgres)
- **Data**: Synthetic fixtures or recorded human data from CSVs
- **Purpose**: Verify correctness of business logic in isolation

```python
def test_dwell_time(keyboard_processor):
    for i in range(50):  # one window; each key is held for 100 ms
        result = keyboard_processor.process_event(make_event("a", KeyEventType.DOWN, i * 200.0))
        keyboard_processor.process_event(make_event("a", KeyEventType.UP, i * 200.0 + 100.0))
    assert result["dwell_time_mean"] == pytest.approx(100.0)
```

### 2. Integration Tests (Real Dependencies)

- **Scope**: Multi-component flows (API → Orchestrator → Persistence)
- **Dependencies**: Real Redis and Postgres from the local stack. The tests make their own database and drop it, use Redis database 15, and refuse any address that is not on this computer
- **Data**: Unique session IDs with timestamps for isolation
- **Purpose**: Verify the system works end-to-end with real infrastructure

```python
def test_keyboard_then_evaluate(client):
    # Stream keyboard events via API
    response = client.post("/stream/keyboard", json=keyboard_payload)
    assert response.status_code == 204
    
    # Then evaluate via API
    response = client.post("/evaluate", json=eval_payload)
    assert response.status_code == 200
    assert response.json()["decision"] in ["ALLOW", "CHALLENGE", "BLOCK"]
```

### 3. Property-Based Tests (Invariant Verification)

- **Scope**: Algorithmic invariants that must always hold
- **Method**: Test with boundary values, random inputs, and edge cases
- **Purpose**: Catch edge cases humans wouldn't think to test

Examples:
- Risk scores are always in [0.0, 1.0]
- Dwell times are always positive
- A stroke that breaks a hard mouse rule always scores 1.0

### 4. Same Decisions as v2.1 (Replay)

- **Scope**: the whole engine through its API, with a fixed clock
- **Method**: the same recorded and generated sessions go through tag `v2.1` and this version; every answer, audit
  record (as built, and as stored), learned model and stored device must be identical, on fakes, on real Postgres, and
  with the database down. Sessions that are meant to differ are listed in the test, each with its decisions before and now. Extra decisions in small steps around each limit notice a limit that moved by 0.01
- **Needs**: the tag (`git fetch origin tag v2.1`), about 85 seconds and 750 MB of memory
- **Purpose**: show exactly which decisions a change alters, and that no other does. A change that is meant to alter
  decisions adds them to the list, with the reason (D-024)

---

## Source → Test Mapping Rules

Test files follow this pattern where they can; the table lists what tests what:

```
core/<module>/<file>.py → tests/<module>/test_<file>.py
```

### Mapping Table

| Source File | Test File |
|-------------|-----------|
| `core/processors/keyboard.py` | `tests/processors/test_keyboard_processor.py` |
| `core/processors/mouse.py` | `tests/processors/test_mouse_processor.py` |
| `core/models/keyboard.py` | `tests/models/test_keyboard_model.py` |
| `core/models/mouse.py` | `tests/models/test_mouse_model.py` |
| `core/models/navigator.py` | `tests/models/test_navigator_model.py` |
| `core/schemas/inputs.py` | `tests/schemas/test_schemas.py` |
| `core/schemas/outputs.py` | `tests/schemas/test_schemas.py` |
| `core/orchestrator.py` | `tests/test_orchestrator.py` |
| `main.py` | `tests/test_api.py` |
| Blocks, strikes, limits and records, across files | `tests/test_blocks.py` |
| What a person's lift of a block changes, and what it doesn't, across files | `tests/test_lifts.py` |
| Which strikes a proof ends when its report is sent again, across files | `tests/v1/test_older_strikes.py` |
| Proofs, known devices, strange typing, who teaches the models, across files | `tests/test_proof.py` |
| Redis or Postgres down, slow or full; two requests at once, across files | `tests/test_part_down.py` |
| `core/version.py`, and the version in the docs | `tests/test_version.py` |
| `v1/`, `core/rules.py`, `core/sentences.py`, `docs/api/` | `tests/v1/` |
| `persistence/before_login.py` | `tests/v1/test_room_before_login.py`; the flood itself `attacks/security/flood_before_login.py` |
| `persistence/` (Postgres) | `tests/persistence/test_storage.py` |
| `persistence/pause.py` | `tests/persistence/test_pause.py`; with the real parts `tests/test_part_down.py` |
| `persistence/location_file.py` | `tests/test_location_file.py` |
| `db/`, `compose.yaml`, `scripts/`, `.github/workflows/`, the guards of `attacks/security/` (top of the repo) | `tests/stack/` |
| Everything together, against tag `v2.1` | `tests/test_same_decisions.py` |

### Naming Conventions

- Test files: `test_<source_name>.py`
- Test classes: `TestFeatureName` or `TestClassName`
- Test methods: `test_<what_is_being_tested>`

---

## What MUST Be Tested

### Always Test

| Category | Examples | Why |
|----------|----------|-----|
| **Public APIs** | Every endpoint in `main.py` | Contract guarantee |
| **Decision Logic** | ALLOW/CHALLENGE/BLOCK thresholds | Security-critical paths |
| **Physics Rules** | Teleport detection, linearity checks | Bot detection accuracy |
| **Boundary Conditions** | Min/max values, empty inputs | Prevent edge case bugs |
| **Error Paths** | Invalid payloads, rate limiting | Graceful degradation |
| **Idempotency** | `eval_id` deduplication | Correctness under retry |

### Test Data Requirements

| Type | Requirement |
|------|-------------|
| **Human Behavior** | Use real recorded CSVs (`human_keyboard_recording.csv`, `human_mouse_recording.csv`) |
| **Bot Patterns** | Generate synthetic data with known anomalies (constant timing, perfect lines) |
| **Cold Start** | Test with zero prior data (no identity, no model) |
| **Session Isolation** | Use `test_` prefix and timestamp suffixes for unique session IDs |

---

## What Should NOT Be Tested

| Don't Test | Reason |
|------------|--------|
| Third-party library internals | e.g., Pydantic's serialization, River's HST internals |
| Private methods (`_method`) | Implementation details that may change |
| Logging output content | Side effects, not behavior |
| Exact floating-point values | Use `pytest.approx()` for numerical comparisons |
| Postgres/Redis configuration | Infrastructure, not application logic |

---

## Test Invariants

These properties **must always hold**. A test that breaks one of them shows a bug:

### Risk Scores

```python
assert 0.0 <= result.risk <= 1.0  # Always bounded
```

### Decision Thresholds

No risk alone gives a BLOCK. Without a fixed rule, a trusted session or a cold start, in NORMAL mode (all limits:
[decision-engine.md](decision-engine.md)):

```python
if result.risk >= 0.50:
    assert result.decision == SentinelDecision.CHALLENGE
else:
    assert result.decision == SentinelDecision.ALLOW
```

### Mouse rules

```python
# More than 300 px, on average less than 0.2 px from a straight line, and neither level nor upright (the edge of the screen)
assert mouse_model.score_one(stroke) == (1.0, ["inhuman_linearity"])
```

### Timing Invariants

```python
assert dwell_time >= 0  # No negative durations
```

### Idempotency

```python
result1 = orchestrator.evaluate(payload_with_eval_id)
result2 = orchestrator.evaluate(payload_with_eval_id)
assert result1.decision == result2.decision
assert result1.risk == result2.risk
# Another question with the same eval_id raises AnotherQuestionError, a 409 in the API
```

---

## CI Enforcement

### Required Checks

`.github/workflows/checks.yml` runs on every pull request and on `main`. It needs no account and no key.

| Check | What it runs | Fails when |
|-------|--------------|------------|
| Engine tests | all of `tests/`, on Postgres and Redis from `compose.yaml` | a test fails, or less than 80% of `core/models`, `core/processors` and `core/schemas` together is covered |
| Method tests | the tests of `.claude/skills/sentinel-sdlc` | a test fails |
| Lint | `uvx ruff@0.17.8 check` on all Python except `legacy/` (rules: `ruff.toml`) | it finds an unused or undefined name, a bare `except` or a similar mistake |
| Types | `mypy` on the engine (rules: `engine/mypy.ini`), not on the tests | types don't fit, or an exception to the rules is no longer needed |
| Auditor | `mypy` (rules: `auditor/api/mypy.ini`), not on the tests, all tests of `auditor/api`, on Postgres and Redis from `compose.yaml`, and the tests of `eval/auditor`, which run `v2.1` and today's review on fixed answers | types don't fit, or a test fails |
| Dashboard | ESLint, the TypeScript check and all tests of `auditor/dashboard`, on Postgres from `compose.yaml`; then the built dashboard in Firefox and Chromium | any of them finds something, a warning of ESLint included; a page asks another website for something, or doesn't work |

- **Names**: checks are required on `main` by name, so a renamed check blocks every PR. `tests/stack/test_checks.py`
  guards the names, and that no check can be skipped.
- **Logs are public**: a failing test shows its assertion, not what the program printed. Run it locally for the rest.
- **Auditor and Dashboard** (D-051) use the Python, PyTorch and Node.js of the images, and need no key: the auditor's tests
  replace the language models and the embedding model. The images themselves are not built.

### Pre-Commit Workflow

```bash
# From engine/, with the stack running. Before every commit:
.venv/bin/pytest -x --tb=short

# With coverage, before a merge:
.venv/bin/pytest --cov=core --cov-report=term-missing
```

### Coverage

Measured on 2026-12-27 (issue 5), all tests except `test_same_decisions.py`, which runs the engine in separate processes:

| Module | Covered | Goal |
|--------|---------|------|
| `core/models/keyboard.py` | 66% | 90% |
| `core/models/mouse.py` | 83% | 90% |
| `core/models/navigator.py` | 100% | 90% |
| `core/processors/keyboard.py` | 95% | 90% |
| `core/processors/mouse.py` | 90% | 90% |
| `core/schemas/` | 100% | 100% |
| `core/orchestrator.py` | 75% | 80% |
| `main.py` (API) | 68% | 80% |

`core/processors/context.py` is left out of the count (`.coveragerc`).

---

## Test Data Assets

### Human Behavior Recordings

Located in `tests/assets/`:

| File | Events | Duration | Use Case |
|------|--------|----------|----------|
| `human_keyboard_recording.csv` | 1,518 | about 102 s | Typing features, and training the typing model |
| `human_mouse_recording.csv` | 16,241 | about 45 min, with long pauses | Stroke features, and the mouse rules |

### Generator Scripts

Located in `tests/assets/generators/`:

| Script | Purpose |
|--------|---------|
| `record_keystrokes.py` | Record real human typing (run locally) |
| `record_mouse.py` | Record real human mouse movements |

### Bot Patterns

Made inside the tests, for example:

```python
def generate_bot_keyboard_events(base_ts, count=50):
    """Perfectly timed keystrokes (0 variance)."""
    events = []
    for i in range(count):
        events.append(KeyboardEvent(key=chr(97+i%26), event_type=DOWN, timestamp=base_ts + i*150))
        events.append(KeyboardEvent(key=chr(97+i%26), event_type=UP, timestamp=base_ts + i*150 + 100))
    return events
```

---

## Adding New Tests

### Checklist

1. ☐ Create test file matching source: `core/foo/bar.py` → `tests/foo/test_bar.py`
2. ☐ Import shared fixtures from `conftest.py`
3. ☐ Cover all public methods of the class/module
4. ☐ Include both success and failure cases
5. ☐ Use real human data for human behavior tests
6. ☐ Use synthetic data with known properties for bot tests
7. ☐ Verify invariants hold (score bounds, decision thresholds)
8. ☐ Run `.venv/bin/pytest` before committing

### Test Class Template

```python
"""
Tests for core/module/feature.py
"""
import pytest
from core.module.feature import FeatureClass


class TestFeatureClass:
    """Tests for FeatureClass functionality."""
    
    def test_basic_operation(self, fixture):
        """Verify basic functionality works."""
        result = fixture.do_something()
        assert result is not None
    
    def test_edge_case_empty_input(self, fixture):
        """Empty input should return safe default."""
        result = fixture.do_something([])
        assert result == expected_default
    
    def test_boundary_max_value(self, fixture):
        """Maximum values are handled correctly."""
        result = fixture.do_something(MAX_VALUE)
        assert 0.0 <= result <= 1.0


class TestFeatureClassBotDetection:
    """Bot detection tests for FeatureClass."""
    
    def test_detects_constant_timing(self, fixture):
        """Zero-variance timing triggers high score."""
        bot_data = generate_constant_timing()
        score = fixture.compute_score(bot_data)
        assert score > 0.8
```

---

## Summary

| Question | Answer |
|----------|--------|
| How do I run tests? | `.venv/bin/pytest` from `engine/`, with the stack running |
| Where's the test for X? | `tests/<module>/test_<X>.py` |
| What must be tested? | Public APIs, decisions, physics, boundaries |
| What shouldn't be tested? | Library internals, private methods, logging |
| How is quality enforced? | All tests, 80% coverage, lint and types on every PR |
| What invariants must hold? | Score bounds, decision thresholds, idempotency |
