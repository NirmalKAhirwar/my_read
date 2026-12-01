import { Link } from "react-router-dom";
import type { Book } from "../types";
import { BookMeta } from "./BookMeta";
import { CoverImage } from "./CoverImage";

interface BookCardProps {
  book: Book;
  score?: number | null;
  rank?: number | null;
}

export function BookCard({ book, score = null, rank = null }: BookCardProps) {
  const href = `/recommend?title=${encodeURIComponent(book.title)}`;
  const similarity =
    score != null ? `${Math.round(Math.min(Math.max(score, 0), 1) * 100)}% match` : null;

  return (
    <article className="book-card">
      <Link to={href} className="book-card-cover" aria-label={`Find books similar to ${book.title}`}>
        <CoverImage book={book} />
        {similarity ? <span className="badge badge-match">{similarity}</span> : null}
        {rank != null && rank <= 3 ? (
          <span className="badge badge-rank">#{rank}</span>
        ) : null}
        <span className="cover-overlay">Find similar</span>
      </Link>
      <div className="book-card-body">
        <h3 className="book-title">
          <Link to={href}>{book.title}</Link>
        </h3>
        <p className="book-author">{book.author ?? "Unknown author"}</p>
        <BookMeta book={book} />
      </div>
    </article>
  );
}
