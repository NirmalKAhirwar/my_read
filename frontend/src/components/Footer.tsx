export function Footer() {
  return (
    <footer className="footer">
      <div className="container footer-inner">
        <p>
          Built with FastAPI, React and item-item collaborative filtering on the{" "}
          <a href="http://www2.informatik.uni-freiburg.de/~cziegler/BX/" target="_blank" rel="noreferrer">
            Book-Crossing
          </a>{" "}
          dataset.
        </p>
        <p className="muted">
          Covers by{" "}
          <a href="https://openlibrary.org" target="_blank" rel="noreferrer">
            Open Library
          </a>
          . Ratings are 1–10; 0 means “unrated”.
        </p>
      </div>
    </footer>
  );
}
