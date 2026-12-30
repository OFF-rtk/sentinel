import hashlib
import os
import logging
from functools import lru_cache
from typing import Any, Dict, List, NamedTuple

import redis
from redis.backoff import NoBackoff
from redis.exceptions import AuthenticationError, ConnectionError, MaxConnectionsError, RedisError
from redis.retry import Retry

from .apps import current_app
from .pause import Pause

# Configure module-level logger
logger = logging.getLogger(__name__)

REDIS_TIMEOUT = 1.0  # seconds, to connect and for each answer. Redis normally answers in under a millisecond


class Kind(NamedTuple):
    """What the names of one kind say after the kind, and how long such a key lasts at most (seconds)."""
    of: str  # "session", "user", "hashed user" or "app". A deletion finds the keys by it (SessionRepository.forget_user)
    seconds: int


# Every kind of key in Redis. name_of() refuses another one, so that nobody adds one and forgets it when a user is deleted (issue 55)
KINDS: Dict[str, Kind] = {
    "SESSION": Kind("session", 1800), "KEYBOARD_STATE": Kind("session", 1800), "MOUSE_STATE": Kind("session", 1800),
    "REFUSED_BATCH": Kind("session", 1800), "FIRST_TRIES": Kind("session", 1800), "EVAL_DEDUP": Kind("session", 300),
    "LOCK": Kind("session", 10), "EVAL_RATE": Kind("session", 2), "STREAM_RATE": Kind("session", 2),
    "USER_SESSIONS": Kind("user", 1800), "USER_EVAL_RATE": Kind("user", 2), "USER_STREAM_RATE": Kind("user", 2),
    "STRICT": Kind("hashed user", 86400), "LAST_PLACE": Kind("hashed user", 25 * 3600),
    "APP_STREAM_RATE": Kind("app", 2), "APP_EVAL_RATE": Kind("app", 2), "APP_SESSION_RATE": Kind("app", 2),
    "APP_REPORT_RATE": Kind("app", 2), "APP_PROOF_RATE": Kind("app", 2),
    "OPEN_ENDS": Kind("app", 1800), "OPEN_HELD": Kind("app", 1800), "OPEN_SIZES": Kind("app", 1800),  # before_login.py. They name sessions without a user only
}


def name_of(kind: str, *of: str) -> str:
    """
    The name of a key in Redis. It starts with the app that is served now, so two apps can never mean the same key (FR-003).
    
    Raises KeyError for a kind that isn't in KINDS.
    """
    KINDS[kind]
    return ":".join((current_app().app, kind, *of))


def one_of(user_id: str, device_id: str) -> List[str]:
    """A user's device in a name, not readable. The user stands apart, so that everything of a user can be found and deleted."""
    return [hashed(part) for part in (user_id, device_id)]


def hashed(part: str) -> str:
    return hashlib.sha256(part.encode()).hexdigest()


class PausingPool(redis.ConnectionPool):
    """A pool that doesn't let every request find out by itself that Redis is down."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.pause = Pause()

    def get_connection(self, *args: Any, **kwargs: Any) -> Any:
        if not self.pause.may_try():
            raise ConnectionError("Redis could not be reached a moment ago")
        try:
            connection = super().get_connection(*args, **kwargs)
        except MaxConnectionsError:  # says nothing about Redis
            self.pause.worked()
            raise
        except RedisError:
            self.pause.failed()
            raise
        self.pause.worked()
        return connection


@lru_cache(maxsize=1)
def get_redis_client() -> redis.Redis:
    """
    Creates a singleton Redis client with a connection pool.
    
    Reads configuration from environment variables:
    - REDIS_URL: Full Redis connection URL (e.g., rediss://default:pass@host:port)
    
    The URL format supports both redis:// (unencrypted) and rediss:// (TLS) protocols.
    """
    redis_url = os.getenv("REDIS_URL")

    if not redis_url:
        logger.critical("REDIS_URL environment variable is not set.")
        raise ValueError("REDIS_URL is required for Redis connection.")

    try:
        # Initialize connection pool from URL
        # rediss:// URLs automatically enable SSL/TLS
        pool = PausingPool.from_url(
            redis_url,
            decode_responses=True,  # Returns str instead of bytes
            max_connections=100,    # more than the engine's threads (40), each uses one at a time
            socket_timeout=REDIS_TIMEOUT,
            socket_connect_timeout=REDIS_TIMEOUT,
            retry=Retry(NoBackoff(), 0),  # the library would try 3 more times by itself
        )
        
        client = redis.Redis(connection_pool=pool)
        
        # Health check: Ping immediately to verify connection
        client.ping()
        logger.info("Successfully connected to Redis")
        
        return client

    except AuthenticationError:
        logger.critical("Redis authentication failed. Check REDIS_URL credentials.")
        raise
    except RedisError as e:
        logger.critical(f"Could not connect to Redis: {e}")
        raise