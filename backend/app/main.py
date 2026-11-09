"""ChatHRMS Backend - FastAPI Application Entry Point."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.models.database import async_session, init_db
from app.routers import chat, admin, tickets
from app.services.ingest_service import ensure_policy_index_synced
from app.services.llm_settings_service import load_llm_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup: initialize database tables
    await init_db()
    async with async_session() as db:
        await load_llm_settings(db)
    try:
        indexed_chunks = ensure_policy_index_synced()
        logger.info("Policy vector index is ready with %s chunks", indexed_chunks)
    except Exception as exc:
        logger.warning("Policy vector warmup skipped: %s", exc)
    print(f"🚀 {settings.APP_NAME} backend started")
    yield
    # Shutdown
    print(f"🛑 {settings.APP_NAME} backend stopped")


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_DESCRIPTION,
    version="0.1.0",
    lifespan=lifespan,
)

# CORS for frontend/web clients.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOW_ORIGINS,
    allow_origin_regex=settings.CORS_ALLOW_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(tickets.router)


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": settings.APP_NAME}
