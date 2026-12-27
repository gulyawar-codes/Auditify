import { Link } from "react-router-dom";

import { getHomePathForSession, loadSession } from "../auth/session";

export default function HomePage() {
  const session = loadSession();
  const dashboardPath = session ? getHomePathForSession(session) : null;

  return (
    <main className="page-shell">
      <section className="card home-card">
        <h1>Auditify</h1>
        <p className="subtitle">
          Submit expense claims with a receipt, let policy checks run automatically, and
          route remaining claims through manager and Finance approval.
        </p>

        <ol className="home-steps">
          <li>
            <strong>Upload a receipt.</strong> Attach a PDF or image, confirm the extracted
            claim fields, and submit.
          </li>
          <li>
            <strong>Automatic policy checks.</strong> The system reviews dates, limits, and
            receipt details, then auto-approves eligible claims.
          </li>
          <li>
            <strong>Manager and Finance approval.</strong> Claims that need review go to the
            reporting manager, then to Finance when required.
          </li>
        </ol>

        {dashboardPath ? (
          <Link className="btn home-action" to={dashboardPath}>
            Open dashboard
          </Link>
        ) : (
          <Link className="btn home-action" to="/login">
            Login
          </Link>
        )}
      </section>
    </main>
  );
}
