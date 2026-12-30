"""Storage held in memory, one version for each engine, with the same behaviour.

- `fake_supabase()` stands in for the hosted library that v2.1 imports.
- `FakeDatabase` stands in for `persistence.database.Database`.

Rows go through JSON on the way in and out, as they do with a real database.
"""

import json
import math
import types

import psycopg


class StorageDown(psycopg.OperationalError):
    """What a fake raises when it plays a database that can't be reached."""


def _copy(value):
    return json.loads(json.dumps(value))


# --- v2.1: the hosted library -------------------------------------------------

class _Query:
    def __init__(self, tables, name, down):
        self._rows = tables.setdefault(name, [])
        self._down = down
        self._filters = []
        self._action = ("select", None)

    def select(self, *_):
        return self

    def eq(self, column, value):
        self._filters.append((column, value))
        return self

    def insert(self, row):
        self._action = ("insert", row)
        return self

    def update(self, row):
        self._action = ("update", row)
        return self

    def upsert(self, row, on_conflict):
        self._action = ("upsert", (row, on_conflict.split(",")))
        return self

    def delete(self):
        self._action = ("delete", None)
        return self

    def execute(self):
        if self._down:
            raise StorageDown("database is down")
        name, value = self._action
        found = [r for r in self._rows if all(r.get(c) == v for c, v in self._filters)]
        if name == "insert":
            self._rows.append(_copy(value))
            found = [value]
        elif name == "update":
            for row in found:
                row.update(_copy(value))
        elif name == "upsert":
            new, keys = value
            old = [r for r in self._rows if all(r[k] == new[k] for k in keys)]
            if old:
                old[0].update(_copy(new))
            else:
                self._rows.append(_copy(new))
            found = [new]
        elif name == "delete":
            for row in found:
                self._rows.remove(row)
        return types.SimpleNamespace(data=_copy(found))


def fake_supabase(tables, down=False):
    """A module to put in `sys.modules["supabase"]`. Rows end up in `tables`."""
    module = types.ModuleType("supabase")
    module.Client = object
    module.create_client = lambda url, key: types.SimpleNamespace(
        table=lambda name: _Query(tables, name, down)
    )
    return module


# --- This version: persistence.database.Database ------------------------------

class FakeDatabase:
    """Answers the engine's own SQL statements from memory."""

    def __init__(self, tables, down=False):
        from persistence import audit_logger, model_store, repository

        self._contexts = tables.setdefault("user_context", [])
        self._models = tables.setdefault("user_behavior_models", [])
        self._logs = tables.setdefault("audit_logs", [])
        self._blocks = []
        self._down = down
        self._answers = {
            repository.SELECT_DEVICES: self._select_context,
            repository.SAVE_DEVICE: self._save_device,
            model_store.SELECT_MODEL: self._select_model,
            model_store.SELECT_MODELS: self._select_models,
            model_store.INSERT_MODEL: self._insert_model,
            model_store.UPDATE_MODEL: self._update_model,
            model_store.DELETE_MODEL: self._delete_model,
            audit_logger.INSERT_LOG: self._insert_log,
            audit_logger.INSERT_LOG_AND_BLOCK: self._insert_log_and_block,
            audit_logger.SELECT_BLOCK: self._select_block,
            audit_logger.INSERT_BLOCKED_TRY: self._insert_blocked_try,
        }

    def execute(self, sql, params):
        if self._down:
            raise StorageDown("database is down")
        return _copy(self._answers[sql](params))

    # Blocks keep real datetimes, so they are held apart from the rows that go through JSON
    def _insert_log_and_block(self, p):
        self._insert_log({"event_id": p["event_id"], "payload": p["payload"]})
        self._blocks.append({**p, "created_at": p["now"], "id": len(self._blocks) + 1, "last_answer_at": None})
        return []

    def _select_block(self, p):
        found = [{"id": b["id"], "stops": (b["session_id"], b["user_id"]) == (p["session_id"], p["user_id"]) and b["ends_at"] > p["now"],
                  "seconds_left": math.ceil((b["ends_at"] - p["now"]).total_seconds())} for b in self._blocks
                 if (b["session_id"] == p["session_id"] or (p["device_id"] and (b["user_id"], b["device_id"]) == (p["user_id"], p["device_id"])))
                 and b["created_at"] > p["strict_since"]]
        return [{**b, "lifted": {}} for b in sorted(found, key=lambda b: (b["stops"], b["seconds_left"]), reverse=True)[:1]]

    def _insert_blocked_try(self, p):
        block = self._blocks[p["block_id"] - 1]
        if block["last_answer_at"] and block["last_answer_at"] > p["answered_before"]:
            return []
        block["last_answer_at"] = p["now"]
        self._insert_log({"event_id": p["event_id"], "payload": p["payload"]})
        return [{"saved": True}]

    def _select_context(self, p):
        return [r for r in self._contexts if r["user_id"] == p["user_id"]]

    def _save_device(self, p):
        found = self._select_context(p)
        if not found:
            found = [{"user_id": p["user_id"], "proven_devices": []}]
            self._contexts += found
        others = [d for d in found[0]["proven_devices"] if d != p["device_id"]]
        found[0]["proven_devices"] = [*others, p["device_id"]][-p["most"]:]
        return []

    def _select_model(self, p):
        return [r for r in self._models
                if (r["user_id"], r["model_type"]) == (p["user_id"], p["model_type"])]

    def _select_models(self, p):
        return [r for r in self._models if r["user_id"] == p["user_id"]]

    def _insert_model(self, p):
        if not p["replace"] and self._select_model(p):
            return []
        for old in self._select_model(p):
            self._models.remove(old)
        self._models.append({**p, "model_version": 1})
        return [{"model_version": 1}]

    def _update_model(self, p):
        found = [r for r in self._select_model(p) if r["model_version"] == p["expected_version"]]
        for row in found:
            row.update({k: v for k, v in p.items() if k != "expected_version"})
            row["model_version"] += 1
        return found

    def _delete_model(self, p):
        for row in self._select_model(p):
            self._models.remove(row)
        return []

    def _insert_log(self, p):
        self._logs.append(dict(p))
        return []
