import { Route, Routes, useLocation } from "react-router-dom";
import { useEffect } from "react";
import { Footer } from "./components/Footer";
import { Navbar } from "./components/Navbar";
import { HomePage } from "./pages/HomePage";
import { RecommendPage } from "./pages/RecommendPage";

function NotFoundPage() {
  return (
    <section className="container page-head">
      <span className="eyebrow">404</span>
      <h1>This page is missing from the shelf.</h1>
      <p className="page-lead">
        The address does not exist, but the catalog does. Head back to the popular books or
        search for a title.
      </p>
      <p>
        <a className="btn btn-primary" href="/">
          Back to MyRead
        </a>
      </p>
    </section>
  );
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "auto" });
  }, [pathname]);
  return null;
}

export function App() {
  return (
    <div className="app-shell">
      <ScrollToTop />
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Navbar />
      <main id="main">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/recommend" element={<RecommendPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
      <Footer />
    </div>
  );
}
