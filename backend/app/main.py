from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from .config import settings
from .db import engine
from .errors import DomainError, domain_error_handler
from .api.accounts import router as accounts_router
from .mcp.server import mcp
from .mcp import tools  # noqa: F401 — register MCP tools
from .api.catalog import router as catalog_router
from .api.cart import router as cart_router
from .api.orders import router as order_router
from .api.chat import router as chat_router

mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", version="0.1.0", lifespan=lifespan)
app.add_exception_handler(DomainError, domain_error_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings().allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id", "MCP-Protocol-Version"],
)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, error: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "ok": False,
            "error": {
                "code": "INVALID_INPUT",
                "message": "Check the supplied fields.",
                "details": [
                    {"field": ".".join(map(str, e["loc"])), "message": e["msg"]}
                    for e in error.errors()
                ],
            },
        },
    )


@app.get("/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ready"}


@app.get("/api/config")
def public_config():
    cfg = settings()
    return {
        "ai_mode": "gemini"
        if cfg.google_api_key
        else "demo"
        if cfg.demo_agent
        else "unconfigured"
    }


app.include_router(accounts_router)
app.include_router(catalog_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(chat_router)
app.mount("/", mcp_app)
