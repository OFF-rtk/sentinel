"""
Sentinel Apps

Which app a request is from, and which app the storage works for (issue 44, FR-002, FR-003). Every statement and every Redis name takes the
app from here, never from what a request says. Without an app there is an error, and nothing is read or written.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterator, Optional


@dataclass(frozen=True)
class Action:
    """An app's settings for one action (docs/api/settings.md). `without_answer` is for the app's own server."""
    strictness: str
    without_answer: str
    proofs: FrozenSet[str]
    sentence: bool = False  # typing one is enough. It is no proof, so it isn't among them


@dataclass(frozen=True)
class Settings:
    """All settings of an app, with the number under which they are stored."""
    number: int
    actions: Dict[str, Action]

    @property
    def full_proofs(self) -> FrozenSet[str]:
        """The proofs that every action takes. Only these make a device known: else a weak one would open what doesn't take it."""
        return frozenset.intersection(*(action.proofs for action in self.actions.values()))

    @property
    def any_proofs(self) -> FrozenSet[str]:
        return frozenset().union(*(action.proofs for action in self.actions.values()))


@dataclass(frozen=True)
class App:
    """A row of engine.apps: its name, and how much it may send in a second. With its newest settings, and the kind of key that was used."""
    app: str
    behaviour_per_second: int = 300
    questions_per_second: int = 50
    sessions_per_second: int = 20
    test: bool = False  # the key is one for tests (v1/trial.py)
    settings: Optional[Settings] = None  # what each action needs. None: the app has none yet
    apps: int = 1  # how many apps there are, this one too. They share the room for sessions before a login (before_login.py)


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
