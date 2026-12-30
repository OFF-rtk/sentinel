"""
Sentinel Orchestrator API

FastAPI application exposing, to callers with the key of an app:
- POST /sessions → JSON response
- POST /sessions/{id}/proof → 204 (no body)
- POST /stream/keyboard → 204 (no body)
- POST /stream/mouse → 204 (no body)
- POST /evaluate → JSON response

The addresses of the contract for apps, /v1, are in v1/routes.py. They come through the same checks, and to answer() for a decision.
New sessions, streams and questions have a limit per second, counted in Redis. GET /health needs no key.
"""

import asyncio
from collections import defaultdict
from contextlib import asynccontextmanager
import logging
import secrets
import time
from typing import Dict, Optional

import psycopg
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.orchestrator import (
    SentinelOrchestrator,
    AnotherQuestionError,
    ReplayAttackError,
)
from core.schemas.inputs import (
    KeyboardStreamPayload,
    MouseStreamPayload,
    EvaluatePayload,
    SessionPayload,
    ProofPayload,
    Id,
)
from core.schemas.outputs import EvaluateResponse, SentinelDecision, SessionResponse
from core.version import ENGINE_VERSION
from persistence.session_repository import NoRoom, SessionEnded, SessionRepository, SessionState
from persistence.app_keys import AppKeys
from persistence.apps import App, current_app, serving
from persistence.audit_logger import AuditLogger, Block, RecordError
from persistence.reports import Reports
from persistence.database import get_database
from persistence.deletion import Cleaner
from persistence.errors import said
from persistence.model_store import DamagedModel
from v1 import errors as v1
from v1.errors import Refusal
from v1.forms import NAMES


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# =============================================================================
# Application State
# =============================================================================

class AppState:
    """Application state container. Its fields are set at the start, before the first request."""
    orchestrator: SentinelOrchestrator
    repo: SessionRepository
    audit_logger: AuditLogger
    reports: Reports
    cleaner: Cleaner
    keys: AppKeys
    places: "defaultdict[str, asyncio.Semaphore]"  # of each app, see AppPlaces
    test_places: asyncio.Semaphore  # of all test keys together


state = AppState()

# How many requests of one app the engine works on at once. It has 40 threads (the default of the library), and a request can wait a second for
# another one of its session. So an app whose requests all wait leaves 10 threads for the others (FR-004)
AT_ONCE = 30
TESTS_AT_ONCE = 3


def only_the_address(line: logging.LogRecord) -> bool:
    """uvicorn logs the path of each request. A path can name a user (DELETE /v1/users/...) or a session, so the log gets the address as it is written here."""
    if isinstance(line.args, tuple) and len(line.args) == 5:
        client, method, path, *rest = line.args
        asked = str(path).partition("?")[0]
        known = (route.path for route in [*router.routes, *app.routes] if isinstance(route, Route) and route.path_regex.match(asked))
        line.args = (client, method, next(known, "(no such address)"), *rest)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Sentinel Orchestrator API...")
    state.keys = AppKeys(get_database())
    state.places = defaultdict(lambda: asyncio.Semaphore(AT_ONCE))
    state.test_places = asyncio.Semaphore(TESTS_AT_ONCE)
    state.repo = SessionRepository()
    state.audit_logger = AuditLogger()
    state.reports = Reports()
    state.cleaner = Cleaner()
    state.orchestrator = SentinelOrchestrator(repo=state.repo, records=state.audit_logger)
    logging.getLogger("uvicorn.access").addFilter(only_the_address)
    state.cleaner.start()
    logger.info("Sentinel Orchestrator ready")
    
    yield
    
    # Shutdown
    state.cleaner.stop()
    logger.info("Shutting down Sentinel Orchestrator API...")


# =============================================================================
# FastAPI Application
# =============================================================================

app = FastAPI(
    title="Sentinel Orchestrator",
    description="Behavioral biometrics security orchestrator",
    version=ENGINE_VERSION,
    lifespan=lifespan,
)


# =============================================================================
# Bad Requests (FR-012): refused before anything is stored
# =============================================================================

