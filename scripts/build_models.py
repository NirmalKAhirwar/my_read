#!/usr/bin/env python3
"""Build the compact model artifacts consumed by the API.

The original project shipped four pandas pickles (about 9 MB plus a 71 MB
books table). The API only needs a small amount
of information, so this script precomputes everything into small JSON files:

* ``models/meta.json``            - dataset + model statistics
* ``models/popular.json``         - popularity based recommendations
* ``models/catalog.json``         - title -> author / ISBN / cover metadata
* ``models/recommendations.json`` - title -> top-N similar titles + scores
* ``models/titles.txt.gz``        - every title, for fuzzy search

Methodology notes
-----------------
* A rating of ``0`` is Book-Crossing's implicit "no rating" value. It is used
  to measure popularity and user activity, but it is *not* treated as a real
  rating when averages or the item-item similarity matrix are computed.
* Popular books need at least 250 interactions (matching the original project)
  and a few explicit ratings.
* The collaborative-filtering matrix keeps the original filters: users with
  more than 200 interactions and books with at least 50 interactions among
  those users.
* Similarity is cosine similarity over mean-centred-free explicit ratings;
  missing cells are filled with 0, which is the standard item-item baseline.

Run ``python scripts/build_models.py`` after ``scripts/prepare_data.py``.
"""

from __future__ import annotations

import gzip
import html
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "datasets"
MODELS = ROOT / "models"

POPULAR_MIN_INTERACTIONS = 250
POPULAR_MIN_EXPLICIT = 5
ACTIVE_USER_MIN_INTERACTIONS = 200
MODELED_BOOK_MIN_INTERACTIONS = 50
NEIGHBORS = 20

OPEN_LIBRARY_COVER = "https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg?default=false"


def _json_default(value: Any) -> Any:
    """Make numpy scalars JSON serialisable."""
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serialisable")


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"), default=_json_default)
    tmp.replace(path)


