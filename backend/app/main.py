from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import audit, auth, employees, leaves, reports, rosters, rules
from app.core.config import get_settings
from app.db.init_db import ensure_database_initialized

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
    ensure_database_initialized()
    return await call_next(request)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "demo_mode": settings.DEMO_MODE,
        "database_dialect": "sqlite" if settings.is_sqlite else "postgresql",
    }


app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(rosters.router)
app.include_router(leaves.router)
app.include_router(rules.router)
app.include_router(reports.router)
app.include_router(audit.router)
