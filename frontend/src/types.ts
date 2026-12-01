export interface Book {
  title: string;
  author: string | null;
  isbn: string | null;
  cover_url: string | null;
  amazon_cover_url: string | null;
  num_ratings: number | null;
  avg_rating: number | null;
}

export interface Recommendation extends Book {
  score: number | null;
}

export interface PopularResponse {
  total: number;
  offset: number;
  limit: number;
  items: Book[];
}

export interface Suggestion {
  title: string;
  author: string | null;
  in_model: boolean;
}

export interface SuggestResponse {
  query: string;
  suggestions: Suggestion[];
}

export interface RecommendResponse {
  query: string;
  matched_title: string | null;
  in_model: boolean;
  message: string | null;
  recommendations: Recommendation[];
  suggestions: string[];
}

export interface Stats {
  books: number;
  titles: number;
  ratings: number;
  explicit_ratings: number;
  users: number;
  popular_books: number;
  modeled_books: number;
  modeled_users: number;
  matrix_density: number;
  generated_at: string | null;
}

export interface Health {
  status: string;
  version: string;
  model_version: number | null;
  modeled_books: number | null;
}
