"""
Sentinel Database Connection

Runs one SQL statement at a time on the Postgres in DATABASE_URL, for the storage classes in this folder.
Any Postgres works; nothing here depends on who hosts it.
"""

import os
from functools import lru_cache
from queue import Empty, Full, LifoQueue
from typing import Any, Dict, List, Optional

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from psycopg.types.json import JsonbDumper

from .pause import Pause

NoAnswer = psycopg.errors._WaitTimeout  # what wait() raises. The library has no public name for it
TIMEOUT = 2  # seconds, to connect and for each statement. Postgres itself ends a statement that takes longer


class Connection(psycopg.Connection[Dict[str, Any]]):  # every row is a dict
    """A connection that doesn't wait for ever when Postgres hangs and so can't end the statement itself."""

    def wait(self, gen: Any, interval: float = 0.1, timeout: Optional[float] = None) -> Any:
        return super().wait(gen, interval, timeout or TIMEOUT + 0.5)


class Database:
    """
    Runs statements, and keeps a few open connections to use again. Safe to use from many threads.

    Making one does not connect, so the engine starts even when the database is down. A database that
    can't be reached fails at once, or after TIMEOUT when nothing answers: a pool that waits for
    the database to come back would hold up every request instead. After that, the next requests fail
    at once for a second (pause.py).
    """

    KEEP_OPEN = 4

    def __init__(self, address: str) -> None:
        conninfo_to_dict(address)  # a badly written address stops the engine at the start
        self._address = address
        self._idle: LifoQueue[Connection] = LifoQueue(self.KEEP_OPEN)
        self.pause = Pause()

    def execute(self, sql: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Run one statement, saved as soon as it is done. Returns its rows; raises psycopg.Error."""
        if not self.pause.may_try():
            raise psycopg.OperationalError("Postgres could not be reached a moment ago")
        try:
            conn = self._take()
        except psycopg.Error:
            self.pause.failed()
            raise
        self.pause.worked()
        try:
            cursor = conn.execute(sql, params)
            return cursor.fetchall() if cursor.description else []
        except NoAnswer:
            self.pause.failed()
            raise
        finally:
            self._give_back(conn)

    def _take(self) -> Connection:
        """An open connection: one kept from before if it still works, otherwise a new one."""
        while True:
            try:
                conn = self._idle.get_nowait()
            except Empty:
                return self._connect()
            try:
                conn.execute("SELECT 1")  # the database may have restarted since
                return conn
            except NoAnswer:  # the other kept ones would hang too
                conn.close()
                raise
            except psycopg.Error:
                conn.close()

    def _give_back(self, conn: Connection) -> None:
        if not conn.closed and conn.pgconn.transaction_status == TransactionStatus.IDLE:
            try:
                self._idle.put_nowait(conn)
                return
            except Full:
                pass
        conn.close()

    def _connect(self) -> Connection:
        conn = Connection.connect(
            self._address,
            autocommit=True,
            row_factory=dict_row,
            connect_timeout=TIMEOUT,
            options=f"-c statement_timeout={TIMEOUT}s",
        )
        conn.adapters.register_dumper(dict, JsonbDumper)
        return conn


@lru_cache(maxsize=1)
def _database(address: str) -> Database:
    return Database(address)


def get_database() -> Optional[Database]:
    """The database in DATABASE_URL, shared by all storage classes. None when it is not set."""
    address = os.environ.get("DATABASE_URL")
    return _database(address) if address else None