MAX_BODY_BYTES = 1024 * 1024  # the largest allowed batch is about half of this
MAX_THROWN_AWAY = 16 * 1024 * 1024
BODY_SECONDS = 10.0  # for the whole body, not for each part
UNREADABLE = "There was an error parsing the body"  # what FastAPI says about a body that json can't read


def refuse(scope: Scope, word: str, code: int, detail: str, headers: Optional[Dict[str, str]] = None) -> JSONResponse:
    """A refusal before any address is reached, in the form of the address that was asked."""
    return v1.error(word, headers) if v1.is_v1(scope["path"]) else JSONResponse({"detail": detail}, code, headers)


class AppPlaces:
    """
    Lets at most AT_ONCE requests of one app work at the same time, because each needs one of the engine's threads. The others wait.
    
    It runs after BodyLimit: a body that is still on its way uses no thread, so it must not take a place either.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/health":  # no key, so no app
            return await self.app(scope, receive, send)
        async with self.places_of(scope["sentinel.app"]):
            await self.app(scope, receive, send)

    @staticmethod
    def places_of(caller: App) -> asyncio.Semaphore:
        return state.test_places if caller.test else state.places[caller.app]


app.add_middleware(AppPlaces)


class BodyLimit:
    """
    Refuses a body that is too large with 413 and one that takes too long with 408, before it is read as JSON.
    
    It counts what really arrives, because a request need not say its length. The rest of a body that is too large is
    thrown away as it comes in, so that the sender gets an answer and not a broken connection; after 16 MB it is cut off.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        
        parts: list[bytes] = []
        size, more, late = 0, True, False
        try:
            async with asyncio.timeout(BODY_SECONDS):
                while more and size <= MAX_THROWN_AWAY:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    part, more = message.get("body", b""), message.get("more_body", False)
                    size += len(part)
                    if size <= MAX_BODY_BYTES:
                        parts.append(part)
                    else:
                        parts.clear()
        except TimeoutError:
            late = True
        
        closes = {"Connection": "close"} if late else None  # what still comes is not the next request
        if size > MAX_BODY_BYTES:
            refusal = refuse(scope, "too_large", status.HTTP_413_CONTENT_TOO_LARGE, f"The body is too large (max {MAX_BODY_BYTES} bytes)", closes)
            return await refusal(scope, receive, send)
        if late:
            refusal = refuse(scope, "too_slow", status.HTTP_408_REQUEST_TIMEOUT, f"The body took too long (max {BODY_SECONDS:g} seconds)", closes)
            return await refusal(scope, receive, send)
        
        whole: list[Message] = [{"type": "http.request", "body": b"".join(parts), "more_body": False}]
        
        async def read_again() -> Message:
            return whole.pop() if whole else await receive()
        
        await self.app(scope, read_again, send)


app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def refuse_bad_values(request: Request, error: RequestValidationError) -> JSONResponse:
    """
    FastAPI's answer without the input: it can be what someone typed, it can be long, and a NaN in it can't be written
    as JSON, which made error 500 out of the refusal.
    """
    if v1.is_v1(request.url.path):
        return v1.error_of_values(error, NAMES)
    problems = [{"type": p["type"], "loc": p["loc"], "msg": p["msg"]} for p in error.errors()[:20]]
    return JSONResponse({"detail": problems}, status.HTTP_422_UNPROCESSABLE_CONTENT)


@app.exception_handler(StarletteHTTPException)
async def refuse_unreadable(request: Request, error: StarletteHTTPException) -> Response:
    """A body that can't be read gives 422 like every other bad one. For a stream, 400 means an old batch."""
    if v1.is_v1(request.url.path):
        return v1.error_of(error)
    if error.status_code == status.HTTP_400_BAD_REQUEST and error.detail == UNREADABLE:
        error = HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, UNREADABLE)
    return await http_exception_handler(request, error)


# =============================================================================
# The App Keys (FR-001, FR-002): only the backend of a known app may ask, and its key says which app it is
# =============================================================================

