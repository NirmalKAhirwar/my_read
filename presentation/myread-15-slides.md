---
marp: true
theme: default
paginate: true
size: 16:9
header: 'MyRead — Book Recommendation System'
footer: 'github.com/NirmalKAhirwar/my_read'
---

<!-- _class: lead -->

# MyRead

### Find your next book from readers who share your taste

**FastAPI · React 19 · Item-item collaborative filtering**

<https://my-read-smoky.vercel.app>

<!--
Welcome. This deck explains how MyRead works and how it was built:
the data, the model, the API, the frontend, the evaluation and the deployment.
-->

---

## The problem

- **271,360 books** and **105,283 readers** — too much choice
- Ratings are **sparse** and **noisy**
- A plain “top rated” list hides the long tail
- Users want suggestions that reflect *their* taste, not the crowd’s

## The goals

- Recommend from **readers with similar taste**
- Keep the API **fast and cheap** to run
- Make the pipeline **reproducible** and measurable

<!--
Book discovery is a needle-in-a-haystack problem. The aim was not just a model,
but a small, honest product: fast recommendations, a working UI and a way to
prove the model beats a popularity baseline.
-->

---

## The dataset: Book-Crossing

| Signal | Count |
| --- | ---: |
| Books | 271,360 |
| Ratings | 1,149,780 |
| Readers | 105,283 |
| Unique normalized titles | 242,131 |
| Explicit ratings (score > 0) | 433,671 |
| Implicit rows (score = 0) | 716,109 |
| Explicit ratings after joining the books table | 383,846 |

<!--
Book-Crossing is a real, messy dataset. Three CSVs: books, ratings and users.
The next slide explains the single most important data decision.
-->

---

## The key insight: `0` is not a rating

- In Book-Crossing, `Book-Rating = 0` means **“interacted, did not score”**
- About **62%** of all ratings are implicit
- Treating `0` as one star would drag averages down and distort similarity

**MyRead separates the two signals**

| Use | Implicit zeros | Explicit ratings |
| --- | :---: | :---: |
| Popularity and reader activity | ✅ | ✅ |
| Average rating | ❌ | ✅ |
| Similarity matrix | ❌ | ✅ |

<!--
This is the trap the original project fell into. A zero is not a bad review.
Counting zeros for activity is useful; using them as scores is not.
-->

---

## System architecture

```text
OFFLINE (build time)                     ONLINE (request time)

datasets/*.csv                           React SPA (Vite)
      │                                        │  fetch /api/*
      ▼                                        ▼
prepare_data.py ──► build_models.py ──►  FastAPI (app.py)
      │  pandas + sklearn                   │  loads JSON once
      ▼                                     ▼
models/*.json (~4 MB) ───────────────►  recommendations
```

- **Offline:** clean, merge, train, precompute
- **Online:** read small JSON files — no pandas, numpy or sklearn
- Modules: `backend/{main,recommender,schemas,config}.py`,
  `scripts/{prepare_data,build_models,build_notebook}.py`

<!--
The split is deliberate. Heavy libraries only run at build time.
The deployed API is small, starts fast and fits the free tier.
-->

---

## Step 1 — prepare and clean the data

- `scripts/prepare_data.py`
  - verifies Git LFS and restores `Books.csv`
  - counts rows quickly and fails fast on missing files
- Clean text: trim, HTML-unescape, normalize whitespace
- Normalize cover URLs to HTTPS; parse publication year
- Deduplicate titles, **preferring rows with a cover**
- Inner-join ratings to book metadata
- Output: one catalog record per title

<!--
Garbage in, garbage out. Cleaning is small but important: duplicate titles,
HTML entities, broken years and mixed HTTP links all leak into the UI.
-->

---

## Step 2 — the popularity shelf

- Keep titles with **≥ 250 interactions** and **≥ 5 explicit ratings**
- Rank by **explicit average**, then interaction count
- **186** titles qualify
- The support floor stops a single `10/10` from topping the chart

> “The Two Towers” — 260 interactions, 9.33 average

Used in two places: the home page baseline and the recommendation fallback.

<!--
Popularity is a strong, cheap baseline. The threshold is the whole trick:
without a support floor, one five-star rating would win.
-->

---

## Step 3 — item-item collaborative filtering

1. Keep readers with **> 200 interactions** → **811**
2. Keep books with **≥ 50 interactions** among them → **706**
3. Build the explicit matrix: **706 × 811**
   - 2.5% dense · **14,289** non-zero cells
4. Compute **cosine similarity** between book vectors
5. Store each book’s **top 20** neighbours

- Missing cells → `0`; diagonal → `0`; non-positive neighbours dropped

<!--
This mirrors the original project's filters, but the output is different:
instead of shipping a large similarity matrix, we ship only the top 20
neighbours per book.
-->

---

## Inside the model

