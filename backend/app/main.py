"""ChatHRMS Backend - FastAPI Application Entry Point."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.models.database import init_db
from app.routers import chat, admin, tickets
from app.services.ingest_service import ensure_policy_index_synced

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup: initialize database tables
    await init_db()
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
    description="Chatbot quản trị nhân sự - HR Management System",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS for Next.js frontend (cho phép truy cập từ mạng LAN)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://10.22.4.231:3000",
    ],
    allow_origin_regex=r"^http://10\.\d+\.\d+\.\d+:\d+$",  # Mọi IP nội bộ 10.x.x.x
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
