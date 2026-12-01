import type {
  Health,
  PopularResponse,
  RecommendResponse,
  Stats,
  SuggestResponse,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function getJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      signal,
      headers: { Accept: "application/json" },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError("The recommendation service is unreachable.", 0);
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}.`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail) && body.detail.length > 0) {
        const first = body.detail[0] as { msg?: unknown };
        if (typeof first?.msg === "string") detail = first.msg;
      }
    } catch {
      // Keep the generic message when the body is not JSON.
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  health: (signal?: AbortSignal) => getJSON<Health>("/api/health", signal),

  stats: (signal?: AbortSignal) => getJSON<Stats>("/api/stats", signal),

  popular: (offset = 0, limit = 24, signal?: AbortSignal) =>
    getJSON<PopularResponse>(`/api/popular?offset=${offset}&limit=${limit}`, signal),

  suggest: (query: string, limit = 8, signal?: AbortSignal) =>
    getJSON<SuggestResponse>(
      `/api/suggest?q=${encodeURIComponent(query)}&limit=${limit}`,
      signal,
    ),

  recommend: (title: string, limit = 6, signal?: AbortSignal) =>
    getJSON<RecommendResponse>(
      `/api/recommend?title=${encodeURIComponent(title)}&limit=${limit}`,
      signal,
    ),
};
