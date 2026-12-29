"""
Sentinel Errors in the Log

No user's name may be in the log (FR-014, SC-005), and the text of an error can quote what somebody sent: Postgres names the values of a row
that it refuses.
"""

import traceback

import psycopg


class OurOwn(Exception):
    """An error whose text was written here, without a user, a session or anything that was sent."""


def said(error: BaseException) -> str:
    """The kind of an error, and its text where that can't name anybody."""
    from redis.exceptions import ConnectionError, TimeoutError  # here, because the auditor's tests read the record's form without Redis
    quotes_nothing = (OurOwn, psycopg.OperationalError, ConnectionError, TimeoutError)  # or a part is away or slow: they say which address, and why
    text = str(error) if isinstance(error, quotes_nothing) else None
    return f"{type(error).__name__}: {text}" if text else type(error).__name__


def where(error: BaseException) -> str:
    """The lines of code that led to it, without the error's text."""
    return "".join(traceback.format_tb(error.__traceback__))
