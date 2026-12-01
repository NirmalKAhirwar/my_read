import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { api } from "../api/client";
import { useDebouncedValue } from "../hooks/useDebouncedValue";
import type { Suggestion } from "../types";

interface SearchBarProps {
  initialValue?: string;
  onSubmit: (query: string) => void;
  autoFocus?: boolean;
  placeholder?: string;
  compact?: boolean;
}

export function SearchBar({
  initialValue = "",
  onSubmit,
  autoFocus = false,
  placeholder = "Search by book title…",
  compact = false,
}: SearchBarProps) {
  const [value, setValue] = useState(initialValue);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [loading, setLoading] = useState(false);
  const debounced = useDebouncedValue(value.trim(), 220);
  const listId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const suppressSuggestions = useRef(false);

  useEffect(() => {
    setValue(initialValue);
    suppressSuggestions.current = false;
  }, [initialValue]);

  useEffect(() => {
    if (suppressSuggestions.current) {
      setLoading(false);
      return;
    }
    if (debounced.length < 2) {
      setSuggestions([]);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    api
      .suggest(debounced, 6, controller.signal)
      .then((response) => {
        setSuggestions(response.suggestions);
        setActive(-1);
        if (
          !suppressSuggestions.current &&
          document.activeElement === inputRef.current
        ) {
          setOpen(true);
        }
      })
      .catch((error: unknown) => {
        if (error instanceof Error && error.name === "AbortError") return;
        setSuggestions([]);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [debounced]);

  const showList = open && suggestions.length > 0;

  function choose(title: string) {
    suppressSuggestions.current = true;
    setValue(title);
    setSuggestions([]);
    setOpen(false);
    setActive(-1);
    inputRef.current?.blur();
    onSubmit(title);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = value.trim();
    if (!query) return;
    suppressSuggestions.current = true;
    setOpen(false);
    onSubmit(query);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!showList) {
        setOpen(true);
        return;
      }
      setActive((index) => (index + 1) % suggestions.length);
    } else if (event.key === "ArrowUp") {
      if (!showList) return;
      event.preventDefault();
      setActive((index) => (index - 1 + suggestions.length) % suggestions.length);
    } else if (event.key === "Enter") {
      if (showList && active >= 0) {
        event.preventDefault();
        choose(suggestions[active].title);
      }
    } else if (event.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  }

  return (
    <form
      className={`search ${compact ? "search-compact" : ""}`.trim()}
      role="search"
      onSubmit={handleSubmit}
    >
      <label className="sr-only" htmlFor={`${listId}-input`}>
        Search for a book title
      </label>
      <div className="search-field">
        <svg viewBox="0 0 24 24" className="search-icon" aria-hidden="true">
          <path
            d="M10.8 4a6.8 6.8 0 1 0 4.2 12.1l4.4 4.4 1.4-1.4-4.4-4.4A6.8 6.8 0 0 0 10.8 4Zm0 2a4.8 4.8 0 1 1 0 9.6 4.8 4.8 0 0 1 0-9.6Z"
            fill="currentColor"
          />
        </svg>
        <input
          ref={inputRef}
          id={`${listId}-input`}
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showList}
          aria-controls={showList ? listId : undefined}
          aria-activedescendant={
            showList && active >= 0 ? `${listId}-option-${active}` : undefined
          }
          autoComplete="off"
          autoFocus={autoFocus}
          placeholder={placeholder}
          value={value}
          onChange={(event) => {
            suppressSuggestions.current = false;
            setValue(event.target.value);
            setOpen(true);
          }}
          onFocus={() => {
            suppressSuggestions.current = false;
            setOpen(true);
          }}
          onBlur={() => {
            window.setTimeout(() => setOpen(false), 140);
          }}
          onKeyDown={handleKeyDown}
        />
        {loading ? <span className="search-spinner" aria-hidden="true" /> : null}
        <button type="submit" className="btn btn-primary search-submit">
          Find books
        </button>
      </div>

      {showList ? (
        <ul className="suggestions" id={listId} role="listbox" aria-label="Search suggestions">
          {suggestions.map((suggestion, index) => (
            <li
              key={suggestion.title}
              id={`${listId}-option-${index}`}
              role="option"
              aria-selected={index === active}
            >
              <button
                type="button"
                className="suggestion"
                onMouseDown={(event) => event.preventDefault()}
                onMouseEnter={() => setActive(index)}
                onClick={() => choose(suggestion.title)}
              >
                <span className="suggestion-title">{suggestion.title}</span>
                <span className="suggestion-meta">
                  {suggestion.author ?? "Unknown author"}
                  {suggestion.in_model ? <em> · recommendations ready</em> : null}
                </span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </form>
  );
}
