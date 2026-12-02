# MoneyMate

![CI](https://github.com/krishaa-9/MoneyMate/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

MoneyMate tracks expenses, monthly category budgets, and spending reports. It includes a Python CLI and a Streamlit dashboard, both backed by the same SQLite-based business logic.

## Features

- Add, edit, delete, filter, and search expenses
- Set and monitor monthly category budgets
- Dashboard metrics for total and monthly spending, remaining budget, and expense counts
- Interactive monthly and category spending charts
- Import and export CSV files
- Integer-cent accounting to avoid floating-point money errors
- A sample, session-isolated browser workspace for public demonstrations
- Existing command-line interface and automated tests

## Local setup

Requires Python 3.9 or newer.

```bash
git clone https://github.com/krishaa-9/MoneyMate.git
cd MoneyMate
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

### Start the web app

```bash
streamlit run streamlit_app.py
```

The browser app starts with sample expenses and budgets. It stores data in an in-memory SQLite database scoped to the current Streamlit session; each visitor gets a separate workspace. Data is temporary and is cleared when that session ends. Use the Expenses page to download a CSV backup before leaving. The public demo is not intended for sensitive financial records.

### Use the CLI

The CLI remains available and stores data persistently in `~/.expense_manager/expenses.db` by default. Choose another database with `--db`.

```bash
python -m expense_manager --help
python -m expense_manager add 45.50 groceries -d "Weekly shop"
python -m expense_manager list
python -m expense_manager budget set groceries 400
python -m expense_manager report
```

See the CLI help and [docs/DESIGN.md](docs/DESIGN.md) for additional commands and architecture notes.

### Run tests

```bash
python -m pytest -v
```

## Deploy to Streamlit Community Cloud

1. Push this project to a GitHub repository you control.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app and select the repository, branch, and `streamlit_app.py` as the main file.
3. Deploy. No secrets or external database are required for the session-isolated demo.

The web app deliberately does not use the CLI's home-directory database: public visitors cannot read or modify each other's workspace. Browser data is ephemeral, so visitors should export CSV backups they want to retain. The CLI continues to use its normal local persistent SQLite database.

## Project layout

```text
streamlit_app.py       # Streamlit pages and session-scoped workspace
expense_manager/
  cli.py               # Command-line interface
  services.py          # Shared expense, budget, reporting, and CSV logic
  models.py            # Domain models and money helpers
  database.py          # SQLite schema and connection helper
tests/                 # Service and CLI tests
```

## License

MIT – see [LICENSE](LICENSE).
