# 🛒 AI Retail Sales Assistant

A beginner-friendly Generative AI project. Upload a retail sales CSV, explore it in a dashboard, and ask questions about it in plain English. The answers, summaries and business recommendations are written by [Claude](https://www.anthropic.com/claude).

<!-- After you run the app, take a screenshot, save it as docs/screenshot.png and uncomment the next line:
![App screenshot](docs/screenshot.png)
-->

## Features

- **Upload any sales CSV**, or try the built-in sample data
- **Automatic cleaning** with Pandas: removes duplicates, converts `$1,234.50` text to numbers, fills missing names with "Unknown", parses dates, and shows a cleaning report
- **Dashboard**: total sales, best-selling products, sales by category, monthly trend
- **Ask questions** like "Which category performs best?" and get answers grounded in your data
- **One-click report** with an executive summary, key findings and recommendations (downloadable as Markdown)
- **Error handling** for bad files, missing columns, empty questions, and API problems (bad key, rate limit, no internet)
- **API key kept in Streamlit secrets**, never in the code

## Tech stack

| Technology | Used for |
|---|---|
| Python 3.10+ | The whole project |
| Pandas | Loading, cleaning and summarizing the data |
| Streamlit | The web interface |
| Claude API (`anthropic` SDK) | Answering questions and writing reports |
| pytest | Automated tests |
| Kaggle | Source of real retail datasets to try |

## How it works

```
CSV file ──► Pandas cleaning ──► short text summary ──► Claude API ──► answer in the app
             (data_utils.py)     (analysis.py)          (claude_helper.py)   (app.py)
```

The app does **not** send your whole CSV to Claude. Pandas does the math (totals, rankings, monthly sums) and builds a short text summary, and only that summary is sent along with your question. This keeps requests cheap and fast, keeps numbers accurate (Pandas calculates them, not the AI), and shares much less of your data. You can see exactly what Claude receives in the **"See exactly what data Claude receives"** box on the *Ask a question* tab.

## Project structure

```
ai-retail-sales-assistant/
├── app.py                      # Streamlit interface (run this)
├── src/
│   ├── data_utils.py           # load CSV, guess columns, clean data
│   ├── analysis.py             # totals, rankings, summary text for Claude
│   └── claude_helper.py        # Claude API calls and error handling
├── data/
│   └── sample_sales.csv        # small fictional dataset (with deliberate mess)
├── tests/                      # pytest tests (no API key needed)
├── docs/
│   ├── STEP_BY_STEP.md         # guided build, test and deploy walkthrough
│   ├── CODE_GUIDE.md           # every function and technology explained
│   └── INTERVIEW_QA.md         # interview questions and answers
├── .streamlit/
│   ├── config.toml             # theme and upload limit
│   └── secrets.toml.example    # template for your API key (copy to secrets.toml)
├── requirements.txt
├── requirements-dev.txt        # adds pytest
├── pytest.ini
└── .gitignore                  # keeps secrets.toml out of Git
```

## Quick start (macOS)

You need Python 3.10 or newer and an Anthropic API key.

```bash
# 1. Check your Python version (needs 3.10+)
python3 --version
#    Too old or missing? Install from https://www.python.org/downloads/ or run: brew install python

# 2. Go to the project folder (change the path to wherever you put it)
cd ~/Documents/ai-retail-sales-assistant

# 3. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # your prompt should now start with (venv)

# 4. Install the packages
pip install -r requirements-dev.txt

# 5. Run the tests (no API key needed)
pytest

# 6. Add your API key
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
open -e .streamlit/secrets.toml   # paste your key, save, close

# 7. Start the app
streamlit run app.py
```

The app opens at <http://localhost:8501>. If Streamlit asks for an email on first run, just press Enter.

**Get an API key:** create one in the Claude Console (platform.claude.com). The API is billed separately from a claude.ai subscription, so you will need to add a small amount of credit there. A question or report typically costs about a cent or less.

> `.streamlit` is a hidden folder. In Finder press **Cmd + Shift + .** to show hidden files.

Without a key the dashboard still works. Only the AI tabs are disabled.

## Using the app

1. In the sidebar, upload a CSV or tick **Use the sample data**.
2. Check the column matching. The app guesses which column is sales, product, category and date. Change any guess that looks wrong.
3. Explore the **Dashboard** tab and the cleaning report.
4. Ask questions in the **Ask a question** tab.
5. Click **Generate report** in the third tab.

### Datasets to try from Kaggle

- **Retail Sales Dataset** (uploaded by Mohammad Talib): one simple table of transactions with a category, quantity and total amount. It has categories but no product names, so the app uses the category column as the "product" column.
- **Superstore sales** datasets (several versions exist): include product names, categories, dates and sales, so every dashboard section is filled in.

Column names differ between uploads, so check them after downloading. See [docs/STEP_BY_STEP.md](docs/STEP_BY_STEP.md).

## Running the tests

```bash
pytest
```

The tests cover loading, cleaning, calculations, question validation and the Claude helper (using a fake client, so no network or key is needed).

## Deploy on Streamlit Community Cloud (free)

1. **Push the project to GitHub.** Run `git status` first and confirm `.streamlit/secrets.toml` is **not** listed. Step-by-step Git commands are in [docs/STEP_BY_STEP.md](docs/STEP_BY_STEP.md).
2. Go to <https://share.streamlit.io> and sign in with GitHub.
3. Click **Create app**, choose your repository and branch, and set the main file path to `app.py`.
4. Open **Advanced settings**, find the **Secrets** box and paste:
   ```toml
   ANTHROPIC_API_KEY = "your-real-key"
   APP_PASSWORD = "choose-a-password"
   ```
5. Click **Deploy**. After a few minutes you get a public `*.streamlit.app` link.
6. To update the app later, just `git push`. It redeploys automatically.

**Protect your API credit.** A public link lets anyone who finds it run questions on *your* key. Keep `APP_PASSWORD` set (the app asks for it before doing anything), set a spend limit on your API account in the Console settings, and share the password only with people you trust (for example, put it in your portfolio's notes for recruiters).

## Security and privacy

- The API key lives only in `.streamlit/secrets.toml` (local) or the Secrets box (deployed). It is never in the code, and `.gitignore` blocks `secrets.toml` from Git.
- Only the short text summary of your data is sent to the Claude API, not the raw file. Don't upload data you aren't allowed to share with a third-party service.
- The system prompt tells Claude to treat the data as data, not instructions, which reduces the effect of odd text inside a CSV.

## Limitations

- Claude only sees the summary, so it cannot answer row-level questions such as "What did customer 17 buy?"
- Each question is independent. There is no conversation memory between questions.
- Dates are parsed with Pandas' default rules. Mixed date formats in one column may produce missing dates (the cleaning report counts them).
- Currency is shown as `$`. Change `CURRENCY` in `src/analysis.py` if needed.

## Ideas for next steps

- Let Claude request specific calculations (tool use) so it can answer row-level questions
- Add conversation memory for follow-up questions
- Add a date-range filter and more charts
- Support Excel files
- Add user-supplied API keys instead of a shared one

## Documentation

- [docs/STEP_BY_STEP.md](docs/STEP_BY_STEP.md): build, test and deploy with checkpoints
- [docs/CODE_GUIDE.md](docs/CODE_GUIDE.md): what every function and technology does
- [docs/INTERVIEW_QA.md](docs/INTERVIEW_QA.md): interview questions about this project
