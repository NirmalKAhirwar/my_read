import { NavLink } from "react-router-dom";

export function Navbar() {
  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <NavLink to="/" className="brand" aria-label="MyRead home">
          <svg viewBox="0 0 64 64" aria-hidden="true" className="brand-mark">
            <path d="M15 17c6-3 12-3 17 0v32c-5-3-11-3-17 0V17Z" fill="currentColor" opacity=".9" />
            <path d="M49 17c-6-3-12-3-17 0v32c5-3 11-3 17 0V17Z" fill="currentColor" opacity=".5" />
          </svg>
          <span>
            My<span className="brand-accent">Read</span>
          </span>
        </NavLink>

        <nav aria-label="Main navigation">
          <ul className="nav-links">
            <li>
              <NavLink to="/" end className={({ isActive }) => (isActive ? "active" : "")}>
                Popular
              </NavLink>
            </li>
            <li>
              <NavLink
                to="/recommend"
                className={({ isActive }) => (isActive ? "active" : "")}
              >
                Recommend
              </NavLink>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
}
