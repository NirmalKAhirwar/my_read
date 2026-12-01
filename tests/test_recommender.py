"""Unit tests for title normalization and fuzzy resolution."""

from __future__ import annotations

import pytest

from backend.recommender import RecommenderModel, get_model, normalize_title


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Harry Potter & the Goblet of Fire", "harry potter and the goblet of fire"),
        ("  The   Hobbit  ", "the hobbit"),
        ("Café Society", "cafe society"),
        ("1984", "1984"),
        ("!!!", ""),
    ],
)
def test_normalize_title(raw: str, expected: str) -> None:
    assert normalize_title(raw) == expected


@pytest.fixture(scope="module")
def model() -> RecommenderModel:
    return get_model()


def test_model_loads(model: RecommenderModel) -> None:
    assert model.meta["version"] == 2
    assert len(model.popular_books) == 186
    assert len(model.neighbors) == 706
    assert model.isbn_to_title["0618346260"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("goblet fire", "Harry Potter and the Goblet of Fire (Book 4)"),
        ("angels n demons", "Angels & Demons"),
        ("pride and prejudice", "Pride and Prejudice"),
        ("the lord of the rings", "The Two Towers (The Lord of the Rings, Part 2)"),
    ],
)
def test_resolve_modeled(model: RecommenderModel, query: str, expected: str) -> None:
    assert model.resolve_modeled(query) == expected


def test_resolve_modeled_handles_typos(model: RecommenderModel) -> None:
    resolved = model.resolve_modeled("harri potter")
    assert resolved is not None
    assert resolved.startswith("Harry Potter")


def test_resolve_modeled_rejects_unrelated(model: RecommenderModel) -> None:
    assert model.resolve_modeled("Some Book That Does Not Exist") is None


def test_suggestions_prefer_popular_titles(model: RecommenderModel) -> None:
    suggestions = model.suggest("harry", limit=5)
    titles = [item["title"] for item in suggestions]
    assert titles[0] in model.popular_by_title
    assert all("Harry" in title or "harri" in title.lower() for title in titles[:2])


def test_suggestions_handle_typos(model: RecommenderModel) -> None:
    titles = [item["title"] for item in model.suggest("harri potter", limit=3)]
    assert titles[0].startswith("Harry Potter")
    assert model.resolve_any("harri potter").startswith("Harry Potter")


def test_stopword_queries_are_ignored(model: RecommenderModel) -> None:
    assert model.resolve_modeled("the") is None
    assert model.resolve_any("a") is None
    assert model.suggest("the", limit=5) == []


def test_recommendations_have_no_self_reference(model: RecommenderModel) -> None:
    for title, neighbours in model.neighbors.items():
        for neighbour, score in neighbours:
            assert neighbour != title
            assert 0 < score <= 1