class AppKeyCheck:
    """
    Refuses every request without "Authorization: Bearer <a key>", before its body is read. Only /health needs no key.
    
    Whatever the request does then is done for the app of its key (persistence/apps.py). There is no CORS rule on purpose: a browser
    doesn't call the engine, the app's backend does (D-055).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/health":
            return await self.app(scope, receive, send)
        try:
            caller = await self.app_of(scope)
        except psycopg.Error as e:
            logger.error(f"The app keys can't be read: {said(e)}")
            refusal = refuse(scope, "keys_away", status.HTTP_503_SERVICE_UNAVAILABLE, "The app key can't be checked now")
            return await refusal(scope, receive, send)
        if caller is None:
            refusal = refuse(scope, "key_needed", status.HTTP_401_UNAUTHORIZED, "A valid app key is needed", {"WWW-Authenticate": "Bearer"})
            return await refusal(scope, receive, send)
        scope["sentinel.app"] = caller  # for v1/routes.py
        # A user's name in DELETE /v1/users/... may end with a "/" too, which is sent as %2F
        a_name = scope["path"].startswith("/v1/users/") and not (scope.get("raw_path") or b"/").endswith(b"/")
        if v1.is_v1(scope["path"]) and scope["path"].endswith("/") and not a_name:  # else the library redirects, behind a proxy to http://, and the key goes along
            return await refuse(scope, "no_such_address", status.HTTP_404_NOT_FOUND, "Not Found")(scope, receive, send)
        if caller.test:  # no app is served, so nothing of a test can be read from the storage or written to it (v1/trial.py)
            if not v1.is_v1(scope["path"]):
                refusal = JSONResponse({"detail": "This is a test key. It works on /v1 only"}, status.HTTP_403_FORBIDDEN)
                return await refusal(scope, receive, send)
            return await self.app(scope, receive, send)
        with serving(caller):
            await self.app(scope, receive, send)

    @staticmethod
    async def app_of(scope: Scope) -> Optional[App]:
        given = [value for name, value in scope["headers"] if name == b"authorization"]
        scheme, _, key = (given[0] if len(given) == 1 else b"").partition(b" ")
        caller = await state.keys.find(key)
        return caller if scheme.lower() == b"bearer" else None


app.add_middleware(AppKeyCheck)  # added last, so it runs first


# =============================================================================
# Health Check
# =============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "version": ENGINE_VERSION}


@app.get("/", include_in_schema=False)
async def root():
    """Redirect root to API documentation."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")


# =============================================================================
# Sessions (FR-002): one user and one device each
# =============================================================================

SESSION_ENDED = Refusal("no_session", status.HTTP_404_NOT_FOUND, "No such session, or it has ended. Start one with POST /sessions")
ALREADY_BLOCKED = Refusal("blocked", status.HTTP_409_CONFLICT, "This session is blocked. A proof doesn't end a block")
STORAGE_AWAY = Refusal("not_kept", status.HTTP_503_SERVICE_UNAVAILABLE, "The storage can't be reached, or this session is busy. Nothing was kept")

# The functions below are `def` and not `async def`, so that each request has its own thread and none waits for another (FR-018)


@app.post("/sessions", status_code=status.HTTP_201_CREATED, response_model=SessionResponse)
def start_session(payload: SessionPayload):
    """Start a session for a user who logged in. It ends 30 minutes after its last use."""
    return SessionResponse(session_id=open_session(payload.user_id, payload.device_id))


def open_session(user_id: Optional[str], device_id: Optional[str]) -> str:
    """The ID of a new session. Without a user it waits for a login (/v1 only)."""
    session_id = f"ses_{secrets.token_urlsafe(32)}"
    try:
        if not state.repo.app_may_start_a_session():
            raise too_many(current_app().sessions_per_second, "new sessions")
        if user_id is None:
            state.repo.start_open_session(session_id, device_id)
        else:
            state.repo.start_session(session_id, user_id, device_id)
    except NoRoom:
        raise Refusal("too_many")
    except RedisError as e:
        logger.error(f"Session start failed: {said(e)}")
        raise STORAGE_AWAY
    return session_id


