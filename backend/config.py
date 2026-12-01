"""Application configuration."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = Path(os.environ.get("MYREAD_MODELS_DIR", BASE_DIR / "models"))
FRONTEND_DIST = Path(os.environ.get("MYREAD_FRONTEND_DIST", BASE_DIR / "frontend" / "dist"))

DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("MYREAD_CORS_ORIGINS", ",".join(DEFAULT_CORS_ORIGINS)).split(",")
    if origin.strip()
]

DEFAULT_POPULAR_LIMIT = 24
MAX_POPULAR_LIMIT = 200
MAX_RECOMMENDATIONS = 12
MAX_SUGGESTIONS = 10
