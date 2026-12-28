"""
Sentinel Orchestrator API

FastAPI application exposing, to callers with the app key:
- POST /sessions → JSON response
- POST /sessions/{id}/proof → 204 (no body)
- POST /stream/keyboard → 204 (no body)
- POST /stream/mouse → 204 (no body)
- POST /evaluate → JSON response

Streams and questions have a limit per second, counted in Redis. GET /health needs no key.
"""

from contextlib import asynccontextmanager
import hashlib
import hmac
import logging
import os
import secrets
from typing import Optional

import psycopg
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException as StarletteHTTPException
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
from persistence.session_repository import SessionEnded, SessionRepository, SessionState
from persistence.audit_logger import AuditLogger, Block, RecordError
from persistence.model_store import DamagedModel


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
    app_key_hash: bytes  # the key itself is not kept


state = AppState()

MIN_KEY_LENGTH = 32


def read_app_key() -> bytes:
    """The hash of the app key from the environment. Without a good key the engine doesn't start."""
    key = os.environ.get("SENTINEL_APP_KEY", "")
    if len(key) < MIN_KEY_LENGTH:
        raise RuntimeError(f"SENTINEL_APP_KEY is missing or shorter than {MIN_KEY_LENGTH} characters. To get one, delete its line in .env and run scripts/create-env.sh.")
    return hashlib.sha256(key.encode()).digest()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Sentinel Orchestrator API...")
    state.app_key_hash = read_app_key()
    state.repo = SessionRepository()
    state.audit_logger = AuditLogger()
    state.orchestrator = SentinelOrchestrator(repo=state.repo, records=state.audit_logger)
    logger.info("Sentinel Orchestrator ready")
    
    yield
    
    # Shutdown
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
UNREADABLE = "There was an error parsing the body"  # what FastAPI says about a body that json can't read


class BodyLimit:
    """
    Refuses a body that is too large with 413, before it is read as JSON.
    
    It counts what really arrives, because a request need not say its length. The rest of a body that is too large is
    thrown away as it comes in, so that the sender gets an answer and not a broken connection; after 16 MB it is cut off.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        
        parts: list[bytes] = []
        size, more = 0, True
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
        
        if size > MAX_BODY_BYTES:
            refusal = JSONResponse({"detail": f"The body is too large (max {MAX_BODY_BYTES} bytes)"}, status.HTTP_413_CONTENT_TOO_LARGE)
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
    problems = [{"type": p["type"], "loc": p["loc"], "msg": p["msg"]} for p in error.errors()[:20]]
    return JSONResponse({"detail": problems}, status.HTTP_422_UNPROCESSABLE_CONTENT)


@app.exception_handler(StarletteHTTPException)
async def refuse_unreadable(request: Request, error: StarletteHTTPException) -> Response:
    """A body that can't be read gives 422 like every other bad one. For a stream, 400 means an old batch."""
    if error.status_code == status.HTTP_400_BAD_REQUEST and error.detail == UNREADABLE:
        error = HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, UNREADABLE)
    return await http_exception_handler(request, error)


# =============================================================================
# The App Key (FR-001): only the backend of a known app may ask
# =============================================================================

