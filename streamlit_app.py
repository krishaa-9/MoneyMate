"""Streamlit interface for MoneyMate's session-isolated expense workspace."""
from datetime import date
from pathlib import Path
import tempfile

import pandas as pd
import plotly.express as px
import streamlit as st

from expense_manager.models import fmt
from expense_manager.services import ExpenseManager


st.set_page_config(
    page_title="MoneyMate",
    page_icon="💸",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { max-width: 1440px; padding-top: 2rem; padding-bottom: 3rem; }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #202b3c 0%, #151d2b 100%) !important;
        border: 1px solid #334155 !important;
        border-radius: 16px;
        padding: 18px 20px;
        min-height: 116px;
        box-shadow: 0 10px 24px rgba(0, 0, 0, .2);
        transition: border-color .2s ease, box-shadow .2s ease, transform .2s ease;
    }
    [data-testid="stMetric"]:hover {
        border-color: #6366f1 !important;
        box-shadow: 0 14px 28px rgba(0, 0, 0, .28);
        transform: translateY(-2px);
    }
    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] *,
    [data-testid="stMetricDelta"],
    [data-testid="stMetricDelta"] * {
        color: #cbd5e1 !important;
    }
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] * {
        color: #f8fafc !important;
        font-weight: 700;
    }
    div[data-testid="stSidebar"] { border-right: 1px solid #e8edf5; }
    .eyebrow { color: #64748b; font-size: .9rem; margin-bottom: .2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _shift_month(month: date, months_back: int) -> date:
    absolute_month = month.year * 12 + month.month - 1 - months_back
    year, zero_based_month = divmod(absolute_month, 12)
    return date(year, zero_based_month + 1, 1)


def _seed_demo(manager: ExpenseManager) -> None:
    today = date.today()
    samples = [
        (0, 2, "food", "Groceries", "82.45"),
        (0, 5, "transport", "Monthly transit pass", "54.00"),
        (0, 9, "dining", "Dinner with friends", "38.60"),
        (0, 13, "utilities", "Internet bill", "64.99"),
        (0, 18, "food", "Market and pantry", "46.20"),
        (1, 4, "transport", "Ride share", "18.75"),
        (1, 11, "shopping", "Household essentials", "72.30"),
        (2, 7, "dining", "Lunch", "24.50"),
    ]
    for months_back, day, category, description, amount in samples:
        month = _shift_month(today, months_back)
        if months_back == 0:
            day = min(day, today.day)
        expense_date = date(month.year, month.month, min(day, 28))
        manager.add_expense(amount, category, description, expense_date.isoformat())
    for category, amount in (
        ("food", "400"),
        ("transport", "180"),
        ("dining", "150"),
        ("utilities", "220"),
        ("shopping", "250"),
    ):
        manager.set_budget(category, amount)


def _replace_workspace(with_demo: bool) -> None:
    current = st.session_state.get("manager")
    if current is not None:
        current.close()
    manager = ExpenseManager(":memory:", check_same_thread=False)
    if with_demo:
        _seed_demo(manager)
    st.session_state["manager"] = manager
    st.session_state.pop("pending_delete_id", None)


if "manager" not in st.session_state:
    _replace_workspace(with_demo=True)

manager = st.session_state["manager"]


def _money(cents: int) -> str:
    return fmt(cents)


def _recent_months() -> list[str]:
    today = date.today()
    return [_shift_month(today, offset).strftime("%Y-%m") for offset in range(12)]


def _month_choices(expenses) -> list[str]:
    return sorted({expense.date[:7] for expense in expenses} | set(_recent_months()), reverse=True)


def _expense_table(expenses) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Date": expense.date,
                "Category": expense.category.title(),
                "Amount": _money(expense.amount_cents),
                "Description": expense.description,
                "ID": expense.id,
            }
            for expense in expenses
        ],
        columns=["Date", "Category", "Amount", "Description", "ID"],
    )


def _page_header(title: str, subtitle: str) -> None:
    st.markdown(f'<p class="eyebrow">MONEY MANAGEMENT</p><h1>{title}</h1>', unsafe_allow_html=True)
    st.caption(subtitle)


