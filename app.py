"""Vercel / ASGI entrypoint.

Vercel's FastAPI support looks for a module-level ``app`` at the project root.
Run locally with ``uvicorn app:app --reload`` or ``make dev``.
"""

from backend.main import app

__all__ = ["app"]
