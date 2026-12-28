# Auditify

Expense claim intake and audit for employees, reporting managers, Finance, HR, and MD.

**Stack:** React, FastAPI, PostgreSQL

**Principle:** AI explains, rules decide.

## Architecture

The app has four layers:

1. **React** — employee, reporting-manager, Finance, HR, and MD screens. The UI calls FastAPI over HTTP and never opens a database connection.
2. **FastAPI** — thin routers for password login, claims, manager review, Finance review, HR, audit history, notifications, and reports. After login, the current user comes from a JWT.
3. **Policy and AI adapters** — receipt parsing, optional OCR, claimed-value rules, late-submission, receipt cross-check rules, risk scoring, the claim state machine, and audit summaries. Rules and approval thresholds decide status. AI only reads receipts and writes explanations.
4. **PostgreSQL** — organisation tables, employees, policy limits and change history, receipt uploads, expense claims, audit flags, and the claim audit log.

```mermaid
flowchart TD
  User[Employee, reporting manager, Finance, HR, MD] --> React[React UI]
  React --> FastAPI[FastAPI]
  FastAPI --> Adapters[Policy and AI adapters]
  Adapters --> Postgres[(PostgreSQL)]
  FastAPI --> Reports[Read-only reports]
  Reports --> Postgres
```

Full design: [docs/PROJ_Expense_Auditor_Architecture.html](docs/PROJ_Expense_Auditor_Architecture.html)

Roadmap and implementation plans:

- [docs/PROJ_Expense_Auditor_Roadmap.html](docs/PROJ_Expense_Auditor_Roadmap.html)
- [docs/PROJ-100_E01_Platform_Foundation_Implementation_Plan.md](docs/PROJ-100_E01_Platform_Foundation_Implementation_Plan.md)
- [docs/PROJ-200_E02_Intake_Parsing_Policy_Engine_Implementation_Plan.md](docs/PROJ-200_E02_Intake_Parsing_Policy_Engine_Implementation_Plan.md)
- [docs/PROJ-300_E03_Workflow_Audit_React_UI_Implementation_Plan.md](docs/PROJ-300_E03_Workflow_Audit_React_UI_Implementation_Plan.md)
- [docs/PROJ-400_E04_Analytics_Hardening_Demo_Implementation_Plan.md](docs/PROJ-400_E04_Analytics_Hardening_Demo_Implementation_Plan.md)
- [docs/PROJ-500_E05_Reimbursement_Finance_Review_Implementation_Plan.md](docs/PROJ-500_E05_Reimbursement_Finance_Review_Implementation_Plan.md)

## Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL
- Optional: Tesseract OCR for image receipts
- Optional: Gemini API key for `AI_MODE=gemini`

## Claim submission

Claim intake keeps three layers:

1. **Claimed values** — merchant, date, amount, category, No. of people, and description. These are what the employee submits.
2. **Receipt evidence** — file, hash, OCR text, and the parser’s extracted values, stored on the server.
3. **PolicyEngine** — claimed-value rules, late-submission, and receipt cross-check rules.

The browser never sends trusted parsed values. The server parses, stores the result, and uses that stored result at submit time.

1. Upload a `.jpg`, `.jpeg`, `.png`, `.webp`, or `.pdf` receipt. Click **Read receipt**.
2. `POST /api/receipts/parse` saves the file, hashes it, extracts text, and parses merchant, date, amount, and category.
3. If parse succeeds, the form pre-fills those fields. If parse fails, the file is kept, the API returns `200` with a warning, and the employee types the fields.
4. The employee reviews the fields, sets **No. of people**, and submits.
5. `POST /api/claims` sends `receipt_id` plus claimed fields. The server loads the stored receipt, copies claimed values onto the claim, then runs policy rules. A future date or a date older than 60 days is blocked. A date 31–60 days old is saved with `LATE_SUBMISSION`.

Paste text is not shown on the employee or manager submit forms. Backend tests can still parse receipt text through the JSON parse endpoint. If **Read receipt** is clicked with no file, the form shows: `Attach a receipt file before reading the receipt.`

Categories: Cab or fuel (`CAB_FUEL`), Food (`FOOD`), Client Lunch/Dinner (`CLIENT_MEAL`), Certification & Training (`TRAINING`), Business (`BUSINESS`), Miscellaneous (`MISC`). Caps are per person. FOOD starts at ₹250 per person. Weekend `CAB_FUEL` and `FOOD` are allowed. Each new claim stores claimed amount, payable amount, and the reimbursement reason.

