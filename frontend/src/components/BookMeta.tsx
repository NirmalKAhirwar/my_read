import type { Book } from "../types";
import { formatCount, formatRating } from "../utils/format";

export function StarIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={`star-icon ${className}`.trim()}>
      <path
        d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8L12 3.6Z"
        fill="currentColor"
      />
    </svg>
  );
}

interface BookMetaProps {
  book: Book;
}

export function BookMeta({ book }: BookMetaProps) {
  return (
    <div className="book-meta">
      {book.avg_rating != null ? (
        <span className="rating" title={`Average rating ${formatRating(book.avg_rating)} / 10`}>
          <StarIcon />
          {formatRating(book.avg_rating)}
        </span>
      ) : (
        <span className="muted">No rating yet</span>
      )}
      {book.num_ratings != null ? (
        <span className="muted" title={`${book.num_ratings} ratings`}>
          {formatCount(book.num_ratings)} ratings
        </span>
      ) : null}
    </div>
  );
}