@app.post("/sessions/{session_id}/proof", status_code=status.HTTP_204_NO_CONTENT)
def prove_session(session_id: Id, payload: ProofPayload):
    """
    The app says that the user passed its own second proof, such as a code sent to them. Only this makes a device known (FR-008).
    
    - One proof is enough for the whole session, and for later ones on this device
    - It doesn't end a block (409)
    """
    try:
        if not state.repo.app_may_prove():
            raise too_many(current_app().sessions_per_second, "proofs")
        session = check_owner(session_id, payload.user_id)
        with state.repo.locked(session_id):
            refuse_if_blocked(session_id, payload.user_id, session)
            prove(session_id, payload.user_id, session.device_id)
    except SessionEnded:
        raise SESSION_ENDED
    except SessionIsBlocked:  # it ended, its block didn't
        raise ALREADY_BLOCKED
    except (RedisError, RecordError, psycopg.Error) as e:
        logger.error(f"A proof could not be saved: {said(e)}")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The proof could not be saved. Send it again")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def refuse_if_blocked(session_id: str, user_id: str, session: SessionState) -> None:
    """Call it with the lock: when a person lifted the session's block, what led to it is forgotten here too."""
    block, lifted = state.audit_logger.find_blocks(session_id, user_id, session.device_id, any_user=session.open)
    if block and block.stops:
        raise ALREADY_BLOCKED
    if session_id in lifted:
        state.repo.start_over(session_id, lifted[session_id])


def prove(session_id: str, user_id: str, device_id: Optional[str]) -> None:
    """What a second proof changes. Call it with the lock. /v1 does the same together with the app's report (v1/desk.py)."""
    # In this order: what was typed before is gone before the device is known, so it is never learned as the owner's
    state.repo.drop_typing(session_id)
    if device_id:
        state.orchestrator.context_processor.repo.save_known_device(user_id, device_id)
    state.orchestrator.model_store.replace_damaged(user_id)
    if not state.repo.prove_session(session_id):
        raise SESSION_ENDED


class SessionIsBlocked(Refusal):
    """The session has ended, its block has not."""
    
    def __init__(self, block: Block) -> None:
        super().__init__("blocked", status.HTTP_403_FORBIDDEN, "This session is blocked")
        self.block = block


def check_owner(session_id: str, user_id: Optional[str], before_login: bool = False) -> SessionState:
    """
    The session, if the app started it for this user. Raises RedisError or RecordError when that can't be read.
    
    A session ends 30 minutes after its last use, a block after an hour. In between there is no 404: it tells an app to start
    a new session, and that one isn't blocked.
    before_login (/v1): a session that has no user yet is everybody's, and one that has needs to hear who it is.
    """
    session = state.repo.get_started_session(session_id, before_login)
    if session is None:
        block = state.audit_logger.find_block(session_id, user_id or "", None, any_user=before_login)
        if block and block.stops:
            raise SessionIsBlocked(block)
        raise SESSION_ENDED
    if session.open:
        return session
    if user_id is None:
        raise Refusal("bad_value", where=["user"])
    if session.user_id != user_id:
        raise Refusal("other_user", status.HTTP_403_FORBIDDEN, "This session belongs to another user")
    return session


def too_many(limit: int, what: str) -> HTTPException:
    return Refusal("too_many", status.HTTP_429_TOO_MANY_REQUESTS, f"Rate limit exceeded (max {limit} {what}/sec for this app)")


def check_stream(payload: KeyboardStreamPayload | MouseStreamPayload) -> None:
    """Before anything of a batch is stored: the app's limit, whose session it is, then the limits of the session and its user."""
    kind = "keyboard" if isinstance(payload, KeyboardStreamPayload) else "mouse"
    try:
        if not state.repo.app_may_send_behaviour():
            session = state.repo.get_started_session(payload.session_id)  # Redis only: without a session, check_owner also asks Postgres
            if session and session.user_id == payload.user_id:
                state.repo.remember_refused_batch(payload.session_id, kind, payload.batch_id)
            raise too_many(current_app().behaviour_per_second, "batches")
        check_owner(payload.session_id, payload.user_id)
        within_limit = state.repo.check_stream_rate_limit(payload.session_id, payload.user_id)
        if not within_limit:
            state.repo.remember_refused_batch(payload.session_id, kind, payload.batch_id)
    except (RedisError, RecordError) as e:
        logger.error(f"Session could not be read: {said(e)}")
        raise STORAGE_AWAY
    
    if not within_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 20 batches/sec in a session, 60 for a user)"
        )


