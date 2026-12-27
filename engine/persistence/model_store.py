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
from typing import Any, Callable, Optional

from .database import get_database


logger = logging.getLogger(__name__)


SELECT_MODEL = """
    SELECT model_blob, feature_window_count, model_version, checksum
    FROM engine.user_behavior_models WHERE user_id = %(user_id)s AND model_type = %(model_type)s
"""

SELECT_COUNT = """
    SELECT feature_window_count
    FROM engine.user_behavior_models WHERE user_id = %(user_id)s AND model_type = %(model_type)s
"""

# A model without a known version replaces whatever is there, and starts again at version 1.
INSERT_MODEL = """
    INSERT INTO engine.user_behavior_models
        (user_id, model_type, model_blob, feature_window_count, checksum, model_version)
    VALUES (%(user_id)s, %(model_type)s, %(model_blob)s, %(feature_window_count)s, %(checksum)s, 1)
    ON CONFLICT (user_id, model_type) DO UPDATE SET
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
    WHERE user_id = %(user_id)s AND model_type = %(model_type)s AND model_version = %(expected_version)s
    RETURNING model_version
"""

DELETE_MODEL = """
    DELETE FROM engine.user_behavior_models WHERE user_id = %(user_id)s AND model_type = %(model_type)s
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
    
    # Per-user locks to serialize learn_with_retry calls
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
        """Load model from Postgres with checksum verification."""
        if self.db is None:
            return None
        
        which = {"user_id": user_id, "model_type": model_type.value}
        
        try:
            rows = self.db.execute(SELECT_MODEL, which)
            
            if not rows:
                logger.debug(f"No {model_type.value} model for user {user_id}")
                return None
            
            row = rows[0]
            blob = row["model_blob"]
            stored_checksum = row["checksum"]
            
            # Validate base64 integrity before decoding
            if len(blob) % 4 != 0:
                logger.error(
                    f"Corrupted blob for {user_id}/{model_type.value}: "
                    f"base64 length {len(blob)} not divisible by 4. "
                    f"Deleting corrupted row and rebuilding."
                )
                self._delete_corrupted(which)
                return None
            blob = base64.b64decode(blob)
            
            # Decompress if zlib-compressed (backward compat: try/except)
            try:
                blob = zlib.decompress(blob)
            except zlib.error:
                pass  # Old uncompressed blob, use as-is
            
            if stored_checksum:
                computed = hashlib.sha256(blob).hexdigest()
                if computed != stored_checksum:
                    logger.error(f"Checksum mismatch for {user_id}/{model_type.value}")
                    return None
            
            # Deserialize — wrapped separately because river's Rust/pyo3 backend
            # can panic (BaseException) on corrupted blobs, which bypasses
            # a normal `except Exception` handler.
            try:
                model = pickle.loads(blob)
            except BaseException as deser_err:
                logger.error(
                    f"Corrupted model blob for {user_id}/{model_type.value}: {deser_err}. "
                    f"Deleting row so model is rebuilt from scratch."
                )
                self._delete_corrupted(which)
                return None
            
            return StoredModel(
                model=model,
                feature_window_count=row["feature_window_count"],
                model_version=row["model_version"],
                user_id=user_id,
                model_type=model_type
            )
            
        except BaseException as e:
            logger.error(f"Failed to load {model_type.value} for {user_id}: {e}")
            return None
    
    def _delete_corrupted(self, which: dict[str, str]) -> None:
        """Delete a corrupted row, so the next save creates a clean one."""
        try:
            self.db.execute(DELETE_MODEL, which)  # type: ignore[union-attr]  # only called after a read
            logger.info(f"Deleted corrupted {which['model_type']} row for {which['user_id']}")
        except Exception as del_err:
            logger.error(f"Failed to delete corrupted row: {del_err}")
    
    def save_model(
        self,
        user_id: str,
        model: Any,
        feature_window_count: int,
        model_type: ModelType = ModelType.IDENTITY,
        expected_version: Optional[int] = None
    ) -> bool:
        """Save model with optimistic locking."""
        if self.db is None:
            return False
        
        try:
            blob = pickle.dumps(model)
            checksum = hashlib.sha256(blob).hexdigest()
            compressed = zlib.compress(blob, level=6)
            encoded_blob = base64.b64encode(compressed).decode("utf-8")
            
            logger.info(
                f"Saving {model_type.value} for {user_id}: "
                f"pickle={len(blob)} bytes, compressed={len(compressed)} bytes, "
                f"base64={len(encoded_blob)} chars"
            )
            
            # Sanity check: base64 must always be divisible by 4
            if len(encoded_blob) % 4 != 0:
                logger.error(
                    f"Base64 encoding produced invalid length {len(encoded_blob)} "
                    f"for {user_id}/{model_type.value}. Aborting save."
                )
                return False
            
            record = {
                "user_id": user_id,
                "model_type": model_type.value,
                "model_blob": encoded_blob,
                "feature_window_count": feature_window_count,
                "checksum": checksum,
            }
            
            if expected_version is not None:
                record["expected_version"] = expected_version
                if not self.db.execute(UPDATE_MODEL, record):
                    logger.warning(f"Version conflict {user_id}/{model_type.value}")
                    return False
            else:
                self.db.execute(INSERT_MODEL, record)
            
            logger.debug(f"Saved {model_type.value} for {user_id}, windows={feature_window_count}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save {model_type.value} for {user_id}: {e}")
            return False
    
    def _get_learn_lock(self, user_id: str, model_type: ModelType) -> threading.Lock:
        """Get or create a per-user per-model lock."""
        lock_key = f"{user_id}:{model_type.value}"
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
            True if learning succeeded
        """
        lock = self._get_learn_lock(user_id, model_type)
        
        # Non-blocking acquire: if another thread is already learning
        # for this user+model, skip this cycle entirely instead of
        # queueing up (the next stream batch will pick it up).
        acquired = lock.acquire(blocking=False)
        if not acquired:
            logger.debug(
                f"Skipping {model_type.value} learning for {user_id}: "
                f"another thread is already learning"
            )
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
        """Get feature_window_count without loading full model."""
        if self.db is None:
            return 0
        
        try:
            rows = self.db.execute(SELECT_COUNT, {"user_id": user_id, "model_type": model_type.value})
            return rows[0]["feature_window_count"] if rows else 0
            
        except Exception as e:
            logger.warning(f"Failed to get sample count: {e}")
            return 0
