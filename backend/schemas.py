"""Pydantic response models for the public API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Book(BaseModel):
    title: str
    author: str | None = None
    isbn: str | None = None
    cover_url: str | None = None
    amazon_cover_url: str | None = None
    num_ratings: int | None = None
    avg_rating: float | None = None


class Recommendation(Book):
    score: float | None = Field(
        default=None,
        description="Item-item cosine similarity between the seed book and this book.",
    )


class PopularResponse(BaseModel):
    total: int
    offset: int
    limit: int
    items: list[Book]


class Suggestion(BaseModel):
    title: str
    author: str | None = None
    in_model: bool = Field(
        description="True when collaborative-filtering recommendations exist for this title."
    )


class SuggestResponse(BaseModel):
    query: str
    suggestions: list[Suggestion]


class RecommendResponse(BaseModel):
    query: str
    matched_title: str | None = None
    in_model: bool
    message: str | None = None
    recommendations: list[Recommendation]
    suggestions: list[str] = Field(default_factory=list)


class StatsResponse(BaseModel):
    books: int
    titles: int
    ratings: int
    explicit_ratings: int
    users: int
    popular_books: int
    modeled_books: int
    modeled_users: int
    matrix_density: float
    generated_at: str | None = None


class HealthResponse(BaseModel):
    status: str
    version: str
    model_version: int | None = None
    modeled_books: int | None = None
