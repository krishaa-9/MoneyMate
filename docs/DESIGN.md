# Design Document – Personal Expense Manager

## 1. Problem Statement
People often lose track of where their money goes. This project provides a lightweight tool to record expenses, enforce monthly category budgets, and generate summaries.

## 2. Requirements

### Functional
| ID | Requirement |
|----|-------------|
| FR1 | User can add an expense (amount, category, description, date) |
| FR2 | User can view, filter and search expenses |
| FR3 | User can edit and delete an expense |
| FR4 | User can set a monthly budget per category |
| FR5 | System shows budget usage and flags overspending |
| FR6 | System generates category and monthly reports |
| FR7 | User can import/export data as CSV |

### Non-Functional
| ID | Requirement |
|----|-------------|
| NFR1 | Monetary values must be exact (integer cents) |
| NFR2 | CLI data persists in local SQLite; web accounts persist in PostgreSQL with per-user isolation |
| NFR3 | Invalid input yields clear errors, never a crash |
| NFR4 | CLI core uses the Python standard library; the web app uses Streamlit, PostgreSQL, Argon2, and email-validation dependencies |
| NFR5 | Core logic covered by automated tests |

## 3. Use Cases
- **UC1 Record expense** – User → `add` → system validates → stores → confirms.
- **UC2 Review spending** – User → `list`/`report` → system queries and displays.
- **UC3 Control budget** – User → `budget set` → later `budget status` shows % used and OVER BUDGET alerts.
- **UC4 Backup data** – User → `export` / `import` CSV.

## 4. Architecture
The CLI and Streamlit UI are presentation layers over shared services. CLI data uses local SQLite; authenticated web sessions use PostgreSQL. Web queries are scoped to the signed-in user and PostgreSQL row-level security enforces the same ownership boundary.

## 5. Database Design (ER Diagram)

```mermaid
erDiagram
    USERS {
        int id PK
        string full_name
        string email UK
        string password_hash
        datetime created_at
    }
    EXPENSES {
        int id PK
        int user_id FK
        int amount_cents
        string category
        string description
        string date
        string created_at
    }
    BUDGETS {
        int user_id PK, FK
        string category PK
        int monthly_limit_cents
    }
    USERS ||--o{ EXPENSES : owns
    USERS ||--o{ BUDGETS : owns
    BUDGETS ||--o{ EXPENSES : "limits by category and month"
```

## 6. Class Diagram

```mermaid
classDiagram
    class ExpenseManager {
        +add_expense()
        +update_expense()
        +delete_expense()
        +list_expenses()
        +set_budget()
        +budget_status()
        +summary_by_category()
        +monthly_totals()
        +export_csv()
        +import_csv()
    }
    class AuthService {
        +register()
        +authenticate()
    }
    class User {
        +id
        +full_name
        +email
    }
    class Expense {
        +id
        +amount_cents
        +category
        +description
        +date
    }
    class BudgetStatus {
        +category
        +limit_cents
        +spent_cents
        +percent_used()
        +exceeded()
    }
    ExpenseManager ..> Expense : creates
    ExpenseManager ..> BudgetStatus : creates
    AuthService ..> User : verifies
```

## 7. Key Design Decisions
- **Integer cents** instead of floats: `0.1 + 0.2 != 0.3` in floating point; cents avoid rounding drift.
- **SQLite**: serverless, ships with Python, ACID-safe.
- **Categories normalised to lowercase** so "Food" and "food" aren't split.
- **Parameterised SQL** everywhere to prevent SQL injection.
- **Argon2id password hashes** and PostgreSQL row-level security protect user accounts and financial records.

## 8. Test Plan
| Area | Tests |
|------|-------|
| Validation | invalid amounts, dates, empty category |
| CRUD | add/get/update/delete, not-found error |
| Filtering | category, month, keyword, date range |
| Budgets | overspend detection, month isolation, overwrite limit |
| Reports | category ranking, monthly totals |
| Precision | repeated 0.10 additions equal exactly 0.30 |
| I/O | CSV round-trip with commas in text |
| CLI | end-to-end add/list/delete and error exit code |
| Authentication | Argon2 hashing, invalid credentials, duplicate and invalid registration |
| Account isolation | Expense, budget, report, and cross-account record separation |

Run: `pytest -v`.
