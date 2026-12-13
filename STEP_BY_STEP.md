# Step-by-step: build, test and deploy

Plan for about 90 minutes. Every checkpoint says what to do, what you should see, and what to check if you don't.

| Part | What | Time |
|---|---|---|
| 1 | Choose a Kaggle dataset | 10 min |
| 2 | Set up your Mac | 15 min |
| 3 | Build and test in checkpoints | 40 min |
| 4 | Put the project on GitHub | 10 min |
| 5 | Deploy to Streamlit Community Cloud | 15 min |

**Two ways to use this project**

- **Fast path:** run the finished code (Part 2, then Checkpoints 3 to 6) and read the code afterwards using `CODE_GUIDE.md`.
- **Learning path (recommended for a portfolio):** create the files yourself, one module at a time, in the order of Checkpoints 1 to 3, using the finished files as your reference. Run that module's tests before moving on. Typing the code, even while looking at it, is what makes you able to explain it in an interview.

---

## Part 1: Choose a dataset

The app works with any CSV that has a numeric sales column. It is happiest when there are also product, category and date columns.

| Dataset | Good for | Watch out for |
|---|---|---|
| **Retail Sales Dataset** (Kaggle, uploaded by Mohammad Talib) | Simplest start. One tidy table of transactions with a category, quantity and total amount. | No product names. The app falls back to the category column for the "best-selling" table. |
| **Superstore** sales datasets (several versions on Kaggle) | Richest demo: product names, categories, dates, sales. | Different uploads use slightly different columns. Some files are not UTF-8 (the app handles this). |

I suggest starting with the built-in `data/sample_sales.csv`, then trying one Kaggle dataset at Checkpoint 6.

**Download from Kaggle**

1. Create a free account at kaggle.com and search for the dataset name.
2. Click **Download** on the dataset page and unzip the file.
3. Look at the first lines to see the real column names:
   ```bash
   head -3 ~/Downloads/the-file-you-unzipped.csv
   ```
