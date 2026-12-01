import { useEffect, useState, type CSSProperties } from "react";
import type { Book } from "../types";
import { coverCandidates, hashHue, initials } from "../utils/format";

interface CoverImageProps {
  book: Pick<Book, "title" | "isbn" | "cover_url" | "amazon_cover_url">;
  className?: string;
}

export function CoverImage({ book, className = "" }: CoverImageProps) {
  const candidates = coverCandidates(book);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setAttempt(0);
  }, [book.title, book.isbn, book.cover_url, book.amazon_cover_url]);

  const src = candidates[attempt];
  const style = { "--cover-hue": hashHue(book.title) } as CSSProperties;

  return (
    <div className={`cover ${className}`.trim()} style={style}>
      <div className="cover-fallback" aria-hidden="true">
        <span>{initials(book.title)}</span>
      </div>
      {src ? (
        <img
          src={src}
          alt={`Cover of ${book.title}`}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={() => setAttempt((value) => value + 1)}
        />
      ) : null}
    </div>
  );
}
