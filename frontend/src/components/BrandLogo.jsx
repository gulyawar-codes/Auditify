import { Link } from "react-router-dom";

/**
 * Auditify Concept 02 — Monogram 'A' brand mark.
 * Geometric flat-top 'A' with overlapping Signal Amber verification checkmark.
 */
export function BrandMark({
  size = 32,
  letterColor = "#FAF8F5",
  checkColor = "#F59E0B",
  knockoutColor = "#12151C",
  className = "",
}) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path d="M26 10H38L52 50H42L32 21L22 50H12L26 10Z" fill={letterColor} />
      <path
        d="M20 35L30.5 46L50 23"
        stroke={knockoutColor}
        strokeWidth="11"
        strokeLinecap="square"
        strokeLinejoin="miter"
      />
      <path
        d="M20 35L30.5 46L50 23"
        stroke={checkColor}
        strokeWidth="6.5"
        strokeLinecap="square"
        strokeLinejoin="miter"
      />
    </svg>
  );
}

/**
 * Shared Graphite & Signal Amber top navigation bar for authenticated pages.
 */
export function AppTopBar({ roleLabel }) {
  return (
    <header className="app-topbar dot-grid">
      <div className="app-topbar-inner">
        <Link to="/" className="app-brand-link" aria-label="Auditify home">
          <span className="app-brand-icon">
            <BrandMark size={22} />
          </span>
          <span className="app-brand-name">Auditify</span>
          <span className="app-brand-divider" aria-hidden="true" />
          <span className="app-brand-tag">AI explains · Rules decide</span>
        </Link>
        {roleLabel ? <span className="app-topbar-role">{roleLabel}</span> : null}
      </div>
    </header>
  );
}
