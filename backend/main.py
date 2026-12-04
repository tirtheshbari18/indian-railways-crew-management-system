"""Vercel & ASGI entrypoint exposing the FastAPI `app` at backend root."""

from app.main import app  # noqa: F401
