"""
Sentinel Addresses of /v1
"""

import logging
from typing import Annotated, Any, Callable, Coroutine, Dict, Union

import psycopg
from fastapi import APIRouter, Depends, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException  # FastAPI's own is a kind of it. What it raises for a body that it can't read is this one

from core.orchestrator import AnotherQuestionError, ReplayAttackError
from persistence.audit_logger import RecordError
from persistence.errors import said, where
from persistence.session_repository import SessionEnded

from .desk import Desk
from .errors import Refusal
from .forms import Answer, Batch, ErrorAnswer, NewSession, Outcome, Question, SentenceResult, Session, SessionStarted, TypedSentence, User
from .trial import Trial

logger = logging.getLogger(__name__)


class Address(APIRoute):
    """Gives every error of an address its word, so that none is forgotten."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def handle_errors(request: Request) -> Response:
            try:
                return await handle(request)
            except (HTTPException, RequestValidationError):
                raise
            except SessionEnded:
                raise Refusal("no_session")
            except ReplayAttackError:
                raise Refusal("old_batch")
            except AnotherQuestionError:
                raise Refusal("question_used")
            except (RedisError, RecordError, psycopg.Error) as e:
                logger.error(f"{self.path} not kept: {said(e)}")
                raise Refusal("not_kept")
            except Exception as e:
                logger.error(f"{self.path} failed: {type(e).__name__}\n{where(e)}")
                raise Refusal("internal")
        return handle_errors


def server(request: Request) -> Union[Desk, Trial]:
    """The app's server, known by its key (main.AppKeyCheck)."""
    app = request.scope["sentinel.app"]
    return Trial(app) if app.test else Desk(app)


def behaviour_sender(request: Request) -> Union[Desk, Trial]:
    """Who may send behaviour: only the app's server (D-080). If browsers may too some day, this is the place."""
    return server(request)


Server = Annotated[Union[Desk, Trial], Depends(server)]
Sender = Annotated[Union[Desk, Trial], Depends(behaviour_sender)]
WORDS: Dict[int, str] = {
    401: "key_needed", 403: "other_user, other_device", 404: "no_session or no_sentence", 408: "too_slow", 409: "login_first, after_login, blocked, old_batch, question_used or report_used",
    413: "too_large", 422: "bad_value, unreadable, unknown_action, proof_does_not_count or test_only", 429: "too_many or still_blocked",
    500: "internal", 503: "not_kept or keys_away",
}
router = APIRouter(prefix="/v1", tags=["v1"], route_class=Address,
                   responses={status: {"model": ErrorAnswer, "description": words} for status, words in WORDS.items()})


# `def` and not `async def`, as in main.py: each request has its own thread


@router.post("/sessions", status_code=201, operation_id="start_session")
def start(new: NewSession, desk: Server) -> SessionStarted:
    """Somebody opened a page of the app, or has logged in."""
    return desk.start(new)


@router.post("/sessions/{session}/behaviour", status_code=204, response_class=Response, operation_id="send_behaviour")
def behave(session: Annotated[Session, Path()], batch: Batch, desk: Sender) -> None:
    """What they typed and how the mouse moved, about once a second. Never which key."""
    desk.behave(session, batch)


@router.post("/decisions", operation_id="ask")
def decide(question: Question, desk: Server) -> Answer:
    """May this action happen? An error is never an allow."""
    return desk.decide(question)


@router.post("/sessions/{session}/sentence", operation_id="type_sentence")
def type_sentence(session: Annotated[Session, Path()], typed: TypedSentence, desk: Sender) -> SentenceResult:
    """They typed the sentence of the last challenge. It is compared and forgotten."""
    return desk.type_sentence(session, typed)


@router.post("/outcomes", status_code=204, response_class=Response, operation_id="report_outcome")
def report(outcome: Outcome, desk: Server) -> None:
    """What the app knows afterwards."""
    desk.report(outcome)


@router.delete("/users/{user:path}", status_code=204, response_class=Response, operation_id="delete_user")
def delete(user: Annotated[User, Path()], desk: Server) -> None:
    """Sentinel forgets this user. Their records stay for their time without the person, and a block runs to its end."""
    desk.forget(user)
