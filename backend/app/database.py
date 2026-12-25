import os
import threading
from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def normalize_db_url(url: str) -> str:
    cleaned = url.strip().strip('"').strip("'")
    if cleaned.startswith("postgresql+psycopg2://"):
        return cleaned.replace("postgresql+psycopg2://", "postgresql+psycopg://", 1)
    if cleaned.startswith("postgresql://"):
        return cleaned.replace("postgresql://", "postgresql+psycopg://", 1)
    if cleaned.startswith("postgres://"):
        return cleaned.replace("postgres://", "postgresql+psycopg://", 1)
    return cleaned


def build_engine(database_url: str | None = None) -> Engine:
    url = normalize_db_url(database_url or get_settings().database_url)
    connect_args = {}
    engine_kwargs: dict = {"pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    elif os.environ.get("VERCEL"):
        # Avoid stale pooled TCP connections across frozen serverless invocations.
        engine_kwargs["poolclass"] = NullPool

    engine = create_engine(url, connect_args=connect_args, **engine_kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

_schema_lock = threading.Lock()
_schema_initialized = False


def _ensure_subscription_columns(target_engine: Engine) -> None:
    """Safely add new columns to existing deployments without dropping data."""
    try:
        inspector = inspect(target_engine)
        if "subscriptions" not in inspector.get_table_names():
            return
        existing = {col["name"] for col in inspector.get_columns("subscriptions")}
        with target_engine.begin() as conn:
            if "billing_interval" not in existing:
                conn.execute(
                    text("ALTER TABLE subscriptions ADD COLUMN billing_interval VARCHAR(16) NOT NULL DEFAULT 'monthly'")
                )
            if "amount_paise" not in existing:
                conn.execute(
                    text("ALTER TABLE subscriptions ADD COLUMN amount_paise INTEGER NOT NULL DEFAULT 14900")
                )
    except Exception:
        # Never block startup if permissions differ; Alembic migration handles formal upgrades.
        pass


def ensure_schema(target_engine: Engine | None = None) -> None:
    """Create missing tables once per process (safe for serverless cold starts)."""
    global _schema_initialized
    if target_engine is not None and target_engine is not engine:
        Base.metadata.create_all(bind=target_engine)
        _ensure_subscription_columns(target_engine)
        return
    if _schema_initialized:
        return
    with _schema_lock:
        if _schema_initialized:
            return
        Base.metadata.create_all(bind=engine)
        _ensure_subscription_columns(engine)
        _schema_initialized = True


def get_db() -> Generator[Session, None, None]:
    ensure_schema()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
