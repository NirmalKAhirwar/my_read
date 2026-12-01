# MyRead

**Find your next book from the readers who share your taste.**

MyRead is a full-stack book recommendation app built on the
[Book-Crossing](http://www2.informatik.uni-freiburg.de/~cziegler/BX/) dataset:
271,360 books, 1,149,780 ratings and 105,283 readers. It pairs a popularity
shelf with item-item collaborative filtering, typo-tolerant search, and a
reproducible offline evaluation.

- **Backend** — FastAPI + Pydantic, compact precomputed model artifacts
- **Frontend** — React 19 + TypeScript + Vite, no UI framework
- **Analysis** — executed Jupyter notebook with EDA, charts and evaluation
- **Deployment** — Vercel (single FastAPI function serving the API and SPA)

**Live:** <https://my-read-smoky.vercel.app>

## One command

After the one-time setup, start both servers with:

```bash
make dev
```

- Frontend: **http://127.0.0.1:5173**
- API docs: **http://127.0.0.1:8000/api/docs**

`Ctrl+C` stops both processes. For a single-port production build instead:

```bash
make serve
```

Then open **http://127.0.0.1:8000**.

## Features

| Feature | What it does |
| --- | --- |
| Popular shelf | Highest-rated titles with at least 250 interactions |
| Smart search | Typo-tolerant autocomplete across 242,131 titles |
| Recommendations | Top-20 cosine neighbours for 706 modeled books |
| Graceful fallback | Author and popularity recommendations for unmodeled titles |
| Cover art | Open Library by ISBN, then Amazon, then a generated gradient |
| API docs | Interactive OpenAPI docs at `/api/docs` |

![Offline evaluation](reports/figures/08_offline_evaluation.png)

On a leave-one-out evaluation over 644 active readers, collaborative filtering
beats the popularity baseline on hit rate at 5 and 10, MRR@10, and catalog
coverage:

| Metric | Item-item CF | Popularity |
| --- | ---: | ---: |
| Hit rate @5 | 8.5% | 5.0% |
| Hit rate @10 | 10.7% | 7.5% |
| MRR @10 | 0.052 | 0.028 |
| Catalog coverage @10 | 71.4% | 4.1% |

## Quick start

**Prerequisites:** Python 3.11+, Node.js 20.19+ (or 22.12+), Git, and
[Git LFS](https://git-lfs.com) (the books CSV is stored in LFS).

```bash
git clone https://github.com/NirmalKAhirwar/my_read
cd my_read
git lfs pull            # fetch the real datasets/Books.csv
make setup              # .venv + Python deps + frontend deps
make data               # verify/restore datasets/ (safe to re-run)
make models             # build models/*.json (~15 s)
make dev                # FastAPI on :8000 + Vite on :5173
```

After the first setup, `make dev` is the only command you need day to day.
Open **http://127.0.0.1:5173** and API docs at **http://127.0.0.1:8000/api/docs**.

Prefer doing it by hand?

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python scripts/prepare_data.py
python scripts/build_models.py
uvicorn app:app --reload --port 8000   # terminal 1
cd frontend && npm install && npm run dev   # terminal 2
```

## Commands

```bash
make setup     # create .venv and install Python + frontend dependencies
make data      # restore Git LFS datasets if needed
make models    # rebuild the JSON model artifacts
make notebook  # regenerate + execute the analysis notebook
make dev       # backend and frontend with hot reload
make build     # type-check and build the production frontend
make serve     # build, then serve the whole app on :8000
make test      # pytest + Vitest
make lint      # Ruff + TypeScript
make clean     # remove caches and frontend/dist
```

## API

All responses are JSON; validation and missing routes also return JSON.

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | Service and model status |
| `GET /api/stats` | Dataset and matrix statistics |
| `GET /api/popular?offset=0&limit=24` | Paginated popularity shelf (max 200) |
| `GET /api/suggest?q=harri+potter&limit=8` | Fuzzy title autocomplete (max 10) |
| `GET /api/recommend?title=1984&limit=6` | Similar books, or a labelled fallback (max 12) |
| `GET /api/books/{isbn}` | Catalog metadata by ISBN |

```bash
curl 'http://127.0.0.1:8000/api/recommend?title=1984&limit=3'
```

```json
{
  "query": "1984",
  "matched_title": "1984",
  "in_model": true,
  "message": null,
  "recommendations": [
    {
      "title": "Brave New World",
      "author": "Aldous Huxley",
      "isbn": "...",
      "cover_url": "https://covers.openlibrary.org/b/isbn/...-M.jpg?default=false",
      "score": 0.3011
    }
  ],
  "suggestions": []
}
```

## How it works

### Ratings: implicit vs explicit

`Book-Rating = 0` is **implicit feedback**, not a one-star review. About 62% of
Book-Crossing is implicit. MyRead counts those rows for popularity and reader
activity, but excludes them from averages and from the similarity matrix.

### Popularity shelf

Titles need at least **250 interactions** and at least 5 explicit ratings.
Average ratings use explicit scores only; the support floor prevents a single
10/10 from topping the chart. 186 titles qualify.

### Collaborative filtering

1. Keep readers with **more than 200 interactions** → 811 readers.
2. Keep books with **at least 50 interactions** among those readers → 706 books.
3. Build a 706 × 811 explicit-rating matrix (2.5% dense).
4. Compute cosine similarity between book vectors and store each book's top 20
   neighbours.

At request time the API only reads small JSON files — no pandas, numpy or
scikit-learn in production.

### Inference

| Artifact | Size | Purpose |
| --- | ---: | --- |
| `models/meta.json` | <1 KB | Dataset and model statistics |
| `models/popular.json` | 60 KB | Popularity shelf |
| `models/catalog.json` | 168 KB | Author / ISBN / cover metadata |
| `models/recommendations.json` | 492 KB | Precomputed neighbours |
| `models/titles.txt.gz` | 3.4 MB | Full title index for search |

Total: about **4 MB**, replacing the original ~80 MB of pandas pickles.

### Evaluation protocol

One positive explicit rating is held out per active reader; similarity is
rebuilt from the remaining ratings; the held-out book is ranked against unseen
books. The baseline is the most-rated training books. This avoids the
information leak of a random rating split.

The full notebook covers data quality, reader activity, authors/publishers,
sparsity, similarity heatmaps, threshold analysis, fuzzy search, qualitative
recommendations and the evaluation above. Every figure is saved under
`reports/figures/` and every table under `reports/tables/`.

## Project layout

```text
.
├── app.py                      # Vercel / uvicorn entrypoint
├── backend/
│   ├── config.py               # paths, CORS, limits
│   ├── main.py                 # FastAPI routes + SPA serving
│   ├── recommender.py          # search, resolution, recommendations
│   └── schemas.py              # Pydantic response models
├── frontend/
│   ├── src/
│   │   ├── api/client.ts       # typed fetch wrapper
│   │   ├── components/         # nav, cards, search, states
│   │   ├── pages/              # Home + Recommend
│   │   └── styles/global.css   # design system
│   └── vite.config.ts          # /api proxy to :8000
├── datasets/                   # Book-Crossing CSVs (Books.csv via LFS)
├── models/                     # generated runtime artifacts
├── scripts/
│   ├── prepare_data.py         # restore LFS data safely
│   ├── build_models.py         # canonical model pipeline
│   ├── build_notebook.py       # notebook source generator
│   └── dev.sh                  # backend + frontend dev runner
├── reports/                    # notebook figures, tables, evaluation
├── presentation/               # 15-slide deck (Markdown + PPTX)
├── tests/                      # API + recommender tests
└── books_recommender_system_using_Collaborative_filtering.ipynb
```

## Presentation

A 15-slide walkthrough of the approach lives in `presentation/`:

- `myread-15-slides.md` — editable [Marp](https://marp.app) deck
- `myread-15-slides.pptx` — the same deck exported to PowerPoint

```bash
npx @marp-team/marp-cli@latest presentation/myread-15-slides.md \
  --pptx -o presentation/myread-15-slides.pptx
```

## Deployment

The repository is configured for Vercel's first-class FastAPI support:

- Vercel detects the `app` instance in `app.py`.
- `buildCommand` installs and builds the frontend into `frontend/dist`.
- `app.frontend("/", directory="frontend/dist", fallback="index.html")` serves
  the SPA, with API routes taking priority.
- `models/**`, `backend/**` and the built `frontend/dist/**` are included in
  the function bundle; `datasets/`, `reports/`, `scripts/` and `tests/` are
  excluded to keep the deployment small.
- The project is connected to `NirmalKAhirwar/my_read`, so pushes to `master`
  deploy automatically.

Production: <https://my-read-smoky.vercel.app>

```bash
npm i -g vercel
vercel            # preview
vercel --prod     # production
```

Commit `models/` before deploying (it is not generated on Vercel). To use a
separate frontend host instead, set `VITE_API_BASE` for the frontend and
`MYREAD_CORS_ORIGINS` for the API.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `MYREAD_MODELS_DIR` | `models/` | Location of the precomputed artifacts |
| `MYREAD_FRONTEND_DIST` | `frontend/dist` | Built SPA served by FastAPI |
| `MYREAD_CORS_ORIGINS` | localhost origins | Comma-separated allowed origins |
| `VITE_API_BASE` | same origin | API base URL for split hosting |

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `invalid load key, 'v'` | `datasets/Books.csv` is a Git LFS pointer. Run `git lfs install && git lfs pull`, or `make data`. |
| `/api/health` returns 503 | Model artifacts are missing. Run `make models`. |
| Search returns nothing | Rebuild `models/titles.txt.gz` with `make models`. |
| Blank covers | Open Library has no cover for that ISBN; the gradient fallback is expected. |
| `npm run dev` fails on old Node | Use Node 20 or newer (`node -v`). |
| `address already in use` | Stop the process on ports 8000/5173, or run `make dev` again after closing the old server. |
| Frontend shows “service is unreachable” | The API is not running. Start both with `make dev`, or check `http://127.0.0.1:8000/api/health`. |
| CORS errors with split hosting | Set `MYREAD_CORS_ORIGINS` on the API to the frontend origin. |

## Credits

- Dataset: Cai-Nicolas Ziegler, *Book-Crossing Dataset*, University of Freiburg.
- Covers: [Open Library](https://openlibrary.org).
- Built with FastAPI, React, Vite, scikit-learn and seaborn.