Existing rules on claimed values: `CATEGORY_CAP`, `DUPLICATE_CLAIM`, `SPLIT_TRANSACTION`, `WEEKEND_SPEND`, `RESTRICTED_ITEM`, `LATE_SUBMISSION`.

Receipt rules, only when a receipt is attached:

| Rule | When it fires | Severity | Weight |
| --- | --- | --- | --- |
| `AMOUNT_MISMATCH` | claimed amount ≠ parsed amount | HIGH | 40 |
| `DATE_MISMATCH` | claimed date ≠ parsed date | HIGH | 35 |
| `MERCHANT_MISMATCH` | normalized merchant names differ | MEDIUM | 20 |
| `CATEGORY_MISMATCH` | claimed category ≠ parsed category | LOW | 10 |
| `RECEIPT_UNVERIFIED` | receipt saved, parse failed | MEDIUM | 25 |

If parse failed, mismatch rules are skipped and `RECEIPT_UNVERIFIED` fires. Score stays `min(100, sum of weights)`. A clean, successfully parsed claim up to ₹1,000 becomes `AUTO_APPROVED` and notifies the reporting manager. Every other claim becomes `FLAGGED_FOR_AUDIT`. A clean claim above ₹1,000 can have score 0. The reporting manager can approve a clean claim up to ₹5,000. A larger or risky claim goes to Finance. Claim detail shows claimed values beside receipt values.

Hybrid intake: [PROJ-407 in the E04 plan](docs/PROJ-400_E04_Analytics_Hardening_Demo_Implementation_Plan.md). Date rules, reimbursement limits, and Finance review: [E05 plan](docs/PROJ-500_E05_Reimbursement_Finance_Review_Implementation_Plan.md).

## Backend setup

From the repo root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` for your local PostgreSQL password. Do not commit `.env`.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL URL. Use the `postgresql+psycopg://` dialect. Example: `postgresql+psycopg://postgres:postgres@localhost:5432/expense_auditor` |
| `AI_MODE` | `offline`, `gemini`, `groq`, or `ollama`. Demo-safe default is `offline`. |
| `GEMINI_API_KEY` | Required only when `AI_MODE=gemini`. Leave empty for offline demos. |
| `CORS_ORIGINS` | Comma-separated React origins. Default: `http://localhost:5173,http://127.0.0.1:5173` |
| `JWT_SECRET` | Secret used to sign login tokens. Set a local value. Do not commit it. |
| `JWT_EXPIRE_MINUTES` | Token lifetime. Default: `60`. |
| `TESSERACT_CMD` | Full path to `tesseract.exe` when OCR is installed. |
| `UPLOAD_DIR` | Folder for uploaded receipts. Default: `uploads` |

`GEMINI_MODEL`, `API_HOST`, `API_PORT`, and `MAX_UPLOAD_MB` are also listed in `.env.example`.

### AI_MODE

| Value | Behavior |
| --- | --- |
| `offline` | Regex parser and template summaries. Use this for demos and pytest. |
| `gemini` | Gemini parser and summarizer when `GEMINI_API_KEY` is set. Invalid or failed AI output falls back to regex and the template summary. |
| `groq` | Not wired this week. The API uses the regex parser. |
| `ollama` | Not wired this week. The API uses the regex parser. |

Restart the API after changing `AI_MODE`.

## Database setup

Create the database. Adjust the user if your local install is different:

```powershell
psql -U postgres -c "CREATE DATABASE expense_auditor;"
```

Set `DATABASE_URL` in `backend/.env`, then initialize tables and seed from `backend/` with the venv active:

```powershell
python -m scripts.init_db
python -m scripts.seed
```

Both commands are safe to run more than once. `init_db` creates missing tables, adds hybrid claim columns, and applies E05 migrations when they are absent. Seed remaps retired categories onto the six current types. After seed, run `python -m scripts.create_hr_admin` if no active `HR_ADMIN` exists.

If you own the local database and leftover demo claims would confuse totals, reset it:

```powershell
psql -U postgres -c "DROP DATABASE IF EXISTS expense_auditor;"
psql -U postgres -c "CREATE DATABASE expense_auditor;"
python -m scripts.init_db
python -m scripts.seed
```

Seeded accounts (10 employees, 24 policy limits). Every demo account uses password `DemoPass123!`.

