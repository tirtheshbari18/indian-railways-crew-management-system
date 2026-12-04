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


def test_backend_main_entrypoint_resolves_app():
    backend_root = Path(__file__).resolve().parents[1]
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    import main as backend_main

    ensure_database_initialized()
    assert backend_main.app.title.startswith("Railway Crew Management System")