class AppKeyCheck:
    """
    Refuses every request without "Authorization: Bearer <the app key>", before its body is read. Only /health needs no key.
    
    There is no CORS rule on purpose: a browser doesn't call the engine, the app's backend does (D-055).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] != "/health" and not self.has_key(scope):
            refusal = JSONResponse({"detail": "A valid app key is needed"}, status.HTTP_401_UNAUTHORIZED, {"WWW-Authenticate": "Bearer"})
            return await refusal(scope, receive, send)
        await self.app(scope, receive, send)

    @staticmethod
    def has_key(scope: Scope) -> bool:
        given = [value for name, value in scope["headers"] if name == b"authorization"]
        scheme, _, key = (given[0] if len(given) == 1 else b"").partition(b" ")
        # Hashes have one length, so the time says nothing about the key's length either
        same = hmac.compare_digest(hashlib.sha256(key).digest(), state.app_key_hash)
        return same and scheme.lower() == b"bearer"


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

SESSION_ENDED = HTTPException(status.HTTP_404_NOT_FOUND, "No such session, or it has ended. Start one with POST /sessions")
ALREADY_BLOCKED = HTTPException(status.HTTP_409_CONFLICT, "This session is blocked. A proof doesn't end a block")
STORAGE_AWAY = HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The storage can't be reached, or this session is busy. Nothing was kept")

# The functions below are `def` and not `async def`, so that each request has its own thread and none waits for another (FR-018)


@app.post("/sessions", status_code=status.HTTP_201_CREATED, response_model=SessionResponse)
def start_session(payload: SessionPayload):
    """Start a session for a user who logged in. It ends 30 minutes after its last use."""
    session_id = f"ses_{secrets.token_urlsafe(32)}"
    try:
        state.repo.start_session(session_id, payload.user_id, payload.device_id)
    except RedisError as e:
        logger.error(f"Session start failed: {e}")
        raise STORAGE_AWAY
    return SessionResponse(session_id=session_id)


@app.post("/sessions/{session_id}/proof", status_code=status.HTTP_204_NO_CONTENT)
def prove_session(session_id: Id, payload: ProofPayload):
    """
    The app says that the user passed its own second proof, such as a code sent to them. Only this makes a device known (FR-008).
    
    - One proof is enough for the whole session, and for later ones on this device
    - It doesn't end a block (409)
    """
    try:
        session = check_owner(session_id, payload.user_id)
        with state.repo.locked(session_id):
            block = state.audit_logger.find_block(session_id, payload.user_id, session.device_id)
            if block and block.stops:
                raise ALREADY_BLOCKED
            # In this order: what was typed before is gone before the device is known, so it is never learned as the owner's
            state.repo.drop_typing(session_id)
            if session.device_id:
                state.orchestrator.context_processor.repo.save_known_device(payload.user_id, session.device_id)
            state.orchestrator.model_store.replace_damaged(payload.user_id)
            if not state.repo.prove_session(session_id):
                raise SESSION_ENDED
    except SessionEnded:
        raise SESSION_ENDED
    except SessionIsBlocked:  # it ended, its block didn't
        raise ALREADY_BLOCKED
    except (RedisError, RecordError, psycopg.Error) as e:
        logger.error(f"A proof could not be saved: {e}")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The proof could not be saved. Send it again")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class SessionIsBlocked(HTTPException):
    """The session has ended, its block has not."""
    
    def __init__(self, block: Block) -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, "This session is blocked")
        self.block = block


def check_owner(session_id: str, user_id: str) -> SessionState:
    """
    The session, if the app started it for this user. Raises RedisError or RecordError when that can't be read.
    
    A session ends 30 minutes after its last use, a block after an hour. In between there is no 404: it tells an app to start
    a new session, and that one isn't blocked.
    """
    session = state.repo.get_started_session(session_id)
    if session is None:
        block = state.audit_logger.find_block(session_id, user_id, None)
        if block and block.stops:
            raise SessionIsBlocked(block)
        raise SESSION_ENDED
    if session.user_id != user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This session belongs to another user")
    return session


def check_stream(payload: KeyboardStreamPayload | MouseStreamPayload) -> None:
    """Before anything of a batch is stored: whose session it is, then the limit per second."""
    try:
        check_owner(payload.session_id, payload.user_id)
        within_limit = state.repo.check_stream_rate_limit(payload.session_id, payload.user_id)
        if not within_limit:
            kind = "keyboard" if isinstance(payload, KeyboardStreamPayload) else "mouse"
            state.repo.remember_refused_batch(payload.session_id, kind, payload.batch_id)
    except (RedisError, RecordError) as e:
        logger.error(f"Session could not be read: {e}")
        raise STORAGE_AWAY
    
    if not within_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 20 batches/sec in a session, 60 for a user)"
        )


def not_kept(payload: KeyboardStreamPayload | MouseStreamPayload, error: Exception) -> HTTPException:
    logger.error(f"Batch not kept: {error}")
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
    except (RedisError, psycopg.Error) as e:
        raise not_kept(payload, e)
    except Exception as e:
        logger.error(f"Keyboard stream error: {e}")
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
    except (RedisError, psycopg.Error) as e:
        raise not_kept(payload, e)
    except Exception as e:
        logger.error(f"Mouse stream error: {e}")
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
        logger.error(f"No answer, because the records can't be reached: {e}")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The answer could not be recorded, so there is none")
    except AnotherQuestionError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Evaluate error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error during evaluation"
        )


def answer(payload: EvaluatePayload) -> EvaluateResponse:
    """The engine's answer. When it can't be sure, a block still counts, and everyone else is asked for more proof (FR-017)."""
    try:
        return judge(payload)
    except (RedisError, psycopg.Error) as e:  # nothing is recorded yet
        logger.error(f"Not sure, because something can't be read or saved: {e}")
        sign = "damaged_model" if isinstance(e, DamagedModel) else "storage_unreachable"
    block = state.audit_logger.find_block(payload.session_id, payload.request_context.user_id, device_of(payload))
    if block and block.stops:
        return answer_blocked(payload, block)
    result = EvaluateResponse(
        decision=SentinelDecision.CHALLENGE, risk=0.5, mode="NORMAL", ban_expires_in_seconds=None, block_reason=None,
        anomaly_vectors=[sign])
    state.audit_logger.save(payload, result)
    return result


def device_of(payload: EvaluatePayload) -> Optional[str]:
    return payload.client_fingerprint.device_id if payload.client_fingerprint else None


def judge(payload: EvaluatePayload) -> EvaluateResponse:
    """Whose session it is, then the limits, then a block, then the question itself."""
    user_id, device_id = payload.request_context.user_id, device_of(payload)
    block: Optional[Block] = None
    try:
        session = check_owner(payload.session_id, user_id)
        if session.device_id != device_id:  # also when the question leaves out a device that the session has
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This session belongs to another device")
    except SessionIsBlocked as e:
        block = e.block
    
    # Counted before the block is answered, so a blocked session is limited too
    if not state.repo.check_eval_rate_limit(payload.session_id, user_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 10 evaluations/sec in a session, 30 for a user)"
        )
    
    with state.repo.locked(payload.session_id):  # the block is read inside: a question of the same moment may just have caused it
        block = block or state.audit_logger.find_block(payload.session_id, user_id, device_id)
        if block and block.stops:
            return answer_blocked(payload, block)
        return state.orchestrator.evaluate(payload, strict=block is not None)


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
    if not state.audit_logger.save_blocked_try(payload, result, block):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "This session is blocked. Its tries are answered once per 10 seconds",
                            {"Retry-After": "10"})
    return result


# =============================================================================
# Entry Point
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