| id | name | email | grade | department | reports to |
| --- | --- | --- | --- | --- | --- |
| 1 | System Actor | `system@company.com` | MANAGER | SYSTEM | — |
| 101 | Ananya Rao | `e101@company.com` | JUNIOR | Engineering | 202 |
| 102 | Rahul Mehta | `e102@company.com` | JUNIOR | Sales | 201 |
| 103 | Priya Nair | `e103@company.com` | SENIOR | Engineering | 202 |
| 104 | Vikram Shah | `e104@company.com` | SENIOR | Finance | 201 |
| 201 | Meera Kapoor | `e201@company.com` | MANAGER | Finance | 401 |
| 202 | Arjun Iyer | `e202@company.com` | MANAGER | Engineering | 401 |
| 301 | Kavya Menon | `e301@company.com` | SENIOR | Finance | 201 |
| 401 | Rohan Das | `e401@company.com` | DIRECTOR | Engineering | — |
| 501 | Nisha Verma | `e501@company.com` | SENIOR | HR | 401 |

`system@company.com` is reserved for automatic audit-log entries. Kavya Menon has the `FINANCE` role. Rohan Das has `MD`. Nisha Verma has `HR_ADMIN`. Department, grade, role, and reporting manager stay separate. `MANAGER` is not an assigned role.

Policy caps are per person. FOOD is ₹250 for every grade. Weekend `CAB_FUEL` and `FOOD` are allowed. `No. of people` is shown for every reimbursement type. A manager can edit an existing limit. Reseeding keeps edited limits.

## Start the API

From `backend/` with the venv active:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health: `http://127.0.0.1:8000/health`
- Database health: `http://127.0.0.1:8000/health/db`
- Login: `POST http://127.0.0.1:8000/api/auth/login`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

Test password login:

```powershell
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"e102@company.com\",\"password\":\"DemoPass123!\"}"
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"e201@company.com\",\"password\":\"DemoPass123!\"}"
```

Later API calls send `Authorization: Bearer <access_token>`. The current user comes from the token.

Report APIs are available to Finance. Send the JWT from a Finance login:

```powershell
curl "http://127.0.0.1:8000/api/reports/monthly-spend" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/api/reports/top-flags" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/api/reports/monthly-spend/export?format=csv" -H "Authorization: Bearer <access_token>"
```

Approved spend includes `AUTO_APPROVED`, `MANAGER_APPROVED`, and `FINANCE_APPROVED`, and sums payable amounts.

## Frontend setup

From the repo root, in a second terminal:

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. `frontend/.env` must set:

```
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Change that URL if the API is not on port 8000.

- Employee home: `/employee`
- Reporting-manager home: `/manager`
- Policy settings: `/manager/policy`
- Finance home: `/finance`
- Finance analytics: `/finance/analytics`
- HR home: `/hr`
- MD home: `/md`

## Tests

From `backend/` with the venv active:

```powershell
pytest
```

Database tests skip if PostgreSQL is down. Seed the database before running the full suite. Rule, state-machine, and parser tests force `AI_MODE=offline` and do not need a Gemini key.

## Receipt OCR (optional)

1. Install Tesseract, for example `winget install UB-Mannheim.TesseractOCR`.
2. Set `TESSERACT_CMD` in `backend/.env`, for example `C:\Program Files\Tesseract-OCR\tesseract.exe`.
3. Restart the API.

PDFs with a text layer do not need Tesseract. If a scan cannot be read, attach the file and enter the claim details manually.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| PostgreSQL is down | Start PostgreSQL, confirm `DATABASE_URL`, then open `http://127.0.0.1:8000/health/db`. |
| CORS error in the browser | `CORS_ORIGINS` must include `http://localhost:5173` and `http://127.0.0.1:5173`. Restart the API after editing `.env`. |
| Tesseract path | Set `TESSERACT_CMD` to the real `tesseract.exe` path. If OCR cannot read the image, attach the file and enter the claim details manually. |
| Port 8000 is in use | Start the API with `--port 8001` and set `VITE_API_BASE_URL=http://127.0.0.1:8001`. |
| Login fails | Run `python -m scripts.seed` from `backend/`. Demo password is `DemoPass123!`. Confirm `JWT_SECRET` is set. |
| Demo totals look wrong | Leftover claims from earlier runs can change duplicate, split, and spend totals. Reset the database only if you own it, then seed again. |
