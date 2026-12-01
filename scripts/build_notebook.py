#!/usr/bin/env python3
"""Generate the analysis notebook.

The notebook is generated from source so that it stays readable and easy to
update. Run this script, then execute the notebook with::

    python scripts/build_notebook.py
    jupyter nbconvert --to notebook --execute --inplace \
        books_recommender_system_using_Collaborative_filtering.ipynb
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "books_recommender_system_using_Collaborative_filtering.ipynb"


def md(source: str) -> nbformat.NotebookNode:
    return new_markdown_cell(textwrap.dedent(source).strip())


def code(source: str) -> nbformat.NotebookNode:
    return new_code_cell(textwrap.dedent(source).strip())


CELLS = [
    md(
        """
        # MyRead — Book Recommendations with Item-Item Collaborative Filtering

        **Dataset:** [Book-Crossing](http://www2.informatik.uni-freiburg.de/~cziegler/BX/)
        (Cai-Nicolas Ziegler, 2004) — 271,360 books, 1,149,780 ratings, 278,858 users.

        This notebook is the reproducible analysis behind the MyRead web app. It covers:

        1. **Data quality** — missing values, duplicates, dirty years, implicit ratings.
        2. **Exploratory analysis** — rating distributions, reader activity, authors, publishers.
        3. **Modelling** — popularity baseline and item-item cosine collaborative filtering.
        4. **Offline evaluation** — leave-one-out hit rate, precision, MRR and coverage
           against a popularity baseline.
        5. **Artifact export** — the compact JSON files that the FastAPI service loads.

        The production pipeline lives in `scripts/build_models.py`; this notebook imports
        and runs the same function, so the analysis and the deployed model cannot drift
        apart. All figures are saved to `reports/figures/` and tables to `reports/tables/`.

        > **Notebook convention:** `0` is not a bad rating. In Book-Crossing it means
        > *implicit feedback* ("this user interacted with the book but did not score it").
        > Treating zeros as one-star ratings would poison both averages and similarity.
        """
    ),
    md(
        """
        ## 0. Setup

        The notebook is expected to run from the repository root. It also works if
        Jupyter was started one directory above, which is common when the project is
        opened from an IDE.
        """
    ),
    code(
        """
        %matplotlib inline

        import html as html_lib
        import json
        import sys
        import time
        import warnings
        from datetime import datetime, timezone
        from pathlib import Path

        import matplotlib.pyplot as plt
        import numpy as np
        import pandas as pd
        import seaborn as sns
        from IPython.display import Markdown, display
        from sklearn.metrics.pairwise import cosine_similarity

        warnings.filterwarnings("ignore", category=FutureWarning)
        warnings.filterwarnings("ignore", category=RuntimeWarning)

        ROOT = Path.cwd()
        if not (ROOT / "datasets").is_dir():
            ROOT = ROOT.parent
        sys.path.insert(0, str(ROOT))

        REPORTS = ROOT / "reports"
        FIGURES = REPORTS / "figures"
        TABLES = REPORTS / "tables"
        for directory in (FIGURES, TABLES):
            directory.mkdir(parents=True, exist_ok=True)

        SEED = 42
        rng = np.random.default_rng(SEED)

        sns.set_theme(style="whitegrid", context="notebook")
        plt.rcParams.update(
            {
                "figure.dpi": 120,
                "savefig.dpi": 140,
                "savefig.bbox": "tight",
                "axes.spines.top": False,
                "axes.spines.right": False,
                "axes.titleweight": "bold",
                "axes.titlesize": 12,
                "font.size": 10,
            }
        )

        COLOURS = {
            "teal": "#0f766e",
            "teal_light": "#5eead4",
            "blue": "#0284c7",
            "amber": "#d97706",
            "rose": "#e11d48",
            "ink": "#0f172a",
            "muted": "#64748b",
        }


        def save_figure(fig: plt.Figure, name: str) -> None:
            path = FIGURES / f"{name}.png"
            fig.savefig(path, dpi=140, bbox_inches="tight", facecolor="white")
            print(f"saved {path.relative_to(ROOT)}")


        def pct(value: float) -> str:
            return f"{value * 100:.1f}%"


        print(f"Python {sys.version.split()[0]} · pandas {pd.__version__} · numpy {np.__version__}")
        print(f"Project root: {ROOT}")
        """
    ),
    md(
        """
        ## 1. Load the data

        `scripts/prepare_data.py` restores `datasets/Books.csv` if a fresh checkout only
        contains the Git LFS pointer. The three CSVs are small enough to hold in memory.

        | Table | Columns |
        | --- | --- |
        | `Books.csv` | ISBN, title, author, year, publisher, three cover URLs |
        | `Ratings.csv` | user id, ISBN, rating (0–10; 0 = implicit) |
        | `Users.csv` | user id, location, age |
        """
    ),
    code(
        """
        books = pd.read_csv(
            ROOT / "datasets" / "Books.csv", dtype={"ISBN": str}, low_memory=False
        )
        ratings = pd.read_csv(ROOT / "datasets" / "Ratings.csv", dtype={"ISBN": str})
        users = pd.read_csv(ROOT / "datasets" / "Users.csv")

        # Titles and names in Book-Crossing contain HTML entities ("Angels &amp; Demons").
        for frame, columns in (
            (books, ["Book-Title", "Book-Author", "Publisher"]),
            (users, ["Location"]),
        ):
            for column in columns:
                frame[column] = (
                    frame[column].astype("string").fillna("").str.strip().map(html_lib.unescape)
                )

        print(f"Books   : {len(books):>9,} rows × {books.shape[1]} columns")
        print(f"Ratings : {len(ratings):>9,} rows × {ratings.shape[1]} columns")
        print(f"Users   : {len(users):>9,} rows × {users.shape[1]} columns")

        display(books.head(3))
        display(ratings.head(3))
        display(users.head(3))
        """
    ),
    md(
        """
        ## 2. Data quality

        Before any modelling it helps to know what is broken. The main issues in
        Book-Crossing are:

        * **Implicit ratings.** About 62% of rows have rating `0`.
        * **Missing ages.** More than a third of users have no age; a handful report
          impossible values (0, 244).
        * **Dirty publication years.** `Year-Of-Publication` is text because some rows
          contain publisher names.
        * **Repeated titles.** The same book can appear under multiple ISBNs/editions.
        * **Ratings without catalog metadata.** Some ISBNs in `Ratings.csv` are not in
          `Books.csv`; those rows are dropped by the inner join.
        """
    ),
    code(
        """
        missing_rows = []
        for name, frame in (("Books", books), ("Ratings", ratings), ("Users", users)):
            for column, count in frame.isna().sum().items():
                if count:
                    missing_rows.append(
                        {
                            "dataset": name,
                            "column": column,
                            "missing": int(count),
                            "percent": round(float(count) / len(frame) * 100, 2),
                        }
                    )
        missing = pd.DataFrame(missing_rows).sort_values(
            ["dataset", "missing"], ascending=[True, False]
        )
        display(missing.reset_index(drop=True))

        checks = pd.DataFrame(
            [
                {
                    "check": "Repeated ISBNs in Books",
                    "count": int(books["ISBN"].duplicated().sum()),
                },
                {
                    "check": "Repeated titles in Books",
                    "count": int(books["Book-Title"].duplicated().sum()),
                },
                {
                    "check": "Ratings for an ISBN missing from Books",
                    "count": int((~ratings["ISBN"].isin(books["ISBN"])).sum()),
                },
                {
                    "check": "Users with no ratings",
                    "count": int((~users["User-ID"].isin(ratings["User-ID"])).sum()),
                },
            ]
        )
        display(checks)
        """
    ),
    md(
        """
        ### Ratings: implicit versus explicit

        The rating distribution is the most important modelling decision in this
        project. A `0` carries *interaction* information (the reader opened the book
        record) but no preference direction. MyRead therefore:

        * counts `0` rows when measuring popularity/activity,
        * ignores `0` rows when computing averages and cosine similarity.
        """
    ),
    code(
        """
        rating_counts = ratings["Book-Rating"].value_counts().sort_index()
        ratings_table = pd.DataFrame(
            {"rating": rating_counts.index, "count": rating_counts.to_numpy()}
        )
        ratings_table["share"] = ratings_table["count"].map(lambda value: f"{value / len(ratings) * 100:.2f}%")
        display(ratings_table)

        implicit = int((ratings["Book-Rating"] == 0).sum())
        explicit = int((ratings["Book-Rating"] > 0).sum())
        print(f"Implicit (0)      : {implicit:,} ({pct(implicit / len(ratings))})")
        print(f"Explicit (1–10)   : {explicit:,} ({pct(explicit / len(ratings))})")

        fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
        axes[0].hist(
            ratings.loc[ratings["Book-Rating"] > 0, "Book-Rating"],
            bins=np.arange(0.5, 11.5, 1),
            color=COLOURS["teal"],
            edgecolor="white",
        )
        axes[0].set(
            title="Explicit ratings lean high",
            xlabel="Rating",
            ylabel="Ratings",
            xticks=range(1, 11),
        )
        axes[1].bar(
            ["Implicit (0)", "Explicit (1–10)"],
            [implicit, explicit],
            color=[COLOURS["amber"], COLOURS["teal"]],
        )
        axes[1].set(title="Two thirds of interactions are implicit", ylabel="Ratings")
        for index, value in enumerate((implicit, explicit)):
            axes[1].text(
                index, value, pct(value / len(ratings)), ha="center", va="bottom", fontsize=9
            )
        save_figure(fig, "01_rating_distribution")
        plt.show()
        """
    ),
    md(
        """
        ### Reader and book activity

        Book-Crossing is extremely long-tailed. Most users rated exactly one book, while
        a tiny group of power users produced a large share of all ratings. This is why
        the collaborative-filtering model keeps users with **more than 200
        interactions** — with fewer signals the cosine vectors are mostly noise.
        """
    ),
    code(
        """
        user_activity = ratings.groupby("User-ID").size()
        book_activity = ratings.groupby("ISBN").size()

        activity_table = pd.DataFrame(
            {
                "ratings per user": user_activity.quantile([0.5, 0.9, 0.99, 0.999]),
                "ratings per book": book_activity.quantile([0.5, 0.9, 0.99, 0.999]),
            }
        )
        display(activity_table.round(1))

        fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
        axes[0].hist(
            user_activity,
            bins=np.logspace(0, np.log10(user_activity.max()), 45),
            color=COLOURS["blue"],
            alpha=0.85,
        )
        axes[0].set(
            title="Reader activity is long-tailed",
            xlabel="Ratings per user (log)",
            ylabel="Users (log)",
            xscale="log",
            yscale="log",
        )

        sorted_users = np.sort(user_activity.to_numpy())[::-1]
        user_share = np.arange(1, len(sorted_users) + 1) / len(sorted_users)
        cumulative = np.cumsum(sorted_users) / sorted_users.sum()
        axes[1].plot(user_share, cumulative, color=COLOURS["teal"], linewidth=2)
        for cut in (0.01, 0.05, 0.10):
            index = min(np.searchsorted(user_share, cut), len(cumulative) - 1)
            axes[1].axvline(cut, color=COLOURS["muted"], linestyle=":", linewidth=1)
            axes[1].annotate(
                f"top {cut:.0%} → {pct(cumulative[index])}",
                (cut, cumulative[index]),
                textcoords="offset points",
                xytext=(6, -14),
                fontsize=8,
                color=COLOURS["muted"],
            )
        axes[1].set(
            title="A few readers produce most ratings",
            xlabel="Share of readers (most active first)",
            ylabel="Cumulative share of ratings",
            xlim=(0, 1),
            ylim=(0, 1.02),
        )
        save_figure(fig, "02_activity_long_tail")
        plt.show()
        """
    ),
    md(
        """
        ### User ages and publication years

        Cleaning rules used everywhere in the project:

        * ages outside `5–100` are treated as missing;
        * years outside `1900–2005` (the dataset was collected in 2004) are treated as
          missing. This removes values such as `0`, `2050` and publisher names.
        """
    ),
    code(
        """
        age = users["Age"]
        valid_age = age[(age >= 5) & (age <= 100)]

        raw_year = books["Year-Of-Publication"]
        year = pd.to_numeric(raw_year, errors="coerce")
        valid_year = year[(year >= 1900) & (year <= 2005)]

        print(f"Age present        : {pct(age.notna().mean())} of users")
        print(f"Age in 5–100       : {pct(len(valid_age) / len(users))} · median {valid_age.median():.0f}")
        print(f"Year parsed        : {pct(year.notna().mean())}")
        print(f"Year in 1900–2005  : {pct(((year >= 1900) & (year <= 2005)).mean())}")
        print("Unparseable years  :", raw_year[year.isna()].value_counts().head(3).to_dict())

        fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
        axes[0].hist(valid_age, bins=range(5, 101, 5), color=COLOURS["teal"], edgecolor="white")
        axes[0].set(title="Reader ages peak in the 20s–30s", xlabel="Age", ylabel="Users")
        axes[1].hist(
            valid_year, bins=range(1900, 2006, 5), color=COLOURS["blue"], edgecolor="white"
        )
        axes[1].set(
            title="Catalog skews to late-20th-century books",
            xlabel="Publication year",
            ylabel="Books",
        )
        save_figure(fig, "03_age_and_publication_year")
        plt.show()
        """
    ),
    md(
        """
        ### Authors and publishers

        Averages need a support threshold: a book with one 10/10 rating is not better
        than a book with 5,000 ratings averaging 8.5. The tables below require at least
        150 explicit ratings for an author and 500 for a publisher.
        """
    ),
    code(
        """
        merged = ratings.merge(
            books[["ISBN", "Book-Title", "Book-Author", "Publisher"]],
            on="ISBN",
            how="inner",
        )
        merged = merged[merged["Book-Title"] != ""]
        explicit_books = merged[merged["Book-Rating"] > 0]
        print(
            f"Merged ratings: {len(merged):,} of {len(ratings):,} "
            f"({pct(len(merged) / len(ratings))})"
        )

        author_stats = (
            explicit_books.groupby("Book-Author")
            .agg(
                explicit_ratings=("Book-Rating", "size"),
                avg_rating=("Book-Rating", "mean"),
                titles=("Book-Title", "nunique"),
            )
            .query("explicit_ratings >= 150")
            .sort_values("explicit_ratings", ascending=False)
            .head(15)
        )
        publisher_stats = (
            explicit_books.groupby("Publisher")
            .agg(
                explicit_ratings=("Book-Rating", "size"),
                avg_rating=("Book-Rating", "mean"),
                titles=("Book-Title", "nunique"),
            )
            .query("explicit_ratings >= 500")
            .sort_values("explicit_ratings", ascending=False)
            .head(12)
        )

        display(author_stats.round(2))
        display(publisher_stats.round(2))
        author_stats.to_csv(TABLES / "top_authors.csv")
        publisher_stats.to_csv(TABLES / "top_publishers.csv")

        fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))
        author_stats.sort_values("explicit_ratings").plot.barh(
            y="explicit_ratings", ax=axes[0], color=COLOURS["teal"], legend=False
        )
        axes[0].set(title="Most-rated authors", xlabel="Explicit ratings", ylabel="")
        publisher_stats.sort_values("explicit_ratings").plot.barh(
            y="explicit_ratings", ax=axes[1], color=COLOURS["blue"], legend=False
        )
        axes[1].set(title="Most-rated publishers", xlabel="Explicit ratings", ylabel="")
        save_figure(fig, "04_authors_and_publishers")
        plt.show()
        """
    ),
    md(
        """
        ### How many books survive a popularity threshold?

        The app's "Popular" shelf keeps books with at least **250 interactions**
        (ratings plus implicit rows). The average shown to users is computed from
        explicit ratings only. The table shows how sensitive that cut-off is.
        """
    ),
    code(
        """
        book_stats = merged.groupby("Book-Title").agg(interactions=("Book-Rating", "size"))
        book_stats["explicit_ratings"] = (
            merged[merged["Book-Rating"] > 0].groupby("Book-Title").size()
        )
        book_stats["avg_rating"] = (
            merged[merged["Book-Rating"] > 0].groupby("Book-Title")["Book-Rating"].mean()
        )
        book_stats = book_stats.fillna({"explicit_ratings": 0})

        thresholds = [50, 100, 150, 200, 250, 300, 500, 1_000]
        threshold_table = pd.DataFrame(
            [
                {
                    "min_interactions": threshold,
                    "books": int((book_stats["interactions"] >= threshold).sum()),
                }
                for threshold in thresholds
            ]
        )
        display(threshold_table)
        threshold_table.to_csv(TABLES / "popularity_thresholds.csv", index=False)

        plot = book_stats[book_stats["explicit_ratings"] >= 5]
        fig, ax = plt.subplots(figsize=(9, 4.6))
        ax.scatter(
            plot["interactions"],
            plot["avg_rating"],
            s=9,
            alpha=0.25,
            color=COLOURS["blue"],
            edgecolors="none",
        )
        ax.axvline(250, color=COLOURS["rose"], linestyle="--", linewidth=1.2)
        ax.annotate(
            "popularity floor (250 interactions)",
            (250, 1.2),
            rotation=90,
            va="bottom",
            ha="right",
            fontsize=8,
            color=COLOURS["rose"],
        )
        ax.set(
            title="Popularity and quality are correlated but far from identical",
            xlabel="Interactions per title (log)",
            ylabel="Average explicit rating",
            xscale="log",
        )
        save_figure(fig, "05_popularity_vs_quality")
        plt.show()
        """
    ),
    md(
        """
        ## 3. Collaborative filtering

        ### Design choices

        * **User filter:** readers with more than 200 interactions. This keeps 811
          users with enough signal to form meaningful vectors.
        * **Book filter:** at least 50 interactions among those active readers. This
          keeps 706 titles.
        * **Matrix values:** explicit ratings only, missing cells filled with `0`.
        * **Similarity:** cosine similarity between book columns. For each book the top
          20 neighbours are precomputed, so the API never needs scikit-learn at runtime.
        * **Serving artifacts:** `models/recommendations.json`, `models/popular.json`,
          `models/catalog.json`, `models/titles.txt.gz`, `models/meta.json`.

        The resulting matrix is tiny (706 × 811) but extremely sparse — typical for
        explicit-feedback recommendation data.
        """
    ),
    code(
        """
        ACTIVE_USER_MIN_INTERACTIONS = 200
        MODELED_BOOK_MIN_INTERACTIONS = 50
        NEIGHBOURS = 20

        activity_per_user = merged.groupby("User-ID").size()
        active_users = activity_per_user[
            activity_per_user > ACTIVE_USER_MIN_INTERACTIONS
        ].index

        active = merged[merged["User-ID"].isin(active_users)]
        activity_per_book = active.groupby("Book-Title").size()
        modeled_titles = activity_per_book[
            activity_per_book >= MODELED_BOOK_MIN_INTERACTIONS
        ].index

        explicit_active = active[active["Book-Rating"] > 0]
        pivot = (
            explicit_active.pivot_table(
                index="Book-Title",
                columns="User-ID",
                values="Book-Rating",
                aggfunc="mean",
            )
            .reindex(index=sorted(modeled_titles), columns=sorted(active_users))
            .fillna(0.0)
        )
        pivot = pivot.loc[pivot.to_numpy().any(axis=1)]

        nonzero = int((pivot.to_numpy() > 0).sum())
        cells = int(pivot.size)
        density = nonzero / cells

        display(
            pd.DataFrame(
                [
                    {"property": "Active readers", "value": f"{pivot.shape[1]:,}"},
                    {"property": "Modelled books", "value": f"{pivot.shape[0]:,}"},
                    {"property": "Matrix cells", "value": f"{cells:,}"},
                    {"property": "Explicit cells", "value": f"{nonzero:,}"},
                    {"property": "Density", "value": pct(density)},
                    {"property": "Sparsity", "value": pct(1 - density)},
                ]
            )
        )
        print(
            "The model is built on a very narrow, very active slice of the catalog. "
            "That is a deliberate trade-off between coverage and signal quality."
        )
        """
    ),
    code(
        """
        book_support = (pivot > 0).sum(axis=1)
        user_support = (pivot > 0).sum(axis=0)
        top_titles = book_support.sort_values(ascending=False).head(30).index
        top_users = user_support.sort_values(ascending=False).head(60).index
        presence = (pivot.loc[top_titles, top_users] > 0).astype(int)

        fig, ax = plt.subplots(figsize=(11, 5.6))
        sns.heatmap(
            presence,
            cmap=sns.color_palette(["#e2e8f0", COLOURS["teal"]], as_cmap=True),
            cbar=False,
            linewidths=0.2,
            linecolor="white",
            xticklabels=False,
            yticklabels=[
                title[:32] + ("…" if len(title) > 32 else "")
                for title in presence.index
            ],
            ax=ax,
        )
        ax.set(
            title="Presence matrix for the 30 most-rated books × 60 most active readers",
            xlabel="Active readers",
            ylabel="",
        )
        ax.tick_params(axis="y", labelsize=7)
        save_figure(fig, "06_presence_heatmap")
        plt.show()
        """
    ),
    code(
        """
        similarity = cosine_similarity(pivot.to_numpy(dtype=float))
        np.fill_diagonal(similarity, 0.0)

        sim_titles = book_support.sort_values(ascending=False).head(14).index
        positions = [pivot.index.get_loc(title) for title in sim_titles]
        labels = [title[:24] + ("…" if len(title) > 24 else "") for title in sim_titles]
        similarity_frame = pd.DataFrame(
            similarity[np.ix_(positions, positions)], index=labels, columns=labels
        )

        fig, ax = plt.subplots(figsize=(9.5, 7.5))
        sns.heatmap(
            similarity_frame,
            cmap="mako",
            square=True,
            linewidths=0.4,
            linecolor="#0f172a",
            cbar_kws={"label": "cosine similarity"},
            ax=ax,
        )
        ax.set_title("Item-item similarity among the most-rated books")
        save_figure(fig, "07_similarity_heatmap")
        plt.show()

        upper = similarity[np.triu_indices_from(similarity, k=1)]
        print(
            f"Similarity pairs: {upper.size:,} · mean {upper.mean():.3f} · "
            f"median {np.median(upper):.3f} · max {upper.max():.3f}"
        )
        """
    ),
    md(
        """
        ## 4. Build the production artifacts

        The notebook deliberately does **not** retype the pipeline. It calls
        `scripts/build_models.build_all()`, the same function used by `make models` and
        by the README instructions. That keeps the notebook results identical to the
        artifacts the API serves.
        """
    ),
    code(
        """
        from scripts.build_models import build_all

        started = time.perf_counter()
        meta = build_all(ROOT)
        elapsed = time.perf_counter() - started
        print(f"Artifact build finished in {elapsed:.1f}s")
        """
    ),
    code(
        """
        artifact_rows = [
            {
                "file": path.name,
                "size_kb": round(path.stat().st_size / 1024, 1),
            }
            for path in sorted((ROOT / "models").iterdir())
            if path.is_file()
        ]
        display(pd.DataFrame(artifact_rows))
        print(json.dumps(meta, indent=2))
        """
    ),
    md(
        """
        ## 5. Inspect the recommendations

        The popularity shelf and the collaborative-filtering neighbours are what the
        React frontend renders. These tables are a quick sanity check that the exported
        JSON is useful, not just well-formed.
        """
    ),
    code(
        """
        popular = pd.DataFrame(json.loads((ROOT / "models" / "popular.json").read_text()))
        popular["avg_rating"] = popular["avg_rating"].round(2)
        display(
            popular[["rank", "title", "author", "avg_rating", "num_ratings", "num_explicit"]]
            .head(10)
            .reset_index(drop=True)
        )
        popular.to_csv(TABLES / "popular_books.csv", index=False)
        """
    ),
    code(
        """
        neighbours = json.loads((ROOT / "models" / "recommendations.json").read_text())
        catalog = json.loads((ROOT / "models" / "catalog.json").read_text())


        def recommendation_table(seed_title: str, limit: int = 6) -> pd.DataFrame:
            rows = []
            for rank, (title, score) in enumerate(neighbours.get(seed_title, [])[:limit], start=1):
                rows.append(
                    {
                        "rank": rank,
                        "title": title,
                        "author": catalog.get(title, {}).get("author"),
                        "similarity": round(float(score), 4),
                    }
                )
            return pd.DataFrame(rows)


        for seed_title in (
            "1984",
            "Harry Potter and the Sorcerer's Stone (Book 1)",
            "The Da Vinci Code",
            "Pride and Prejudice",
        ):
            display(Markdown(f"**Because you liked _{seed_title}_**"))
            display(recommendation_table(seed_title))
        """
    ),
    md(
        """
        ### Fuzzy search

        The API uses `rapidfuzz` over all 242,000 titles, but only after a cheap
        substring pass. This keeps typo-tolerant autocomplete interactive on a laptop
        and in a serverless function.
        """
    ),
    code(
        """
        from backend.recommender import get_model

        api_model = get_model()
        started = time.perf_counter()
        api_model._ensure_titles()
        print(
            f"Loaded {len(api_model.titles):,} titles in {time.perf_counter() - started:.2f}s"
        )

        search_rows = []
        for query in (
            "harri potter",
            "goblet fire",
            "angels n demons",
            "pride and prejudice",
            "some made up title",
        ):
            started = time.perf_counter()
            resolved = api_model.resolve_modeled(query)
            suggestions = api_model.suggest(query, limit=3)
            search_rows.append(
                {
                    "query": query,
                    "resolved": resolved,
                    "in_model": resolved is not None,
                    "top_suggestion": suggestions[0]["title"] if suggestions else None,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            )
        display(pd.DataFrame(search_rows))
        """
    ),
    md(
        """
        ## 6. Offline evaluation

        ### Protocol

        Items already rated by a reader cannot be recommended to that reader, so a
        random split leaks information. This notebook uses **leave-one-out**:

        1. Start from the 706 × 811 modeled matrix.
        2. For every reader with at least 5 explicit ratings and at least one rating
           `≥ 7`, hold out one positive rating at random (seed `42`).
        3. Rebuild cosine similarity using **only the remaining ratings**.
        4. Build a profile from the reader's other positive ratings (`≥ 7`), score
           every book by `profile · similarity`, and hide books the reader already
           rated.
        5. Report where the held-out book ranks.

        Metrics:

        * **Hit rate @K** — share of readers whose held-out book appears in the top K.
        * **Precision @K** — hits / (readers × K).
        * **MRR @10** — mean of `1 / rank` when the held-out book is in the top 10.
        * **Coverage** — share of the 706 modeled books that ever appear in a top-K list.

        The baseline is the most-rated books in the training matrix ("popularity"),
        with the same filters. Popularity is a strong baseline; beating it is the
        minimum bar for collaborative filtering to be worth shipping.
        """
    ),
    code(
        """
        train = pivot.copy()
        test_cases = []

        for user_id in train.columns:
            column = train[user_id]
            rated = column[column > 0]
            if len(rated) < 5:
                continue
            positive = rated[rated >= 7]
            pool = positive if len(positive) else rated
            test_title = rng.choice(pool.index)
            test_cases.append((user_id, test_title, float(rated.loc[test_title])))
            train.loc[test_title, user_id] = 0.0

        train_matrix = train.to_numpy(dtype=float)
        train_similarity = cosine_similarity(train_matrix)
        np.fill_diagonal(train_similarity, 0.0)

        rated_mask = train_matrix > 0
        popularity_counts = rated_mask.sum(axis=1)
        popularity_order = np.argsort(-popularity_counts, kind="stable")

        book_position = {title: index for index, title in enumerate(train.index)}
        user_position = {user_id: index for index, user_id in enumerate(train.columns)}

        print(f"Readers with a usable hold-out: {len(test_cases):,}")
        print(f"Training explicit cells      : {int(rated_mask.sum()):,}")
        seed_counts = [
            int((train_matrix[:, user_position[user_id]] >= 7).sum())
            for user_id, _title, _rating in test_cases
        ]
        print(f"Mean positive seeds per reader: {np.mean(seed_counts):.1f}")
        """
    ),
    code(
        """
        def evaluate_ranking(k: int) -> dict:
            cf_hits = pop_hits = 0
            cf_mrr = pop_mrr = 0.0
            cf_recommended: set[int] = set()
            pop_recommended: set[int] = set()
            cf_ranks: list[int] = []
            pop_ranks: list[int] = []

            for user_id, test_title, _rating in test_cases:
                user_index = user_position[user_id]
                book_index = book_position[test_title]
                already_rated = rated_mask[:, user_index]
                seeds = np.flatnonzero(train_matrix[:, user_index] >= 7)
                if seeds.size == 0:
                    continue

                scores = train_matrix[seeds, user_index] @ train_similarity[seeds, :]
                scores[already_rated] = -np.inf
                order = np.argsort(-scores, kind="stable")

                cf_rank = int(np.flatnonzero(order == book_index)[0]) + 1
                cf_ranks.append(cf_rank)
                cf_hits += int(cf_rank <= k)
                cf_mrr += 1 / cf_rank if cf_rank <= 10 else 0.0
                cf_recommended.update(order[:k].tolist())

                ranked_by_popularity = popularity_order[~already_rated[popularity_order]]
                pop_rank = int(np.flatnonzero(ranked_by_popularity == book_index)[0]) + 1
                pop_ranks.append(pop_rank)
                pop_hits += int(pop_rank <= k)
                pop_mrr += 1 / pop_rank if pop_rank <= 10 else 0.0
                pop_recommended.update(ranked_by_popularity[:k].tolist())

            total = len(cf_ranks)
            books = pivot.shape[0]
            return {
                "k": k,
                "readers": total,
                "cf_hit_rate": cf_hits / total,
                "popularity_hit_rate": pop_hits / total,
                "cf_precision": cf_hits / (total * k),
                "popularity_precision": pop_hits / (total * k),
                "cf_mrr_at_10": cf_mrr / total,
                "popularity_mrr_at_10": pop_mrr / total,
                "cf_coverage": len(cf_recommended) / books,
                "popularity_coverage": len(pop_recommended) / books,
                "cf_ranks": cf_ranks,
                "popularity_ranks": pop_ranks,
            }


        results = [evaluate_ranking(k) for k in (5, 10)]
        metrics = pd.DataFrame(
            [{key: value for key, value in row.items() if not key.endswith("_ranks")} for row in results]
        )
        display(metrics.round(4))
        metrics.to_csv(TABLES / "evaluation_metrics.csv", index=False)
        """
    ),
    code(
        """
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))

        positions = np.arange(len(metrics))
        width = 0.36
        axes[0].bar(
            positions - width / 2,
            metrics["cf_hit_rate"],
            width,
            label="Item-item CF",
            color=COLOURS["teal"],
        )
        axes[0].bar(
            positions + width / 2,
            metrics["popularity_hit_rate"],
            width,
            label="Popularity",
            color=COLOURS["amber"],
        )
        axes[0].set_xticks(positions, [f"@{k}" for k in metrics["k"]])
        axes[0].set(
            title="Hit rate on the held-out book",
            ylabel="Hit rate",
            ylim=(0, max(0.6, metrics[["cf_hit_rate", "popularity_hit_rate"]].to_numpy().max() * 1.25)),
        )
        axes[0].legend(frameon=False)
        for index, row in metrics.iterrows():
            axes[0].text(
                index - width / 2,
                row["cf_hit_rate"],
                f"{row['cf_hit_rate']:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
            axes[0].text(
                index + width / 2,
                row["popularity_hit_rate"],
                f"{row['popularity_hit_rate']:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )

        for ranks, label, colour in (
            (results[-1]["cf_ranks"], "Item-item CF", COLOURS["teal"]),
            (results[-1]["popularity_ranks"], "Popularity", COLOURS["amber"]),
        ):
            capped = np.sort(np.minimum(np.asarray(ranks), 200))
            share = np.arange(1, len(capped) + 1) / len(capped)
            axes[1].step(capped, share, where="post", label=label, color=colour, linewidth=1.8)
        axes[1].set(
            title="Where the held-out book ranks (capped at 200)",
            xlabel="Rank (log)",
            ylabel="Cumulative share of readers",
            xscale="log",
            xlim=(1, 200),
            ylim=(0, 1),
        )
        axes[1].legend(frameon=False, loc="lower right")

        save_figure(fig, "08_offline_evaluation")
        plt.show()

        evaluation = {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seed": SEED,
            "protocol": (
                "Leave-one-out over the 706x811 modeled matrix: one positive explicit "
                "rating per reader is held out, item-item cosine similarity is rebuilt "
                "from the remaining ratings, and the held-out book is ranked against "
                "books the reader has not rated. Baseline: most-rated training books."
            ),
            "readers": results[0]["readers"],
            "modeled_books": int(pivot.shape[0]),
            "modeled_users": int(pivot.shape[1]),
            "metrics": metrics.round(6).to_dict(orient="records"),
            "notes": [
                "Book/user sets are selected using the full dataset (mild selection leakage).",
                "The positive-profile evaluation measures ranking quality, not online engagement.",
                "Coverage is reported over the modeled catalog, not all 271,360 books.",
            ],
        }
        (REPORTS / "evaluation.json").write_text(
            json.dumps(evaluation, indent=2, default=float), encoding="utf-8"
        )
        print(f"saved reports/evaluation.json")
        print(
            f"At K=10, CF covers {pct(results[-1]['cf_coverage'])} of modeled books "
            f"vs {pct(results[-1]['popularity_coverage'])} for popularity."
        )
        """
    ),
    md(
        """
        ### Reading the results

        * Collaborative filtering should beat the popularity baseline on hit rate and
          MRR if the reader profile carries signal. The margin is usually modest
          because Book-Crossing's modeled slice is small (706 books) and the popularity
          baseline is already strong.
        * The rank curve shows the practical difference: popularity can only ever put
          the same small set of books near the top, while CF reaches a much larger part
          of the modeled catalog.
        * A held-out rating is a proxy for "next book". It cannot capture mood,
          seasonality, or the fact that people often read series out of order.
        * If CF did not beat popularity, the right response would be to improve the
          matrix (more users/books, implicit signals, matrix factorisation) before
          changing the UI — not to hide the evaluation.

        ### Limitations and next steps

        1. **Coverage:** 706 modeled books is only 0.26% of the catalog. A matrix
           factorisation model (ALS/BPR) could scale to more books and users.
        2. **Implicit feedback:** 62% of rows are implicit; confidence-weighted ALS
           would use them instead of discarding them.
        3. **Cold start:** new titles fall back to author/popularity recommendations.
           Content-based features (author, publisher, year, title embeddings) could
           close that gap.
        4. **Evaluation:** an online A/B test on click-through and saves is the real
           test; offline metrics are a guardrail, not a goal.
        """
    ),
    md(
        """
        ## 7. Reproduce everything

        ```bash
        make setup        # create .venv and install Python + frontend dependencies
        make data         # restore Git LFS data (datasets/Books.csv)
        make models       # rebuild models/*.json
        make notebook     # re-execute this notebook with saved outputs
        make dev          # FastAPI on :8000 + Vite on :5173
        make test         # pytest + frontend unit tests
        make build        # production frontend build
        make serve        # one-port production server on :8000
        ```

        **Artifacts**

        | Path | Purpose |
        | --- | --- |
        | `models/meta.json` | dataset and model statistics |
        | `models/popular.json` | popularity shelf (186 titles) |
        | `models/catalog.json` | metadata for every title the API can show |
        | `models/recommendations.json` | top-20 neighbours per modeled title |
        | `models/titles.txt.gz` | full title index for fuzzy search |
        | `reports/figures/` | every chart in this notebook |
        | `reports/tables/` | evaluation and EDA tables |
        """
    ),
]


def main() -> Path:
    notebook = new_notebook(
        cells=CELLS,
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "pygments_lexer": "ipython3"},
        },
    )
    notebook.nbformat = 4
    notebook.nbformat_minor = 5
    nbformat.write(notebook, NOTEBOOK)
    print(f"Wrote {NOTEBOOK.relative_to(ROOT)} with {len(CELLS)} cells")
    return NOTEBOOK


if __name__ == "__main__":
    main()
