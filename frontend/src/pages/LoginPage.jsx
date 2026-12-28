import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { ApiError, login } from "../api/client";
import { getHomePathForSession, loadSession, saveSession } from "../auth/session";
import { BrandMark } from "../components/BrandLogo";

export default function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const existingSession = loadSession();
  if (existingSession) {
    const existingHome = getHomePathForSession(existingSession);
    if (existingHome) {
      return <Navigate to={existingHome} replace />;
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = email.trim();

    if (!trimmed) {
      setError("Enter a valid email");
      return;
    }
    if (!password) {
      setError("Enter your password");
      return;
    }

    setError("");
    setIsSubmitting(true);

    try {
      const result = await login(trimmed, password);
      const user = result?.user;
      const targetPath = getHomePathForSession(user);

      if (!targetPath || !result?.access_token) {
        setError("Login failed. Try again.");
        return;
      }

      saveSession({ ...user, token: result.access_token });
      navigate(targetPath, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setError("Invalid email or password");
        } else if (err.status === 422) {
          setError("Enter a valid email and password");
        } else if (err.status === 0) {
          setError(err.message || "Cannot reach the API");
        } else {
          setError("Login failed. Try again.");
        }
      } else {
        setError("Cannot reach the API");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="login-shell">
      <aside className="login-brand-panel dot-grid">
        <Link to="/" className="login-brand-top" aria-label="Auditify home">
          <span className="lp-brand-icon">
            <BrandMark size={24} />
          </span>
          <span className="login-brand-title">Auditify</span>
        </Link>

        <div className="login-brand-copy">
          <div className="login-eyebrow">
            <span className="login-eyebrow-dot" />
            AI explains &middot; Rules decide
          </div>
          <h2>Expense audits without the spreadsheet chase.</h2>
          <p>
            One workspace for employees, reporting managers, Finance, HR, and leadership. Every
            claim is verified against receipt evidence and policy limits automatically.
          </p>
        </div>

        <ul className="login-points">
          <li>Server-side receipt parsing &amp; SHA-256 verification</li>
          <li>Clean claims up to ₹1,000 auto-approve instantly</li>
          <li>Role-based queues for Manager, Finance, HR &amp; MD</li>
        </ul>
      </aside>

      <div className="login-form-panel">
        <section className="card login-card">
          <h1>Auditify</h1>
          <p className="subtitle">Sign in with your company email and password.</p>
          <p className="login-home-link">
            <Link to="/">&larr; Back to home</Link>
          </p>

          {error && (
            <div className="error-banner" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="field">
              <label htmlFor="email">Company email</label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="e102@company.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                disabled={isSubmitting}
              />
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                disabled={isSubmitting}
              />
            </div>

            <button className="btn" type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <div className="hint">
            Demo accounts: Employee <code>e102@company.com</code> &middot; Manager{" "}
            <code>e201@company.com</code> &middot; Finance <code>e301@company.com</code>{" "}
            &middot; MD <code>e401@company.com</code> &middot; HR <code>e501@company.com</code>
            <br />
            Password for every demo account: <code>DemoPass123!</code>
          </div>
        </section>
      </div>
    </main>
  );
}
