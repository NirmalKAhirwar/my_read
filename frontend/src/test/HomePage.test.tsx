import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HomePage } from "../pages/HomePage";

const stats = {
  books: 271_360,
  titles: 242_131,
  ratings: 1_149_780,
  explicit_ratings: 383_846,
  users: 105_283,
  popular_books: 186,
  modeled_books: 706,
  modeled_users: 811,
  matrix_density: 0.024956,
  generated_at: "2026-01-01T00:00:00+00:00",
};

const popular = {
  total: 1,
  offset: 0,
  limit: 200,
  items: [
    {
      title: "The Hobbit",
      author: "J. R. R. Tolkien",
      isbn: "0618346260",
      cover_url: null,
      amazon_cover_url: null,
      num_ratings: 460,
      avg_rating: 9.1,
    },
  ],
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const body = url.includes("/api/stats") ? stats : popular;
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("HomePage", () => {
  it("renders dataset statistics and the popular shelf", async () => {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    );

    await waitFor(() =>
      expect(screen.getAllByText("The Hobbit").length).toBeGreaterThan(0),
    );

    expect(screen.getByText("1.1M")).toBeInTheDocument();
    expect(screen.getByText("J. R. R. Tolkien")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /popular right now/i })).toBeInTheDocument();
  });
});
