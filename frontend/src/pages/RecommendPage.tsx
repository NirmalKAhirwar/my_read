import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { BookCard } from "../components/BookCard";
import { BookGrid } from "../components/BookGrid";
import { ErrorState } from "../components/States";
import { SearchBar } from "../components/SearchBar";
import { useApi } from "../hooks/useApi";

export function RecommendPage() {
  const [params, setParams] = useSearchParams();
  const title = params.get("title") ?? "";
  const [limit, setLimit] = useState(8);
  const resultsRef = useRef<HTMLDivElement>(null);

  const result = useApi(title ? `recommend:${title}:${limit}` : "recommend:none", (signal) =>
    title
      ? api.recommend(title, limit, signal)
      : Promise.resolve(null),
  );

  useEffect(() => {
    if (title && result.data) {
      resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [title, result.data]);

  const scores = useMemo(() => {
    const map = new Map<string, number>();
    for (const item of result.data?.recommendations ?? []) {
      if (item.score != null) map.set(item.title, item.score);
    }
    return map;
  }, [result.data]);

  function search(query: string) {
    setParams({ title: query });
  }

  const seed = result.data;
  const recs = seed?.recommendations ?? null;

  return (
    <>
      <section className="container page-head">
        <span className="eyebrow">
          <span className="eyebrow-dot" /> Recommendations
        </span>
        <h1>What should I read next?</h1>
        <p className="page-lead">
          Pick a book you enjoyed. MyRead finds readers with similar taste and surfaces what
          they rated highly.
        </p>
        <SearchBar
          key={title}
          initialValue={title}
          onSubmit={search}
          autoFocus={!title}
          placeholder="Try “The Hobbit” or “Gone Girl”…"
        />
      </section>

      <section className="container section" ref={resultsRef} aria-live="polite">
        {!title ? (
          <div className="state-card">
            <span className="state-icon" aria-hidden="true">
              🔎
            </span>
            <h2>Start with a title</h2>
            <p>
              Search for any of the 242,000 books in the Book-Crossing catalog. Titles with
              enough ratings get collaborative-filtering recommendations; everything else falls
              back to great books by the same author or the popularity chart.
            </p>
            <div className="chip-row">
              {["1984", "The Da Vinci Code", "Pride and Prejudice", "Harry Potter"].map(
                (suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    className="chip"
                    onClick={() => search(suggestion)}
                  >
                    {suggestion}
                  </button>
                ),
              )}
            </div>
          </div>
        ) : result.loading ? (
          <>
            <div className="section-heading">
              <div>
                <h2>Finding books like “{title}”</h2>
                <p>Searching the catalog and scoring similar readers…</p>
              </div>
            </div>
            <BookGrid books={null} loading skeletons={8} />
          </>
        ) : result.error ? (
          <ErrorState message={result.error} onRetry={result.reload} />
        ) : seed ? (
          <>
            <div className="section-heading">
              <div>
                <h2>
                  {seed.in_model ? "Readers also enjoyed" : "You might also like"}
                </h2>
                <p>
                  {seed.matched_title ? (
                    <>
                      Based on <strong>{seed.matched_title}</strong>
                      {seed.in_model
                        ? " · item-item collaborative filtering"
                        : " · popularity and author fallback"}
                    </>
                  ) : (
                    <>We could not match that title exactly.</>
                  )}
                </p>
              </div>
              {seed.in_model ? (
                <label className="limit-control">
                  <span>Show</span>
                  <select
                    value={limit}
                    onChange={(event) => setLimit(Number(event.target.value))}
                  >
                    {[4, 8, 12].map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null}
            </div>

            {seed.message ? <p className="notice">{seed.message}</p> : null}

            {recs && recs.length > 0 ? (
              <div className="book-grid">
                {recs.map((book) => (
                  <BookCard key={book.title} book={book} score={book.score} />
                ))}
              </div>
            ) : (
              <div className="state-card">
                <h2>No recommendations found</h2>
                <p>Try another title from the catalog.</p>
              </div>
            )}

            {seed.suggestions.length > 0 ? (
              <div className="suggestions-block">
                <h3>Titles with recommendations</h3>
                <div className="chip-row">
                  {seed.suggestions.map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      className="chip"
                      onClick={() => search(suggestion)}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            {seed.matched_title ? (
              <p className="muted attribution">
                Seed title: <Link to={`/recommend?title=${encodeURIComponent(seed.matched_title)}`}>{seed.matched_title}</Link>
                {scores.size > 0 ? " · match % = cosine similarity between reader rating vectors" : null}
              </p>
            ) : null}
          </>
        ) : null}
      </section>
    </>
  );
}
