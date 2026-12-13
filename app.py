"""AI Retail Sales Assistant - a Streamlit app.

Run it with:  streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from src.analysis import (
    CURRENCY,
    build_data_summary,
    monthly_sales,
    money,
    sales_by_category,
    top_products,
    total_sales,
)
from src.claude_helper import DEFAULT_MODEL, ClaudeError, answer_question, generate_report
from src.data_utils import clean_data, guess_columns, load_csv

SAMPLE_FILE = Path(__file__).parent / "data" / "sample_sales.csv"
NO_COLUMN = "(none)"

# Streamlit rule: set_page_config must be the first Streamlit command
st.set_page_config(page_title="AI Retail Sales Assistant", page_icon="🛒", layout="wide")


def get_secret(name, default=None):
    """Read a value from Streamlit secrets. Returns `default` if it is not set."""
    try:
        return st.secrets[name]
    except Exception:  # no secrets file, or the key is missing
        return default


@st.cache_data(show_spinner=False)
def prepare_data(raw_df, sales_col, product_col, category_col, date_col):
    """Clean the data. Cached so it does not re-run on every click."""
    return clean_data(raw_df, sales_col, product_col, category_col, date_col)


def optional_picker(label, columns, guess):
    """A sidebar dropdown for a column the user may leave empty. Returns None for '(none)'."""
    options = [NO_COLUMN] + columns
    index = options.index(guess) if guess in options else 0
    choice = st.selectbox(label, options, index=index)
    return None if choice == NO_COLUMN else choice


# ---------------------------------------------------------------- Header
st.title("🛒 AI Retail Sales Assistant")
st.caption("Upload your sales data, explore it, and ask Claude questions in plain English.")

# Optional password. If APP_PASSWORD is set in your secrets, nothing below runs until it is
# entered, so strangers who find your deployed link cannot spend your API credit.
# (This is a basic guard, not full user authentication.)
app_password = get_secret("APP_PASSWORD")
if app_password:
    entered_password = st.sidebar.text_input("Password", type="password")
    if entered_password != app_password:
        st.info("Enter the password in the sidebar to use this app.")
        st.stop()

# ---------------------------------------------------------------- Sidebar: load data
with st.sidebar:
    st.header("1. Load your data")
    uploaded_file = st.file_uploader("Upload a CSV file", type=["csv"])
    use_sample = st.checkbox("Use the sample data", help="A small fictional store dataset for trying the app.")

if uploaded_file is None and not use_sample:
    st.info("👈 Upload a CSV file in the sidebar, or tick **Use the sample data** to try the app.")
    st.stop()

try:
    if uploaded_file is not None:  # an uploaded file always wins over the sample
        raw_df = load_csv(uploaded_file)
        source_name = uploaded_file.name
    else:
        raw_df = load_csv(SAMPLE_FILE)
        source_name = SAMPLE_FILE.name
except (ValueError, OSError) as error:
    st.error(f"Could not load the data: {error}")
    st.stop()

# ---------------------------------------------------------------- Sidebar: match columns
columns = list(raw_df.columns)
guesses = guess_columns(raw_df)

with st.sidebar:
    st.header("2. Match your columns")
    st.caption("We guessed these from your column names. Change them if they look wrong.")
    default_sales = columns.index(guesses["sales"]) if guesses["sales"] in columns else 0
    sales_col = st.selectbox("Sales amount (required)", columns, index=default_sales)
    product_col = optional_picker("Product name", columns, guesses["product"])
    category_col = optional_picker("Category", columns, guesses["category"])
    date_col = optional_picker("Order date", columns, guesses["date"])

# ---------------------------------------------------------------- Clean the data
try:
    df, report = prepare_data(raw_df, sales_col, product_col, category_col, date_col)
except ValueError as error:
    st.error(str(error))
    st.stop()

# Forget old answers when the dataset or column choices change
data_key = (source_name, sales_col, product_col, category_col, date_col)
if st.session_state.get("data_key") != data_key:
    st.session_state.data_key = data_key
    st.session_state.history = []
    st.session_state.report = None

# This short text summary is the only thing we send to Claude
data_summary = build_data_summary(df, sales_col, product_col, category_col, date_col)

# ---------------------------------------------------------------- Sidebar: API status
api_key = get_secret("ANTHROPIC_API_KEY")
model = get_secret("CLAUDE_MODEL", DEFAULT_MODEL)

with st.sidebar:
    st.header("3. Claude API")
    if api_key:
        st.success("API key found")
    else:
        st.warning("No API key found. The dashboard works, but the AI tabs need a key. See the README.")
    st.caption("Privacy: only a short text summary of your data is sent to the Claude API, never the full file.")

# ---------------------------------------------------------------- Tabs
tab_dashboard, tab_ask, tab_report = st.tabs(["📊 Dashboard", "💬 Ask a question", "📝 Summary & recommendations"])

# ----- Dashboard
with tab_dashboard:
    total = total_sales(df, sales_col)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total sales", money(total))
    col2.metric("Sales records", f"{len(df):,}")
    col3.metric("Average per record", money(total / len(df)))
    if product_col and product_col != category_col:
        col4.metric("Unique products", f"{df[product_col].nunique():,}")
    elif category_col:
        col4.metric("Categories", f"{df[category_col].nunique():,}")
    else:
        col4.metric("Unique products", "n/a")

    left, right = st.columns(2)

    with left:
        st.subheader("🏆 Best-selling products")
        if product_col:
            top = top_products(df, product_col, sales_col, n=10)
            st.dataframe(
                top,
                hide_index=True,
                column_config={
                    sales_col: st.column_config.ProgressColumn(
                        "Sales", format=f"{CURRENCY}%.0f", min_value=0, max_value=float(top[sales_col].max())
                    )
                },
            )
        else:
            st.info("Choose a product column in the sidebar to see this table.")

    with right:
        st.subheader("🗂️ Sales by category")
        if category_col:
            by_category = sales_by_category(df, category_col, sales_col)
            st.bar_chart(by_category.set_index(category_col)[sales_col])
            st.dataframe(by_category, hide_index=True)
        else:
            st.info("Choose a category column in the sidebar to see this chart.")

    if date_col:
        monthly = monthly_sales(df, date_col, sales_col)
        if monthly is not None:
            st.subheader("📈 Sales by month")
            st.line_chart(monthly.set_index("month"))
        else:
            st.warning("No valid dates were found in the date column, so the monthly chart is hidden.")

    with st.expander("🧹 Data cleaning report"):
        labels = {
            "rows_before": "Rows in the original file",
            "empty_rows_removed": "Empty rows removed",
            "duplicates_removed": "Duplicate rows removed",
            "invalid_sales_removed": "Rows removed (sales was not a number)",
            "missing_text_filled": "Missing product/category names set to 'Unknown'",
            "invalid_dates": "Missing or invalid dates",
            "negative_sales_rows": "Negative sales rows (kept, e.g. refunds)",
            "rows_after": "Rows used for analysis",
        }
        st.table(pd.DataFrame({"Check": list(labels.values()), "Count": [report[key] for key in labels]}))

    with st.expander("👀 Preview of the cleaned data"):
        st.dataframe(df.head(50))

# ----- Ask a question
with tab_ask:
    st.subheader("Ask a question about your data")
    st.caption("Examples: Which category performs best? What month had the highest sales? Which products should I reorder?")

    with st.form("question_form"):
        question = st.text_area(
            "Your question", max_chars=500, placeholder="e.g. Which product category brings in the most revenue?"
        )
        submitted = st.form_submit_button("Ask Claude", type="primary", disabled=not api_key)

    if submitted:
        try:
            with st.spinner("Claude is analyzing your data..."):
                answer = answer_question(api_key, question, data_summary, model)
            st.session_state.history.insert(0, (question.strip(), answer))
        except ValueError as error:  # empty or too-long question
            st.warning(str(error))
        except ClaudeError as error:  # any API problem
            st.error(str(error))

    for past_question, past_answer in st.session_state.history:
        with st.chat_message("user"):
            st.write(past_question)
        with st.chat_message("assistant"):
            st.markdown(past_answer)

    with st.expander("🔍 See exactly what data Claude receives"):
        st.text(data_summary)

# ----- Summary & recommendations
with tab_report:
    st.subheader("Sales summary and business recommendations")
    st.caption("Claude reads the data summary and writes a short report.")

    if st.button("Generate report", type="primary", disabled=not api_key):
        try:
            with st.spinner("Claude is writing your report..."):
                st.session_state.report = generate_report(api_key, data_summary, model)
        except ClaudeError as error:
            st.error(str(error))

    if st.session_state.report:
        st.markdown(st.session_state.report)
        st.download_button(
            "Download report (Markdown)",
            st.session_state.report,
            file_name="sales_report.md",
            mime="text/markdown",
        )
