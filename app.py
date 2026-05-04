import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import date, timedelta

st.set_page_config(page_title="Family Budget App", page_icon="💰", layout="wide")

SHEET_NAME = "Family Budget"

# Change this to one Friday that you get paid.
# Example: if your next payday is 2026-05-08, use "2026-05-08"
PAYDAY_ANCHOR = "2026-05-15"

PEOPLE = ["Justin", "Kelly"]

CATEGORIES = [
    "Savings", "Faith Promise", "Nanny", "Student Loan", "Cell Phone",
    "KUB", "Car", "WKUD", "Car Insurance", "Nanny Car Insurance",
    "Mortgage", "Russel's", "AT&T", "Rooms To Go", "Nanny BCBS",
    "Nanny Hospital/Dental", "Misc",
]


def connect_to_sheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]

    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"],
        scopes=scopes,
    )

    client = gspread.authorize(creds)
    sheet = client.open(SHEET_NAME)
    return sheet.worksheet("Transactions"), sheet.worksheet("Income")


def current_pay_period(anchor_str):
    anchor = pd.to_datetime(anchor_str).date()
    today = date.today()

    days_since_anchor = (today - anchor).days
    periods_since_anchor = days_since_anchor // 14

    start = anchor + timedelta(days=periods_since_anchor * 14)
    end = start + timedelta(days=13)

    if today < start:
        start -= timedelta(days=14)
        end -= timedelta(days=14)

    return start, end


transactions_ws, income_ws = connect_to_sheet()

st.title("💰 Family Budget App")

tab1, tab2, tab3 = st.tabs(["Add Spending", "Add Income", "Dashboard"])

with tab1:
    st.header("Add Spending")

    with st.form("spending_form", clear_on_submit=True):
        transaction_date = st.date_input("Date", value=date.today())
        person = st.selectbox("Who spent it?", PEOPLE)
        category = st.selectbox("Category", CATEGORIES)
        amount = st.number_input("Amount", min_value=0.01, step=1.00)
        description = st.text_input("Description / Store")

        submitted = st.form_submit_button("Add Transaction")

        if submitted:
            transactions_ws.append_row([
                str(transaction_date),
                person,
                category,
                float(amount),
                description,
            ])
            st.success("✅ Spending saved!")

with tab2:
    st.header("Add Income")

    with st.form("income_form", clear_on_submit=True):
        income_date = st.date_input("Pay Date", value=date.today())
        income_person = st.selectbox("Who got paid?", PEOPLE)
        income_amount = st.number_input("Income Amount", min_value=0.01, step=100.00)
        income_description = st.text_input("Description", value="Paycheck")

        income_submitted = st.form_submit_button("Add Income")

        if income_submitted:
            income_ws.append_row([
                str(income_date),
                income_person,
                float(income_amount),
                income_description,
            ])
            st.success("✅ Income saved!")

with tab3:
    st.header("Paycheck Dashboard")

    default_start, default_end = current_pay_period(PAYDAY_ANCHOR)

    col_a, col_b = st.columns(2)
    with col_a:
        period_start = st.date_input("Pay Period Start", value=default_start)
    with col_b:
        period_end = st.date_input("Pay Period End", value=default_end)

    transaction_records = transactions_ws.get_all_records()
    income_records = income_ws.get_all_records()

    transactions_df = pd.DataFrame(transaction_records)
    income_df = pd.DataFrame(income_records)

    if transactions_df.empty:
        transactions_df = pd.DataFrame(columns=["Date", "Person", "Category", "Amount", "Description"])

    if income_df.empty:
        income_df = pd.DataFrame(columns=["Date", "Person", "Amount", "Description"])

    transactions_df["Date"] = pd.to_datetime(transactions_df["Date"], errors="coerce")
    transactions_df["Amount"] = pd.to_numeric(transactions_df["Amount"], errors="coerce").fillna(0)

    income_df["Date"] = pd.to_datetime(income_df["Date"], errors="coerce")
    income_df["Amount"] = pd.to_numeric(income_df["Amount"], errors="coerce").fillna(0)

    start_ts = pd.to_datetime(period_start)
    end_ts = pd.to_datetime(period_end)

    period_spending = transactions_df[
        (transactions_df["Date"] >= start_ts) &
        (transactions_df["Date"] <= end_ts)
    ]

    period_income = income_df[
        (income_df["Date"] >= start_ts) &
        (income_df["Date"] <= end_ts)
    ]

    total_income = period_income["Amount"].sum()
    total_spent = period_spending["Amount"].sum()
    money_left = total_income - total_spent

    col1, col2, col3 = st.columns(3)
    col1.metric("Income This Pay Period", f"${total_income:,.2f}")
    col2.metric("Spent This Pay Period", f"${total_spent:,.2f}")
    col3.metric("Money Left", f"${money_left:,.2f}")

    st.divider()

    st.subheader("Spending by Category")

    if not period_spending.empty:
        category_summary = (
            period_spending.groupby("Category", as_index=False)["Amount"]
            .sum()
            .sort_values("Amount", ascending=False)
        )

        st.dataframe(category_summary, use_container_width=True)
        st.bar_chart(category_summary.set_index("Category"))
    else:
        st.info("No spending in this pay period yet.")

    st.subheader("Income Entered")

    if not period_income.empty:
        st.dataframe(
            period_income.sort_values("Date", ascending=False),
            use_container_width=True,
        )
    else:
        st.info("No income entered for this pay period yet.")

    st.subheader("Recent Spending")

    if not period_spending.empty:
        st.dataframe(
            period_spending.sort_values("Date", ascending=False),
            use_container_width=True,
        )
    else:
        st.info("No spending entered for this pay period yet.")