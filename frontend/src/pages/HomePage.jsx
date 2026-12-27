import { useState } from "react";
import { Link } from "react-router-dom";

import { getHomePathForSession, loadSession } from "../auth/session";
import { BrandMark } from "../components/BrandLogo";

const PERSONA_INFO = {
  employee: {
    label: "Submit a claim",
    hint: (
      <>
        Routes to <strong>/employee</strong> &middot; Clean claims up to ₹1,000 auto-approve
      </>
    ),
  },
  manager: {
    label: "Review my team",
    hint: (
      <>
        Routes to <strong>/manager</strong> &middot; Approve direct reports up to ₹5,000 &amp; edit caps
      </>
    ),
  },
  finance: {
    label: "Audit & analytics",
    hint: (
      <>
        Routes to <strong>/finance/analytics</strong> &middot; Export CSV, Excel &amp; PDF reports
      </>
    ),
  },
};

export default function HomePage() {
  const session = loadSession();
  const dashboardPath = session ? getHomePathForSession(session) : null;
  const primaryPath = dashboardPath || "/login";
  const primaryLabel = dashboardPath ? "Open dashboard" : "Login";
  const [persona, setPersona] = useState("employee");

  return (
    <div className="lp-root">
      {/* Top Navbar + Expensify-style Split Hero */}
      <div className="lp-hero-band dot-grid">
        <header className="lp-nav">
          <Link to="/" className="lp-brand" aria-label="Auditify home">
            <span className="lp-brand-icon">
              <BrandMark size={24} />
            </span>
            <span className="lp-brand-text">Auditify</span>
          </Link>

          <nav className="lp-nav-links" aria-label="Primary navigation">
            <a href="#how-it-works">How it works</a>
            <a href="#policy-engine">Policy engine</a>
            <a href="#team-strip">Teams</a>
            <a href="#footer">Resources</a>
          </nav>

          <div className="lp-nav-actions">
            {!dashboardPath && (
              <Link className="lp-btn-ghost" to="/login">
                Log in
              </Link>
            )}
            <Link className="lp-btn-amber" to={primaryPath}>
              {dashboardPath ? "Open dashboard" : "Get started"}
            </Link>
          </div>
        </header>

        <section className="lp-hero-grid">
          <div>
            <div className="lp-eyebrow">
              <span className="lp-eyebrow-dot" />
              AI explains &middot; Rules decide
            </div>

            <h1 className="lp-hero-title">
              You weren&apos;t born to <span>audit</span> receipts.
            </h1>

            <p className="lp-hero-sub">
              Submit expense claims with a receipt, let deterministic policy checks verify dates,
              caps, and duplicates automatically, and route remaining claims through Manager and
              Finance approval.
            </p>

            {/* Interactive /get-started role segmentation box */}
            <div className="lp-onboard-box">
              <div className="lp-onboard-label">I want to:</div>
              <div className="lp-persona-row" role="tablist" aria-label="Workflow preview">
                {Object.entries(PERSONA_INFO).map(([key, item]) => (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    aria-selected={persona === key}
                    className={`lp-persona-btn${persona === key ? " active" : ""}`}
                    onClick={() => setPersona(key)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <div className="lp-onboard-cta-row">
                <span className="lp-persona-hint">{PERSONA_INFO[persona].hint}</span>
                <Link className="lp-btn-amber home-action" to={primaryPath}>
                  {primaryLabel} &rarr;
                </Link>
              </div>
            </div>
          </div>

          {/* Right visual: Claimed vs Receipt Evidence mockup */}
          <div className="lp-mock-wrap" aria-hidden="true">
            <div className="lp-float-badge">
              <svg width="10" height="10" viewBox="0 0 12 12" fill="currentColor">
                <path d="M1 1l10 4.5-4.2 1.3L5.5 11z" />
              </svg>
              Receipt Parser &middot; OCR
            </div>

            <div className="lp-mock-card">
              <div className="lp-mock-head">
                <div className="lp-mock-merchant">
                  <div className="lp-mock-avatar">UB</div>
                  <div>
                    <div className="lp-mock-name">Uber India &middot; Cab / Fuel</div>
                    <div className="lp-mock-meta">Rahul Mehta (e102) &middot; 1 person</div>
                  </div>
                </div>
                <span className="lp-mock-status">MANAGER</span>
              </div>

              <div className="lp-mock-compare">
                <div className="lp-mock-box">
                  <div className="lp-mock-box-label">Claimed Values</div>
                  <div className="lp-mock-amount">₹1,200</div>
                  <div className="lp-mock-sub">CAB_FUEL &middot; Weekday</div>
                </div>
                <div className="lp-mock-box verified">
                  <div className="lp-mock-box-label">Receipt Evidence</div>
                  <div className="lp-mock-amount">₹1,200 ✓</div>
                  <div className="lp-mock-sub">SHA-256 verified match</div>
                </div>
              </div>

              <div>
                <div className="lp-mock-score-row">
                  <span>Policy Engine Check</span>
                  <span className="lp-mock-score-val">Risk Score: 0 / 100</span>
                </div>
                <div className="lp-mock-bar">
                  <div className="lp-mock-bar-fill" />
                </div>
                <div className="lp-chip-row">
                  <span className="lp-chip">AMOUNT_MATCH</span>
                  <span className="lp-chip">DATE_VALID</span>
                  <span className="lp-chip">NO_DUPLICATE</span>
                  <span className="lp-chip route">&gt; ₹1,000 &rarr; MANAGER</span>
                </div>
              </div>

              <div className="lp-mock-summary">
                <strong>AI Summary:</strong> All receipt fields match the claimed values with zero
                policy flags. Routed to reporting manager <strong>Meera Kapoor</strong> because the
                total exceeds the ₹1,000 auto-approval limit.
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* Dotted Trust Bar */}
      <section id="team-strip" className="lp-trust-strip dot-grid">
        <div className="lp-trust-inner">
          <p className="lp-trust-title">
            Built for every team involved in expense intake, policy, and audit
          </p>
          <div className="lp-trust-logos">
            <span>Engineering</span>
            <span className="mono-label">Finance Ops</span>
            <span>People &amp; HR</span>
            <span className="serif-mark">Internal Audit</span>
            <span>Sales</span>
            <span className="mono-label">Leadership &middot; MD</span>
            <span>Compliance</span>
          </div>
        </div>
      </section>

      {/* 3-Step Workflow + Policy Engine Rules */}
      <main id="how-it-works" className="lp-section">
        <div className="lp-section-head">
          <div>
            <div className="lp-section-kicker">End-to-End Audit Workflow</div>
            <h2>Three layers. Zero guesswork.</h2>
          </div>
          <span className="lp-pill-note">Deterministic thresholds decide status</span>
        </div>

        <ol className="lp-steps-grid" style={{ listStyle: "none", padding: 0, margin: "0 0 24px" }}>
          <li className="lp-step-card">
            <span className="lp-step-num">01</span>
            <h3>Upload a receipt</h3>
            <p>
              Attach a PDF or image, confirm the extracted claim fields, and submit. Uploaded files
              are hashed and verified server-side.
            </p>
          </li>
          <li className="lp-step-card">
            <span className="lp-step-num">02</span>
            <h3>Automatic policy checks</h3>
            <p>
              The system reviews dates, limits, duplicates, and receipt details, then auto-approves
              eligible clean claims up to ₹1,000.
            </p>
          </li>
          <li className="lp-step-card">
            <span className="lp-step-num">03</span>
            <h3>Manager and Finance approval</h3>
            <p>
              Clean claims up to ₹5,000 go to the reporting manager, while larger or flagged claims
              escalate to Finance with full audit logs.
            </p>
          </li>
        </ol>

        <div id="policy-engine" className="lp-bento-grid">
          <div className="lp-bento-card">
            <h3>Approval Routing Thresholds</h3>
            <div className="lp-threshold-list">
              <div className="lp-threshold-row auto">
                <div>
                  <strong>AUTO_APPROVED</strong>
                  <span>Clean parsed claim &le; ₹1,000</span>
                </div>
                <span className="mono-label">Score 0</span>
              </div>
              <div className="lp-threshold-row manager">
                <div>
                  <strong>MANAGER_APPROVED</strong>
                  <span>Clean claim ₹1,001 &ndash; ₹5,000</span>
                </div>
                <span className="mono-label">Direct mgr</span>
              </div>
              <div className="lp-threshold-row finance">
                <div>
                  <strong>FINANCE REVIEW</strong>
                  <span>&gt; ₹5,000 or any policy flag</span>
                </div>
                <span className="mono-label">Audit ready</span>
              </div>
            </div>
          </div>

          <div className="lp-bento-card">
            <h3>Receipt Cross-Check Rules</h3>
            <div className="lp-rule-grid">
              <div className="lp-rule-item">
                <span className="lp-rule-code">AMOUNT_MISMATCH</span>
                <span className="lp-rule-weight high">+40 HIGH</span>
              </div>
              <div className="lp-rule-item">
                <span className="lp-rule-code">DATE_MISMATCH</span>
                <span className="lp-rule-weight high">+35 HIGH</span>
              </div>
              <div className="lp-rule-item">
                <span className="lp-rule-code">RECEIPT_UNVERIFIED</span>
                <span className="lp-rule-weight med">+25 MED</span>
              </div>
              <div className="lp-rule-item">
                <span className="lp-rule-code">MERCHANT_MISMATCH</span>
                <span className="lp-rule-weight med">+20 MED</span>
              </div>
              <div className="lp-rule-item">
                <span className="lp-rule-code">CATEGORY_MISMATCH</span>
                <span className="lp-rule-weight low">+10 LOW</span>
              </div>
              <div className="lp-rule-item">
                <span className="lp-rule-code">LATE_SUBMISSION</span>
                <span className="lp-rule-weight med">31&ndash;60 d</span>
              </div>
            </div>
            <p className="lp-categories-line">
              Categories: <strong>CAB_FUEL</strong> &middot; <strong>FOOD (₹250/person)</strong>{" "}
              &middot; <strong>CLIENT_MEAL</strong> &middot; <strong>TRAINING</strong> &middot;{" "}
              <strong>BUSINESS</strong> &middot; <strong>MISC</strong>
            </p>
          </div>
        </div>
      </main>

      {/* 4-Column Graphite Dotted Footer + Oversized Amber Wordmark */}
      <footer id="footer" className="lp-footer dot-grid">
        <div className="lp-footer-inner">
          <div className="lp-footer-cols">
            <div>
              <div className="lp-footer-head">Features</div>
              <ul className="lp-footer-list">
                <li><a href="#how-it-works">Receipt Intake &amp; OCR</a></li>
                <li><a href="#policy-engine">Policy Rule Engine</a></li>
                <li><a href="#policy-engine">Risk Scoring</a></li>
                <li><a href="#how-it-works">Manager &amp; Finance Review</a></li>
                <li><Link to={primaryPath}>Finance Analytics</Link></li>
                <li><Link to={primaryPath}>CSV / Excel / PDF Exports</Link></li>
              </ul>
            </div>

            <div>
              <div className="lp-footer-head">Resources</div>
              <ul className="lp-footer-list">
                <li><span className="lp-footer-static">AuditifyApproved!</span></li>
                <li><span className="lp-footer-static">Press Kit</span></li>
                <li><span className="lp-footer-static">Support</span></li>
                <li><span className="lp-footer-static">AuditifyHelp</span></li>
                <li><span className="lp-footer-static">Community</span></li>
                <li><span className="lp-footer-static">Privacy</span></li>
                <li><span className="lp-footer-static">Auditify App</span></li>
                <li><span className="lp-footer-static">AI Disclosure</span></li>
              </ul>
            </div>

            <div>
              <div className="lp-footer-head">Learn more</div>
              <ul className="lp-footer-list">
                <li><span className="lp-footer-static">About Auditify</span></li>
                <li><span className="lp-footer-static">Blog</span></li>
                <li><span className="lp-footer-static">Jobs</span></li>
                <li><span className="lp-footer-static">Auditify.org</span></li>
                <li><span className="lp-footer-static">Investor Relations</span></li>
              </ul>
              <div className="lp-footer-socials" aria-label="Social channels (coming soon)">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M22.46 6c-.77.35-1.6.58-2.46.69a4.3 4.3 0 0 0 1.88-2.37 8.59 8.59 0 0 1-2.72 1.04 4.28 4.28 0 0 0-7.29 3.9A12.14 12.14 0 0 1 3.04 4.8a4.28 4.28 0 0 0 1.32 5.71 4.24 4.24 0 0 1-1.94-.54v.05a4.28 4.28 0 0 0 3.43 4.2 4.3 4.3 0 0 1-1.93.07 4.28 4.28 0 0 0 4 2.97A8.6 8.6 0 0 1 2 19.06a12.12 12.12 0 0 0 6.56 1.92c7.88 0 12.2-6.53 12.2-12.2l-.01-.55A8.7 8.7 0 0 0 22.46 6z" />
                </svg>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <rect x="2" y="2" width="20" height="20" rx="5" ry="5" />
                  <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z" />
                  <line x1="17.5" y1="6.5" x2="17.51" y2="6.5" />
                </svg>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M16.6 5.82s.51.5 0 0A4.28 4.28 0 0 1 15.54 3h-3.09v12.4a2.59 2.59 0 0 1-2.59 2.5c-1.42 0-2.6-1.16-2.6-2.6 0-1.72 1.66-3.01 3.37-2.48V9.66c-3.45-.46-6.47 2.22-6.47 5.64 0 3.33 2.76 5.7 5.69 5.7 3.14 0 5.69-2.55 5.69-5.7V9.01a7.35 7.35 0 0 0 4.3 1.38V7.3s-1.88.09-3.24-1.48z" />
                </svg>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z" />
                </svg>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z" />
                  <rect x="2" y="9" width="4" height="12" />
                  <circle cx="4" cy="4" r="2" />
                </svg>
              </div>
            </div>

            <div>
              <div className="lp-footer-head">Get Started</div>
              <ul className="lp-footer-list">
                <li><Link to="/login">Create a new account</Link></li>
                <li><Link to="/login">Log in</Link></li>
              </ul>
              <div className="lp-store-badges" aria-label="Mobile apps coming soon">
                <div className="lp-store-badge" role="img" aria-label="Download on the App Store (coming soon)">
                  <svg className="lp-store-icon" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                    <path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.8-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M15.96 6.32c.68-.83 1.14-1.99 1.01-3.15-.98.04-2.17.65-2.87 1.48-.62.72-1.17 1.9-1.02 3.03 1.09.08 2.2-.54 2.88-1.36z" />
                  </svg>
                  <span className="lp-store-copy">
                    <small>Download on the</small>
                    <strong>App Store</strong>
                  </span>
                </div>
                <div className="lp-store-badge" role="img" aria-label="Get it on Google Play (coming soon)">
                  <svg className="lp-store-icon" viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M3.61 1.814L13.793 12 3.61 22.186a1.46 1.46 0 0 1-.61-1.186V3c0-.463.225-.893.61-1.186z" fill="#32BBFF" />
                    <path d="M17.213 8.58L13.793 12l3.42 3.42 3.86-2.205c.71-.405.71-1.425 0-1.83L17.213 8.58z" fill="#FFCE00" />
                    <path d="M3.61 1.814L13.793 12l3.42-3.42L5.09 1.65a1.44 1.44 0 0 0-1.48.164z" fill="#00F076" />
                    <path d="M13.793 12L3.61 22.186a1.44 1.44 0 0 0 1.48.164l12.123-6.93L13.793 12z" fill="#F63448" />
                  </svg>
                  <span className="lp-store-copy">
                    <small>GET IT ON</small>
                    <strong>Google Play</strong>
                  </span>
                </div>
              </div>
              <p className="lp-footer-copyright">&copy; 2026 Auditify, Inc.</p>
            </div>
          </div>

          <div className="lp-legal">
            <p>
              Auditify keeps policy enforcement strictly deterministic: AI reads uploaded receipts
              and drafts explanations, while server-side PolicyEngine rules and approval thresholds
              decide claim status and payable amounts.
            </p>
            <p>
              The browser never sends trusted parsed values. Receipt files are SHA-256 hashed and
              stored on the server. Optional OCR uses Tesseract; parsing supports offline regex mode
              or Gemini when configured.
            </p>
          </div>
        </div>

        <div className="lp-wordmark-stage" aria-hidden="true">
          <div className="lp-wordmark">Auditify</div>
        </div>
      </footer>
    </div>
  );
}
