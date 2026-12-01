import type { Book } from "../types";
import { BookCard } from "./BookCard";

export function SkeletonCard() {
  return (
    <div className="book-card skeleton-card" aria-hidden="true">
      <div className="skeleton skeleton-cover" />
      <div className="book-card-body">
        <div className="skeleton skeleton-line skeleton-line-lg" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-line skeleton-line-sm" />
      </div>
    </div>
  );
}

interface BookGridProps {
  books: Book[] | null;
  loading?: boolean;
  skeletons?: number;
  scores?: Map<string, number>;
  showRank?: boolean;
}

export function BookGrid({
  books,
  loading = false,
  skeletons = 8,
  scores,
  showRank = false,
}: BookGridProps) {
  if (loading && !books) {
    return (
      <div className="book-grid" aria-busy="true" aria-label="Loading books">
        {Array.from({ length: skeletons }, (_, index) => (
          <SkeletonCard key={index} />
        ))}
      </div>
    );
  }

  return (
    <div className="book-grid">
      {(books ?? []).map((book, index) => (
        <BookCard
          key={`${book.title}-${index}`}
          book={book}
          score={scores?.get(book.title) ?? null}
          rank={showRank ? index + 1 : null}
        />
      ))}
    </div>
  );
}
