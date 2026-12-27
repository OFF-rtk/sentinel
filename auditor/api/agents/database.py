"""One statement at a time on the Postgres in DATABASE_URL. The tables are in db/migrations/, schema `auditor`."""

import os

import psycopg
from psycopg.rows import DictRow, dict_row


def connect() -> psycopg.Connection[DictRow]:
    """A new connection that saves each statement at once. Raises psycopg.OperationalError within 3 seconds."""
    return psycopg.connect(
        os.environ["DATABASE_URL"],
        autocommit=True,
        row_factory=dict_row,
        connect_timeout=3,
        options="-c statement_timeout=5s",
    )


def execute(sql: str, params: dict) -> list[DictRow]:
    """A review takes seconds and makes about ten of these, so each one opens its own connection."""
    with connect() as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchall() if cursor.description else []