def _clean_text(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").fillna("").str.strip()
    return cleaned.map(lambda value: html.unescape(value).strip())


def _https(url: Any) -> str | None:
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip()
    return "https://" + url[7:] if url.startswith("http://") else url


def _cover_url(isbn: str | None) -> str | None:
    if not isbn:
        return None
    return OPEN_LIBRARY_COVER.format(isbn=isbn)


def load_dataset() -> tuple[pd.DataFrame, pd.DataFrame]:
    books_path = DATASETS / "Books.csv"
    ratings_path = DATASETS / "Ratings.csv"
    if not books_path.exists() or not ratings_path.exists():
        raise SystemExit(
            "Missing datasets. Run `python scripts/prepare_data.py` first."
        )

    books = pd.read_csv(books_path, dtype={"ISBN": str}, low_memory=False)
    ratings = pd.read_csv(ratings_path, dtype={"ISBN": str})
    return books, ratings


def clean_books(books: pd.DataFrame) -> pd.DataFrame:
    clean = books.copy()
    clean["ISBN"] = _clean_text(clean["ISBN"])
    clean["Book-Title"] = _clean_text(clean["Book-Title"])
    clean["Book-Author"] = _clean_text(clean["Book-Author"])
    clean["Publisher"] = _clean_text(clean["Publisher"])
    for column in ("Image-URL-S", "Image-URL-M", "Image-URL-L"):
        clean[column] = clean[column].map(_https)
    clean["Year-Of-Publication"] = pd.to_numeric(
        clean["Year-Of-Publication"], errors="coerce"
    )
    return clean


def build_catalog(books: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """One metadata record per title, preferring rows that have a cover."""
    usable = books[books["Book-Title"] != ""].copy()
    usable["_has_cover"] = usable["Image-URL-M"].notna()
    usable = usable.sort_values("_has_cover", ascending=False).drop_duplicates(
        "Book-Title"
    )

    catalog: dict[str, dict[str, Any]] = {}
    for _, row in usable.iterrows():
        title = str(row["Book-Title"])
        isbn = str(row["ISBN"]) if row["ISBN"] else None
        catalog[title] = {
            "author": str(row["Book-Author"]) if row["Book-Author"] else None,
            "isbn": isbn,
            "cover_url": _cover_url(isbn),
            "amazon_cover_url": row["Image-URL-M"],
        }
    return catalog


def build_popular(merged: pd.DataFrame, catalog: dict[str, dict[str, Any]]) -> list[dict]:
    merged = merged.copy()
    merged["_explicit"] = merged["Book-Rating"] > 0

    counts = merged.groupby("Book-Title").agg(
        num_ratings=("Book-Rating", "size"),
        num_explicit=("_explicit", "sum"),
    )
    averages = (
        merged.loc[merged["_explicit"]]
        .groupby("Book-Title")["Book-Rating"]
        .mean()
        .rename("avg_rating")
    )
    table = counts.join(averages, how="left")
    table = table[
        (table["num_ratings"] >= POPULAR_MIN_INTERACTIONS)
        & (table["num_explicit"] >= POPULAR_MIN_EXPLICIT)
    ].sort_values(["avg_rating", "num_ratings"], ascending=False)

    popular: list[dict] = []
    for rank, (title, row) in enumerate(table.iterrows(), start=1):
        meta = catalog.get(title, {})
        popular.append(
            {
                "title": title,
                "author": meta.get("author"),
                "isbn": meta.get("isbn"),
                "cover_url": meta.get("cover_url"),
                "amazon_cover_url": meta.get("amazon_cover_url"),
                "num_ratings": int(row["num_ratings"]),
                "num_explicit": int(row["num_explicit"]),
                "avg_rating": round(float(row["avg_rating"]), 3),
                "rank": rank,
            }
        )
    return popular


def build_collaborative(
    merged: pd.DataFrame,
) -> tuple[dict[str, list[list[Any]]], dict[str, Any]]:
    """Item-item collaborative filtering with precomputed neighbours."""
    user_activity = merged.groupby("User-ID").size()
    active_users = user_activity[user_activity > ACTIVE_USER_MIN_INTERACTIONS].index

    active = merged[merged["User-ID"].isin(active_users)]
    book_activity = active.groupby("Book-Title").size()
    modeled_books = set(book_activity[book_activity >= MODELED_BOOK_MIN_INTERACTIONS].index)

    explicit = active[active["Book-Rating"] > 0]
    pivot = explicit.pivot_table(
        index="Book-Title",
        columns="User-ID",
        values="Book-Rating",
        aggfunc="mean",
    )
    pivot = pivot.reindex(
        index=sorted(modeled_books), columns=sorted(active_users)
    ).fillna(0.0)

    # A book can be selected by interaction count yet only ever receive 0
    # ratings. Such rows carry no signal for cosine similarity, so drop them.
    nonzero_rows = pivot.to_numpy().any(axis=1)
    dropped = int((~nonzero_rows).sum())
    pivot = pivot.iloc[np.flatnonzero(nonzero_rows)]

    matrix = pivot.to_numpy(dtype=np.float64)
    similarity = cosine_similarity(matrix)
    np.fill_diagonal(similarity, 0.0)

    keep = min(NEIGHBORS, similarity.shape[0] - 1)
    order = np.argsort(-similarity, axis=1)[:, :keep]

    titles = list(pivot.index)
    recommendations: dict[str, list[list[Any]]] = {}
    for row_index, title in enumerate(titles):
        neighbours = []
        for column_index in order[row_index]:
            score = float(similarity[row_index, column_index])
            if score <= 0:
                continue
            neighbours.append([titles[int(column_index)], round(score, 4)])
        recommendations[str(title)] = neighbours

    nonzero = int((matrix > 0).sum())
    cells = int(matrix.shape[0] * matrix.shape[1])
    stats = {
        "modeled_books": len(titles),
        "modeled_users": int(matrix.shape[1]),
        "matrix_cells": cells,
        "matrix_nonzero": nonzero,
        "matrix_density": round(nonzero / cells, 6) if cells else 0.0,
        "dropped_empty_books": dropped,
        "neighbors_per_book": int(keep),
        "active_user_min_interactions": ACTIVE_USER_MIN_INTERACTIONS,
        "modeled_book_min_interactions": MODELED_BOOK_MIN_INTERACTIONS,
    }
    return recommendations, stats


def build_all(root: Path | None = None) -> dict[str, Any]:
    global ROOT, DATASETS, MODELS

    if root is not None:
        ROOT = Path(root)
        DATASETS = ROOT / "datasets"
        MODELS = ROOT / "models"

    books, ratings = load_dataset()
    books = clean_books(books)
    catalog = build_catalog(books)
    merged = ratings.merge(
        books[["ISBN", "Book-Title", "Book-Author", "Image-URL-M"]],
        on="ISBN",
        how="inner",
    )
    merged = merged[merged["Book-Title"] != ""]

    popular = build_popular(merged, catalog)
    recommendations, cf_stats = build_collaborative(merged)

    # The API only needs metadata for books it can display.
    needed = set(recommendations) | {item["title"] for item in popular}
    catalog = {title: catalog[title] for title in needed if title in catalog}

    all_titles = sorted(
        {title for title in books["Book-Title"].unique() if title}
    )

    MODELS.mkdir(parents=True, exist_ok=True)
    _write_json(MODELS / "popular.json", popular)
    _write_json(MODELS / "catalog.json", catalog)
    _write_json(MODELS / "recommendations.json", recommendations)

    tmp_titles = MODELS / "titles.txt.gz.tmp"
    with gzip.open(tmp_titles, "wt", encoding="utf-8", compresslevel=9) as fh:
        fh.write("\n".join(all_titles))
    tmp_titles.replace(MODELS / "titles.txt.gz")

    explicit_ratings = int((merged["Book-Rating"] > 0).sum())
    meta = {
        "version": 2,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "totals": {
            "books": len(books),
            "titles": len(all_titles),
            "ratings": len(ratings),
            "explicit_ratings": explicit_ratings,
            "users": int(ratings["User-ID"].nunique()),
        },
        "popularity": {
            "books": len(popular),
            "min_interactions": POPULAR_MIN_INTERACTIONS,
            "min_explicit_ratings": POPULAR_MIN_EXPLICIT,
        },
        "collaborative_filtering": cf_stats,
        "search": {"titles": len(all_titles)},
    }
    _write_json(MODELS / "meta.json", meta)

    sizes = {
        path.name: path.stat().st_size
        for path in sorted(MODELS.iterdir())
        if path.is_file()
    }
    print("Built model artifacts:")
    for name, size in sizes.items():
        print(f"  - {name}: {size / 1024:.1f} KB")
    print(
        f"  totals: {meta['totals']['books']:,} books, "
        f"{meta['totals']['ratings']:,} ratings, "
        f"{len(popular)} popular, "
        f"{cf_stats['modeled_books']} x {cf_stats['modeled_users']} CF matrix"
    )
    return meta


def main() -> int:
    try:
        build_all()
    except SystemExit as exc:
        print(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
