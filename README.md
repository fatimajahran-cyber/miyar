# Miyar | معيار

A local-first, bilingual business-intelligence MVP for Libyan SMEs. It analyzes
only the columns present in the uploaded CSV/Excel file and keeps uploaded
business data in the account's private local SQLite database. Account, plan,
subscription, and payment-review metadata are stored locally in SQLite;
receipt files are kept in a private local data directory.

## Run locally

Use Python 3.10 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:MIYAR_ADMIN_EMAIL = "admin@example.com"
$env:MIYAR_ADMIN_PASSWORD = "use-a-long-unique-password"
python -m streamlit run app.py
```

On macOS/Linux, activate with `source .venv/bin/activate` and set the
environment variables using the shell's normal syntax. The administrator
account is created only on first run when both variables are set. If an account
with that email already exists, startup will not promote it to administrator.
Users can register from the sign-in screen. Do not reuse production credentials.

Optional configuration:

- `MIYAR_DATA_DIR`: local directory for SQLite and private receipt files
  (defaults to `./data`).

## Features

- English/Arabic labels and LTR/RTL page direction; responsive layout.
- CSV, XLS, and XLSX import, visible preview, schema/value checks, missing-value
  counts, cleaned CSV download, and explicit column mapping. Validated datasets
  and their mappings persist between sessions, with owner-scoped load and delete.
- Dashboard, sales, product, financial, and inventory views. Unavailable
  measures are identified rather than estimated.
- Evidence-linked observations, Plotly charts, and PDF summary export.
- User registration/login, admin-managed LYD plans, private bank-transfer
  receipt submission, and manual administrator approval/rejection. Plan prices
  are entered by an administrator; no prices are pre-populated.

## Validation

```powershell
python -m pytest -q
```

## MVP boundaries

This is a local MVP, not a production identity or internet-facing multi-tenant
deployment. Set a strong administrator password and restrict access to the host
and its `MIYAR_DATA_DIR`. SQLite is behind a repository boundary so a
PostgreSQL-backed implementation can replace it later. No payment gateway or
automatic receipt recognition is included.
