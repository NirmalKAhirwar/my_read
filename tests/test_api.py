"""API tests. They require the model artifacts built by scripts/build_models.py."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_version"] == 2
    assert body["modeled_books"] > 0


def test_stats(client: TestClient) -> None:
    response = client.get("/api/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["books"] == 271_360
    assert body["ratings"] == 1_149_780
    assert 0 < body["matrix_density"] < 1


def test_popular_pagination(client: TestClient) -> None:
    response = client.get("/api/popular", params={"offset": 0, "limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 186
    assert len(body["items"]) == 5
    assert body["items"][0]["title"]
    assert body["items"][0]["avg_rating"] <= 10


def test_popular_limit_is_validated(client: TestClient) -> None:
    assert client.get("/api/popular", params={"limit": 0}).status_code == 422
    assert client.get("/api/popular", params={"limit": 200}).status_code == 200
    assert client.get("/api/popular", params={"limit": 201}).status_code == 422
    assert client.get("/api/popular", params={"limit": 500}).status_code == 422


def test_suggest_handles_typos(client: TestClient) -> None:
    response = client.get("/api/suggest", params={"q": "harri potter", "limit": 5})
    assert response.status_code == 200
    titles = [item["title"] for item in response.json()["suggestions"]]
    assert any("Harry Potter" in title for title in titles)


def test_suggest_ignores_short_queries(client: TestClient) -> None:
    response = client.get("/api/suggest", params={"q": "h"})
    assert response.status_code == 200
    assert response.json()["suggestions"] == []


def test_recommend_for_modeled_title(client: TestClient) -> None:
    response = client.get("/api/recommend", params={"title": "1984", "limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["in_model"] is True
    assert body["matched_title"] == "1984"
    assert 1 <= len(body["recommendations"]) <= 5
    scores = [item["score"] for item in body["recommendations"]]
    assert all(score is not None and 0 < score <= 1 for score in scores)
    assert scores == sorted(scores, reverse=True)
    assert body["recommendations"][0]["title"] != "1984"


def test_recommend_falls_back_for_unknown_title(client: TestClient) -> None:
    response = client.get(
        "/api/recommend", params={"title": "Some Book That Does Not Exist", "limit": 4}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["in_model"] is False
    assert body["recommendations"]
    assert body["message"]


def test_recommend_requires_title(client: TestClient) -> None:
    assert client.get("/api/recommend").status_code == 422
    assert client.get("/api/recommend", params={"title": ""}).status_code == 422


def test_book_by_isbn(client: TestClient) -> None:
    response = client.get("/api/books/0618346260")
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "The Two Towers (The Lord of the Rings, Part 2)"
    assert body["isbn"] == "0618346260"


def test_unknown_isbn_returns_json_404(client: TestClient) -> None:
    response = client.get("/api/books/0000000000")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert "detail" in response.json()


def test_unknown_api_route_returns_json_404(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
