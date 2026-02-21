from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
import os

DB_PATH = os.environ.get("DB_PATH", "data/jobs.db")
DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"

engine = create_async_engine(DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def _run_migrations(conn):
    """Idempotent schema migrations for columns added after initial release."""
    from sqlalchemy import text
    migrations = [
        "ALTER TABLE jobs ADD COLUMN min_experience INTEGER",
    ]
    for sql in migrations:
        try:
            await conn.execute(text(sql))
        except Exception:
            pass  # column already exists — OperationalError on SQLite


async def init_db():
    """Create all tables on startup."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    async with engine.begin() as conn:
        from backend import models  # noqa: F401 — ensure models are imported
        await conn.run_sync(Base.metadata.create_all)
        await _run_migrations(conn)


async def get_db():
    """FastAPI dependency that yields a DB session."""
    async with SessionLocal() as session:
        yield session
