"""
Sentinel Model Store

Postgres persistence for behavioral models.
Uses the engine.user_behavior_models table.

Supports two model types:
- keyboard_hst: HST model for session anomaly detection (per-user persistent)
- keyboard_identity: Identity model for continuity detection
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import pickle
import zlib
import threading
from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

import psycopg

from .apps import current_app
from .database import get_database
from .errors import OurOwn


logger = logging.getLogger(__name__)


class DamagedModel(OurOwn, psycopg.DataError):
    """The stored model can't be read or isn't one that the engine saved, and trying again doesn't help. An error as any other: it is not "no model"."""


SELECT_MODEL = """
    SELECT model_type, model_blob, feature_window_count, model_version, checksum, signature
    FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s
"""

SELECT_MODELS = """
    SELECT model_type, model_blob, feature_window_count, model_version, checksum, signature
    FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s
"""

# Starts at version 1. What is there is replaced only when that is wanted; else no row back means that someone else saved first.
INSERT_MODEL = """
    INSERT INTO engine.user_behavior_models
        (app, user_id, model_type, model_blob, feature_window_count, checksum, signature, model_version)
    VALUES (%(app)s, %(user_id)s, %(model_type)s, %(model_blob)s, %(feature_window_count)s, %(checksum)s, %(signature)s, 1)
    ON CONFLICT (app, user_id, model_type) DO UPDATE SET
        model_blob = excluded.model_blob,
        feature_window_count = excluded.feature_window_count,
        checksum = excluded.checksum,
        signature = excluded.signature,
        model_version = 1,
        last_trained_at = now(),
        created_at = now(),
        updated_at = now()
    WHERE %(replace)s
    RETURNING model_version
"""

# No row back means that someone else saved first.
UPDATE_MODEL = """
    UPDATE engine.user_behavior_models SET
        model_blob = %(model_blob)s,
        feature_window_count = %(feature_window_count)s,
        checksum = %(checksum)s,
        signature = %(signature)s,
        model_version = model_version + 1,
        last_trained_at = now(),
        updated_at = now()
    WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s AND model_version = %(expected_version)s
    RETURNING model_version
"""

DELETE_MODEL = """
    DELETE FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s
"""


MIN_KEY = 32  # characters


class ModelType(str, Enum):
    """Model types stored in Postgres."""
    HST = "keyboard_hst"
    IDENTITY = "keyboard_identity"


@dataclass
class StoredModel:
    """Model data from Postgres."""
    model: Any
    feature_window_count: int
    model_version: int
    user_id: str
    model_type: ModelType


class Models:
    """
    A user's models, as one read finds them: for a whole question, from judging to learning (FR-015).
    
    Nothing is read before it is needed. Each method raises psycopg.Error.
    """
    
    def __init__(self, store: ModelStore, user_id: str) -> None:
        self.user_id = user_id
        self._store = store
        self._rows: Optional[Dict[str, Dict[str, Any]]] = None
    
    def _row(self, model_type: ModelType) -> Optional[Dict[str, Any]]:
        if self._rows is None:
            db = self._store.db
            self._rows = {row["model_type"]: row for row in db.execute(SELECT_MODELS, {"user_id": self.user_id})} if db else {}
        return self._rows.get(model_type.value)
    
    def count(self, model_type: ModelType) -> int:
        """How many windows the model has learned, 0 without one."""
        row = self._row(model_type)
        return row["feature_window_count"] if row else 0
    
    def open(self, model_type: ModelType) -> Optional[StoredModel]:
        """The model, or None when this user has none. A new copy each time, because learning changes it. Raises DamagedModel."""
        row = self._row(model_type)
        return self._store.opened(row, self.user_id, model_type) if row else None


