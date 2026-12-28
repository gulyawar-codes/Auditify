# Auditify — Expense Audit & Fraud Policy Engine

| Field | Details |
| --- | --- |
| **Status** | Active Implementation |
| **Audience** | Internal Leadership & Prospective Clients |
| **Architecture** | React · FastAPI · PostgreSQL |
| **Core Principle** | AI explains, deterministic rules decide |

## Executive Summary
Auditify automates employee expense claim intake, policy compliance checking, fraud detection, and multi-stage approval workflows with a full audit trail. Receipt extraction and plain-English summaries are powered by AI with offline fallbacks, while all approval, flagging, and reimbursement decisions are governed by transparent, auditable business rules.

# PROJECT DESCRIPTION
Auditify is a web application with a Python (FastAPI) backend and a React frontend UI that helps a company check employee expense claims quickly and fairly. It reads messy receipt text, checks it against company spending policies, flags suspicious claims, and keeps a full record of who approved or rejected what.

The system tackles real-world finance problems like:

Checking receipts by hand

Enforcing grade-based spending limits

Catching split-bill and duplicate claims

Flagging weekend and restricted-item spending

Tracking approvals with a proper audit trail

Explaining flagged claims in plain English

**Key idea: AI explains, rules decide.** AI is only used to read receipts and write short summaries. The actual approve/flag decisions come from clear, testable Python rules, so every result can be explained and audited.

The platform is built on proven backend engineering practices:

Rule-based business logic

State-driven workflows

Layered, extensible architecture

Database design and transactions

External AI API integration (with an offline fallback)

Audit logging

# BUSINESS PROBLEM STATEMENT
In most companies, finance teams review hundreds of expense claims every week and run into issues like:

Receipts come in as messy, unstructured text

Manual checking is slow and error-prone

Spending limits differ by employee grade and are hard to enforce

Employees split one big bill into smaller bills to stay under the cap

The same claim is submitted twice on different dates

Weekend and personal-looking expenses slip through

Nobody knows who approved a claim, or why

Approvers can end up approving their own claims

Reviewers have to dig through details to understand why a claim looks suspicious

This application fixes these by automating the checks and keeping a clear, tamper-proof record.

# USER ROLES
Department, grade, role, and reporting manager stay separate.

- **Department** is where the person works.
- **Grade** decides spending limits: `JUNIOR`, `SENIOR`, `MANAGER`, `DIRECTOR`.
- **Role** decides what the person can do. One person can hold several roles: `EMPLOYEE`, `FINANCE`, `HR_ADMIN`, `MD`, `SYS_ADMIN` (`SYS_ADMIN` is used for `System Actor`, `id = 1`). `MANAGER` is not an assigned role.
- **Reporting manager** is `manager_id`. That person approves the claim first.

## 1. Employee
Anyone who submits expense claims.

**Permissions**

Submit a claim by uploading a receipt file, reviewing claimed fields, then submitting

View own claims and their status

View flags and the AI summary on own claims

See recent claim events
## 2. Reporting manager
The person named on the claimant's `manager_id`.

**Permissions**

View claims from their reports that are waiting for review

Approve a clean claim up to ₹5,000, or reject it (a note is mandatory)

Send a risky claim, or a clean claim above ₹5,000, to Finance

View the audit log of those claims

Cannot approve own claims

Is notified when a report's claim is auto-approved

View reports and exports
## 3. Finance
A user with the `FINANCE` role. Working in the Finance department does not grant this role.

**Permissions**

Review claims in `PENDING_FINANCE`

Approve or reject with a mandatory note

Cannot decide their own claim (and own claims are filtered out of the Finance queue) or a claim they already approved as the reporting manager

View reports and exports
## 4. HR
A user with the `HR_ADMIN` role.

**Permissions**

Add, edit, and deactivate employees

Cannot change their own grade or roles

Cannot delete an employee, and cannot deactivate themselves or `System Actor` (`id = 1`)

A Finance-role assignment waits for MD approval
## 5. MD
A user with the `MD` role.

**Permissions**

Approve or reject a pending Finance-role request

When the MD also holds `EMPLOYEE` and/or has direct reports (`has_reports == true`), they also get Employee actions (`Submit Claim`, `My Claims`) and Reporting-manager actions (`Review Queue`, `Analytics`, `Policy Settings`, `Notifications`).

