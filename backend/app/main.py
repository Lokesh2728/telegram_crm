"""FastAPI Application Entry Point."""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Ensure environment variables are loaded immediately from .env
load_dotenv()

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import close_db, init_db
from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger, setup_logging
from app.managers.telegram_client_manager import get_telegram_client_manager
from app.schemas.common import ApiErrorResponse

setup_logging()
logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager handling startup and shutdown events."""
    load_dotenv()
    settings = get_settings()
    db_url_from_env = os.getenv("DATABASE_URL") or settings.DATABASE_URL

    print("\n" + "=" * 70, flush=True)
    print(f"[APP STARTUP] DATABASE_URL (fetched from env): {db_url_from_env}", flush=True)
    print("=" * 70 + "\n", flush=True)
    logger.info("DATABASE_URL (fetched from env): %s", db_url_from_env)
    logger.info("Starting %s in %s mode...", settings.APP_NAME, settings.APP_ENV)

    # Ensure session directory exists
    session_dir = settings.get_session_dir_path()
    logger.info("Session storage path: %s", session_dir)

    # Auto-initialize database tables if not yet created
    try:
        await init_db()
        logger.info("Database schema verified.")
    except Exception as e:
        logger.warning("Database schema check warning: %s", e)

    # Auto-reconnect active authenticated account on startup
    try:
        from app.core.database import async_session_factory
        from app.repositories.telegram_repository import TelegramRepository
        async with async_session_factory() as db_session:
            repo = TelegramRepository(db_session)
            active_acc = await repo.get_primary_active_account()
            if active_acc and active_acc.auth_status == "authenticated":
                client_mgr = get_telegram_client_manager()
                client = await client_mgr.get_or_create_client(
                    active_acc.phone_number,
                    session_name=active_acc.session_name,
                )
                if await client.is_user_authorized():
                    me = await client.get_me()
                    logger.info(
                        "Auto-connected authenticated Telegram account: %s (@%s)",
                        getattr(me, "first_name", "User"),
                        getattr(me, "username", "no_username"),
                    )
    except Exception as e:
        logger.warning("Auto-reconnection on startup note: %s", e)

    # Start background scheduler and register default automation handlers
    try:
        from app.managers.scheduler_manager import get_scheduler_manager
        from app.managers.default_jobs import register_default_jobs_and_seed
        scheduler = get_scheduler_manager()
        await register_default_jobs_and_seed(scheduler)
        scheduler.start()
    except Exception as e:
        logger.warning("Scheduler startup warning: %s", e)

    yield

    # Graceful shutdown: disconnect all MTProto clients, stop scheduler, and close DB pool
    logger.info("Shutting down %s...", settings.APP_NAME)
    try:
        from app.managers.scheduler_manager import get_scheduler_manager
        scheduler = get_scheduler_manager()
        await scheduler.stop()
    except Exception as e:
        logger.warning("Scheduler shutdown error: %s", e)

    client_manager = get_telegram_client_manager()
    await client_manager.shutdown_all()
    await close_db()
    logger.info("Shutdown completed successfully.")


def create_application() -> FastAPI:
    """Instantiate and configure the FastAPI application."""
    load_dotenv()
    settings = get_settings()
    db_url_from_env = os.getenv("DATABASE_URL") or settings.DATABASE_URL
    print(f"[APP STARTUP] DATABASE_URL (fetched from env): {db_url_from_env}", flush=True)

    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description=(
            "Production-oriented backend for Telegram Channel Management System. "
            "Phase 1: Telegram user account MTProto authentication and persistent session management."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/api/v1/openapi.json",
        lifespan=lifespan,
    )

    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Centralized Exception Handlers
    @app.exception_handler(TelegramAppException)
    async def telegram_app_exception_handler(
        request: Request,
        exc: TelegramAppException,
    ) -> JSONResponse:
        """Handle domain-specific Telegram application exceptions."""
        logger.warning(
            "TelegramAppException on %s %s: [%s] %s",
            request.method,
            request.url.path,
            exc.error_code,
            exc.message,
        )
        error_content = ApiErrorResponse(
            success=False,
            message=exc.message,
            error_code=exc.error_code,
            detail=exc.data if exc.data else None,
        ).model_dump()
        return JSONResponse(status_code=exc.status_code, content=error_content)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """Handle Pydantic request body and query parameter validation errors."""
        errors = exc.errors()
        first_error_msg = errors[0].get("msg", "Validation error") if errors else "Validation error"
        field_loc = " -> ".join(str(loc) for loc in errors[0].get("loc", [])) if errors else ""
        formatted_msg = f"{first_error_msg} at '{field_loc}'" if field_loc else first_error_msg

        logger.info("Validation error on %s %s: %s", request.method, request.url.path, formatted_msg)
        error_content = ApiErrorResponse(
            success=False,
            message=formatted_msg,
            error_code="VALIDATION_ERROR",
            detail={"errors": errors},
        ).model_dump()
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_content,
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        """Handle standard Starlette/FastAPI HTTP exceptions."""
        detail_msg = exc.detail if isinstance(exc.detail, str) else "HTTP error"
        error_content = ApiErrorResponse(
            success=False,
            message=detail_msg,
            error_code="HTTP_ERROR",
            detail=exc.detail if isinstance(exc.detail, dict) else None,
        ).model_dump()
        return JSONResponse(status_code=exc.status_code, content=error_content)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """Handle unexpected internal server errors."""
        logger.exception("Unhandled server exception on %s %s: %s", request.method, request.url.path, exc)
        error_content = ApiErrorResponse(
            success=False,
            message="An internal server error occurred while processing the request.",
            error_code="INTERNAL_SERVER_ERROR",
            detail=None,
        ).model_dump()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_content,
        )

    # Health check & system info
    @app.get("/health", tags=["Health"], summary="Service Health Check")
    async def health_check() -> dict[str, str]:
        from sqlalchemy.engine.url import make_url
        url_obj = make_url(settings.DATABASE_URL)
        return {
            "status": "healthy",
            "service": settings.APP_NAME,
            "version": "1.0.0",
            "database_name": str(url_obj.database or "default"),
            "database_host": str(url_obj.host or "localhost"),
        }

    # Include API Routers
    app.include_router(api_v1_router)

    return app


app = create_application()

