import type { Book } from "../types";

const compact = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumFractionDigits: 1,
});

const full = new Intl.NumberFormat("en");

export function formatCount(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return compact.format(value);
}

export function formatFullCount(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return full.format(value);
}

export function formatRating(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return value.toFixed(2);
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value == null || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function initials(title: string): string {
  const words = title
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .split(/\s+/)
    .filter(Boolean);
  if (words.length === 0) return "?";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[1][0]}`.toUpperCase();
}

export function hashHue(title: string): number {
  let hash = 0;
  for (const character of title) {
    hash = (hash * 31 + character.codePointAt(0)!) % 360;
  }
  return hash;
}

function https(url: string | null | undefined): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (!trimmed) return null;
  return trimmed.startsWith("http://") ? `https://${trimmed.slice(7)}` : trimmed;
}

export function coverCandidates(
  book: Pick<Book, "title" | "isbn" | "cover_url" | "amazon_cover_url">,
): string[] {
  const urls = [
    https(book.cover_url),
    https(book.amazon_cover_url),
    book.isbn
      ? `https://covers.openlibrary.org/b/isbn/${encodeURIComponent(book.isbn)}-M.jpg?default=false`
      : null,
  ].filter((url): url is string => Boolean(url));
  return [...new Set(urls)];
}
