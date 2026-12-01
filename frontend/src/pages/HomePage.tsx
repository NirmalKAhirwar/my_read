import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { BookGrid } from "../components/BookGrid";
import { ErrorState } from "../components/States";
import { SearchBar } from "../components/SearchBar";
import { useApi } from "../hooks/useApi";
import { formatCount, formatFullCount, formatPercent } from "../utils/format";

const PAGE_SIZE = 24;
const SUGGESTED_TITLES = ["1984", "Harry Potter", "The Da Vinci Code", "Pride and Prejudice"];

export function HomePage() {
  const navigate = useNavigate();
  const [visible, setVisible] = useState(PAGE_SIZE);
  const stats = useApi("stats", (signal) => api.stats(signal));
  const popular = useApi("popular", (signal) => api.popular(0, 200, signal));

  const books = popular.data?.items ?? null;
  const shownBooks = books ? books.slice(0, visible) : null;
  const total = popular.data?.total ?? 0;

  function search(query: string) {
    navigate(`/recommend?title=${encodeURIComponent(query)}`);
  }

  return (
    <>
      <section className="hero">
        <div className="container hero-inner">
          <div className="hero-copy">
            <span className="eyebrow">
              <span className="eyebrow-dot" /> Book-Crossing · collaborative filtering
            </span>
            <h1>
              Find the book you <span className="gradient-text">didn’t know</span> you needed.
            </h1>
            <p className="hero-lead">
              Search a title you loved and MyRead will surface the books that readers with
              similar taste could not put down.
            </p>

            <SearchBar onSubmit={search} autoFocus placeholder="Try “1984” or “Harry Potter”…" />

            <div className="hero-hints">
              <span>Try</span>
              {SUGGESTED_TITLES.map((title) => (
                <button key={title} type="button" className="chip" onClick={() => search(title)}>
                  {title}
                </button>
              ))}
            </div>

            <dl className="hero-stats">
              <div>
                <dt>Books</dt>
                <dd>{stats.data ? formatCount(stats.data.books) : "—"}</dd>
              </div>
              <div>
                <dt>Ratings</dt>
                <dd>{stats.data ? formatCount(stats.data.ratings) : "—"}</dd>
              </div>
              <div>
                <dt>Readers</dt>
                <dd>{stats.data ? formatCount(stats.data.users) : "—"}</dd>
              </div>
              <div>
                <dt>Modelled</dt>
                <dd>{stats.data ? formatFullCount(stats.data.modeled_books) : "—"}</dd>
              </div>
            </dl>
          </div>

          <div className="hero-art" aria-hidden="true">
            <div className="book-stack">
              <span className="spine spine-1" />
              <span className="spine spine-2" />
              <span className="spine spine-3" />
              <span className="spine spine-4" />
            </div>
            <div className="floating-card">
              <span className="floating-label">Model coverage</span>
              <strong>{stats.data ? formatCount(stats.data.explicit_ratings) : "—"}</strong>
              <span>explicit ratings</span>
            </div>
            <div className="floating-card floating-card-alt">
              <span className="floating-label">Matrix density</span>
              <strong>{stats.data ? formatPercent(stats.data.matrix_density, 2) : "—"}</strong>
              <span>{stats.data ? `${stats.data.modeled_users} active readers` : "loading…"}</span>
            </div>
          </div>
        </div>
      </section>

      <section className="container section" aria-labelledby="popular-heading">
        <div className="section-heading">
          <div>
            <h2 id="popular-heading">Popular right now</h2>
            <p>Highest rated books with at least 250 reader interactions.</p>
          </div>
          <Link className="text-link" to="/recommend">
            Get personal recommendations →
          </Link>
        </div>

        {popular.error ? (
          <ErrorState message={popular.error} onRetry={popular.reload} />
        ) : (
          <BookGrid books={shownBooks} loading={popular.loading} skeletons={8} showRank />
        )}

        {books && visible < Math.min(total, books.length) ? (
          <div className="load-more">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setVisible((value) => value + PAGE_SIZE)}
            >
              Show more books
            </button>
            <span className="muted">
              Showing {Math.min(visible, books.length)} of {total}
            </span>
          </div>
        ) : null}
      </section>

      <section className="container section" aria-labelledby="how-heading">
        <div className="section-heading">
          <div>
            <h2 id="how-heading">How it works</h2>
            <p>Three ideas working together to make every recommendation useful.</p>
          </div>
        </div>
        <div className="feature-grid">
          <article className="feature-card">
            <span className="feature-num">01</span>
            <h3>Popularity baseline</h3>
            <p>
              Books are ranked by average explicit rating, with a 250-interaction floor so a
              handful of 10s cannot dominate the list.
            </p>
          </article>
          <article className="feature-card">
            <span className="feature-num">02</span>
            <h3>Item-item similarity</h3>
            <p>
              Cosine similarity between 706 books rated by 811 of the most active readers.
              Books liked by the same people end up close together.
            </p>
          </article>
          <article className="feature-card">
            <span className="feature-num">03</span>
            <h3>Forgiving search</h3>
            <p>
              Typo-tolerant fuzzy matching runs across all 242,000 titles, so partial titles
              and misspellings still land somewhere useful.
            </p>
          </article>
        </div>
      </section>
    </>
  );
}