def not_kept(payload: KeyboardStreamPayload | MouseStreamPayload, error: Exception) -> HTTPException:
    logger.error(f"Batch not kept: {said(error)}")
    if isinstance(error, SessionEnded):
        check_stream(payload)  # says it as for every session that has ended, also when it is blocked
    return STORAGE_AWAY


# =============================================================================
# Stream Endpoints (HTTP 204)
# =============================================================================

@app.post("/stream/keyboard", status_code=status.HTTP_204_NO_CONTENT)
def stream_keyboard(payload: KeyboardStreamPayload):
    """
    Ingest keyboard biometric stream.
    
    - Validates batch_id for anti-replay
    - Updates behavioral state
    - Never returns security decisions
    - 204 means that the batch is kept. If it can't be, the answer is 503
    """
    check_stream(payload)
    
    try:
        state.orchestrator.process_keyboard_stream(payload)
    except ReplayAttackError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except (RedisError, RecordError, psycopg.Error) as e:
        raise not_kept(payload, e)
    except Exception as e:
        logger.error(f"Keyboard stream error: {said(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error processing keyboard stream"
        )
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/stream/mouse", status_code=status.HTTP_204_NO_CONTENT)
def stream_mouse(payload: MouseStreamPayload):
    """
    Ingest mouse biometric stream.
    
    - Validates batch_id for anti-replay
    - Updates behavioral state
    - Never returns security decisions
    - 204 means that the batch is kept. If it can't be, the answer is 503
    """
    check_stream(payload)
    
    try:
        state.orchestrator.process_mouse_stream(payload)
    except ReplayAttackError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except (RedisError, RecordError, psycopg.Error) as e:
        raise not_kept(payload, e)
    except Exception as e:
        logger.error(f"Mouse stream error: {said(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error processing mouse stream"
        )
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =============================================================================
# Evaluate Endpoint (JSON Response)
# =============================================================================