An `MD` with no reporting manager (`manager_id` is `NULL`) bypasses manager approval: clean, receipt-verified claims become `AUTO_APPROVED` at any amount; non-clean or unverified claims go directly to `PENDING_FINANCE`.

# APPLICATION MODULES


| **Module** | **Description** |
| --- | --- |
| User and organisation | Departments, grades, roles, reporting manager, and HR employee management |
| Claim Management | Submit and track expense claims |
| Receipt Parsing (OCR + AI) | Read receipts from photo or PDF (JSON text parse remains for tests) and turn them into structured data |
| Policy Engine | Run all policy and fraud rules on a claim |
| Risk Scoring | Calculate a 0–100 risk score from triggered rules |
| Approval Workflow | Auto-approval, reporting-manager review, and Finance review |
| AI Audit Summary | Write a short explanation for flagged claims |
| Audit Log | Record every status change, who did it, and why |
| Policy Configuration | Store spending limits in the database and let a reporting manager (`has_reports == true`) edit them |
| Reports | Show spend, flags, and history, and export CSV, Excel, and PDF |
| Notifications | Show the latest claim event per claim (`DISTINCT ON (claim.id)`), including `current_status` and auto-approval alerts for the reporting manager |
# APPLICATION FLOW
## Application Start Flow
User opens the web app

The user signs in with email and password. The API returns a JWT. Later API calls use that token. The current user comes from the token, not from an id in the request body.

The home route follows the user's roles and whether they have reports:

a. Employee home

b. Reporting-manager home, when the user has reports

c. Finance home, when the user has the `FINANCE` role

d. HR home, when the user has the `HR_ADMIN` role

e. MD home, when the user has the `MD` role
## Claim Submission Flow
Employee uploads a receipt file

Server saves the file, hashes it, extracts text, and parses:

a. Merchant

b. Date

c. Amount

d. Category

If AI fails or is offline, the regex fallback parser takes over

If parse succeeds, the form is pre-filled. If parse fails, the file is kept and the employee types the fields

Employee reviews claimed merchant, date, amount, category, No. of people, and description, then submits

Server loads the stored receipt and parse result. Browser-sent parsed values are not trusted

The server blocks a future date and a date more than 60 days old before saving. A date 31–60 days old is saved with a late flag.

Claim is saved with claimed values, payable amount, reimbursement reason, and status `SUBMITTED`

Policy Engine runs the claimed-value rules, the late-submission rule, and the receipt cross-check rules

Risk score is calculated

A clean, successfully parsed claim up to ₹1,000 moves to `AUTO_APPROVED`. The reporting manager is notified.

For an `MD` with no reporting manager (`manager_id` is `NULL`), a clean, receipt-verified claim becomes `AUTO_APPROVED` at any amount; any other claim skips manager review and moves directly to `PENDING_FINANCE`.

Every other claim moves to `FLAGGED_FOR_AUDIT` for the reporting manager. A clean claim above ₹1,000 can have risk score 0.

For flagged claims with a score above 0, AI writes a 2-sentence summary

Flags, score, summary, payable amount, and status are saved and shown on screen. The reviewer sees claimed values beside receipt values
## Review Flow
The reporting manager opens claims from their reports that are waiting for review

Picks a claim and reads the flags and AI summary

Approves or rejects with a mandatory note

System checks the guards (must be the reporting manager, not own claim, not already decided)

A clean claim up to ₹5,000 becomes `MANAGER_APPROVED`

A claim above ₹5,000, or any claim with risk above 0, becomes `PENDING_FINANCE`

Finance approves it as `FINANCE_APPROVED` or rejects it. Finance cannot be the claimant or the approving manager.

Status updates and an audit log entry is written
## Audit Trail Flow
User asks for a claim's history

System shows every status change with actor, note, and time

# MAIN FEATURES
## 1. AI-Powered Receipt Parsing
Upload a messy receipt and get clean data back:

Merchant, date, amount, currency, category

Validated with Pydantic before use

Falls back to a regex parser if AI is unavailable
## 2. Grade-Based Policy Limits
Limits depend on employee grade and expense category

Stored in the database, not hardcoded

