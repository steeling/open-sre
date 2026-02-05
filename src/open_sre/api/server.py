"""HTTP API server with Connect-RPC compatible endpoints."""

import json
import logging
from collections import deque
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from open_sre.api.handlers import AgentServiceHandler

# Path to static files
STATIC_DIR = Path(__file__).parent.parent / "static"

# In-memory log buffer (last 500 lines)
LOG_BUFFER: deque[dict[str, Any]] = deque(maxlen=500)

# Browser console log buffer
CONSOLE_BUFFER: deque[dict[str, Any]] = deque(maxlen=300)


class BufferedLogHandler(logging.Handler):
    """Custom log handler that stores logs in memory for UI display."""
    
    def emit(self, record: logging.LogRecord) -> None:
        try:
            LOG_BUFFER.append({
                "timestamp": self.formatter.formatTime(record) if self.formatter else record.created,
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            })
        except Exception:
            pass


def setup_log_buffer() -> None:
    """Add buffered handler to root logger."""
    handler = BufferedLogHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s'))
    handler.setLevel(logging.DEBUG)
    logging.getLogger().addHandler(handler)
    # Also add to open_sre loggers
    logging.getLogger('open_sre').addHandler(handler)


async def health_check(request: Request) -> Response:
    """Health check endpoint for readiness/liveness probes."""
    return JSONResponse({"status": "healthy"})


async def get_logs(request: Request) -> Response:
    """Return recent logs from the in-memory buffer."""
    # Get optional query params
    limit = int(request.query_params.get("limit", 100))
    level = request.query_params.get("level", "").upper()
    
    logs = list(LOG_BUFFER)
    
    # Filter by level if specified
    if level:
        logs = [l for l in logs if l["level"] == level]
    
    # Return most recent
    return JSONResponse({"logs": logs[-limit:]})


async def post_console_log(request: Request) -> Response:
    """Receive browser console logs."""
    try:
        body = await request.json()
        entries = body if isinstance(body, list) else [body]
        for entry in entries:
            CONSOLE_BUFFER.append(entry)
        return JSONResponse({"ok": True})
    except Exception:
        return JSONResponse({"error": "bad request"}, status_code=400)


async def get_console_logs(request: Request) -> Response:
    """Return captured browser console logs."""
    limit = int(request.query_params.get("limit", 100))
    logs = list(CONSOLE_BUFFER)[-limit:]
    return JSONResponse({"logs": logs})


async def index(request: Request) -> Response:
    """Serve the main UI."""
    return FileResponse(STATIC_DIR / "index.html")


def create_app(
    handler: AgentServiceHandler,
    lifespan: Callable[..., AbstractAsyncContextManager[dict[str, Any]]] | None = None,
) -> Starlette:
    """
    Create the ASGI application with Connect-RPC compatible routes.

    Args:
        handler: The AgentService implementation
        lifespan: Optional lifespan context manager for startup/shutdown

    Returns:
        Starlette ASGI application
    """

    async def chat_endpoint(request: Request) -> Response:
        """Handle Chat RPC - streaming response."""
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON"}, status_code=400)

        message = body.get("message", "")
        session_id = body.get("session_id") or body.get("sessionId")

        async def event_stream():
            try:
                async for event in handler.chat(message, session_id):
                    yield json.dumps(event) + "\n"
            except Exception as e:
                log.exception("Error in chat stream")
                yield json.dumps({"text": f"\nError: {str(e)}\n"}) + "\n"

        return StreamingResponse(
            event_stream(),
            media_type="application/x-ndjson",
            headers={"X-Content-Type-Options": "nosniff"},
        )

    async def list_agents_endpoint(request: Request) -> Response:
        """Handle ListAgents RPC."""
        agents = await handler.list_agents()
        return JSONResponse({"names": agents})

    routes = [
        Route("/", index, methods=["GET"]),
        Route("/health", health_check, methods=["GET"]),
        Route("/healthz", health_check, methods=["GET"]),
        Route("/api/logs", get_logs, methods=["GET"]),
        Route("/api/console", post_console_log, methods=["POST"]),
        Route("/api/console", get_console_logs, methods=["GET"]),
        # Connect-RPC style paths
        Route("/sre.v1.AgentService/Chat", chat_endpoint, methods=["POST"]),
        Route("/sre.v1.AgentService/ListAgents", list_agents_endpoint, methods=["POST"]),
    ]

    # Add static files if directory exists
    if STATIC_DIR.exists():
        routes.append(Mount("/static", app=StaticFiles(directory=STATIC_DIR), name="static"))

    return Starlette(
        routes=routes,
        lifespan=lifespan,
    )
