# Code guide: technologies and functions explained

## Technologies

**Python.** The language everything is written in. Version 3.10+ is required by the Anthropic SDK.

**Pandas.** A library for working with tables of data (a `DataFrame` is a table). Here it does all the real work: reading the CSV, cleaning it, and calculating totals with `groupby`. Because Pandas does the math, the numbers are exact, not guessed by an AI.

**Streamlit.** Turns a Python script into a web app with no HTML or JavaScript. You write `st.title(...)`, `st.dataframe(...)`, `st.button(...)` and Streamlit draws them. Two ideas to understand:

- *Rerun model:* every time the user clicks or types, Streamlit runs the whole script again from top to bottom.
- *Session state:* because of reruns, normal variables reset. `st.session_state` is a dictionary that survives reruns. The app uses it to keep question history and the generated report.

**Claude API and the `anthropic` SDK.** The API lets your code send text to a Claude model and get text back. The SDK (`pip install anthropic`) wraps the web requests in simple Python calls: you create a client with your key and call `client.messages.create(model=..., max_tokens=..., messages=[...])`. The reply is a list of content blocks, and the text is in the blocks whose type is `"text"`. The app uses `claude-sonnet-5-5` by default, and you can switch to the cheaper `claude-haiku-5-5` through a secret.

**Streamlit secrets.** A way to store passwords and API keys outside your code. Locally it is the file `.streamlit/secrets.toml` (kept out of Git). On Streamlit Community Cloud you paste the same content in the app's Secrets settings. Code reads values with `st.secrets["NAME"]`.

**pytest.** Runs the functions in the `tests/` folder and reports which ones fail. A test is a function whose name starts with `test_` and that uses `assert`.

**Git and GitHub.** Git tracks changes to your files. GitHub hosts the repository online, which is also what Streamlit Community Cloud deploys from.

**Kaggle.** A site with free datasets. Used here only as a source of real retail CSVs to try.

---

## `src/data_utils.py`: get the data ready

### `load_csv(file)`
Reads a CSV and returns a DataFrame. It accepts either a file path (used for the sample file) or an uploaded file object (from Streamlit). It tries UTF-8 first and falls back to latin-1 because some CSVs are saved in an older encoding and would otherwise crash. It turns empty files, unreadable files and header-only files into `ValueError` messages the app can show, and removes stray spaces from column names.

### `_find_column(columns, keywords, exclude=())`
A small helper (the leading underscore means "for internal use"). It walks through a list of keywords in priority order and returns the first column whose name contains one. `exclude` skips columns containing certain whole words, so `Sub-Category` is not mistaken for `Category`, and `Ship Date` is not mistaken for `Order Date`.

### `guess_columns(df)`
Uses `_find_column` to guess which columns are sales, product, category and date, and returns them in a dictionary. If there is no product-name column, it uses the category column so the "best sellers" table still shows something. The user can override every guess in the sidebar.

### `clean_data(df, sales_col, product_col, category_col, date_col)`
Returns `(clean_df, report)`. It works on a copy so the original data is untouched. Steps:

1. Remove completely empty rows and exact duplicate rows.
2. Convert the sales column to numbers. It strips `$`, `€`, `£`, commas and spaces, so `"$1,200.50"` becomes `1200.5`. Anything that still isn't a number (like `"N/A"`) becomes missing and that row is removed, because a sale with no amount can't be counted.
3. Fill missing product and category names with `"Unknown"` instead of deleting the rows, because their sales are real.
4. Convert the date column to real dates. Unreadable dates become missing but the row is kept for the same reason.

The `report` dictionary counts everything that was changed, and the app shows it so the user can see what happened to their data. If no sales value survives, it raises `ValueError` with advice to pick another column.

---

## `src/analysis.py`: calculations and the summary for Claude

### `money(value)`
Formats a number as `$1,234.50`, with negatives as `-$5.00`. The currency symbol is the `CURRENCY` constant at the top of the file.

### `total_sales(df, sales_col)`
Adds up the sales column and returns a plain float.

