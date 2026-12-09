from datetime import date, timedelta

import numpy as np
import pandas as pd

import analytics as an
from config import HABITS


def make_matrix(n=30, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(end="2026-12-06", periods=n, freq="D", name="day")
    sleep = rng.normal(7, 1, n)
    return pd.DataFrame({
        "sleep_hours": sleep,
        "study_hours": 0.8 * sleep + rng.normal(0, 0.1, n),
        "exercise_minutes": rng.normal(30, 10, n),
        "water_glasses": rng.normal(8, 2, n),
    }, index=idx)[list(HABITS)]


def test_streaks():
    today = date(2026, 12, 8)
    hits = {today, today - timedelta(1), today - timedelta(2), today - timedelta(5)}
    assert an.streaks(hits, today) == (3, 3)
    # today not logged yet: yesterday's streak is still alive
    assert an.streaks({today - timedelta(1), today - timedelta(2)}, today) == (2, 2)
    assert an.streaks(set(), today) == (0, 0)


def test_correlation_finds_sleep_study():
    top = an.top_pair(an.correlations(make_matrix()))
    assert {top["a"], top["b"]} == {"sleep_hours", "study_hours"}
    assert top["r"] > 0.9


def test_week_summary():
    m = make_matrix()
    goals = {k: c["default_goal"] for k, c in HABITS.items()}
    monday = date(2026, 11, 30)
    s = an.week_summary(m, goals, monday)
    assert s["sleep_hours"]["days_logged"] == 7
    assert s["study_hours"]["progress"] > 0


def test_empty_matrix_is_safe():
    m = an.to_matrix(pd.DataFrame(columns=["day", "habit", "value"]))
    goals = {k: c["default_goal"] for k, c in HABITS.items()}
    assert an.correlations(m).empty
    assert an.week_summary(m, goals, date(2026, 12, 7))["study_hours"]["days_logged"] == 0