def _dashboard() -> None:
    _page_header("Your money, in focus.", "A clear view of your spending, budgets, and recent activity.")
    expenses = manager.list_expenses()
    months = _month_choices(expenses)
    selected_month = st.selectbox("Overview month", months, index=0, key="dashboard_month")
    month_expenses = manager.list_expenses(month=selected_month)
    statuses = manager.budget_status(selected_month)
    remaining = sum(status.remaining_cents for status in statuses)
    all_time_total = manager.total()

    metric_columns = st.columns(4)
    metric_columns[0].metric("Total expenses", _money(all_time_total))
    metric_columns[1].metric("Monthly spending", _money(manager.total(selected_month)))
    metric_columns[2].metric(
        "Remaining budget",
        _money(remaining) if statuses else "Not set",
        help="Combined remaining amount across category budgets for this month.",
    )
    metric_columns[3].metric(
        "Expenses",
        f"{len(expenses)}",
        delta=f"{len(month_expenses)} this month",
        delta_color="off",
    )

    st.divider()
    left, right = st.columns((1.5, 1))
    with left:
        st.subheader("Spending over time")
        selected_year = int(selected_month[:4])
        monthly = manager.monthly_totals(selected_year)
        if monthly:
            frame = pd.DataFrame(monthly, columns=["Month", "Spending"])
            frame["Spending"] = frame["Spending"] / 100
            chart = px.area(
                frame,
                x="Month",
                y="Spending",
                markers=True,
                color_discrete_sequence=["#4f46e5"],
            )
            chart.update_layout(
                margin=dict(l=8, r=8, t=16, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                yaxis_title="Amount",
                xaxis_title=None,
                hovermode="x unified",
            )
            st.plotly_chart(chart, use_container_width=True)
        else:
            st.info("Add an expense to start seeing your spending trend.")

    with right:
        st.subheader("This month's categories")
        categories = manager.summary_by_category(selected_month)
        if categories:
            category_frame = pd.DataFrame(categories, columns=["Category", "Amount"])
            category_frame["Amount"] = category_frame["Amount"] / 100
            chart = px.pie(
                category_frame,
                names="Category",
                values="Amount",
                hole=0.64,
                color_discrete_sequence=px.colors.qualitative.Prism,
            )
            chart.update_traces(textposition="inside", textinfo="percent")
            chart.update_layout(
                margin=dict(l=8, r=8, t=12, b=8),
                showlegend=True,
                legend_title_text="",
            )
            st.plotly_chart(chart, use_container_width=True)
        else:
            st.info("No spending recorded for this month.")

    st.subheader("Budget check-in")
    if statuses:
        budget_columns = st.columns(min(len(statuses), 3))
        for index, status in enumerate(statuses):
            with budget_columns[index % len(budget_columns)]:
                st.markdown(f"**{status.category.title()}**")
                st.progress(min(status.percent_used / 100, 1.0))
                st.caption(
                    f"{_money(status.spent_cents)} of {_money(status.limit_cents)}"
                    f" · {status.percent_used:.0f}% used"
                )
                if status.exceeded:
                    st.warning("Over budget")
    else:
        st.info("Set category budgets to track how much you have left this month.")

    st.subheader("Recent expenses")
    if expenses:
        st.dataframe(_expense_table(expenses[:5]), hide_index=True, use_container_width=True)
    else:
        st.info("Your workspace is empty. Add an expense from the Expenses page.")


def _expenses_page() -> None:
    _page_header("Expenses", "Add, find, and manage your transactions.")

    with st.expander("Add an expense", expanded=True):
        with st.form("add_expense_form", clear_on_submit=True):
            first, second = st.columns(2)
            amount = first.text_input("Amount", placeholder="e.g. 24.50")
            category = second.text_input("Category", placeholder="e.g. groceries")
            description = first.text_input("Description", placeholder="What was it for?")
            expense_date = second.date_input("Date", value=date.today())
            submitted = st.form_submit_button("Add expense", type="primary")
        if submitted:
            try:
                manager.add_expense(amount, category, description, expense_date.isoformat())
                st.success("Expense added.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))

    expenses = manager.list_expenses()
    st.subheader("Your transactions")
    with st.container(border=True):
        first, second, third = st.columns((1, 1, 1.4))
        categories = sorted({expense.category for expense in expenses})
        selected_category = first.selectbox(
            "Category",
            ["All categories", *categories],
            key="expense_filter_category",
        )
        selected_month = second.selectbox(
            "Month",
            ["All time", *_month_choices(expenses)],
            key="expense_filter_month",
        )
        search = third.text_input("Description contains", key="expense_filter_search")
        fourth, fifth = st.columns(2)
        start = fourth.text_input("From date (YYYY-MM-DD)", key="expense_filter_start")
        end = fifth.text_input("To date (YYYY-MM-DD)", key="expense_filter_end")

    try:
        filtered = manager.list_expenses(
            category=None if selected_category == "All categories" else selected_category,
            month=None if selected_month == "All time" else selected_month,
            start=start.strip() or None,
            end=end.strip() or None,
            search=search.strip() or None,
        )
    except ValueError as error:
        st.error(str(error))
        filtered = []

    st.caption(f"{len(filtered)} expense(s) · total {_money(sum(item.amount_cents for item in filtered))}")
    if filtered:
        st.dataframe(_expense_table(filtered), hide_index=True, use_container_width=True)
        selected_expense = st.selectbox(
            "Select an expense to edit or delete",
            filtered,
            format_func=lambda item: (
                f"#{item.id} · {item.date} · {item.category.title()} · {_money(item.amount_cents)}"
            ),
            key="expense_to_manage",
        )
        with st.expander("Edit selected expense"):
            with st.form(f"edit_expense_{selected_expense.id}"):
                first, second = st.columns(2)
                edit_amount = first.text_input("Amount", value=f"{selected_expense.amount:.2f}")
                edit_category = second.text_input("Category", value=selected_expense.category)
                edit_description = first.text_input("Description", value=selected_expense.description)
                edit_date = second.date_input(
                    "Date",
                    value=date.fromisoformat(selected_expense.date),
                    key=f"edit_date_{selected_expense.id}",
                )
                save = st.form_submit_button("Save changes", type="primary")
            if save:
                try:
                    manager.update_expense(
                        selected_expense.id,
                        amount=edit_amount,
                        category=edit_category,
                        description=edit_description,
                        date=edit_date.isoformat(),
                    )
                    st.success("Expense updated.")
                    st.rerun()
                except (ValueError, KeyError) as error:
                    st.error(str(error))

        pending_delete = st.session_state.get("pending_delete_id")
        if st.button("Delete selected expense", key="request_delete"):
            st.session_state["pending_delete_id"] = selected_expense.id
            st.rerun()
        if pending_delete == selected_expense.id:
            st.warning(f"Delete expense #{selected_expense.id}? This cannot be undone.")
            confirm, cancel = st.columns(2)
            if confirm.button("Confirm delete", type="primary", key="confirm_delete"):
                try:
                    manager.delete_expense(selected_expense.id)
                    st.session_state.pop("pending_delete_id", None)
                    st.success("Expense deleted.")
                    st.rerun()
                except KeyError as error:
                    st.error(str(error))
            if cancel.button("Cancel", key="cancel_delete"):
                st.session_state.pop("pending_delete_id", None)
                st.rerun()
    else:
        st.info("No expenses match these filters.")

    st.divider()
    st.subheader("CSV")
    import_column, export_column = st.columns(2)
    with import_column:
        uploaded = st.file_uploader("Import expenses", type=["csv"], key="expense_csv_upload")
        if uploaded is not None and st.button("Import CSV", key="import_csv_button"):
            try:
                with tempfile.TemporaryDirectory() as directory:
                    csv_path = Path(directory) / "upload.csv"
                    csv_path.write_bytes(uploaded.getvalue())
                    imported = manager.import_csv(csv_path)
                st.success(f"Imported {imported} expense(s).")
                st.rerun()
            except (OSError, UnicodeDecodeError, ValueError, KeyError) as error:
                st.error(f"Could not import CSV: {error}")
    with export_column:
        st.write("Download a CSV backup of all expenses in this workspace.")
        if st.button("Prepare CSV export", key="prepare_export"):
            try:
                with tempfile.TemporaryDirectory() as directory:
                    csv_path = Path(directory) / "moneymate-expenses.csv"
                    count = manager.export_csv(csv_path)
                    exported = csv_path.read_bytes()
                st.session_state["csv_export_bytes"] = exported
                st.session_state["csv_export_count"] = count
            except OSError as error:
                st.error(f"Could not export CSV: {error}")
        if "csv_export_bytes" in st.session_state:
            st.download_button(
                f"Download {st.session_state['csv_export_count']} expenses",
                data=st.session_state["csv_export_bytes"],
                file_name="moneymate-expenses.csv",
                mime="text/csv",
                key="download_csv",
            )


def _budgets_page() -> None:
    _page_header("Budgets", "Set monthly category limits and keep spending on track.")
    months = _month_choices(manager.list_expenses())
    selected_month = st.selectbox("Budget month", months, key="budget_month")
    statuses = manager.budget_status(selected_month)

    if statuses:
        total_limit = sum(status.limit_cents for status in statuses)
        total_spent = sum(status.spent_cents for status in statuses)
        total_remaining = total_limit - total_spent
        columns = st.columns(3)
        columns[0].metric("Budgeted", _money(total_limit))
        columns[1].metric("Spent", _money(total_spent))
        columns[2].metric("Remaining", _money(total_remaining))
        for status in statuses:
            with st.container(border=True):
                first, second = st.columns((3, 1))
                first.markdown(
                    f"**{status.category.title()}**  ·  "
                    f"{_money(status.spent_cents)} / {_money(status.limit_cents)}"
                )
                first.progress(min(status.percent_used / 100, 1.0))
                first.caption(f"{status.percent_used:.1f}% used")
                if status.exceeded:
                    second.error(f"Over by {_money(-status.remaining_cents)}")
                else:
                    second.success(f"{_money(status.remaining_cents)} left")
    else:
        st.info("No budgets set yet. Add a category limit below.")

    st.divider()
    st.subheader("Set or update a budget")
    categories = sorted(
        {expense.category for expense in manager.list_expenses()}
        | {status.category for status in manager.budget_status(selected_month)}
    )
    with st.form("budget_form"):
        first, second = st.columns(2)
        category = first.text_input(
            "Category",
            placeholder="e.g. groceries",
            help=f"Existing categories: {', '.join(categories)}" if categories else None,
        )
        limit = second.text_input("Monthly limit", placeholder="e.g. 400.00")
        submitted = st.form_submit_button("Save budget", type="primary")
    if submitted:
        try:
            manager.set_budget(category, limit)
            st.success(f"Monthly budget saved for {category.strip().lower()}.")
            st.rerun()
        except ValueError as error:
            st.error(str(error))

    if statuses:
        with st.expander("Remove a budget"):
            category_to_remove = st.selectbox(
                "Budget category",
                [status.category for status in statuses],
                key="budget_to_remove",
            )
            if st.button("Remove budget", key="remove_budget"):
                manager.remove_budget(category_to_remove)
                st.success("Budget removed.")
                st.rerun()


def _reports_page() -> None:
    _page_header("Reports", "Explore your category mix and monthly spending patterns.")
    year_values = sorted(
        {int(expense.date[:4]) for expense in manager.list_expenses()}
        | {date.today().year},
        reverse=True,
    )
    year = st.selectbox("Report year", year_values, key="report_year")
    month_values = _month_choices(manager.list_expenses())
    month = st.selectbox("Category report month", month_values, key="report_month")
    categories = manager.summary_by_category(month)
    total = manager.total(month)

    first, second = st.columns(2)
    with first:
        st.subheader(f"Spending by category · {month}")
        if categories:
            frame = pd.DataFrame(categories, columns=["Category", "Amount"])
            frame["Amount"] = frame["Amount"] / 100
            chart = px.bar(
                frame,
                x="Amount",
                y="Category",
                orientation="h",
                text_auto=".2f",
                color="Amount",
                color_continuous_scale="Teal",
            )
            chart.update_layout(
                yaxis={"categoryorder": "total ascending"},
                coloraxis_showscale=False,
                margin=dict(l=8, r=8, t=16, b=8),
                xaxis_title="Amount",
                yaxis_title=None,
            )
            st.plotly_chart(chart, use_container_width=True)
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Category": category.title(),
                            "Amount": _money(amount),
                            "Share": f"{amount / total:.1%}" if total else "0%",
                        }
                        for category, amount in categories
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.info("No expenses recorded for this month.")
    with second:
        st.subheader(f"Monthly spending · {year}")
        monthly = manager.monthly_totals(year)
        if monthly:
            frame = pd.DataFrame(monthly, columns=["Month", "Amount"])
            frame["Amount"] = frame["Amount"] / 100
            chart = px.line(
                frame,
                x="Month",
                y="Amount",
                markers=True,
                color_discrete_sequence=["#0f766e"],
            )
            chart.update_layout(
                margin=dict(l=8, r=8, t=16, b=8),
                xaxis_title=None,
                yaxis_title="Amount",
            )
            st.plotly_chart(chart, use_container_width=True)
            st.metric("Year-to-date spending", _money(sum(amount for _, amount in monthly)))
        else:
            st.info("No spending recorded for this year.")


def _settings_page() -> None:
    _page_header("Settings", "Manage this browser session's workspace.")
    st.subheader("Private, session-isolated workspace")
    st.write(
        "Your workspace uses an in-memory SQLite database tied to this Streamlit session. "
        "Visitors have separate workspaces; records are not written to the server's shared "
        "personal database and are cleared when the session ends. Download a CSV backup "
        "before leaving if you want to keep your data."
    )
    st.info("A sample workspace is loaded automatically when a new session starts.")
    first, second = st.columns(2)
    with first:
        if st.button("Restore sample data", type="primary"):
            _replace_workspace(with_demo=True)
            st.success("Sample workspace restored.")
            st.rerun()
    with second:
        if st.button("Start with a blank workspace"):
            _replace_workspace(with_demo=False)
            st.success("Blank workspace created for this session.")
            st.rerun()


with st.sidebar:
    st.markdown("## 💸 MoneyMate")
    st.caption("Personal spending, made clear.")
    page = st.radio(
        "Navigation",
        ["Dashboard", "Expenses", "Budgets", "Reports", "Settings"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Demo workspace · private to this session")

if page == "Dashboard":
    _dashboard()
elif page == "Expenses":
    _expenses_page()
elif page == "Budgets":
    _budgets_page()
elif page == "Reports":
    _reports_page()
else:
    _settings_page()