### `top_products(df, product_col, sales_col, n=10, ascending=False)`
Groups rows by product, sums the sales for each, sorts, and keeps the first `n`. With `ascending=True` it returns the worst sellers instead. `groupby` is the core Pandas idea in this project: "split the rows into groups, then calculate something for each group".

### `sales_by_category(df, category_col, sales_col)`
Same idea, grouped by category, with an extra `share_pct` column showing each category's percentage of total sales.

### `monthly_sales(df, date_col, sales_col)`
Groups sales by month (`dt.to_period("M")`) and returns a table with `month` (like `2025-03`) and the sales. Returns `None` if the column isn't dates or has no valid dates, so the app can skip the chart instead of crashing.

### `build_data_summary(df, sales_col, product_col, category_col, date_col, top_n=10)`
Builds the text that is sent to Claude: record count, total, average, date range, top products, lowest products, sales by category, and sales by month. Any column that wasn't chosen is simply left out. This is the heart of the AI design: **Pandas calculates, Claude explains.**

---

## `src/claude_helper.py`: everything that touches the API

### `ClaudeError`
A custom exception. Its message is always friendly and safe to show to the user. The app catches this one type for all API trouble.

### `validate_question(question)`
Rejects empty questions and questions over 500 characters, and returns the question with spaces trimmed. It runs before any API call, so bad input costs nothing.

### `_call_claude(api_key, user_message, model, max_tokens, client=None)`
The only function that talks to the API.

1. Stops early with a friendly message if there is no key.
2. Creates the client and calls `client.messages.create(...)` with the system prompt and the user message.
3. Catches each kind of failure and re-raises it as a `ClaudeError`: wrong key, rate limit, timeout, no connection, other API errors. The order of the `except` blocks matters: specific errors go first, general ones last.
4. Joins the text blocks of the reply, ignoring other block types.
5. Reports an empty reply as an error, and adds a note if the reply was cut off by `max_tokens`.

The optional `client` argument exists so tests can pass in a fake client (this is called *dependency injection*).

### `answer_question(api_key, question, data_summary, model, client=None)`
Validates the question, wraps the summary in `<sales_data>` tags, adds the question, and calls `_call_claude`. The tags and the system prompt tell Claude to treat the summary as data, to use only its numbers, and to say so when the answer isn't there.

### `generate_report(api_key, data_summary, model, client=None)`
Same pattern, but asks for a fixed four-section Markdown report: executive summary, key findings, recommendations, limitations.

---

## `app.py`: the interface

It runs top to bottom on every interaction:

1. **Page setup and title.** `st.set_page_config` must be the first Streamlit call.
2. **`get_secret(name, default)`.** Reads a secret safely and returns a default if the secrets file or key doesn't exist.
3. **Optional password gate.** If `APP_PASSWORD` is set, the script stops (`st.stop()`) until it is entered.
4. **Load data.** Upload or sample file. Errors are shown with `st.error` and the script stops.
5. **`optional_picker(label, columns, guess)`.** A dropdown with a "(none)" choice for optional columns. Returns `None` when "(none)" is selected.
6. **Column mapping.** Dropdowns pre-selected with the guesses.
7. **`prepare_data(...)`.** Calls `clean_data`, wrapped in `@st.cache_data` so cleaning isn't repeated on every click while the inputs are unchanged.
8. **Reset on change.** If the file or column choices change, old answers are cleared from `st.session_state`.
9. **Summary and API status.** Builds the summary once and shows whether a key was found.
10. **Three tabs.** Dashboard (metrics, tables, charts, cleaning report), Ask a question (a form, a spinner, and a chat-style history), and Summary & recommendations (a button, the report, a download button). The AI buttons are disabled when there is no key.

---

## `tests/`

- `test_data_utils.py`: loading (including bad encodings and empty files), column guessing for two real-world layouts, cleaning the messy cases, and a run of the whole sample file.
- `test_analysis.py`: money formatting, totals, ranking order, category shares, monthly grouping, and what the summary contains.
- `test_claude_helper.py`: question validation, what is sent to the API, and handling of empty or cut-off replies, all using a fake client so no key or internet is needed.

The Streamlit screens (`app.py`) and the real API calls are checked by hand in the checkpoints of `STEP_BY_STEP.md`.
