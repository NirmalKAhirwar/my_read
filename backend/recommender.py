"""Recommendation engine backed by precomputed, compact model artifacts."""

from __future__ import annotations

import gzip
import json
import logging
import re
import threading
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz, process

from .config import MODELS_DIR

logger = logging.getLogger(__name__)

_MODEL_FILES = (
    "meta.json",
    "popular.json",
    "catalog.json",
    "recommendations.json",
    "titles.txt.gz",
)

MIN_SUGGESTION_LENGTH = 2

_STOPWORDS = {
    "a",
    "an",
    "and",
    "at",
    "by",
    "for",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "to",
}


class ModelNotReady(RuntimeError):
    """Raised when the model artifacts have not been built yet."""


def normalize_title(value: str) -> str:
    """Lowercase, de-accent and collapse a title into a searchable form."""
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = value.casefold().replace("&", " and ")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


class RecommenderModel:
    def __init__(self, models_dir: Path = MODELS_DIR) -> None:
        missing = [name for name in _MODEL_FILES if not (models_dir / name).is_file()]
        if missing:
            raise ModelNotReady(
                f"Model artifacts are missing from {models_dir}: {', '.join(missing)}. "
                "Run `python scripts/build_models.py` first."
            )

        self.models_dir = models_dir
        self.meta: dict[str, Any] = self._read_json("meta.json")
        self.popular_books: list[dict[str, Any]] = self._read_json("popular.json")
        self.catalog: dict[str, dict[str, Any]] = self._read_json("catalog.json")
        self.neighbors: dict[str, list[list[Any]]] = self._read_json(
            "recommendations.json"
        )

        self.popular_by_title = {item["title"]: item for item in self.popular_books}
        self.popular_norm = {
            normalize_title(item["title"]) for item in self.popular_books
        }
        self.isbn_to_title = {
            item["isbn"]: title
            for title, item in self.catalog.items()
            if item.get("isbn")
        }

        self.titles: list[str] = []
        self.title_norms: list[str] = []
        self.norm_to_title: dict[str, str] = {}
        self.word_index: dict[str, list[int]] = {}
        self.word_vocabulary: list[str] = []
        self._titles_loaded = False
        self._titles_lock = threading.Lock()

        self.modeled_norm: dict[str, str] = {}
        for title in self.neighbors:
            self.modeled_norm.setdefault(normalize_title(title), title)

        self._suggestion_cache: dict[tuple[str, int], list[dict[str, Any]]] = {}
        self._cache_lock = threading.Lock()

        # Warm the title index in the background so the first autocomplete
        # request does not pay the one-off decompression cost.
        threading.Thread(
            target=self._ensure_titles,
            name="myread-title-index",
            daemon=True,
        ).start()

        logger.info(
            "Loaded model v%s: %d popular books, %d modeled books",
            self.meta.get("version"),
            len(self.popular_books),
            len(self.neighbors),
        )

    # ------------------------------------------------------------------ utils
    def _read_json(self, name: str) -> Any:
        with (self.models_dir / name).open(encoding="utf-8") as fh:
            return json.load(fh)

    def _ensure_titles(self) -> None:
        """Load the full title index lazily; most API calls never need it."""
        if self._titles_loaded:
            return
        with self._titles_lock:
            if self._titles_loaded:
                return
            with gzip.open(self.models_dir / "titles.txt.gz", "rt", encoding="utf-8") as fh:
                titles = [line.rstrip("\n") for line in fh if line.strip()]
            word_index: dict[str, list[int]] = {}
            for title in titles:
                norm = normalize_title(title)
                if not norm:
                    continue
                position = len(self.title_norms)
                self.title_norms.append(norm)
                self.norm_to_title.setdefault(norm, title)
                for word in set(norm.split()):
                    word_index.setdefault(word, []).append(position)
            self.word_index = word_index
            self.word_vocabulary = list(word_index)
            self.titles = titles
            self._titles_loaded = True
            logger.info(
                "Loaded title index: %d titles, %d words",
                len(self.title_norms),
                len(self.word_vocabulary),
            )

    def _book(self, title: str) -> dict[str, Any]:
        meta = self.catalog.get(title, {})
        payload: dict[str, Any] = {
            "title": title,
            "author": meta.get("author"),
            "isbn": meta.get("isbn"),
            "cover_url": meta.get("cover_url"),
            "amazon_cover_url": meta.get("amazon_cover_url"),
        }
        popular = self.popular_by_title.get(title)
        if popular:
            payload["num_ratings"] = popular.get("num_ratings")
            payload["avg_rating"] = popular.get("avg_rating")
        else:
            payload["num_ratings"] = None
            payload["avg_rating"] = None
        return payload

    def _display_title(self, norm: str) -> str | None:
        return self.modeled_norm.get(norm) or self.norm_to_title.get(norm)

    @staticmethod
    def _meaningful_tokens(tokens: list[str]) -> list[str]:
        """Drop stopwords and one-letter noise, but never return nothing."""
        meaningful = [
            token for token in tokens if len(token) >= 2 and token not in _STOPWORDS
        ]
        return meaningful or tokens

    @staticmethod
    def _token_strength(token: str, word: str) -> int:
        """How well a query token matches one word of a title.

        3 = exact, 2 = plausible prefix, 1 = typo tolerated by ``fuzz``.
        """
        if word == token:
            return 3
        if len(token) >= 3 and word.startswith(token):
            return 2
        if len(token) >= 3 and fuzz.ratio(token, word) >= 80:
            return 1
        return 0

    def _candidate_strengths(self, tokens: list[str], candidate: str) -> list[int]:
        words = candidate.split()
        return [
            max((self._token_strength(token, word) for word in words), default=0)
            for token in tokens
        ]

    def _candidate_ok(self, tokens: list[str], candidate: str) -> bool:
        tokens = self._meaningful_tokens(tokens)
        if len(tokens) == 1:
            token = tokens[0]
            if len(token) < 3 or token in _STOPWORDS:
                return False
        strengths = self._candidate_strengths(tokens, candidate)
        if len(tokens) == 1:
            return strengths[0] == 3
        return all(strength > 0 for strength in strengths) and any(
            strength >= 2 for strength in strengths
        )

    def _candidate_rank(self, tokens: list[str], candidate: str) -> tuple[int, int, bool, int]:
        tokens = self._meaningful_tokens(tokens)
        strengths = self._candidate_strengths(tokens, candidate)
        return (
            sum(strength == 3 for strength in strengths),
            sum(strengths),
            candidate in self.popular_norm,
            -len(candidate),
        )

    def _token_positions(self, token: str) -> set[int]:
        """Title positions where *token* appears exactly, by prefix, or as a typo.

        Exact and prefix words come from the inverted index; ``rapidfuzz`` over
        the ~100k-word vocabulary finds one-edit mistakes such as
        ``harri`` → ``harry``. Running fuzzy scoring over words instead of
        242k titles keeps this scan in the tens of milliseconds.
        """
        positions = set(self.word_index.get(token, ()))
        if len(token) >= 3:
            for word in self.word_vocabulary:
                if word.startswith(token):
                    positions.update(self.word_index[word])
        if len(token) >= 4:
            for word, _score, _index in process.extract(
                token,
                self.word_vocabulary,
                scorer=fuzz.ratio,
                limit=50,
                score_cutoff=80,
            ):
                positions.update(self.word_index[word])
        return positions

    def _prefix_candidates(self, tokens: list[str]) -> list[str]:
        """Cheap whole-word pass used before full-title fuzzy search."""
        tokens = self._meaningful_tokens(tokens)

        if len(tokens) == 1:
            token = tokens[0]
            if len(token) < 3 or token in _STOPWORDS:
                return []
            return [self.title_norms[i] for i in sorted(self.word_index.get(token, ()))]

        positions: set[int] | None = None
        for token in tokens:
            token_positions = self._token_positions(token)
            if not token_positions:
                return []
            positions = token_positions if positions is None else positions & token_positions
            if not positions:
                return []
        return [self.title_norms[i] for i in sorted(positions or ())]

    def _fuzzy_pool(self, tokens: list[str]) -> list[str]:
        """Narrow the full title index to plausible candidates before fuzzy search.

        Each meaningful token produces a substring pool; the smallest non-empty
        pool is used so that a query like "some unknown book" scores a few
        hundred titles instead of every title.
        """
        meaningful = self._meaningful_tokens(tokens)
        pool: list[str] = []
        for token in meaningful:
            candidates = [candidate for candidate in self.title_norms if token in candidate]
            if candidates and (not pool or len(candidates) < len(pool)):
                pool = candidates
        return pool or self.title_norms

    # -------------------------------------------------------------- searching
    def suggest(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        """Return title suggestions ordered from most to least relevant."""
        norm_query = normalize_title(query)
        if len(norm_query) < MIN_SUGGESTION_LENGTH:
            return []

        cache_key = (norm_query, limit)
        with self._cache_lock:
            cached = self._suggestion_cache.get(cache_key)
        if cached is not None:
            return cached

        self._ensure_titles()

        tokens = norm_query.split()
        if len(tokens) == 1 and (len(tokens[0]) < 3 or tokens[0] in _STOPWORDS):
            return []
        ranks: dict[str, float] = {}

        def consider(norm: str, fuzzy_score: float = 0.0) -> None:
            if not norm or not self._candidate_ok(tokens, norm):
                return
            if norm == norm_query:
                score = 1000.0
            elif norm.startswith(norm_query):
                score = 150.0
            elif norm_query in norm:
                score = 100.0
            else:
                strengths = self._candidate_strengths(
                    self._meaningful_tokens(tokens), norm
                )
                score = fuzzy_score + 10.0 * sum(strengths)
            if norm in self.modeled_norm:
                score += 50.0
            if norm in self.popular_norm:
                score += 70.0
            score -= len(norm) * 0.01
            previous = ranks.get(norm)
            if previous is None or score > previous:
                ranks[norm] = score

        for norm in self._prefix_candidates(tokens):
            consider(norm)

        if len(ranks) < limit:
            pool = self._fuzzy_pool(tokens)
            fuzzy = process.extract(
                norm_query,
                pool,
                scorer=fuzz.WRatio,
                limit=max(100, limit * 8),
                score_cutoff=72,
            )
            for norm, score, _index in fuzzy:
                consider(norm, float(score))

        ordered = sorted(
            ranks.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:limit]

        suggestions: list[dict[str, Any]] = []
        for norm, _score in ordered:
            title = self._display_title(norm)
            if title is None:
                continue
            suggestions.append(
                {
                    "title": title,
                    "author": self.catalog.get(title, {}).get("author"),
                    "in_model": norm in self.modeled_norm,
                }
            )

        with self._cache_lock:
            self._suggestion_cache[cache_key] = suggestions
        return suggestions

    def resolve_modeled(self, query: str) -> str | None:
        """Find the modeled title that best matches *query*."""
        norm = normalize_title(query)
        if not norm:
            return None
        if norm in self.modeled_norm:
            return self.modeled_norm[norm]

        tokens = norm.split()
        if len(tokens) == 1 and (len(tokens[0]) < 3 or tokens[0] in _STOPWORDS):
            return None

        candidates = [
            candidate
            for candidate in self.modeled_norm
            if self._candidate_ok(tokens, candidate)
        ]
        if candidates:
            best = max(
                candidates,
                key=lambda candidate: self._candidate_rank(tokens, candidate),
            )
            return self.modeled_norm[best]

        matches = process.extract(
            norm,
            list(self.modeled_norm),
            scorer=fuzz.WRatio,
            limit=30,
            score_cutoff=80,
        )
        eligible = [
            (self._candidate_rank(tokens, candidate), score, candidate)
            for candidate, score, _index in matches
            if self._candidate_ok(tokens, candidate)
        ]
        if eligible:
            _rank, _score, candidate = max(eligible)
            return self.modeled_norm[candidate]
        return None

    def resolve_any(self, query: str) -> str | None:
        """Find any known title (modeled or not) matching *query*."""
        norm = normalize_title(query)
        if not norm:
            return None
        self._ensure_titles()
        if norm in self.norm_to_title:
            return self.modeled_norm.get(norm) or self.norm_to_title[norm]

        tokens = norm.split()
        if len(tokens) == 1 and (len(tokens[0]) < 3 or tokens[0] in _STOPWORDS):
            return None

        candidates = self._prefix_candidates(tokens)
        if candidates:
            best = min(
                candidates,
                key=lambda candidate: (
                    candidate not in self.modeled_norm,
                    -self._candidate_rank(tokens, candidate)[0],
                    len(candidate),
                ),
            )
            return self._display_title(best)

        matches = process.extract(
            norm,
            self._fuzzy_pool(tokens),
            scorer=fuzz.WRatio,
            limit=40,
            score_cutoff=84,
        )
        eligible = [
            (self._candidate_rank(tokens, candidate), score, candidate)
            for candidate, score, _index in matches
            if self._candidate_ok(tokens, candidate)
        ]
        if eligible:
            _rank, _score, candidate = max(eligible)
            return self._display_title(candidate)
        return None

    # ---------------------------------------------------------- recommending
    def popular(self, offset: int = 0, limit: int = 24) -> tuple[list[dict], int]:
        items = self.popular_books[offset : offset + limit]
        return [dict(item) for item in items], len(self.popular_books)

    def recommend(self, query: str, limit: int = 6) -> dict[str, Any]:
        matched = self.resolve_modeled(query)
        if matched is not None:
            neighbors = self.neighbors.get(matched, [])
            recommendations = []
            for title, score in neighbors[:limit]:
                item = self._book(title)
                item["score"] = score
                recommendations.append(item)
            if recommendations:
                return {
                    "query": query,
                    "matched_title": matched,
                    "in_model": True,
                    "message": None,
                    "recommendations": recommendations,
                    "suggestions": [],
                }

        any_title = self.resolve_any(query)
        suggestions = [
            item["title"]
            for item in self.suggest(query, limit=6)
            if item["in_model"]
        ][:5]

        fallback: list[dict[str, Any]] = []
        seen: set[str] = set()

        # Prefer other books by the same author when the exact title is not in
        # the collaborative-filtering matrix.
        author = self.catalog.get(any_title or "", {}).get("author")
        if author:
            for title in self.neighbors:
                if len(fallback) >= limit:
                    break
                if self.catalog.get(title, {}).get("author") != author:
                    continue
                item = self._book(title)
                item["score"] = None
                fallback.append(item)
                seen.add(title)

        for item in self.popular_books:
            if len(fallback) >= limit:
                break
            if item["title"] in seen:
                continue
            entry = dict(item)
            entry["score"] = None
            fallback.append(entry)
            seen.add(item["title"])

        if any_title:
            message = (
                f"We found “{any_title}”, but there are not enough ratings for it "
                "to power collaborative filtering. Here are related popular books instead."
            )
        else:
            message = (
                f"We could not find “{query}” in the catalog. Check the spelling, "
                "or try one of the suggestions below."
            )

        return {
            "query": query,
            "matched_title": any_title,
            "in_model": False,
            "message": message,
            "recommendations": fallback[:limit],
            "suggestions": suggestions,
        }

    def book_by_isbn(self, isbn: str) -> dict[str, Any] | None:
        title = self.isbn_to_title.get(isbn)
        if title is None:
            return None
        return self._book(title)

    def stats(self) -> dict[str, Any]:
        totals = self.meta.get("totals", {})
        cf = self.meta.get("collaborative_filtering", {})
        return {
            "books": int(totals.get("books", 0)),
            "titles": int(totals.get("titles", 0)),
            "ratings": int(totals.get("ratings", 0)),
            "explicit_ratings": int(totals.get("explicit_ratings", 0)),
            "users": int(totals.get("users", 0)),
            "popular_books": len(self.popular_books),
            "modeled_books": int(cf.get("modeled_books", 0)),
            "modeled_users": int(cf.get("modeled_users", 0)),
            "matrix_density": float(cf.get("matrix_density", 0.0)),
            "generated_at": self.meta.get("generated_at"),
        }


@lru_cache(maxsize=1)
def get_model() -> RecommenderModel:
    return RecommenderModel(MODELS_DIR)
