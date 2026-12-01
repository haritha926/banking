# Digital Wallet & Settlement Simulator

A role-based, full-stack financial simulation platform built with **React**, **Vite**, **Django REST Framework**, and **PostgreSQL**. It demonstrates how customers initiate digital wallet payments, how operations administrators simulate payment clearing and double-entry ledger posting, and how merchants track payable balances and simulated settlement batches.

> **Simulation Notice:** This project is an educational and assessment simulator. No real money, external payment gateways, or live bank transfers are executed.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Technologies Used](#2-technologies-used)
3. [Architecture & Folder Structure](#3-architecture--folder-structure)
4. [Role-Based Portals](#4-role-based-portals)
5. [Payment Processing Workflow](#5-payment-processing-workflow)
6. [Double-Entry Ledger Design](#6-double-entry-ledger-design)
7. [Settlement Simulation Workflow](#7-settlement-simulation-workflow)
8. [Environment Variables Configuration](#8-environment-variables-configuration)
9. [Backend Installation & Setup](#9-backend-installation--setup)
10. [Frontend Installation & Setup](#10-frontend-installation--setup)
11. [Running the Application Locally](#11-running-the-application-locally)
12. [Demo Credentials](#12-demo-credentials)
13. [API Endpoints Reference](#13-api-endpoints-reference)
14. [Current Status & Known Limitations](#14-current-status--known-limitations)

---

## 1. Project Overview

The **Digital Wallet & Settlement Simulator** separates responsibilities across three dedicated portals backed by a single PostgreSQL database and REST API:

- **Customers** log in with their mobile number and PIN, view their wallet balance (`LRD`), choose a registered merchant, and pay for **Food** or **Water**.
- **Merchants** log in with their Merchant ID and PIN to monitor incoming payments (auto-refreshed every 5 seconds), track payable balances, and inspect settlement batch history.
- **Administrators / Operations** log in to process pending payment callbacks (`SUCCESS` or `FAILED`), inspect balanced double-entry ledger records, group eligible transactions into simulated settlement batches, and run financial reconciliation checks.

All role checks, balance updates, and duplicate-prevention locks are enforced on the **backend** inside atomic PostgreSQL transactions.

---

## 2. Technologies Used

### Frontend
- **React (`19.3.1`)** & **Vite (`8.4.0`)** — Single-page application and build tooling
- **React Router DOM (`7.18.7`)** — Role-protected portal routing
- **Axios (`1.21.1`)** — Centralized HTTP client with token authentication interceptors
- **Lucide React (`1.85.0`)** — UI icons
- **CSS** — Custom responsive banking dashboard theme (`Frontend/src/styles/theme.css`)

### Backend & Database
- **Python** & **Django (`6.1.3`)** — Web framework, ORM, and migrations
- **Django REST Framework (`3.18.3`)** — REST APIs, serializers, and `TokenAuthentication`
- **django-cors-headers (`4.9.0`)** — Cross-origin resource sharing for the React client
- **PostgreSQL** (`psycopg 3.3.9` / `psycopg-binary`) — Relational database with `DecimalField` precision and database constraints

---

## 3. Architecture & Folder Structure

### High-Level Architecture

```text
React + Vite Frontend (http://localhost:5173)
  ├── AuthContext (Token stored in localStorage, verified via /api/auth/me/)
  ├── ProtectedRoute (Redirects mismatched or unauthenticated users)
  └── Axios API Client (Attaches Authorization: Token <key>)
          │
          ▼  HTTP / JSON (CORS enabled)
Django REST Framework Backend (http://localhost:8000/api/)
  ├── Role Permissions (IsCustomer, IsMerchant, IsAdminRole)
  ├── Atomic Services (transaction.atomic + select_for_update row locks)
  └── Modular Apps: accounts, wallet, payments, ledger, settlements
          │
          ▼  psycopg
PostgreSQL Database (banking_db)
```

### Repository Folder Structure

```text
banking/
├── .gitignore
├── README.md
├── Backend/
│   ├── .env.example              # Backend environment template
│   ├── manage.py
│   ├── requirements.txt          # Python dependencies
│   ├── config/
│   │   ├── settings.py           # DB, DRF TokenAuth, CORS, env loader
│   │   ├── urls.py               # Root API routing
│   │   ├── asgi.py
│   │   └── wsgi.py
│   ├── accounts/                 # UserProfile, Merchant, auth & merchant APIs
│   │   ├── models.py             # UserProfile & Merchant models
│   │   ├── permissions.py        # IsCustomer, IsMerchant, IsAdminRole
│   │   ├── serializers.py        # Login validation & user summary
│   │   ├── views.py              # LoginView, LogoutView, MeView
│   │   ├── merchant_views.py     # MerchantOverviewView
│   │   ├── urls.py               # /api/auth/*
│   │   ├── merchant_urls.py      # /api/merchant/*
│   │   ├── tests.py              # Auth unit tests
│   │   └── management/commands/
│   │       └── seed_demo_data.py # Seeds demo Customer, Merchant, Admin
│   ├── wallet/                   # Customer wallet balance & summary
│   │   ├── models.py             # Wallet (balance >= 0 constraint)
│   │   ├── serializers.py
│   │   ├── views.py              # CustomerWalletView
│   │   └── urls.py               # /api/wallet/*
│   ├── payments/                 # Payment initiation & atomic processing
│   │   ├── models.py             # Payment (PROVIDER_PENDING / LEDGER_POSTED / FAILED)
│   │   ├── serializers.py
│   │   ├── services.py           # process_payment() atomic service
│   │   ├── views.py              # CustomerPaymentListCreateView
│   │   ├── urls.py               # /api/customer/payments/*
│   │   └── tests.py              # Workflow & role-isolation tests
│   ├── ledger/                   # Double-entry accounting journal
│   │   ├── models.py             # LedgerEntry (DEBIT / CREDIT)
│   │   ├── serializers.py
│   │   └── views.py              # AdminLedgerListView
│   └── settlements/              # Settlement batches & reconciliation
│       ├── models.py             # SettlementBatch, SettlementTransaction, ReconciliationRecord
│       ├── serializers.py
│       ├── services.py           # create_settlement_batch() atomic service
│       ├── views.py              # Admin dashboard, payments, settlements, reconciliation
│       ├── urls.py               # /api/operations/*
│       └── tests.py              # Settlement & reconciliation tests
└── Frontend/
    ├── .env.example              # Frontend environment template
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx               # Router & role-guarded routes
        ├── main.jsx
        ├── index.css
        ├── styles/
        │   └── theme.css         # Responsive banking UI styles
        ├── context/
        │   ├── AuthContext.jsx   # Session state & /api/auth/me/ check
        │   └── useAuth.js        # useAuth hook
        ├── services/
        │   ├── api.js            # Axios instance & endpoint helpers
        │   └── formatters.js     # Currency, date/time & route helpers
        ├── components/
        │   ├── AlertBanner.jsx
        │   ├── ConfirmModal.jsx
        │   ├── DashboardLayout.jsx
        │   ├── EmptyState.jsx
        │   ├── ProtectedRoute.jsx
        │   ├── StatCard.jsx
        │   └── StatusBadge.jsx
        └── pages/
            ├── Login.jsx             # Common login with portal tabs
            ├── CustomerDashboard.jsx # /customer/dashboard
            ├── MerchantDashboard.jsx # /merchant/dashboard
            └── AdminDashboard.jsx    # /admin/dashboard
```

---

## 4. Role-Based Portals

### A. Customer Portal (`/customer/dashboard`)
- Displays customer name, mobile number, formatted Wallet ID (`WAL-0001`), available wallet balance, total transactions, successful payments, and pending payments.
- Allows initiating **Food** or **Water** payments to a selected registered merchant with client-side and server-side amount/balance validation plus a confirmation modal.
- Displays a searchable, filterable transaction history showing Transaction ID (`PAY-...`), category, merchant, amount, date, time, status, and failure notes.

### B. Merchant Portal (`/merchant/dashboard`)
- Displays merchant business name, Merchant ID, POS status (`ACTIVE`), total payable balance, total incoming payments, pending count, and simulated settlement totals.
- Automatically polls `/api/merchant/overview/` every **5 seconds** so payments processed by Admin appear without manual page reloads.
- Separates incoming `PROVIDER_PENDING` payments, full searchable payment history, and settlement batch history (showing batch references, amounts, and included transactions).
- Only `LEDGER_POSTED` payments increase the merchant's `payable_balance`.

### C. Admin / Operations Portal (`/admin/dashboard`)
- **Dashboard:** Displays total customers, total merchants, total transactions, total payment volume, pending/posted/failed counts, merchant payables, settlement totals, and live ledger balance status (`BALANCED` / `UNBALANCED`).
- **Pending Payments:** Lists `PROVIDER_PENDING` payments with confirmation modals to simulate **Success** (`LEDGER_POSTED`) or **Failed** (`FAILED`).
- **All Payments:** Searchable and filterable by category (`FOOD`/`WATER`) and status.
- **Ledger Inspector:** Displays immutable double-entry ledger rows with explicit **Debit Amount** and **Credit Amount** columns and debit/credit equality check.
- **Settlements:** Lists eligible unsettled `LEDGER_POSTED` payments, creates `SETTLEMENT_SIMULATED_ONLY` batches, and displays batch history.
- **Reconciliation:** Compares posted payments, ledger debits/credits, merchant payables, and settled/unsettled amounts (`MATCHED`, `BALANCED`, `SIMULATED_ONLY`), highlights mismatches if any exist, and persists audit snapshots (`ReconciliationRecord`).

---

## 5. Payment Processing Workflow

1. **Payment Initiation (Customer):** Customer selects a merchant, chooses `FOOD` or `WATER`, enters a valid positive amount within their wallet balance, confirms in the modal, and submits `POST /api/customer/payments/`.
2. **Pending State:** The backend creates a `Payment` record with status `PROVIDER_PENDING`. Neither the customer's `Wallet.balance` nor the merchant's `payable_balance` changes yet.
3. **Operations Decision (Admin):** Admin reviews the pending payment and calls `POST /api/operations/payments/<payment_id>/process/` inside `transaction.atomic()` with `select_for_update()` row locking:
   - **If `outcome = "SUCCESS"`:**
     - Verifies the customer wallet has sufficient funds.
     - Debits `Wallet.balance` and credits `Merchant.payable_balance`.
     - Updates `Payment.status` to `LEDGER_POSTED`.
     - Inserts two balanced `LedgerEntry` rows (`DEBIT` and `CREDIT`).
   - **If `outcome = "FAILED"`:**
     - Updates `Payment.status` to `FAILED` with an optional `failure_reason`.
     - Leaves wallet and merchant balances untouched and creates zero ledger entries.
4. **Duplicate Prevention:** Because `process_payment()` locks the `Payment` row and rejects any status other than `PROVIDER_PENDING`, a payment can never be processed twice.

---

## 6. Double-Entry Ledger Design

Every successful (`LEDGER_POSTED`) payment generates **two matching rows** in `ledger_ledgerentry` within the same atomic database transaction as the balance updates:

| Entry | `entry_type` | `account_type` | `account_reference` | Effect |
| --- | --- | --- | --- | --- |
| Row 1 | `DEBIT` | `CUSTOMER_WALLET` | Customer username/phone | Records funds leaving the customer wallet |
| Row 2 | `CREDIT` | `MERCHANT_PAYABLE` | Merchant `merchant_id` | Records payable obligation owed to the merchant |

Key accounting safeguards in `Backend/ledger/models.py`:
- All monetary columns use `DecimalField(max_digits=14, decimal_places=2)` — floating-point arithmetic is never used.
- A database check constraint (`ledger_entry_amount_positive`) forbids zero or negative entries.
- A unique constraint (`unique_payment_ledger_entry_type` on `(payment, entry_type)`) ensures a payment can have at most one `DEBIT` and one `CREDIT` entry.
- The Ledger Inspector and Reconciliation endpoints verify that `SUM(DEBIT) == SUM(CREDIT)`.

---

## 7. Settlement Simulation Workflow

1. Admin opens the **Settlements** tab, which queries `GET /api/operations/settlements/eligible/`. Only payments with `status = LEDGER_POSTED` and no linked `SettlementTransaction` appear.
2. Admin selects one or more eligible payments and submits `POST /api/operations/settlements/`.
3. `create_settlement_batch()` locks the `Merchant` and selected `Payment` rows inside `transaction.atomic()`:
   - Rejects any `PROVIDER_PENDING` or `FAILED` payment.
   - Rejects any payment already linked to a `SettlementTransaction`.
   - Creates a `SettlementBatch` with a unique `SET-...` reference, calculated `total_amount`, `transaction_count`, and status **`SETTLEMENT_SIMULATED_ONLY`**.
   - Creates `SettlementTransaction` records for each included payment.
4. **Duplicate Settlement Prevention:** `SettlementTransaction.payment` is a `OneToOneField`, creating a PostgreSQL `UNIQUE` constraint that makes it impossible for any payment to belong to more than one batch.
5. No actual bank transfer is executed; `Merchant.payable_balance` reflects total ledger-posted earnings while settled vs. unsettled portions are tracked separately.

---

## 8. Environment Variables Configuration

Never commit `.env` files containing real secrets or database passwords. Both `.gitignore` and the repository layout keep local secrets out of version control.

### Backend (`Backend/.env.example`)
Copy `Backend/.env.example` to `Backend/.env` and fill in your local values:

```env
SECRET_KEY=replace-with-a-strong-random-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=banking_db
DB_USER=postgres
DB_PASSWORD=your-postgres-password
DB_HOST=localhost
DB_PORT=5432
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

`Backend/config/settings.py` automatically reads `Backend/.env` on startup if the file exists (and falls back to OS environment variables in production).

### Frontend (`Frontend/.env.example`)
Copy `Frontend/.env.example` to `Frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000/api
```

---

## 9. Backend Installation & Setup

### Prerequisites
- Python 3.12+ (installed locally with virtual environment support)
- PostgreSQL running on `localhost:5432`

### Step 1: Create the PostgreSQL Database
Open `psql` or pgAdmin and create the database:

```sql
CREATE DATABASE banking_db;
```

### Step 2: Create Virtual Environment & Install Dependencies
```powershell
cd Backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```
*(On macOS/Linux: `source venv/bin/activate`)*

### Step 3: Configure Environment & Run Migrations
```powershell
copy .env.example .env
# Edit .env and set your local DB_PASSWORD and SECRET_KEY
python manage.py migrate
python manage.py seed_demo_data
```

`seed_demo_data` is safe to re-run and creates the three demo accounts with hashed passwords plus a `500.00 LRD` wallet for the demo customer.

---

## 10. Frontend Installation & Setup

### Prerequisites
- Node.js 20+ and `npm`

```powershell
cd Frontend
npm install
copy .env.example .env
```

*(Note: On Windows PowerShell, if `npm` scripts are blocked by execution policy, use `npm.cmd` instead of `npm`, e.g. `npm.cmd install`.)*

---

## 11. Running the Application Locally

Start both servers in separate terminals:

**Terminal 1 — Django Backend (`http://localhost:8000`):**
```powershell
cd Backend
.\venv\Scripts\python.exe manage.py runserver
```

**Terminal 2 — React + Vite Frontend (`http://localhost:5173`):**
```powershell
cd Frontend
npm.cmd run dev
```

Open **`http://localhost:5173`** in your browser. (Opening `http://localhost:8000/` directly only shows the API health JSON message, because the React interface is served on port `5173`.)

### Running Tests & Checks
```powershell
# Backend integration tests (runs against PostgreSQL test database)
cd Backend
.\venv\Scripts\python.exe manage.py test accounts payments settlements

# Frontend lint & production build check
cd Frontend
npm.cmd run lint
npm.cmd run build
```

---

## 12. Demo Credentials

| Role | Identifier | PIN / Password | Landing Route | Initial Balance |
| --- | --- | --- | --- | --- |
| **Customer** | `+231770000001` | `1234` | `/customer/dashboard` | `500.00 LRD` Wallet |
| **Merchant** | `mer_demo_001` | `1234` | `/merchant/dashboard` | `0.00 LRD` Payable |
| **Admin / Operations** | `admin` | `admin123` | `/admin/dashboard` | N/A |

All passwords and PINs are stored securely in PostgreSQL using Django's `set_password()` hashing, and all login requests are verified against the database by the backend API.

---

## 13. API Endpoints Reference

All endpoints except `/`, `/api/`, and `/api/auth/login/` require the HTTP header:

```http
Authorization: Token <your-token>
```

### Health & Authentication (`accounts`)
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/` and `/api/` | Public | API health check message |
| `POST` | `/api/auth/register/` | Public | Register a new `CUSTOMER` (creates `Wallet` with `500.00 LRD` simulated starter balance) or `MERCHANT` account in PostgreSQL |
| `POST` | `/api/auth/login/` | Public | Authenticate by `portal` (`CUSTOMER`/`MERCHANT`/`ADMIN`), `identifier`, and `password`; returns DRF token & user summary |
| `POST` | `/api/auth/logout/` | Authenticated | Deletes the caller's current DRF auth token |
| `GET` | `/api/auth/me/` | Authenticated | Returns server-verified user profile and role |

### Customer Portal (`wallet`, `payments`)
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/wallet/` | Customer only | Returns wallet ID, balance, currency, payment summary counts, and registered merchants list |
| `GET` | `/api/customer/payments/` | Customer only | Lists the authenticated customer's own payment history |
| `POST` | `/api/customer/payments/` | Customer only | Creates a new `FOOD` or `WATER` payment in `PROVIDER_PENDING` status |

### Merchant Portal (`accounts`)
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/merchant/overview/` | Merchant only | Returns merchant profile, `pos_status`, `payable_balance`, incoming pending payments, full payment history, and settlement batch history |

### Admin / Operations Portal (`settlements`, `ledger`)
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/operations/dashboard/` | Admin only | Returns customer/merchant/transaction counts, volumes, wallet/payable totals, settlement totals, and ledger balance status |
| `GET` | `/api/operations/accounts/` | Admin only | Lists all registered customers (username, phone, wallet balance, status) and merchants (name, merchant ID, payable balance, status) |
| `GET` | `/api/operations/payments/` | Admin only | Lists all payments; supports optional `?status=PROVIDER_PENDING|LEDGER_POSTED|FAILED` query filter |
| `POST` | `/api/operations/payments/<payment_id>/process/` | Admin only | Simulates payment outcome (`{ "outcome": "SUCCESS" | "FAILED", "failure_reason": "..." }`) atomically |
| `GET` | `/api/operations/ledger/` | Admin only | Lists all `LedgerEntry` rows with debit/credit totals and `is_balanced` flag |
| `GET` | `/api/operations/settlements/eligible/` | Admin only | Lists unsettled `LEDGER_POSTED` payments eligible for settlement (optional `?merchant_id=`) |
| `GET` | `/api/operations/settlements/` | Admin only | Lists all `SettlementBatch` records and nested `SettlementTransaction` items |
| `POST` | `/api/operations/settlements/` | Admin only | Creates a `SETTLEMENT_SIMULATED_ONLY` batch (`{ "merchant_id": "...", "payment_ids": [...], "notes": "..." }`) |
| `GET` | `/api/operations/reconciliation/` | Admin only | Computes live reconciliation checks (`MATCHED`/`BALANCED`/`SIMULATED_ONLY`) and returns saved history |
| `POST` | `/api/operations/reconciliation/` | Admin only | Runs reconciliation checks and saves a `ReconciliationRecord` snapshot to PostgreSQL |

---

## 14. Current Status & Known Limitations

### Implemented & Verified
- All three role-based portals (`/customer/dashboard`, `/merchant/dashboard`, `/admin/dashboard`) are implemented and connected to PostgreSQL via DRF APIs.
- Automated backend tests (`manage.py test accounts payments settlements`) verify authentication, role isolation (`403`), `PROVIDER_PENDING` initiation, atomic `SUCCESS`/`FAILED` simulation, double-entry ledger balance, duplicate payment/settlement prevention, merchant overview, and reconciliation checks.
- Frontend linting (`oxlint`) passes with `0` errors and `vite build` succeeds.

### Known Limitations
- **Simulated Payouts Only:** Settlement batches strictly remain `SETTLEMENT_SIMULATED_ONLY`; no external banking APIs or payment gateways are integrated.
- **Admin Provisioning & Wallet Top-Up UI:** Customers and Merchants can register via `/api/auth/register/` (and the Sign Up tab on the Login page), while Admin accounts are provisioned internally (`seed_demo_data` or `createsuperuser`) for security; there is no separate wallet top-up endpoint/screen.
- **Single Seeded Currency:** The demo wallet uses `LRD` without multi-currency conversion.
- **Token Lifecycle:** Uses standard DRF `TokenAuthentication` (tokens persist until explicit logout rather than expiring/refreshing via JWT).
- **Production Serving:** `requirements.txt` contains development dependencies; for cloud deployment (e.g., Render/Railway), install a WSGI server such as `gunicorn` (and `whitenoise` if serving static files from Django) and configure production environment variables (`DEBUG=False`, strong `SECRET_KEY`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`).
