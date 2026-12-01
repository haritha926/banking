# Digital Wallet & Settlement Simulator

A full-stack financial simulation platform built with **React (Vite)**, **Django REST Framework**, and **PostgreSQL**, implementing role-based portals, atomic payment processing, double-entry ledger accounting, simulated settlement batches, and automated reconciliation.

---

## Tech Stack

- **Frontend:** React 19, Vite, React Router DOM, Axios, Lucide React, CSS
- **Backend:** Python, Django 6, Django REST Framework, django-cors-headers, psycopg
- **Database:** PostgreSQL (`banking_db`)

---

## Project Structure

```text
banking/
├── Backend/
│   ├── accounts/          # UserProfile, Merchant, auth APIs, permissions, seed command
│   ├── wallet/            # Customer Wallet model & API
│   ├── payments/          # Payment model, customer payment APIs, atomic processing service
│   ├── ledger/            # Double-entry LedgerEntry model & admin journal API
│   ├── settlements/       # SettlementBatch, SettlementTransaction, operations & reconciliation APIs
│   ├── config/            # Django settings & URL routing
│   ├── .env.example       # Environment variable template (copy to .env)
│   ├── requirements.txt   # Python dependencies
│   └── manage.py
├── Frontend/
│   ├── src/
│   │   ├── components/    # Reusable UI components & ProtectedRoute
│   │   ├── context/       # AuthContext (server-verified session state)
│   │   ├── pages/         # Login, CustomerDashboard, MerchantDashboard, AdminDashboard
│   │   ├── services/      # Centralized Axios client & formatters
│   │   └── styles/        # Banking UI theme stylesheet
│   ├── .env.example       # Frontend API URL template
│   └── package.json
├── .gitignore
└── README.md
```

---

## Demo Credentials

Seeded via `python manage.py seed_demo_data`:

| Portal | Identifier | PIN / Password | Default Landing Route | Initial Balance |
| --- | --- | --- | --- | --- |
| **Customer** | `+231770000001` | `1234` | `/customer/dashboard` | `500.00 LRD` Wallet |
| **Merchant** | `mer_demo_001` | `1234` | `/merchant/dashboard` | `0.00 LRD` Payable |
| **Admin / Operations** | `admin` | `admin123` | `/admin/dashboard` | N/A |

---

## Core Business Workflows

### 1. Payment Workflow
1. Customer logs in with mobile number + PIN and submits a **Food** or **Water** payment.
2. Payment is created with status `PROVIDER_PENDING`. Neither customer wallet nor merchant balance changes yet.
3. Admin reviews pending payments and processes each payment once:
   - **Approve (`SUCCESS`)**: Inside `transaction.atomic()` with row locks (`select_for_update`), status changes to `LEDGER_POSTED`, customer wallet is debited, merchant payable balance increases, and two balanced `LedgerEntry` rows (`DEBIT` on `CUSTOMER_WALLET`, `CREDIT` on `MERCHANT_PAYABLE`) are recorded.
   - **Fail (`FAILED`)**: Status changes to `FAILED`; customer wallet and merchant payable balances are untouched and no ledger postings are created.
4. Duplicate processing is blocked at both service and database levels.

### 2. Settlement Workflow
- Admin selects unsettled `LEDGER_POSTED` payments to create a settlement batch.
- Batch status is always `SETTLEMENT_SIMULATED_ONLY` (no real bank transfers occur).
- Each payment has a `OneToOneField` constraint in `SettlementTransaction`, guaranteeing a payment can never belong to more than one batch.

### 3. Reconciliation
- Verifies that `Total Debits == Total Credits`, `Ledger Credits == Posted Payments`, `Merchant Payable == Posted Payments`, `Settled + Unsettled == Posted Payments`, and `0` ledger entries exist for pending/failed payments.

---

## Local Setup Instructions

### 1. PostgreSQL Database
Create a PostgreSQL database named `banking_db`:

```sql
CREATE DATABASE banking_db;
```

### 2. Backend Setup
```bash
cd Backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Update DB_PASSWORD and SECRET_KEY in .env
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

The backend API runs at `http://localhost:8000/api/`.

### 3. Frontend Setup
```bash
cd Frontend
npm install
copy .env.example .env
npm run dev
```

The frontend app runs at `http://localhost:5173`.

---

## Running Tests

Backend automated tests (tests auth, role permissions, payment workflow, double-entry ledger, duplicate prevention, settlement eligibility, and reconciliation):

```bash
cd Backend
python manage.py test accounts payments settlements
```

Frontend lint & build check:

```bash
cd Frontend
npm run lint
npm run build
```

---

## API Documentation

All protected endpoints require header: `Authorization: Token <token>`

### Authentication (`/api/auth/`)
- `POST /api/auth/login/` — Login with `{ portal, identifier, password }`
- `POST /api/auth/logout/` — Revoke current API token
- `GET /api/auth/me/` — Return authenticated user summary and role

### Customer (`/api/wallet/`, `/api/customer/payments/`)
- `GET /api/wallet/` — Get wallet balance and payment summary counts
- `GET /api/customer/payments/` — List customer's payment history
- `POST /api/customer/payments/` — Submit new Food/Water payment (`PROVIDER_PENDING`)

### Merchant (`/api/merchant/`)
- `GET /api/merchant/overview/` — Get payable balance, incoming pending payments, payment history, and settlement history

### Admin / Operations (`/api/operations/`)
- `GET /api/operations/dashboard/` — Operations metrics and ledger balance status
- `GET /api/operations/payments/?status=` — List all or filtered payments
- `POST /api/operations/payments/<id>/process/` — Process pending payment (`{ "outcome": "SUCCESS" | "FAILED", "failure_reason": "..." }`)
- `GET /api/operations/ledger/` — View double-entry ledger journal and debit/credit totals
- `GET /api/operations/settlements/eligible/` — List unsettled `LEDGER_POSTED` payments
- `GET /api/operations/settlements/` — List all simulated settlement batches
- `POST /api/operations/settlements/` — Create simulated settlement batch (`{ "merchant_id": "...", "payment_ids": [...], "notes": "..." }`)
- `GET /api/operations/reconciliation/` — Run live financial reconciliation checks and list audit history
- `POST /api/operations/reconciliation/` — Run and save a `ReconciliationRecord` audit snapshot to PostgreSQL

---

## GitHub & Deployment Notes

### Before Pushing to GitHub
- Confirm `.env` files (`Backend/.env`, `Frontend/.env`) are **not** tracked (`git status` should never show `.env`).
- Never commit `SECRET_KEY` or PostgreSQL passwords.

### Production Deployment Checklist
1. **Backend (e.g., Render / Railway / Fly.io + Managed PostgreSQL):**
   - Set environment variables: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS=your-api-domain.com`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `CORS_ALLOWED_ORIGINS=https://your-frontend-domain.com`.
   - Run `python manage.py migrate` and `python manage.py collectstatic --noinput`.
   - Serve with `gunicorn config.wsgi:application` (add `gunicorn` and `whitenoise` if serving Django static files in production).
2. **Frontend (e.g., Vercel / Netlify):**
   - Set `VITE_API_BASE_URL=https://your-api-domain.com/api`.
   - Build command: `npm run build`, output directory: `dist`.
