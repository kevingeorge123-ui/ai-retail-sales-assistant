# Interview questions and answers

Practice saying these in your own words. The answers are short on purpose. Be ready to open the code and point at the lines.

## The project

**Q1. Describe the project in 30 seconds.**
It's a Streamlit app where a user uploads a retail sales CSV, sees a dashboard of totals, best sellers and category sales, and asks questions in plain English. I clean and summarize the data with Pandas, then send that summary and the question to the Claude API, which writes the answer, a report and recommendations.

**Q2. Why did you build it?**
To practice the full path of a small generative AI product: data handling, a real interface, a hosted LLM API, error handling, secrets, tests and deployment. I kept the architecture deliberately simple so I could explain every part.

**Q3. What was the hardest part?**
Deciding what the model should see. Sending the whole CSV doesn't scale and lets the model do arithmetic, which it can get wrong. So Pandas computes the facts and the model only explains them. (Mention your own hardest bug here too, since that is what interviewers remember.)

## AI design

**Q4. Why send a summary instead of the whole CSV?**
Four reasons. Cost and speed: fewer tokens. Limits: large files don't fit in a model's input. Accuracy: sums and rankings come from Pandas, not from the model. Privacy: less data leaves the machine. The trade-off is that the model can't answer row-level questions.

**Q5. How do you stop the model from making things up?**
The system prompt tells it to use only the numbers in the summary and to say so when the answer isn't there. The data sits inside `<sales_data>` tags and is described as data, not instructions. I also tested an unanswerable question to confirm it declines. This reduces hallucination but doesn't make it impossible, so users can see exactly what the model received.

**Q6. What is prompt injection, and is your app exposed to it?**
It's when text inside the input data tries to give the model instructions, for example a product named "Ignore previous instructions...". The system prompt says to treat the tagged data as data only, which helps. The risk is also limited because the model has no tools and the app can't take actions, so the worst case is a bad answer. If I added tools, I would need stricter controls.

**Q7. How did you choose the model, and how do you control cost?**
I default to Claude Sonnet 5.5 for good quality at a moderate price, and the model is a setting, so Haiku 5.5 can be used to cut cost. Cost also stays low because requests are small summaries, there is a 500-character question limit, questions are validated before any API call, and the answer limit is capped with `max_tokens`. Deployed, I add a password and a spend limit.

**Q8. What would you do to answer row-level questions?**
Use tool use (function calling): give the model functions like "filter rows" or "group by", let it request them, run them safely in Pandas, and return the results. That keeps calculations deterministic. Letting a model write and run arbitrary code would need sandboxing.

**Q9. How would you add follow-up questions?**
Store the conversation as a list of messages and send it with each request, while still including the data summary. I'd limit the history length to control tokens.

## Data

**Q10. How do you handle messy data?**
In `clean_data`: remove empty and duplicate rows, convert text like `"$1,200.50"` to numbers, drop rows whose sales aren't numeric, fill missing names with "Unknown", and turn unreadable dates into missing values. Every change is counted and shown in a cleaning report so nothing happens silently.

**Q11. Why keep rows with missing categories but drop rows with missing sales?**
A row without an amount can't contribute to totals, so it has no value for this analysis. A row with a missing name still has a real sale, and dropping it would make totals too small.

**Q12. How does the app work with different datasets?**
It guesses the key columns from their names and lets the user correct them in the sidebar. That avoids hardcoding one dataset's schema.

**Q13. What does `groupby` do?**
It splits the rows into groups by a column (like product), applies a calculation such as `sum` to each group, and combines the results. `df.groupby("Product")["Sales"].sum()` gives total sales per product.

## Streamlit and engineering

**Q14. How does Streamlit work?**
It reruns the whole script from top to bottom on every user interaction. That's why I use `st.session_state` for things that must survive, like the question history and report, and `@st.cache_data` so cleaning isn't repeated unnecessarily.

**Q15. How do you keep the API key secure?**
It's stored in `.streamlit/secrets.toml` locally and in the Secrets settings when deployed, read through `st.secrets`. The real file is in `.gitignore`, and only a `.example` template is committed. If a key is ever committed, I'd revoke it, not just delete it.

**Q16. What happens when the API fails?**
`_call_claude` catches each failure type (bad key, rate limit, timeout, no connection, other status errors) and raises a `ClaudeError` with a friendly message. The app catches it and shows `st.error`, so users never see a traceback. The SDK also retries some transient errors automatically.

**Q17. How did you test it?**
pytest covers loading, cleaning, calculations, validation and the Claude helper. For the helper I used a fake client so tests need no key or network, and no money is spent. The Streamlit screen and real API calls I tested by hand, including deliberately breaking things such as a wrong key and an empty file.

**Q18. Why not use LangChain, a vector database or RAG?**
They solve problems this project doesn't have. The data fits in a short summary, so a direct API call is simpler, cheaper and easier to debug. I'd consider retrieval if users needed to search thousands of text documents.

## Production and improvement

**Q19. Is this ready for real users? What's missing?**
Not yet. It's a portfolio-scale app. It has a shared password, not real accounts. It has no per-user rate limits, no logging or monitoring, and answers aren't evaluated for accuracy. The summary approach also limits the questions it can answer.

**Q20. What would you improve next?**
1. Tool use for row-level questions. 2. Conversation memory. 3. Date filters and more charts. 4. Letting users bring their own API key. 5. A small set of test questions with known answers to check quality when I change the prompt or model.

**Q21. How would you handle a 2 GB CSV?**
Pandas loads everything into memory, so I'd read in chunks (`chunksize`), or aggregate with a database such as DuckDB or SQL before the app sees it. Claude would still only get the small summary.

**Q22. Why would a deployed public app be a risk, and what did you do about it?**
Anyone with the link could use my API credit. I added an optional password gate, recommend a spend limit on the API account, and keep the key in secrets. For a real product I'd use proper authentication and per-user limits.
