"""Database connection and session factory using SQLAlchemy 2.0 async engine."""
import ssl
from collections.abc import AsyncGenerator
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.base import Base

logger = get_logger(__name__)


def create_engine_and_sessionmaker() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Build the async SQLAlchemy engine and sessionmaker based on application settings."""
    settings = get_settings()
    db_url = settings.DATABASE_URL

    # Pool arguments only apply to network databases (MySQL, PostgreSQL), not in-memory SQLite
    connect_args = {}
    engine_kwargs = {
        "echo": settings.DB_ECHO,
        "future": True,
    }

    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        engine_kwargs["connect_args"] = connect_args
    else:
        # MySQL / TiDB Cloud TLS configuration
        engine_kwargs["pool_size"] = settings.DB_POOL_SIZE
        engine_kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW
        engine_kwargs["pool_pre_ping"] = True
        engine_kwargs["pool_recycle"] = 3600

        if db_url.startswith("mysql+asyncmy://"):
            ssl_context = ssl.create_default_context()
            if "ssl=false" in db_url.lower():
                db_url = (
                    db_url.replace("?ssl=false&", "?")
                    .replace("?ssl=false", "")
                    .replace("&ssl=false", "")
                )
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
            engine_kwargs["connect_args"] = {
                "ssl": ssl_context
            }
        else:
            raise ValueError(
                "Expected mysql+asyncmy:// database URL for TiDB Cloud"
            )

    engine = create_async_engine(db_url, **engine_kwargs)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_factory


# Module-level engine and sessionmaker instances
engine, async_session_factory = create_engine_and_sessionmaker()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for yielding database sessions."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def _ensure_meta_campaign_columns(sync_conn) -> None:
    """Safely add new Meta insights/CPR columns on existing installations without manual migration."""
    inspector = inspect(sync_conn)
    if "meta_ad_campaigns" not in inspector.get_table_names():
        return

    existing = {col["name"] for col in inspector.get_columns("meta_ad_campaigns")}
    dialect = sync_conn.dialect.name
    json_type = "JSON" if dialect != "sqlite" else "TEXT"
    fk_int_type = "BIGINT NULL" if dialect != "sqlite" else "INTEGER NULL"

    columns_to_add = [
        ("ad_account_pk", fk_int_type),
        ("effective_status", "VARCHAR(32) NULL"),
        ("reach", "INTEGER NOT NULL DEFAULT 0"),
        ("frequency", "FLOAT NOT NULL DEFAULT 0"),
        ("inline_link_clicks", "INTEGER NOT NULL DEFAULT 0"),
        ("outbound_clicks", "INTEGER NOT NULL DEFAULT 0"),
        ("ctr", "FLOAT NOT NULL DEFAULT 0"),
        ("raw_actions", f"{json_type} NULL"),
        ("raw_conversions", f"{json_type} NULL"),
        ("raw_cost_per_action_type", f"{json_type} NULL"),
        ("result_mode", "VARCHAR(32) NOT NULL DEFAULT 'auto'"),
        ("result_event_name", "VARCHAR(128) NULL"),
        ("result_formula_events", f"{json_type} NULL"),
        ("manual_results_count", "INTEGER NULL"),
        ("manual_result_label", "VARCHAR(64) NULL"),
    ]
    for col_name, col_def in columns_to_add:
        if col_name not in existing:
            sync_conn.execute(text(f"ALTER TABLE meta_ad_campaigns ADD COLUMN {col_name} {col_def}"))


async def init_db() -> None:
    """Create database tables if they do not exist (useful for testing and initial bootstrap)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_meta_campaign_columns)
    logger.info("Database tables initialized.")


async def close_db() -> None:
    """Dispose of engine connection pool on shutdown."""
    await engine.dispose()
    logger.info("Database connection engine closed.")

