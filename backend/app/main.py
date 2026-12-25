from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import get_settings
from app.database import engine, ensure_schema
from app.routers import auth, billing, exercises, platform, repos


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="2.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Razorpay-Signature"],
        expose_headers=["X-Total-Count", "X-Question-Limit", "X-Plan-Limited", "Content-Disposition"],
    )

    app.include_router(auth.router, prefix="/api")
    app.include_router(repos.router, prefix="/api")
    app.include_router(exercises.router, prefix="/api")
    app.include_router(billing.router, prefix="/api")
    app.include_router(platform.router, prefix="/api")

    @app.get("/api/health")
    def health() -> dict[str, str | bool]:
        settings = get_settings()
        db_ok = False
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        return {
            "status": "ok",
            "database": settings.database_backend,
            "database_source": settings.database_env_source,
            "database_connected": db_ok,
            "ai_provider": settings.active_ai_provider,
        }

    return app


app = create_app()
