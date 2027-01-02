"""
Sentinel Apps

Which app a request is from, and which app the storage works for (issue 44, FR-002, FR-003). Every statement and every Redis name takes the
app from here, never from what a request says. Without an app there is an error, and nothing is read or written.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Iterator


@dataclass(frozen=True)
class App:
    """A row of engine.apps: its name, and how much it may send in a second."""
    app: str
    behaviour_per_second: int = 300
    questions_per_second: int = 50
    sessions_per_second: int = 20


_serving: ContextVar[App] = ContextVar("app")


def current_app() -> App:
    """The app of this request. Raises LookupError when there is none."""
    return _serving.get()


@contextmanager
def serving(app: App) -> Iterator[None]:
    """Everything inside is done for this app, also in the threads that FastAPI starts for the request."""
    before = _serving.set(app)
    try:
        yield
    finally:
        _serving.reset(before)