A reporting manager (`has_reports == true`) can edit an existing limit. Each edit is recorded. Reseeding keeps edited limits.

FOOD starts at ₹250 per person for every grade. Weekend spending is allowed for `CAB_FUEL` and `FOOD`.

Each new claim stores claimed amount, payable amount, and the reason for any difference
## 3. Fraud & Anomaly Detection Rules
Category cap exceeded (per person)

Late submission, 31–60 days after the expense date

Future dates and claims older than 60 days are blocked before save

Duplicate claims

Split transactions at the same merchant

Weekend spending

Restricted items (alcohol, tobacco, gift cards)

Claimed amount, date, merchant, or category does not match the receipt

Receipt saved but parse failed
## 4. Risk Scoring
Each rule adds points

Total score is capped at 100

A clean, parsed claim up to ₹1,000 is auto-approved (or any amount for an `MD` with `manager_id` = `NULL`). Non-clean or unverified exempt MD claims go directly to `PENDING_FINANCE`; every other claim goes to the reporting manager.
## 5. Guarded Approval Workflow
Fixed status flow, no illegal jumps

Rejected claims are final

Only the reporting manager reviews the claim first

No self-approval

Notes required on every human decision

Clean claims above ₹1,000 and up to ₹5,000 can end at manager approval

Larger or risky claims need Finance approval
## 6. Immutable Audit Trail
Every transition is logged

Log entries can only be added, never edited or deleted
## 7. AI Audit Summary
Short, plain-English reason for each flagged claim

Built only from facts the rules already proved
## 8. Offline-Safe Design
App keeps working with no internet or API quota

AI can be switched on or off using a config setting
## 9. Receipt Image / PDF Upload (OCR)
Upload a photo or PDF of a receipt. The UI requires a file.

OCR or PDF extract reads the image/PDF and extracts the raw text

The extracted text flows into `IReceiptParser`. Parse pre-fills the form. The employee submits claimed fields.

File path and a SHA-256 hash of the receipt are stored, so the same image uploaded twice is caught as a duplicate

If parse fails, the file is kept and the employee types the claim. Backend tests may still parse JSON receipt text.

# FUNCTIONAL REQUIREMENTS
## Module 1 — User, Organisation, and Access
**Features**

Sign in with email and password

Current user comes from the JWT

Department, grade, roles, designation, employee code, and reporting manager are stored separately

HR adds, edits, deactivates, and reactivates employees. Employees are never deleted.

HR safety guards block self-deactivation and block deactivating or modifying `System Actor` (`id = 1`).

The first `HR_ADMIN` comes from a one-time setup script

Assigning a Finance role needs MD approval (returns HTTP `202 Accepted` while stored as a pending request)

Changing a reporting manager moves that employee's pending claims

`GET /api/auth/me` and login responses include `has_reports` on `UserProfile`