4. Keep the CSV outside your project folder (or don't commit it), so your repository stays small.

Column names are from the dataset pages as I understand them, and uploaders sometimes change files, so trust what `head -3` shows you.

---

## Part 2: Set up your Mac

Follow **Quick start (macOS)** in the README, steps 1 to 5. After each step check:

| Step | You should see |
|---|---|
| `python3 --version` | `Python 3.10` or higher |
| `source venv/bin/activate` | Your prompt starts with `(venv)` |
| `pip install -r requirements-dev.txt` | Ends with "Successfully installed ..." |
| `pytest` | `34 passed` |

If `pytest` passes, your environment is correct and the data and Claude-helper code works.

---

## Part 3: Build and test in checkpoints

### Checkpoint 1: load and clean data (`src/data_utils.py`)

Learning path: create `src/__init__.py` (empty) and `src/data_utils.py` with `load_csv`, `_find_column`, `guess_columns` and `clean_data`.

```bash
pytest tests/test_data_utils.py
```

Expected: `14 passed`. Then look at the cleaning on the messy sample file:

```bash
python3 - <<'EOF'
from src.data_utils import load_csv, guess_columns, clean_data
df = load_csv("data/sample_sales.csv")
g = guess_columns(df)
print(g)
clean, report = clean_data(df, g["sales"], g["product"], g["category"], g["date"])
print(report)
EOF
```

You should see the guesses `Sales`, `Product Name`, `Category`, `Order Date`, and this report:

```
rows_before 302, duplicates_removed 2, invalid_sales_removed 4,
missing_text_filled 7, invalid_dates 3, rows_after 296
```

These match the mess deliberately placed in the sample file: 2 copied rows, 4 sales values of "N/A", 7 blank names, 3 unreadable dates.

If it fails: run the commands from the project folder (where `app.py` is), and make sure `src/__init__.py` exists.

### Checkpoint 2: calculations (`src/analysis.py`)

Learning path: create `analysis.py` with `money`, `total_sales`, `top_products`, `sales_by_category`, `monthly_sales`, `build_data_summary`.

```bash
pytest tests/test_analysis.py
```

Expected: `9 passed`. Then print the summary that will be sent to Claude:

```bash
python3 - <<'EOF'
from src.data_utils import load_csv, guess_columns, clean_data
from src.analysis import build_data_summary
df = load_csv("data/sample_sales.csv")
g = guess_columns(df)
clean, _ = clean_data(df, g["sales"], g["product"], g["category"], g["date"])
print(build_data_summary(clean, g["sales"], g["product"], g["category"], g["date"]))
EOF
```

You should see `Total sales: $35,356.66`, `Wireless Earbuds: $5,503.30` as the top product, and `Electronics: $12,803.20 (36.2% of total)` as the top category.

**Read this text carefully.** It is the only thing Claude ever sees about your data. If a number is missing here, Claude cannot use it.

### Checkpoint 3: the interface, without AI (`app.py`)

Learning path: create `app.py`. Build it in layers: sidebar and loading first, then the Dashboard tab, then the other two tabs.

```bash
streamlit run app.py
```

In the browser:

1. Tick **Use the sample data** in the sidebar.
2. Check that the column guesses are `Sales`, `Product Name`, `Category`, `Order Date`.
3. Open the Dashboard: Total sales `$35,356.66`, Sales records `296`, Average per record `$119.45`.
4. Open **Data cleaning report** and compare it with Checkpoint 1.
5. Look at the **Ask a question** tab: the button is greyed out because there is no API key yet. That is intended.

Stop the app with **Ctrl + C** in the terminal.

### Checkpoint 4: the first AI answer (`src/claude_helper.py`)

Learning path: create `claude_helper.py`, then add your key:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
open -e .streamlit/secrets.toml
```

Restart the app (`streamlit run app.py`). The sidebar should show **API key found**. On the *Ask a question* tab, try:

| Question | What a good answer looks like |
|---|---|
| Which category had the highest sales? | Electronics, about $12,803 (36% of sales) |
| Which month was best? | December, about $5,671 |
| Which products might I stop selling? | Mentions the lowest sellers (e.g. Shampoo) and warns that sales alone don't prove it |
| What did order ORD-1010 buy? | Says it cannot tell from the summary. This is the "don't guess" rule working |

Then open the **Summary & recommendations** tab and click **Generate report**. It should show four sections: executive summary, key findings, recommendations and limitations.

Wording will differ each time. What matters is that the **numbers match the summary**. If Claude states a number that isn't in the summary, tighten the system prompt in `claude_helper.py`.

### Checkpoint 5: break it on purpose

Good projects survive bad input. Try each of these and confirm you get a friendly message, not a red Python traceback.

| Try this | Expected |
|---|---|
| Submit an empty question | Yellow warning: "Please type a question first." |
| Put `ANTHROPIC_API_KEY = "wrong"` in secrets, restart, ask something | "Claude rejected your API key..." |
| Turn Wi-Fi off, ask something | "Could not reach the Claude API..." |
| Upload an empty file (`touch ~/Desktop/empty.csv`, then upload it) | "The file is empty..." |
| Choose `Product Name` as the sales column | "No valid numbers were found in the 'Product Name' column..." |
| Choose "(none)" for category and date | Those sections show a hint instead of crashing |

Put your real key back afterwards.

### Checkpoint 6: a real Kaggle file

Upload your downloaded CSV. Check:

- Are the guessed columns right? If not, fix them in the sidebar (this is a normal part of using the app).
- Read the cleaning report. Does the number of removed rows make sense?
- Ask 3 questions where you can verify the answer yourself in the dashboard.

Take a screenshot of the dashboard and save it as `docs/screenshot.png` for the README.

---

## Part 4: Put it on GitHub

1. Create a new **empty** repository on github.com (no README, since you already have one).
2. In the project folder:
   ```bash
   git init
   git add .
   git status
   ```
3. **Check the list.** `.streamlit/secrets.toml` must **not** appear. `secrets.toml.example` should. If the real secrets file is listed, stop and check `.gitignore`.
4. Commit and push (replace the URL with yours):
   ```bash
   git commit -m "Initial commit: AI Retail Sales Assistant"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/ai-retail-sales-assistant.git
   git push -u origin main
   ```
5. If you ever commit a real key by accident, deleting it in a later commit is not enough. Revoke the key in the Claude Console and create a new one.

---

## Part 5: Deploy

Follow **Deploy on Streamlit Community Cloud** in the README. Then check:

1. Open the `*.streamlit.app` link in a private browser window.
2. Enter your `APP_PASSWORD` in the sidebar.
3. Tick **Use the sample data** and ask a question.

If the build fails, open **Manage app** and read the logs. The usual causes are a missing package in `requirements.txt` or a wrong main file path.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `zsh: command not found: python3` | Install Python from python.org or `brew install python`, then open a new terminal |
| `error: externally-managed-environment` when installing | Your virtual environment isn't active. Run `source venv/bin/activate` first |
| `zsh: command not found: streamlit` | Same: activate the venv, then `pip install -r requirements.txt` |
| `ModuleNotFoundError: No module named 'src'` | Run commands from the project folder (the one containing `app.py`) |
| Sidebar says "No API key found" | The file must be exactly `.streamlit/secrets.toml` and contain `ANTHROPIC_API_KEY = "..."` with quotes. Restart the app after editing |
| "Claude rejected your API key" | Copy the key again from the Console, with no spaces or quotes inside the value |
| Error mentioning credit balance | Add credit to your API account in the Console (API billing is separate from claude.ai) |
| "Port 8501 is already in use" | `streamlit run app.py --server.port 8502` |
| Dashboard shows "Unknown" as a big category | Many blank names in your file. Check the cleaning report, or pick a better column |
