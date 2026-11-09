"""SQLAlchemy database setup and session management."""

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=settings.DEBUG)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


async def get_db() -> AsyncSession:
    """Dependency: yields an async database session."""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def add_missing_columns(sync_conn) -> None:
    """create_all never alters existing tables, so add columns introduced after a DB was created."""
    # shortcut: hand-written column adds; switch to Alembic once schema changes go beyond nullable columns.
    existing = {column["name"] for column in inspect(sync_conn).get_columns("employees")}
    if "password_hash" not in existing:
        sync_conn.execute(text("ALTER TABLE employees ADD COLUMN password_hash VARCHAR"))


async def init_db():
    """Create all tables on startup."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(add_missing_columns)