Managers can list their own direct reports with batched pending-claim counts (IDOR-safe; scoped strictly to the authenticated user's token)

Grades: JUNIOR / SENIOR / MANAGER / DIRECTOR

**API**

`POST /api/auth/login` `{ "email": "e102@company.com", "password": "DemoPass123!" }`

`GET /api/auth/me`

`POST /api/auth/logout`

`GET|POST|PATCH /api/employees`

`GET /api/employees/me/team`

`GET /api/departments`

`GET /api/grades`

`POST /api/employees/{id}/deactivate`

`POST /api/employees/{employee_id}/activate`

`GET /api/role-change-requests`

`POST /api/role-change-requests/{id}/decision`
## Module 2 — Claim Management
**Features**

Submit a claim from an uploaded receipt file, after reviewing claimed fields

View own claims

View claim details (flags, score, summary)

Claim responses include enriched fields: `employee_name`, `employee_code`, `department`, `claimed_amount`, and `manager_approved_by`

Receipt ownership (`403`) and single-use protection via `consumed_claim_id` (`422`) prevent reusing or claiming another user's receipt

**Claim Categories**

CAB_FUEL — Cab or fuel Reimbursement

FOOD — Food Reimbursement

CLIENT_MEAL — Client Lunch/Dinner

TRAINING — Certification & Training Reimbursement

BUSINESS — Business Reimbursement

MISC — Miscellaneous Reimbursement

No. of people is required on every type. Caps are per person.

**Claim Statuses**

SUBMITTED

AUTO_APPROVED

FLAGGED_FOR_AUDIT

MANAGER_APPROVED

PENDING_FINANCE

FINANCE_APPROVED

REJECTED

**API**

`POST /api/receipts/parse` multipart `receipt_file` (also accepts `raw_text` as JSON or multipart form field, but rejects sending both `raw_text` and `receipt_file`) then `POST /api/claims` `{ "receipt_id": 41, "merchant": "Uber", "expense_date": "2026-12-05", "amount": "850.00", "category": "CAB_FUEL", "no_of_people": 1, "description": "Client visit cab" }`

The employee id comes from the JWT.

`GET /api/claims` returns the current user's claims, or a reporting manager's review queue.

`GET /api/claims/{claim_id}` returns full claim detail (including `raw_text`).
## Module 3 — Receipt Parsing (AI + OCR)
**Features**

Extract structured data from messy text

Validate output with Pydantic

Regex fallback when AI fails

Upload a receipt photo or PDF instead of pasting text

OCR reads the file and hands the raw text to the same parser

Store the file path and a SHA-256 hash for duplicate-image detection

Upload validation in `file_store.py` restricts files to `.jpg`, `.jpeg`, `.png`, `.webp`, and `.pdf`, verifies MIME types, and enforces `MAX_UPLOAD_MB` (default `10 MB`)

**API**

`POST /api/receipts/parse` multipart `receipt_file`. The current user comes from the JWT.

**Expected Design**

`IOcrReader` `  └── TesseractOcrReader   (offline)`  `Flow: file -> IOcrReader -> raw text -> IReceiptParser -> rest of the pipeline`

**Example**

Input:

`UBER TRIP #9921 - 2026-12-05 Sat 11:30 PM - Airport Drop - Total INR 1,850.00`

Output:

`{` `  "merchant": "Uber",` `  "expense_date": "2026-12-05",` `  "amount": 1850.0,` `  "currency": "INR",` `  "category": "CAB_FUEL",` `  "detected_risk_hints": []` `}`
## Module 4 — Policy Engine & Risk Scoring
**Features**

Run all registered rules on a claim

Collect triggered flags with severity

Calculate risk score (0–100)

Add a new rule without changing existing ones

**Severity Levels**

LOW

MEDIUM

HIGH
## Module 5 — Approval Workflow
**Features**

Validate every status change

The reporting manager approves or rejects claims in the review queue

Finance approves or rejects claims in `PENDING_FINANCE`

Mandatory note on each human decision

Row locking (`SELECT ... FOR UPDATE`) serializes concurrent manager and Finance reviews

**Allowed Transitions**

`SUBMITTED -> AUTO_APPROVED` `SUBMITTED -> FLAGGED_FOR_AUDIT` `SUBMITTED -> PENDING_FINANCE` (exempt `MD` with `manager_id = NULL` only) `FLAGGED_FOR_AUDIT -> MANAGER_APPROVED` `FLAGGED_FOR_AUDIT -> PENDING_FINANCE` `FLAGGED_FOR_AUDIT -> REJECTED` `PENDING_FINANCE -> FINANCE_APPROVED` `PENDING_FINANCE -> REJECTED`

Auto-approval also requires a successfully parsed receipt whose amount and date match the claim, and a claimed total of ₹1,000 or less (exempt `MD` claims with `manager_id = NULL` have no ₹1,000 limit). Finance allows `manager_approved_by` to be `NULL` for those exempt `MD` claims.

**API**

`GET /api/claims?status=FLAGGED_FOR_AUDIT`

`PATCH /api/claims/15/review` `{ "decision": "REJECT", "note": "Split bill to dodge cap" }`

`GET /api/finance/queue`

`PATCH /api/claims/15/finance-review` `{ "decision": "APPROVE", "note": "Receipt and business purpose verified" }`
## Module 6 — Audit Log
**Features**

Log every status change

Store who did it, the note, and the time

View full history of a claim

**API**

`GET /api/claims/15/audit-log`

`GET /api/notifications`
## Module 7 — Policy Configuration
**Features**

Limits per grade and category

Weekend allowed flag per grade and category

Seeded on setup

A reporting manager (`has_reports == true`) can edit an existing row. Changes are append-only. Reseeding does not overwrite an edited row.

Concurrent edits are protected by row locking (`SELECT ... FOR UPDATE`) and optimistic concurrency checks (`expected_max_amount`, `expected_allow_weekend`; returns `409` on conflict).

**API**

`GET /api/policy-limits`

`PATCH /api/policy-limits/{policy_id}`

`GET /api/policy-limits/changes`

**System Health API**

`GET /health`

`GET /health/db`
## Module 8 — Frontend & UX
**Features**

Public landing page (`/` — `HomePage.jsx`)

Persistent left sidebar shell (`AppShell.jsx`) with role badges, live count badges, and collapsible mobile drawer (`<= 900px`)

Dedicated routes: `/submit` (compact identity strip showing `Reports to: <Name> (#<id>)`), `/notifications` (role-aware client-side status filter chips with live counts), `/profile` (unified `Profile` | `My Team` tabs with `/team` redirecting to `/profile?tab=team`), `/manager/policy`, `/manager/analytics`, `/finance/analytics`, `/hr`, `/md`

Manager home tabs (`Needs review` | `Auto-approved`) with sticky right detail/review/audit pane

HR directory UX: slide-over Create/Edit drawer, active-manager dropdown, role checkboxes (disabled for self-edit along with grade), department/status filter chips (excluding `SYSTEM`), search bar, `Activate` / `Deactivate` actions (with confirmation on deactivate), and `Inactive mgr` badge

Claim ticket `#` and claimant name shown in `ClaimDetail` and review queues

# COMPLEXITY LEVEL 1
## Analytics Dashboard & Export Reports
**Objective**

Give finance and leadership visibility into spending trends and exportable audit evidence, not just a per-claim view.

**Why**

Leadership wants trends, not a list of individual claims. Exports are also needed for external audits and for loading data into accounting tools.

**Features**

Spend by department, category, and month

Top flagged employees and most triggered rules

Approval turnaround time

Export reports to CSV, Excel, and PDF

**Effort:** Medium (2–3 days)
## Expected Design
`ReportService -> SQL aggregate (GROUP BY) queries over expense_claims and audit_flags`

**API**

`GET /api/reports/monthly-spend` (includes `total_claimed_amount` on each `MonthlySpendRow`) `GET /api/reports/top-flags` (includes `pending_finance_count` on `TopFlagsResponse`)

`GET /api/reports/monthly-spend/export` `GET /api/reports/top-flags/export` `GET /api/reports/claims/export` (full claim register CSV, Excel, and PDF with spreadsheet formula escaping and PDF HTML escaping)

**Export**

`pandas.to_csv` / `to_excel` for CSV and Excel

`reportlab` for PDF

Implemented: a dedicated analytics dashboard page (`AnalyticsPage.jsx`) in the React frontend, backed by these report endpoints.

# COMPLEXITY LEVEL 2
## AI Assistant & Smart Insights
**Objective**

Use AI to make claims easier to submit and review, without letting it make the final call.
## AI FEATURES
### 1. AI Receipt Extraction
Turns messy receipt text into structured JSON.
### 2. AI Audit Brief
Writes a short summary for flagged claims.

Example:

> "Flagged as HIGH RISK (Score: 90/100). Employee submitted two separate FOOD claims at Taj Cafe on Dec 5 totalling ₹480, getting around the ₹250 per-person FOOD cap."

Only runs when the risk score is above 0.
## AI INTEGRATION
**Active Providers**

Offline (`AI_MODE=offline`, demo-safe default using regex parser and template summary)

Google Gemini (`AI_MODE=gemini`, free tier; requires `GEMINI_API_KEY`)

*(Additional providers such as Groq, Ollama, and OpenAI are listed under Future Scope.)*

**Fallback**

Regex parser for receipts

Template-based summary

Controlled by `AI_MODE` in `.env` (`gemini` / `groq` / `ollama` / `offline`)
## Expected Design
`IReceiptParser` `  ├── LLMReceiptParser ` `  └── RegexFallbackParser `  `IAuditSummarizer` `  ├── LLMAuditSummarizer ` `  └── TemplateSummarizer `

# DESIGN EXPECTATION
Business services should depend only on abstractions.

Example:

`ExpenseAuditService` `      -> IReceiptParser` `      -> IAuditSummarizer` `      -> PolicyEngine` `      -> Repositories`

**Layers**

`React Frontend (UI)` `   ↓` `FastAPI Backend (ExpenseAuditService)` `   ↓` `Policy Engine / AI Adapters / State Machine` `   ↓` `Repositories (SQLAlchemy)` `   ↓` `PostgreSQL`

**Patterns Used**

Strategy / Rule pipeline (policy rules)

State machine (claim workflow)

Adapter + Fallback (AI providers)

Repository (database access)

Dependency Injection

# DATABASE TABLES


| **Table** | **Purpose** |
| --- | --- |
| employees | Profile, password hash, active flag, department, grade, designation, and reporting manager |
| departments | Where people work |
| grades | Spending-limit grades, including Director |
| roles | What a person can do in the app |
| employee_roles | One or more roles per employee |
| role_change_requests | Finance-role requests waiting for MD approval |
| policy_limits | Limits per grade and category |
| policy_limit_changes | Append-only history of policy edits |
| schema_migrations | Ledger of one-time bootstrap and data migrations applied by `python -m scripts.init_db` (Alembic is configured for ongoing SQLAlchemy schema revisions) |
| receipt_uploads | Uploaded receipt, hash, OCR text, parse status, parsed fields |
| expense_claims | Claimed values, payable amount, receipt link, parsed receipt fields, status, risk score, AI summary |
| audit_flags | Rules triggered per claim |
| claim_audit_log | Status change history |

# POLICY RULES, LIMITS & RISK SCORING (VERIFIED)

> **Database migrations:** Schema bootstrap and one-time data migrations live in `backend/scripts/init_db.py` (tracked in `schema_migrations`). Alembic (`backend/alembic/`, `backend/alembic.ini`) is configured against `Base.metadata` and `DATABASE_URL` (`backend/.env`) for ongoing SQLAlchemy schema revisions; do not duplicate changes for the same table in both tools once Alembic revisions are added.

## 1. RuleContext Fields (Headcount & Parsed Receipt Data)

Defined in `backend/app/rules/context.py`:

- `no_of_people: int = 1` — Scales per-person spending limits in `CATEGORY_CAP` and `SPLIT_TRANSACTION`.
- `parse_status: str | None = None` — Receipt parse outcome (`"PARSED"` or `"FAILED"`). Drives the receipt cross-check rules.
- `parsed_merchant: str | None = None` — Merchant extracted from the receipt.
- `parsed_expense_date: date | None = None` — Date extracted from the receipt.
- `parsed_amount: Decimal | None = None` — Amount extracted from the receipt.
- `parsed_category: str | None = None` — Category extracted from the receipt.

`merchant_match_key(merchant)` normalizes merchants with `" ".join((merchant or "").strip().lower().split())` (trims, lowercases, and collapses internal whitespace).

## 2. Amount Caps & Weekend Rules by Grade (INR, Per Person)

Source: `SEED_POLICY_LIMITS` in `backend/scripts/seed.py`. Caps are **per person**; `no_of_people` scales the allowed total.

Initial policy caps:

| Category | `JUNIOR` | `SENIOR` | `MANAGER` | `DIRECTOR` |
| --- | ---: | ---: | ---: | ---: |
| `FOOD` | ₹250.00 | ₹250.00 | ₹250.00 | ₹250.00 |
| `CLIENT_MEAL` | ₹5,000.00 | ₹8,000.00 | ₹12,000.00 | ₹15,000.00 |
| `CAB_FUEL` | ₹3,000.00 | ₹6,000.00 | ₹10,000.00 | ₹12,000.00 |
| `TRAINING` | ₹2,000.00 | ₹4,000.00 | ₹8,000.00 | ₹10,000.00 |
| `BUSINESS` | ₹4,000.00 | ₹7,000.00 | ₹12,000.00 | ₹15,000.00 |
| `MISC` | ₹1,500.00 | ₹2,500.00 | ₹4,000.00 | ₹5,000.00 |

Initial weekend flags:

| Category | `JUNIOR` | `SENIOR` | `MANAGER` | `DIRECTOR` |
| --- | :---: | :---: | :---: | :---: |
| `FOOD` | Yes | Yes | Yes | Yes |
| `CLIENT_MEAL` | No | No | Yes | Yes |
| `CAB_FUEL` | Yes | Yes | Yes | Yes |
| `TRAINING` | Yes | Yes | Yes | Yes |
| `BUSINESS` | No | Yes | Yes | Yes |
| `MISC` | No | No | Yes | Yes |

> **DIRECTOR exemption:** `DIRECTOR` is configured in `UNLIMITED_CAP_GRADES`, so `CATEGORY_CAP` and payable calculation apply **no expenditure cap** for `DIRECTOR` (`payable_amount` equals the claimed amount). Seeded `DIRECTOR` rows remain in `policy_limits`, and `SPLIT_TRANSACTION` currently still reads those rows because it does not check `is_uncapped_grade`.

> **Note:** Retired categories (`MEAL`, `TRAVEL`, `LODGING`, `SOFTWARE`, `OTHER`) are deleted by `seed.py` and replaced by the six categories above. Amounts **equal to** the cap are allowed; only amounts strictly **greater than** the cap trigger a violation.

## 3. Rule Weights (`RISK_SCORER`)

Source: `RULE_WEIGHTS` in `backend/app/scoring/risk_scorer.py`:

```python
RULE_WEIGHTS = {
    "CATEGORY_CAP": 40,
    "DUPLICATE_CLAIM": 40,
    "SPLIT_TRANSACTION": 50,
    "WEEKEND_SPEND": 10,
    "RESTRICTED_ITEM": 25,
    "AMOUNT_MISMATCH": 40,
    "DATE_MISMATCH": 35,
    "MERCHANT_MISMATCH": 20,
    "CATEGORY_MISMATCH": 10,
    "RECEIPT_UNVERIFIED": 25,
    "LATE_SUBMISSION": 10,
}
```

Unknown rule codes log a warning and score as `0`.

## 4. The registered policy rules

Registered in `build_default_engine()` (`backend/app/rules/engine.py`).

### Core Policy Rules

1. **`CATEGORY_CAP`** (`backend/app/rules/category_cap.py`)
   - **Severity:** `MEDIUM` (`HIGH` if policy row is missing) | **Weight:** `40`
   - Skips the check entirely when `is_uncapped_grade(grade)` is `True` (currently `DIRECTOR`).
   - Looks up `max_amount` for `(grade, category)` from `policy_limits`.
   - Defaults `no_of_people` to `1` if missing or `<= 0`.
   - Compares the claimed total with `max_amount * no_of_people`. Amounts equal to that total are allowed.
   - If no policy limit row exists for `(grade, category)`, fires a `HIGH` violation (*"No policy limit configured..."*).

2. **`DUPLICATE_CLAIM`** (`backend/app/rules/duplicate_claim.py`, `backend/app/repositories/expense_repository.py`)
   - **Severity:** `HIGH` | **Weight:** `40`
   - Checks all other non-`REJECTED` claims belonging to the **same employee**.
   - Fires if either matches:
     - **Same identity:** same `merchant_match_key(merchant)` + same `expense_date` + same `amount`.
     - **Same file:** same non-null SHA-256 `receipt_hash` (even if filename was changed).
   - Previously `REJECTED` claims do not count as duplicates.

3. **`SPLIT_TRANSACTION`** (`backend/app/rules/split_transaction.py`)
   - **Severity:** `HIGH` | **Weight:** `50`
   - Finds all non-`REJECTED` claims by the **same employee**, at the same `merchant_match_key(merchant)`, on the same `expense_date`.
   - Includes the current claim in both `count` and `total`.
   - Computes `effective_cap = max_amount * no_of_people` (defaults `no_of_people` to `1` if missing or `<= 0`).
   - Fires if `count >= 2` and `total > effective_cap`.

4. **`WEEKEND_SPEND`** (`backend/app/rules/weekend_spend.py`)
   - **Severity:** `LOW` | **Weight:** `10`
   - Fires if `expense_date` falls on Saturday or Sunday and `allow_weekend` is `False` for the employee's `(grade, category)`.

5. **`RESTRICTED_ITEM`** (`backend/app/rules/restricted_item.py`)
   - **Severity:** `MEDIUM` | **Weight:** `25`
   - Runs a case-insensitive whole-word regex search across `raw_text` and `merchant`.
   - Blocked keywords: `alcohol`, `beer`, `wine`, `whisky`, `whiskey`, `tobacco`, `cigarette`, `cigarettes`, `gift card`, `giftcard`.

6. **`LATE_SUBMISSION`**
   - **Severity:** `LOW` | **Weight:** `10`
   - Fires when the claimed date is 31–60 calendar days before today in India (UTC+05:30).
   - A future date or a date older than 60 days is rejected before the claim is saved.

### Receipt Cross-Check Rules

Source: `backend/app/rules/receipt_cross_check.py`.

7. **`AMOUNT_MISMATCH`**
   - **Severity:** `HIGH` | **Weight:** `40`
   - Fires when `parse_status == "PARSED"`, `parsed_amount` is present, and `amount != parsed_amount`.

8. **`DATE_MISMATCH`**
   - **Severity:** `HIGH` | **Weight:** `35`
   - Fires when `parse_status == "PARSED"`, `parsed_expense_date` is present, and `expense_date != parsed_expense_date`.

9. **`MERCHANT_MISMATCH`**
   - **Severity:** `MEDIUM` | **Weight:** `20`
   - Fires when `parse_status == "PARSED"`, `parsed_merchant` is present, and `merchant_match_key(merchant) != merchant_match_key(parsed_merchant)`.

10. **`CATEGORY_MISMATCH`**
   - **Severity:** `LOW` | **Weight:** `10`
   - Fires when `parse_status == "PARSED"`, `parsed_category` is present, and `category != parsed_category`.

11. **`RECEIPT_UNVERIFIED`**
    - **Severity:** `MEDIUM` | **Weight:** `25`
    - Fires when `parse_status == "FAILED"` (receipt was attached but could not be parsed; details were entered manually).

## 5. Risk Score & Decision

Source: `backend/app/scoring/risk_scorer.py` & `backend/app/services/expense_audit_service.py`:

- **Total risk score:** Sum of weights of all triggered rules, capped at `100` (`min(100, total)`).
- **Auto-approval:** claimed total at most ₹1,000, no rule violations, score 0, and a successfully parsed receipt whose amount and date match the claim. The reporting manager is notified.
- **Exempt MD (`MD` role with `manager_id = NULL`):** clean, receipt-verified claims are `AUTO_APPROVED` at any amount; non-clean or unverified claims go directly to `PENDING_FINANCE` (skipping manager review).
- **Otherwise:** `FLAGGED_FOR_AUDIT`, even when the score is 0 because the amount is above ₹1,000.
- **Reporting manager:** a clean claim up to ₹5,000 becomes `MANAGER_APPROVED`. A larger claim, or any claim with risk above 0, becomes `PENDING_FINANCE`.
- **Finance:** `FINANCE_APPROVED` or `REJECTED`.
- **Key rule:** AI never decides approval or rejection. Deterministic rules and the approval thresholds do.

# SOLUTION REQUIREMENTS
The solution must include:

Python 3.11+ with a clean project structure

Relational SQL database: PostgreSQL

Proper layered architecture

SOLID principles implementation

Clean Code practices

Unit tests (pytest) for rules and state transitions

Rule engine implementation

Approval state machine with audit log

AI integration with offline fallback

FastAPI backend (with Swagger docs), JWT authentication, and a basic React frontend UI

README with architecture diagram, setup, and demo steps

Git-based development workflow

# FUTURE SCOPE
The following capabilities are planned for future releases and are outside the current production scope:

- **Additional AI & OCR Providers:** Support for Groq, Ollama, and OpenAI behind the existing parser/summarizer interfaces, plus optional vision-based OCR (`GeminiVisionOcrReader`).
- **Extended Audit & Approval Controls:** Post-approval review workflows for auto-approved claims, mandatory employee explanations for high-risk claims, send-back/resubmission flows, approval delegation, and financial-year closing rules.
- **Richer Claim Models:** Multi-line expense claims, saved drafts, per diem and mileage allowances, multi-currency conversion, and payout/bank reconciliation.
- **Notifications & Communications:** Email delivery via a transactional outbox alongside in-app notifications.
- **Enterprise Governance & Security:** Effective-dated policy versioning, hash-chained audit logs, refresh-token cookies, login rate limiting, automated backups, and production deployment hardening.
