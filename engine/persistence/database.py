"""
Sentinel Database Connection

Runs one SQL statement at a time on the Postgres in DATABASE_URL, for the storage classes in this folder.
Any Postgres works; nothing here depends on who hosts it.

Each statement is a transaction of its own that first names the app it is for. Postgres then shows and takes only rows of that app,
whatever the statement asks for (db/migrations/0014_app_on_every_row.sql), and forgets the app at the end of the transaction.
"""

import os
from functools import lru_cache
from queue import Empty, Full, LifoQueue
from typing import Any, Dict, List, Optional

import psycopg
from psycopg import sql as compose
from psycopg.conninfo import conninfo_to_dict
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from psycopg.types.json import JsonbDumper

from .apps import current_app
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

    def __init__(self, address: str, options: str = "") -> None:
        conninfo_to_dict(address)  # a badly written address stops the engine at the start
        self._address = address
        self._options = f"-c statement_timeout={TIMEOUT}s {options}"  # Postgres' settings for each connection
        self._idle: LifoQueue[Connection] = LifoQueue(self.KEEP_OPEN)
        self.pause = Pause()

    def execute(self, sql: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Run one statement for the app that is served now, saved as soon as it is done. Returns its rows; raises psycopg.Error.
        
        %(app)s in the statement is that app. Raises LookupError when no app is served.
        """
        app = current_app().app
        return self._run(sql, {"app": app, **params}, app)

    def execute_for_no_app(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """For what is read before the app is known, the apps and their keys, and for the hourly job. No row of any app can be seen this way."""
        return self._run(sql, params or {}, "")

    def _run(self, sql: str, params: Dict[str, Any], app: str) -> List[Dict[str, Any]]:
        if not self.pause.may_try():
            raise psycopg.OperationalError("Postgres could not be reached a moment ago")
        try:
            conn = self._take(app)
        except psycopg.Error:
            self.pause.failed()
            raise
        self.pause.worked()
        try:
            cursor = conn.execute(sql, params)
            rows = cursor.fetchall() if cursor.description else []
            conn.execute("COMMIT")
            return rows
        except NoAnswer:
            self.pause.failed()
            raise
        except psycopg.Error:
            self._roll_back(conn)
            raise
        finally:
            self._give_back(conn)

    @staticmethod
    def _roll_back(conn: Connection) -> None:
        try:
            conn.execute("ROLLBACK")
        except psycopg.Error:
            conn.close()

    def _take(self, app: str) -> Connection:
        """An open connection in a transaction for this app: one kept from before if it still works, otherwise a new one."""
        begin = compose.SQL("BEGIN; SET LOCAL sentinel.app = {}").format(app)  # both in one trip
        while True:
            try:
                conn, kept = self._idle.get_nowait(), True
            except Empty:
                conn, kept = self._connect(), False
            try:
                conn.execute(begin)
                return conn
            except psycopg.Error as e:
                conn.close()
                if not kept or isinstance(e, NoAnswer):  # NoAnswer: the other kept ones would hang too
                    raise
                # else the database has restarted since this connection was used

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
            options=self._options,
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
