# 🔥 Habit Coach

A Streamlit habit tracker with a weekly review that reads like a coach wrote it.

## Features (mapped to the brief)

| Requirement | Where |
|---|---|
| Log study, sleep, exercise, water daily | **Log** tab (pick any past date to fill gaps) |
| Streaks + calendar heatmap | **Dashboard** tab (per habit or overall) |
| Weekly summary charts | **Dashboard** tab (daily bars vs goal, this week vs last week) |
| Sunday Gemini review (wins, problems, one small goal) | **Weekly review** tab, `review.py` |
| SQLite storage | `data/habits.db`, `db.py` |
| Goals with progress bars | **Goals** tab (today + this week) |
| Level up: habits that move together | **Insights** tab: same-day and next-day correlations + scatter plot |

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# open .env and paste your key from https://aistudio.google.com/apikey

streamlit run app.py
```

Want to see it with data straight away? Run `python seed_demo.py` first (60 days of demo logs where sleep drives study hours).

Run the tests with `python -m pytest`.

## How it works

- **Streaks:** a day counts when you hit that habit's daily goal (change goals in the Goals tab). The current streak stays alive until you miss a whole day.
- **Sunday review:** on Sunday, opening the Weekly review tab writes and saves that week's review automatically. On other days you can preview it with the button. `review.py` sends Gemini a JSON summary of the real numbers (totals, goal hits, last week, streaks, strongest pattern) and asks for three sections only. If there's no key or the call fails, a rule-based review is shown instead, so the app never breaks.
- **Correlations:** Pearson r between every pair of habits on the same day, plus "yesterday's A vs today's B" (e.g. does sleep affect *next-day* study?). Needs at least 7 overlapping days. Correlation is not causation.

## Files

```
app.py          Streamlit UI (5 tabs)
config.py       habits, units, default goals, model name
db.py           SQLite: logs, goals, saved reviews
analytics.py    streaks, weekly summary, correlations (pure pandas)
charts.py       Plotly heatmap, bars, scatter
review.py       Gemini prompt + fallback review
seed_demo.py    demo data
tests/          pytest tests for the analytics
```

Change the Gemini model with `GEMINI_MODEL` in `.env`. Add a new habit by adding an entry to `HABITS` in `config.py`.
