import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SearchBar } from "../components/SearchBar";

const suggestion = {
  title: "Harry Potter and the Goblet of Fire (Book 4)",
  author: "J. K. Rowling",
  in_model: true,
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const body = url.includes("/api/suggest")
        ? { query: "harry", suggestions: [suggestion] }
        : {};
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

describe("SearchBar", () => {
  it("does not reopen the suggestion list after a selection", async () => {
    const onSubmit = vi.fn();
    render(<SearchBar onSubmit={onSubmit} />);

    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "harry" } });

    const listbox = await screen.findByRole("listbox", {}, { timeout: 2000 });
    const option = within(listbox).getByRole("button", {
      name: /Harry Potter and the Goblet of Fire/i,
    });
    fireEvent.click(option);

    expect(onSubmit).toHaveBeenCalledWith(suggestion.title);
    expect(input).toHaveValue(suggestion.title);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    // The debounced effect runs again after `value` becomes the selected
    // title; it must stay closed instead of popping the list back open.
    await new Promise((resolve) => setTimeout(resolve, 350));
    await waitFor(() => expect(screen.queryByRole("listbox")).not.toBeInTheDocument());

    fireEvent.change(input, { target: { value: "pride" } });
    expect(await screen.findByRole("listbox", {}, { timeout: 2000 })).toBeInTheDocument();
  });
});
