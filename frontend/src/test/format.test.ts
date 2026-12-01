import { describe, expect, it } from "vitest";
import {
  coverCandidates,
  formatCount,
  formatPercent,
  formatRating,
  hashHue,
  initials,
} from "../utils/format";

describe("format helpers", () => {
  it("formats counts and ratings", () => {
    expect(formatCount(1_149_780)).toBe("1.1M");
    expect(formatRating(8.1234)).toBe("8.12");
    expect(formatRating(null)).toBe("—");
    expect(formatPercent(0.024956, 2)).toBe("2.50%");
  });

  it("derives initials from titles", () => {
    expect(initials("Harry Potter and the Goblet of Fire")).toBe("HP");
    expect(initials("1984")).toBe("19");
    expect(initials("!!!")).toBe("?");
  });

  it("builds stable fallback cover candidates", () => {
    const urls = coverCandidates({
      title: "1984",
      isbn: "0451524934",
      cover_url: "http://covers.example/1984.jpg",
      amazon_cover_url: null,
    });
    expect(urls[0]).toBe("https://covers.example/1984.jpg");
    expect(urls.some((url) => url.includes("0451524934"))).toBe(true);
  });

  it("hashes titles into the hue range", () => {
    const hue = hashHue("The Hobbit");
    expect(hue).toBeGreaterThanOrEqual(0);
    expect(hue).toBeLessThan(360);
    expect(hashHue("The Hobbit")).toBe(hue);
  });
});
