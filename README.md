# MoneyMate

![CI](https://github.com/krishaa-9/MoneyMate/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

MoneyMate combines a multi-user Streamlit personal-finance app with the original Python CLI. The web app stores accounts, expenses, and monthly budgets in PostgreSQL. The CLI continues to use its local SQLite database.

## Features

- Argon2id password hashing, validated registration, login, logout, and idle session expiration
- User-scoped expenses, budgets, reports, and CSV import/export
- PostgreSQL row-level security plus user-scoped service queries
- Dashboard metrics, interactive category and monthly charts, and responsive dark-theme layouts
- Integer-cent accounting to avoid floating-point money errors
- Existing CLI and service test suite

## Requirements

- Python 3.9+
- PostgreSQL 14+ for the web app

Install the Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

## PostgreSQL setup

Create a dedicated, non-superuser role and database. For a self-managed PostgreSQL server, connect as an administrator with `psql` and run:

```sql
CREATE ROLE moneymate_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
CREATE DATABASE moneymate OWNER moneymate_app;
```

Set the role password with `\password moneymate_app` inside `psql` so the password is not embedded in shell history. A managed PostgreSQL provider can supply the database, user, password, host, and port instead. The app creates its `users`, `expenses`, `budgets`, indexes, and row-level-security policies on first startup. The database role must be allowed to create tables, indexes, and policies in the target database; do not use a superuser or a role with `BYPASSRLS`.

Use a URL-encoded password in the connection URL:

```text
postgresql://moneymate_app:URL_ENCODED_PASSWORD@DB_HOST:5432/moneymate?sslmode=require
```

### Local Streamlit Secrets

Create `.streamlit/secrets.toml` in the project root:

```toml
[database]
url = "postgresql://moneymate_app:URL_ENCODED_PASSWORD@DB_HOST:5432/moneymate?sslmode=require"
```

The `.streamlit/secrets.toml` file is ignored by Git. Keep it private and never commit database credentials. For local environments that inject environment variables, `DATABASE_URL` can be used instead.

### Streamlit Community Cloud

1. Create a PostgreSQL 14+ database and a dedicated non-superuser application role.
2. Deploy the repository in [Streamlit Community Cloud](https://share.streamlit.io/) with `streamlit_app.py` as the main file.
3. In the app's **Settings → Secrets**, add the same TOML configuration:

   ```toml
   [database]
   url = "postgresql://moneymate_app:URL_ENCODED_PASSWORD@DB_HOST:5432/moneymate?sslmode=require"
   ```

4. Restart the app. It creates the required tables and row-level-security policies automatically.

Every expense and budget is associated with its account. The application scopes queries by the authenticated account ID, and PostgreSQL row-level security independently enforces the same boundary. Login sessions are server-side and expire after 30 minutes of inactivity. Users should still sign out on shared devices.

## Run the web app

After configuring a PostgreSQL URL:

```bash
streamlit run streamlit_app.py
```

## Use the CLI

The CLI remains independent of the web app's account database. It stores data persistently in `~/.expense_manager/expenses.db` by default; select a different local SQLite file with `--db`.

```bash
python -m expense_manager --help
python -m expense_manager add 45.50 groceries -d "Weekly shop"
python -m expense_manager list
python -m expense_manager budget set groceries 400
python -m expense_manager report
```

## Tests

```bash
python -m pytest -v
```

The authentication and account-isolation tests use temporary SQLite databases. The production web application requires PostgreSQL.

## Project layout

```text
streamlit_app.py       # Authenticated Streamlit app and dashboard
expense_manager/
  auth.py              # Registration and Argon2 password verification
  postgres.py          # PostgreSQL schema, RLS, and connection adapter
  cli.py               # Original command-line interface
  services.py          # Expense, budget, reporting, and CSV logic
  database.py          # SQLite and PostgreSQL connection selection
tests/                 # CLI, service, authentication, and isolation tests
```

## License

MIT – see [LICENSE](LICENSE).