@app.post("/evaluate", response_model=EvaluateResponse)
def evaluate(payload: EvaluatePayload):
    """
    Evaluate session risk and produce security decision.
    
    - Only in a session the app started, for its user and device
    - A blocked session gets BLOCK and the seconds that are left, once per 10 seconds; its other tries get a 429
    - The same eval_id and question within 60 seconds get the same answer; another question gets a 409
    - Returns ALLOW, CHALLENGE, or BLOCK
    - Not sure, because something can't be read or kept in time: CHALLENGE (D-059)
    - Saves one record in Postgres before each answer; if that fails there is no answer, but a 503
    """
    try:
        return answer(payload)
    except RecordError as e:
        logger.error(f"No answer, because the records can't be reached: {said(e)}")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The answer could not be recorded, so there is none")
    except AnotherQuestionError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Evaluate error: {said(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error during evaluation"
        )


def answer(payload: EvaluatePayload) -> EvaluateResponse:
    """The engine's answer. When it can't be sure, a block still counts, and everyone else is asked for more proof (FR-017)."""
    try:
        return judge(payload)
    except (RedisError, psycopg.Error) as e:  # nothing is recorded yet
        logger.error(f"Not sure, because something can't be read or saved: {said(e)}")
        sign = "damaged_model" if isinstance(e, DamagedModel) else "storage_unreachable"
    block = state.audit_logger.find_block(payload.session_id, payload.request_context.user_id, device_of(payload))
    if block and block.stops:
        return answer_blocked(payload, block)
    result = EvaluateResponse(
        decision=SentinelDecision.CHALLENGE, risk=0.5, mode="NORMAL", ban_expires_in_seconds=None, block_reason=None,
        anomaly_vectors=[sign])
    result.inside.causes, result.inside.answered_at = [sign], time.time()
    state.audit_logger.save(payload, result)
    return result


def device_of(payload: EvaluatePayload) -> Optional[str]:
    return payload.client_fingerprint.device_id if payload.client_fingerprint else None


def about_session(payload: EvaluatePayload) -> bool:
    """
    A question of /v1 doesn't say when its session began and whether a proof was passed: the engine knows. True: the session has no user yet.
    
    Call it with the lock, because a login may just have come. Only a login can be asked before the login, and none after it: a user could
    be exchanged, or a withdrawal be called a login, which a proof clears of its review (D-074).
    """
    session = check_owner(payload.session_id, payload.request_context.user_id, before_login=True)
    if payload.rules.login == session.logged_in:
        raise Refusal("after_login" if session.logged_in else "login_first")
    payload.session_start_time = session.started_ts
    payload.mfa_status = "verified" if any(session.proofs.get(kind) for kind in payload.rules.proofs or ()) else "not_verified"
    return session.open


def judge(payload: EvaluatePayload) -> EvaluateResponse:
    """Whose session it is, then the limits, then a block, then the question itself."""
    user_id, device_id = payload.request_context.user_id, device_of(payload)
    block: Optional[Block] = None
    is_open, by_contract = False, payload.rules.fingerprint is not None  # asked at /v1
    if not state.repo.app_may_ask():
        raise too_many(current_app().questions_per_second, "evaluations")
    try:
        session = check_owner(payload.session_id, user_id, before_login=by_contract)
        is_open = session.open
        if session.device_id != device_id:  # also when the question leaves out a device that the session has
            raise Refusal("other_device", status.HTTP_403_FORBIDDEN, "This session belongs to another device")
    except SessionIsBlocked as e:
        block = e.block
    
    # Counted before the block is answered, so a blocked session is limited too. Before a login anybody can name any user, so it isn't
    # counted for the user: they would be locked out. A blocked session that has ended doesn't say anymore whether it had a user
    if not state.repo.check_eval_rate_limit(payload.session_id, None if is_open or block else user_id):
        raise Refusal(
            "too_many", status=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 10 evaluations/sec in a session, 30 for a user)"
        )
    
    with state.repo.locked(payload.session_id):  # the block is read inside: a question of the same moment may just have caused it
        if by_contract and not block:
            is_open = about_session(payload)
        found, lifted = state.audit_logger.find_blocks(payload.session_id, user_id, device_id, any_user=is_open)
        block = block or found
        if block and block.stops:
            return answer_blocked(payload, block)
        if payload.session_id in lifted:
            state.repo.start_over(payload.session_id, lifted[payload.session_id])
        return state.orchestrator.evaluate(payload, strict=block is not None, lifted=lifted)


def answer_blocked(payload: EvaluatePayload, block: Block) -> EvaluateResponse:
    """A try during a block. An ALLOW from before the block is not given again."""
    try:
        kept = state.orchestrator.kept_answer(payload)
    except (AnotherQuestionError, RedisError):
        kept = None  # blocked is blocked, whatever was asked and whatever is away
    if kept and kept.decision == SentinelDecision.BLOCK:
        return kept
    
    result = EvaluateResponse(
        decision=SentinelDecision.BLOCK, risk=1.0, mode="BANNED", ban_expires_in_seconds=max(block.seconds_left, 0), block_reason=None)
    result.inside.causes, result.inside.answered_at = ["blocked"], time.time()
    if not state.audit_logger.save_blocked_try(payload, result, block):
        raise Refusal("still_blocked", status.HTTP_429_TOO_MANY_REQUESTS, "This session is blocked. Its tries are answered once per 10 seconds",
                            {"Retry-After": "10"})
    return result


# =============================================================================
# The Contract /v1, and the Entry Point
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000)
else:
    from v1.routes import router  # last, because it uses what is above
    app.include_router(router)
