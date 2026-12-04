import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routers import audit, auth, employees, leaves, reports, rosters, rules
from app.core.config import get_settings
from app.db.init_db import ensure_database_initialized
from app.db.session import SessionLocal
from app.models.user import User

logger = logging.getLogger("rcms")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_database_initialized()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Portfolio-grade Railway Crew Roster & Duty-Record Management Prototype. "
        "Uses synthetic demo data and configurable rules only — NOT legally or operationally authoritative."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _serverless_db_init_middleware(request: Request, call_next):
    # Guarantees schema & seed exist even in serverless environments that skip ASGI lifespan
    try:
        ensure_database_initialized()
    except Exception as exc:
        logger.exception("Database initialization failed during request startup")
        detail = (
            f"Database initialization error ({type(exc).__name__}): {exc}"
            if settings.DEMO_MODE
            else "Service temporarily unavailable."
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": detail},
        )
    return await call_next(request)


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s %s:\n%s", request.method, request.url.path, traceback.format_exc())
    detail = (
        f"Internal server error ({type(exc).__name__}): {exc}"
        if settings.DEMO_MODE
        else "An unexpected server error occurred."
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": detail},
    )


@app.get("/api/health", tags=["Health"])
def health_check():
    db_ok = False
    user_count = 0
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        user_count = db.query(User).count()
        db_ok = True
    finally:
        db.close()

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "demo_mode": settings.DEMO_MODE,
        "database_dialect": "sqlite" if settings.is_sqlite else "postgresql",
        "database_connected": db_ok,
        "seeded_users": user_count,
    }


app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(rosters.router)
app.include_router(leaves.router)
app.include_router(rules.router)
app.include_router(reports.router)
app.include_router(audit.router)
