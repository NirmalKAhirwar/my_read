"""MyRead: a book recommendation API and single-page frontend."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import (
    CORS_ORIGINS,
    DEFAULT_POPULAR_LIMIT,
    FRONTEND_DIST,
    MAX_POPULAR_LIMIT,
    MAX_RECOMMENDATIONS,
    MAX_SUGGESTIONS,
)
from .recommender import ModelNotReady, get_model
from .schemas import (
    Book,
    HealthResponse,
    PopularResponse,
    RecommendResponse,
    StatsResponse,
    SuggestResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("myread")

app = FastAPI(
    title="MyRead API",
    version="2.0.0",
    description=(
        "Book recommendations from the Book-Crossing dataset. Popularity-based "
        "recommendations plus precomputed item-item collaborative filtering."
    ),
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(ModelNotReady)
async def _model_not_ready(_request, exc: ModelNotReady) -> JSONResponse:
    logger.error("Model not ready: %s", exc)
    return JSONResponse(status_code=503, content={"detail": str(exc)})


def _model():
    try:
        return get_model()
    except ModelNotReady:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to load model")
        raise HTTPException(status_code=500, detail="Model could not be loaded.") from exc


@app.get("/api/health", response_model=HealthResponse, tags=["meta"])
def health() -> dict[str, Any]:
    model = _model()
    return {
        "status": "ok",
        "version": app.version,
        "model_version": model.meta.get("version"),
        "modeled_books": len(model.neighbors),
    }


@app.get("/api/stats", response_model=StatsResponse, tags=["meta"])
def stats() -> dict[str, Any]:
    return _model().stats()


@app.get("/api/popular", response_model=PopularResponse, tags=["books"])
def popular(
    offset: int = Query(0, ge=0),
    limit: int = Query(DEFAULT_POPULAR_LIMIT, ge=1, le=MAX_POPULAR_LIMIT),
) -> dict[str, Any]:
    items, total = _model().popular(offset=offset, limit=limit)
    return {"total": total, "offset": offset, "limit": limit, "items": items}


@app.get("/api/suggest", response_model=SuggestResponse, tags=["books"])
def suggest(
    q: str = Query("", min_length=0, max_length=200),
    limit: int = Query(8, ge=1, le=MAX_SUGGESTIONS),
) -> dict[str, Any]:
    return {"query": q, "suggestions": _model().suggest(q, limit=limit)}


@app.get("/api/recommend", response_model=RecommendResponse, tags=["books"])
def recommend(
    title: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(6, ge=1, le=MAX_RECOMMENDATIONS),
) -> dict[str, Any]:
    result = _model().recommend(title.strip(), limit=limit)
    return result


@app.get("/api/books/{isbn}", response_model=Book, tags=["books"])
def book_by_isbn(isbn: str) -> dict[str, Any]:
    book = _model().book_by_isbn(isbn.strip())
    if book is None:
        raise HTTPException(status_code=404, detail=f"No book found for ISBN {isbn!r}.")
    return book


# Serve the built SPA when it exists (single-port production mode and Vercel).
if FRONTEND_DIST.is_dir():
    app.frontend(
        "/",
        directory=str(FRONTEND_DIST),
        fallback="index.html",
        check_dir=False,
    )
    logger.info("Serving frontend from %s", FRONTEND_DIST)
