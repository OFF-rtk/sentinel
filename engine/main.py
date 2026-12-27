"""
Sentinel Orchestrator API

FastAPI application exposing:
- POST /stream/keyboard → 204 (no body)
- POST /stream/mouse → 204 (no body)
- POST /evaluate → JSON response

All endpoints implement rate limiting via Redis.
"""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, HTTPException, Request, status, BackgroundTasks
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.orchestrator import (
    SentinelOrchestrator,
    ReplayAttackError,
)
from core.schemas.inputs import (
    KeyboardStreamPayload,
    MouseStreamPayload,
    EvaluatePayload,
)
from core.schemas.outputs import EvaluateResponse, SentinelDecision
from core.version import ENGINE_VERSION
from persistence.session_repository import SessionRepository
from persistence.audit_logger import AuditLogger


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


state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Sentinel Orchestrator API...")
    state.repo = SessionRepository()
    state.orchestrator = SentinelOrchestrator(repo=state.repo)
    state.audit_logger = AuditLogger()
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


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
# Stream Endpoints (HTTP 204)
# =============================================================================

@app.post("/stream/keyboard", status_code=status.HTTP_204_NO_CONTENT)
async def stream_keyboard(payload: KeyboardStreamPayload):
    """
    Ingest keyboard biometric stream.
    
    - Validates batch_id for anti-replay
    - Updates behavioral state
    - Never returns security decisions
    """
    # Rate limiting
    if not state.repo.check_stream_rate_limit(payload.session_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 20 batches/sec)"
        )
    
    try:
        state.orchestrator.process_keyboard_stream(payload)
    except ReplayAttackError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Keyboard stream error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error processing keyboard stream"
        )
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/stream/mouse", status_code=status.HTTP_204_NO_CONTENT)
async def stream_mouse(payload: MouseStreamPayload):
    """
    Ingest mouse biometric stream.
    
    - Validates batch_id for anti-replay
    - Updates behavioral state
    - Never returns security decisions
    """
    # Rate limiting
    if not state.repo.check_stream_rate_limit(payload.session_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 20 batches/sec)"
        )
    
    try:
        state.orchestrator.process_mouse_stream(payload)
    except ReplayAttackError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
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
async def evaluate(payload: EvaluatePayload, background_tasks: BackgroundTasks):
    """
    Evaluate session risk and produce security decision.
    
    - Short-circuits on blacklisted users (returns BLOCK + TTL)
    - Supports idempotency via eval_id
    - Returns ALLOW, CHALLENGE, or BLOCK
    - Adds up the weighted risks (weighted sum)
    - Writes an audit log record to Postgres after every call
    """
    # ===== Blacklist Short-Circuit =====
    user_id = payload.request_context.user_id
    try:
        ban_reason = state.repo.client.get(f"blacklist:{user_id}")
        if ban_reason:
            ttl = state.repo.client.ttl(f"blacklist:{user_id}")
            logger.info(f"Blacklisted user {user_id} short-circuited (TTL={ttl}s)")
            result = EvaluateResponse(
                decision=SentinelDecision.BLOCK,
                risk=1.0,
                mode="BANNED",
                ban_expires_in_seconds=max(ttl, 0)  # type: ignore[type-var]
            )
            # Still log the blocked attempt
            background_tasks.add_task(state.audit_logger.log, payload, result)
            return result
    except Exception as e:
        logger.warning(f"Blacklist check failed: {e}")
    
    # Rate limiting (10/sec for evaluate)
    if not state.repo.check_eval_rate_limit(payload.session_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 10 evaluations/sec)"
        )
    
    try:
        result = state.orchestrator.evaluate(payload)
        # Fire-and-forget audit log insertion
        background_tasks.add_task(state.audit_logger.log, payload, result)
        return result
    except Exception as e:
        logger.error(f"Evaluate error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error during evaluation"
        )


# =============================================================================
# Entry Point
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
