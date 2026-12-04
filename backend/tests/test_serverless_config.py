import sys
from pathlib import Path

import pytest

from app.core.config import Settings, normalize_database_url
from app.db.init_db import ensure_database_initialized


def test_normalize_postgres_urls():
    assert (
        normalize_database_url("postgres://user:pass@db.example.com:5432/rcms")
        == "postgresql+psycopg://user:pass@db.example.com:5432/rcms"
    )
    assert (
        normalize_database_url("postgresql://user:pass@db.example.com:5432/rcms")
        == "postgresql+psycopg://user:pass@db.example.com:5432/rcms"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@db.example.com:5432/rcms")
        == "postgresql+psycopg://user:pass@db.example.com:5432/rcms"
    )


def test_vercel_defaults_sqlite_to_tmp(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    s = Settings(_env_file=None)
    assert s.DATABASE_URL == "sqlite:////tmp/railcrew_demo.db"


def test_vercel_api_entrypoint_resolves_app():
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from api.index import app as vercel_app

    ensure_database_initialized()
    assert vercel_app.title.startswith("Railway Crew Management System")