```python
X = explicit_pivot.fillna(0).to_numpy()   # 706 books × 811 readers
S = cosine_similarity(X)                  # 706 × 706
np.fill_diagonal(S, 0)
top20 = np.argsort(-S, axis=1)[:, :20]
```

| Choice | Why it works |
| --- | --- |
| Item-item, not user-user | Book–book similarities are stable over time |
| Cosine on explicit ratings | Scale-robust and a strong baseline |
| Precompute top-20 | A request becomes an O(1) JSON lookup |
| ~4 MB of JSON | Fast cold starts, free-tier friendly |

The deployed API never trains at request time.

<!--
Item-item CF is old but effective. The engineering win is precomputation:
the expensive part happens once, and the request path is just a dictionary read.
-->

---

## Step 4 — typo-tolerant search

- Normalize: NFKD → ASCII, casefold, `&` → “and”, strip punctuation
- Build an **inverted word index** over **242,131** titles
  - **78,990** distinct words
- Match strategy:
  1. exact normalized title
  2. whole-word / prefix candidates
  3. fuzzy pool + RapidFuzz `WRatio`
- Stopword-only queries return nothing
- `"harri potter"` → **Harry Potter**
- Common queries: **2–90 ms**; repeated queries are cached

<!--
Search has to forgive typos without returning nonsense. The inverted index
makes the common case cheap, and fuzzy matching only runs on a narrowed pool.
-->

---

## Step 5 — one endpoint, three behaviors

```text
query ──► resolve_modeled ──► top-20 neighbours  (scored)
      └─► resolve_any ─────► same author ──► popular
      └─► suggest ─────────► “did you mean …?”
```

- **In model:** cosine neighbours with scores
- **Known, but unmodeled:** same author, then popularity
- **Unknown:** suggestions + popular, plus a clear message
- The UI receives `in_model`, `message` and `suggestions`

No dead ends: every query returns something useful.

<!--
Most recommenders fail silently for unknown input. Here the fallback is part
of the product: explain what happened and still show relevant books.
-->

---

## The backend: FastAPI

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Service and model status |
| `GET /api/stats` | Dataset and matrix statistics |
| `GET /api/popular` | Paginated popularity shelf |
| `GET /api/suggest` | Fuzzy autocomplete |
| `GET /api/recommend` | Neighbours or labelled fallback |
| `GET /api/books/{isbn}` | Catalog metadata |
| `GET /api/docs` | Interactive OpenAPI playground |

- Pydantic response models; JSON 404 and 422 errors
- Model cached once; the title index warms in a background thread
- Production also serves the built SPA from the same app

<!--
FastAPI gives typed responses and free API docs. The model is loaded lazily and
cached, and the 3.4 MB title index is decompressed off the request path.
-->

---

## The frontend: React 19 + TypeScript

- Vite + React Router; **no UI library**
- Pages: **Home** (popular shelf, stats) and **Recommend** (results)
- Autocomplete: debounced, keyboard-navigable, cancellable
- Cover fallback: **Open Library → Amazon → CSS gradient**
- Responsive, hand-written CSS design system
- Tested with Vitest and Testing Library

<!--
The UI is intentionally small. The interesting work is in the search bar:
debouncing, aborting stale requests and not reopening the dropdown after a
selection. Covers degrade gracefully instead of showing broken images.
-->

---

## Evaluation: does CF actually help?

**Protocol:** leave-one-out over **644** readers — hold out one positive
explicit rating, rebuild similarity, rank it against unseen books.
Baseline: the most-rated training books.

| Metric | Item-item CF | Popularity |
| --- | ---: | ---: |
| Hit rate @5 | **8.5%** | 5.0% |
| Hit rate @10 | **10.7%** | 7.5% |
| MRR @10 | **0.052** | 0.028 |
| Coverage @10 | **71.4%** | 4.1% |

*Caveats:* selection uses the full dataset; offline ranking ≠ engagement;
coverage is measured over the 706 modeled books.

<!--
CF wins on every metric, and coverage is the most dramatic difference:
popularity only ever recommends a small clique of books. Be honest about the
caveats: this is offline ranking, not proof of online engagement.
-->

---

## Shipping it + takeaways

- **Vercel:** one FastAPI function serves the API **and** the SPA
- Bundled: `models/**`, `backend/**`, `frontend/dist/**`
- Excluded: `datasets/`, `reports/`, `tests/`, `scripts/`
- Python 3.12 pinned; a push to `master` deploys automatically
- **28** backend tests, **6** frontend tests, notebook runs clean

**What made it work**

1. Separate implicit and explicit feedback
2. Precompute offline; keep the runtime tiny
3. Always provide a graceful fallback
4. Make the whole pipeline reproducible

<https://my-read-smoky.vercel.app>

<!--
Close with the engineering lessons. The model is simple; the value is in the
data handling, the precomputed artifacts, the fallbacks and the reproducible
pipeline that anyone can rerun with make models.
-->
