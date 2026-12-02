import sqlite3

import pytest

from expense_manager.auth import AuthService
from expense_manager.services import ExpenseManager


def _create_multitenant_database(path):
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                category TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                date TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE budgets (
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                monthly_limit_cents INTEGER NOT NULL CHECK (monthly_limit_cents > 0),
                PRIMARY KEY (user_id, category)
            );
            """
        )


@pytest.fixture
def auth_setup(tmp_path):
    database_path = tmp_path / "accounts.db"
    _create_multitenant_database(database_path)
    auth = AuthService(str(database_path))
    return auth, database_path


def test_registration_hashes_password_and_authenticates(auth_setup):
    auth, database_path = auth_setup
    account = auth.register("  Ada   Lovelace ", "ADA@example.com", "a-very-long-password")
    with sqlite3.connect(database_path) as connection:
        stored_hash = connection.execute(
            "SELECT password_hash FROM users WHERE id=?", (account["id"],)
        ).fetchone()[0]

    assert account["full_name"] == "Ada Lovelace"
    assert account["email"] == "ada@example.com"
    assert stored_hash.startswith("$argon2id$")
    assert stored_hash != "a-very-long-password"
    assert auth.authenticate("ada@example.com", "a-very-long-password") == account
    assert auth.authenticate("ada@example.com", "incorrect-password") is None


def test_registration_rejects_duplicate_email_and_invalid_inputs(auth_setup):
    auth, _ = auth_setup
    auth.register("Ada Lovelace", "ada@example.com", "a-very-long-password")

    with pytest.raises(ValueError, match="already exists"):
        auth.register("Another Ada", "ADA@example.com", "a-different-long-password")
    with pytest.raises(ValueError, match="Full name"):
        auth.register("A", "other@example.com", "a-different-long-password")
    with pytest.raises(ValueError, match="valid email"):
        auth.register("Another Ada", "not-an-email", "a-different-long-password")
    with pytest.raises(ValueError, match="between 12 and 128"):
        auth.register("Another Ada", "other@example.com", "short")


def test_expenses_budgets_reports_and_csv_are_account_scoped(auth_setup, tmp_path):
    auth, database_path = auth_setup
    first_account = auth.register("First User", "first@example.com", "first-secure-password")
    second_account = auth.register("Second User", "second@example.com", "second-secure-password")
    first = ExpenseManager(database_path, user_id=first_account["id"])
    second = ExpenseManager(database_path, user_id=second_account["id"])
    try:
        owned_expense = first.add_expense("25.50", "Food", "private", "2026-01-05")
        second.add_expense("10.00", "Food", "separate", "2026-01-06")
        first.set_budget("food", "100")
        second.set_budget("food", "30")

        assert [expense.description for expense in first.list_expenses()] == ["private"]
        assert [expense.description for expense in second.list_expenses()] == ["separate"]
        assert first.total("2026-01") == 2550
        assert second.total("2026-01") == 1000
        assert first.budget_status("2026-01")[0].limit_cents == 10000
        assert second.budget_status("2026-01")[0].limit_cents == 3000
        assert first.summary_by_category("2026-01") == [("food", 2550)]
        assert second.summary_by_category("2026-01") == [("food", 1000)]
        assert first.monthly_totals(2026) == [("2026-01", 2550)]
        assert second.monthly_totals(2026) == [("2026-01", 1000)]

        with pytest.raises(KeyError):
            second.get_expense(owned_expense.id)
        with pytest.raises(KeyError):
            second.update_expense(owned_expense.id, amount="1.00")
        with pytest.raises(KeyError):
            second.delete_expense(owned_expense.id)

        first_export = tmp_path / "first.csv"
        second_export = tmp_path / "second.csv"
        assert first.export_csv(first_export) == 1
        assert second.export_csv(second_export) == 1
        assert "private" in first_export.read_text()
        assert "private" not in second_export.read_text()
    finally:
        first.close()
        second.close()