class ModelStore:
    """
    Postgres model persistence with optimistic locking.
    
    Supports:
    - HST model (per-user persistent anomaly detection)
    - Identity model (behavioral continuity)
    - A signature: a model that the engine didn't save itself is never opened, because opening one can run code (D-087)
    - Retry loop for concurrent updates
    """
    
    MAX_RETRIES = 3
    LEARN_WAIT = 3.0  # seconds
    
    # One lock per app, user and model, to serialize learn_with_retry calls
    _learn_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
    _lock_guard = threading.Lock()  # Protects _learn_locks dict itself
    
    def __init__(self) -> None:
        """Use the Postgres in DATABASE_URL."""
        self.db = get_database()
        if self.db is None:
            logger.warning("DATABASE_URL is not set, model store disabled")
            return
        self._key = os.environ.get("MODEL_SIGNING_KEY", "").strip().encode()
        if len(self._key) < MIN_KEY:
            raise RuntimeError("MODEL_SIGNING_KEY is missing or too short. bash scripts/create-env.sh makes one")
        logger.info("ModelStore initialized with Postgres")
    
    def models_of(self, user_id: str) -> Models:
        """All models of this user, read once and only when one of them is needed."""
        return Models(self, user_id)
    
    def _signature(self, user_id: str, record: Dict[str, Any]) -> str:
        """For this model of this user of this app: moved to somebody else, it is worth nothing."""
        signed = [current_app().app, user_id, *(record[part] for part in ("model_type", "feature_window_count", "checksum", "model_blob"))]
        return hmac.new(self._key, json.dumps(signed).encode(), hashlib.sha256).hexdigest()
    
    def load_model(
        self,
        user_id: str,
        model_type: ModelType = ModelType.IDENTITY
    ) -> Optional[StoredModel]:
        """
        The model, or None when this user has none. Raises psycopg.Error: "could not read" is not "none" (FR-017).
        
        DamagedModel: it stays as it is until the app reports a proof (replace_damaged), so nobody gets a model of their own
        silently, and the owner isn't asked for ever (H-001).
        """
        if self.db is None:
            return None
        
        which = {"user_id": user_id, "model_type": model_type.value}
        rows = self.db.execute(SELECT_MODEL, which)
        return self.opened(rows[0], user_id, model_type) if rows else None
    
    def opened(self, row: Dict[str, Any], user_id: str, model_type: ModelType) -> StoredModel:
        """The model of a row. Raises DamagedModel."""
        # First of all: nothing of a model is touched that somebody else could have written
        if not hmac.compare_digest((row["signature"] or "").encode(), self._signature(user_id, row).encode()):
            raise DamagedModel(f"The {model_type.value} model doesn't have the engine's signature")
        # BaseException: river's Rust part can panic on damaged data, which is no Exception
        try:
            model = pickle.loads(zlib.decompress(base64.b64decode(row["model_blob"])))
        except (MemoryError, KeyboardInterrupt, SystemExit):
            raise  # says nothing about the model
        except BaseException as e:  # ours, but made by another version of a library
            raise DamagedModel(f"The {model_type.value} model can't be opened: {type(e).__name__}") from None
        
        return StoredModel(
            model=model,
            feature_window_count=row["feature_window_count"],
            model_version=row["model_version"],
            user_id=user_id,
            model_type=model_type
        )
    
    def replace_damaged(self, user_id: str) -> None:
        """After a proof: delete the user's models that are damaged, so that learning starts again. Raises psycopg.Error."""
        for model_type in self.damaged(user_id):
            self.db.execute(DELETE_MODEL, {"user_id": user_id, "model_type": model_type})  # type: ignore[union-attr]
    
    def damaged(self, user_id: str) -> List[str]:
        """The types of the user's models that are damaged and that a proof replaces. Raises psycopg.Error."""
        found, models = [], self.models_of(user_id)
        for model_type in ModelType:
            try:
                models.open(model_type)
            except DamagedModel as e:
                logger.error(f"{e}. The user passed a proof, so it is deleted and learning starts again")
                found.append(model_type.value)
        return found
    
    def save_model(
        self,
        user_id: str,
        model: Any,
        feature_window_count: int,
        model_type: ModelType = ModelType.IDENTITY,
        expected_version: Optional[int] = None
    ) -> bool:
        """
        Save model with optimistic locking. False: someone else saved first. expected_version: 0 when there was none, None replaces whatever is there.
        
        Raises psycopg.Error when it can't be saved.
        """
        if self.db is None:
            return False
        
        blob = pickle.dumps(model)
        compressed = zlib.compress(blob, level=6)
        record: Dict[str, Any] = {
            "user_id": user_id,
            "model_type": model_type.value,
            "model_blob": base64.b64encode(compressed).decode("utf-8"),
            "feature_window_count": feature_window_count,
            "checksum": hashlib.sha256(blob).hexdigest(),
        }
        record["signature"] = self._signature(user_id, record)
        logger.info(f"Saving {model_type.value}: {len(blob)} bytes, compressed {len(compressed)}")
        
        if expected_version:
            saved = self.db.execute(UPDATE_MODEL, {**record, "expected_version": expected_version})
        else:
            saved = self.db.execute(INSERT_MODEL, {**record, "replace": expected_version is None})
        if not saved:
            logger.warning(f"Version conflict of a {model_type.value}")
        return bool(saved)
    
    def _get_learn_lock(self, user_id: str, model_type: ModelType) -> threading.Lock:
        """Get or create a per-user per-model lock."""
        lock_key = f"{current_app().app}:{user_id}:{model_type.value}"
        with self._lock_guard:
            return self._learn_locks[lock_key]
    
    def learn_with_retry(
        self,
        user_id: str,
        model_type: ModelType,
        learn_fn: Callable[[Any], None],
        create_model_fn: Callable[[], Any],
        window_increment: int = 1,
        known: Optional[Models] = None
    ) -> bool:
        """
        Load-train-save with retry loop for concurrent safety.
        
        Uses a per-user per-model threading lock to serialize access.
        This prevents concurrent load-train-save cycles from producing
        corrupted blobs due to partial reads during writes.
        
        Args:
            user_id: User identifier
            model_type: HST or IDENTITY
            learn_fn: Function to update model (receives model object)
            create_model_fn: Factory for new models if none exists
            window_increment: Number of windows being added
            known: What the caller has read already. Read again only when someone else has saved since
        
        Returns:
            True if learning succeeded. Raises psycopg.Error, and then the stored model is as it was
        """
        lock = self._get_learn_lock(user_id, model_type)
        
        # One after the other: skipping would lose the windows, because the caller has already let go of them
        if not lock.acquire(timeout=self.LEARN_WAIT):
            logger.warning(f"Skipping {model_type.value} learning: another thread takes too long")
            return False
        
        try:
            for attempt in range(self.MAX_RETRIES):
                stored = known.open(model_type) if known and attempt == 0 else self.load_model(user_id, model_type)
                
                if stored is None:
                    # Create new model
                    model = create_model_fn()
                    learn_fn(model)
                    if self.save_model(user_id, model, window_increment, model_type, 0):
                        return True
                else:
                    # Update existing
                    learn_fn(stored.model)
                    new_count = stored.feature_window_count + window_increment
                    if self.save_model(
                        user_id,
                        stored.model,
                        new_count,
                        model_type,
                        stored.model_version
                    ):
                        return True
                
                logger.debug(f"Retry {attempt + 1} for {model_type.value}")
            
            logger.warning(f"Failed to learn after {self.MAX_RETRIES} retries")
            return False
        finally:
            lock.release()
