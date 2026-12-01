# MyRead presentation

A 15-slide deck explaining how MyRead is built: the data, the model, the API,
the frontend, the evaluation and the deployment.

| File | What it is |
| --- | --- |
| `myread-15-slides.md` | Source deck (Markdown + [Marp](https://marp.app) front matter) |
| `myread-15-slides.pptx` | Exported PowerPoint (15 slides) |

Each slide has a `<!-- ... -->` comment with speaking notes. Those comments
appear in the Markdown source but are not rendered on the slide.

## Slide outline

1. **MyRead** — title, tagline, live URL
2. **The problem / The goals** — too much choice, sparse noisy ratings, aims
3. **The dataset** — Book-Crossing counts (books, ratings, readers)
4. **The key insight** — `Book-Rating = 0` is implicit, not a bad score
5. **System architecture** — offline build vs. online request path
6. **Step 1 — prepare and clean the data**
7. **Step 2 — the popularity shelf** (≥ 250 interactions, 186 titles)
8. **Step 3 — item-item collaborative filtering** (811 readers × 706 books)
9. **Inside the model** — cosine similarity, top-20 neighbours, 4 MB JSON
10. **Step 4 — typo-tolerant search** (inverted index + RapidFuzz)
11. **Step 5 — one endpoint, three behaviors** (modeled / known / unknown)
12. **The backend: FastAPI** — endpoints, typed models, SPA serving
13. **The frontend: React 19 + TypeScript** — pages, search, cover fallback
14. **Evaluation** — leave-one-out CF vs. popularity
15. **Shipping it + takeaways** — Vercel bundle, tests, lessons

## Render / export

Preview in a browser:

```bash
npx @marp-team/marp-cli@latest --preview presentation/myread-15-slides.md
```

Export to PowerPoint:

```bash
npx @marp-team/marp-cli@latest presentation/myread-15-slides.md \
  --pptx -o presentation/myread-15-slides.pptx
```

Export to PDF:

```bash
npx @marp-team/marp-cli@latest presentation/myread-15-slides.md \
  --pdf -o presentation/myread-15-slides.pdf
```

Export to a standalone HTML slideshow:

```bash
npx @marp-team/marp-cli@latest presentation/myread-15-slides.md \
  --html -o presentation/myread-15-slides.html
```

## Editing tips

- Slides are separated by a line containing only `---`.
- Keep the front matter (`marp: true`, `paginate: true`, `size: 16:9`).
- `num_ratings`, thresholds and metrics are pulled from `models/meta.json`,
  `reports/evaluation.json` and the README — update them together if the
  pipeline changes.
- Re-export the `.pptx` after editing the Markdown; the two files are not
  linked automatically.
