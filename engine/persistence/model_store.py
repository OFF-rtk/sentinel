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
import logging
import pickle
import zlib
import threading
from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, List, Optional

import psycopg

from .apps import current_app
from .database import get_database


logger = logging.getLogger(__name__)


class DamagedModel(psycopg.DataError):
    """The stored model can't be read, and trying again doesn't help. An error as any other: it is not "no model"."""


SELECT_MODEL = """
    SELECT model_blob, feature_window_count, model_version, checksum
    FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s
"""

SELECT_COUNT = """
    SELECT feature_window_count
    FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s
"""

# A model without a known version replaces whatever is there, and starts again at version 1.
INSERT_MODEL = """
    INSERT INTO engine.user_behavior_models
        (app, user_id, model_type, model_blob, feature_window_count, checksum, model_version)
    VALUES (%(app)s, %(user_id)s, %(model_type)s, %(model_blob)s, %(feature_window_count)s, %(checksum)s, 1)
    ON CONFLICT (app, user_id, model_type) DO UPDATE SET
        model_blob = excluded.model_blob,
        feature_window_count = excluded.feature_window_count,
        checksum = excluded.checksum,
        model_version = 1,
        last_trained_at = now(),
        created_at = now(),
        updated_at = now()
"""

# No row back means that someone else saved first.
UPDATE_MODEL = """
    UPDATE engine.user_behavior_models SET
        model_blob = %(model_blob)s,
        feature_window_count = %(feature_window_count)s,
        checksum = %(checksum)s,
        model_version = model_version + 1,
        last_trained_at = now(),
        updated_at = now()
    WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s AND model_version = %(expected_version)s
    RETURNING model_version
"""

DELETE_MODEL = """
    DELETE FROM engine.user_behavior_models WHERE app = %(app)s AND user_id = %(user_id)s AND model_type = %(model_type)s
"""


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


class ModelStore:
    """
    Postgres model persistence with optimistic locking.
    
    Supports:
    - HST model (per-user persistent anomaly detection)
    - Identity model (behavioral continuity)
    - Checksum verification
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
        else:
            logger.info("ModelStore initialized with Postgres")
    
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
        if not rows:
            logger.debug(f"No {model_type.value} model for user {user_id}")
            return None
        row = rows[0]
        
        # BaseException: river's Rust part can panic on damaged data, which is no Exception
        try:
            if len(row["model_blob"]) % 4 != 0:
                raise ValueError("its length can't be right")
            blob = base64.b64decode(row["model_blob"])
            try:
                blob = zlib.decompress(blob)
            except zlib.error:
                pass  # an old one, not compressed
            if row["checksum"] and hashlib.sha256(blob).hexdigest() != row["checksum"]:
                raise ValueError("its checksum is wrong")
            model = pickle.loads(blob)
        except (MemoryError, KeyboardInterrupt, SystemExit):
            raise  # says nothing about the model
        except BaseException as e:
            raise DamagedModel(f"The {model_type.value} model of {user_id} is damaged: {e}") from None
        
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
        found = []
        for model_type in ModelType:
            try:
                self.load_model(user_id, model_type)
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
        """Save model with optimistic locking. False: someone else saved first. Raises psycopg.Error when it can't be saved."""
        if self.db is None:
            return False
        
        blob = pickle.dumps(model)
        compressed = zlib.compress(blob, level=6)
        record = {
            "user_id": user_id,
            "model_type": model_type.value,
            "model_blob": base64.b64encode(compressed).decode("utf-8"),
            "feature_window_count": feature_window_count,
            "checksum": hashlib.sha256(blob).hexdigest(),
        }
        logger.info(f"Saving {model_type.value} for {user_id}: {len(blob)} bytes, compressed {len(compressed)}")
        
        if expected_version is None:
            self.db.execute(INSERT_MODEL, record)
            return True
        if not self.db.execute(UPDATE_MODEL, {**record, "expected_version": expected_version}):
            logger.warning(f"Version conflict {user_id}/{model_type.value}")
            return False
        return True
    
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
        window_increment: int = 1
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
        
        Returns:
            True if learning succeeded. Raises psycopg.Error, and then the stored model is as it was
        """
        lock = self._get_learn_lock(user_id, model_type)
        
        # One after the other: skipping would lose the windows, because the caller has already let go of them
        if not lock.acquire(timeout=self.LEARN_WAIT):
            logger.warning(f"Skipping {model_type.value} learning for {user_id}: another thread takes too long")
            return False
        
        try:
            for attempt in range(self.MAX_RETRIES):
                stored = self.load_model(user_id, model_type)
                
                if stored is None:
                    # Create new model
                    model = create_model_fn()
                    learn_fn(model)
                    if self.save_model(user_id, model, window_increment, model_type, None):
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
                
                logger.debug(f"Retry {attempt + 1} for {model_type.value}/{user_id}")
            
            logger.warning(f"Failed to learn after {self.MAX_RETRIES} retries")
            return False
        finally:
            lock.release()
    
    def get_sample_count(
        self,
        user_id: str,
        model_type: ModelType = ModelType.IDENTITY
    ) -> int:
        """Get feature_window_count without loading full model. Raises psycopg.Error."""
        if self.db is None:
            return 0
        
        rows = self.db.execute(SELECT_COUNT, {"user_id": user_id, "model_type": model_type.value})
        return rows[0]["feature_window_count"] if rows else 0
