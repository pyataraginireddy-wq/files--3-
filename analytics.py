"""Pure-pandas analytics: streaks, weekly summaries and habit correlations."""
from datetime import date, timedelta

import numpy as np
import pandas as pd

from config import HABITS


def to_matrix(logs: pd.DataFrame) -> pd.DataFrame:
    """Long logs -> one row per calendar day, one column per habit (NaN = not logged)."""
    keys = list(HABITS)
    if logs.empty:
        return pd.DataFrame(columns=keys, index=pd.DatetimeIndex([], name="day"), dtype=float)
    m = logs.pivot(index="day", columns="habit", values="value").reindex(columns=keys)
    full = pd.date_range(m.index.min(), m.index.max(), freq="D", name="day")
    return m.reindex(full).astype(float)


def week_bounds(d: date):
    monday = d - timedelta(days=d.weekday())
    return monday, monday + timedelta(days=6)


# ---------- streaks ----------
def hit_days(matrix: pd.DataFrame, habit: str, goal: float) -> set:
    """Dates on which the habit reached its daily goal."""
    if matrix.empty:
        return set()
    mask = (matrix[habit] >= goal).to_numpy()
    return {ts.date() for ts in matrix.index[mask]}


def streaks(hits: set, today: date):
    """(current, longest). The current streak survives until you miss a full day,
    so it doesn't read 0 every morning before you've logged."""
    d = today if today in hits else today - timedelta(days=1)
    current = 0
    while d in hits:
        current += 1
        d -= timedelta(days=1)
    longest = run = 0
    prev = None
    for d in sorted(hits):
        run = run + 1 if prev is not None and (d - prev).days == 1 else 1
        longest = max(longest, run)
        prev = d
    return current, longest


def overall_share(matrix: pd.DataFrame, goals: dict) -> pd.Series:
    """Per logged day: share of all habits that met their goal (0-1)."""
    if matrix.empty:
        return pd.Series(dtype=float)
    hits = pd.DataFrame({k: matrix[k] >= goals[k] for k in HABITS})
    logged = matrix.notna().any(axis=1)
    return (hits.sum(axis=1) / len(HABITS))[logged]


# ---------- weekly summary ----------
def week_summary(matrix: pd.DataFrame, goals: dict, monday: date) -> dict:
    days = pd.date_range(monday, periods=7)
    week = matrix.reindex(days).astype(float)
    out = {}
    for key, cfg in HABITS.items():
        s = week[key].dropna()
        goal = float(goals[key])
        n = len(s)
        total = float(s.sum())
        avg = float(s.mean()) if n else None
        if cfg["agg"] == "sum":
            progress = total / (goal * 7) if goal else 0.0
        else:
            progress = (avg / goal) if (n and goal) else 0.0
        out[key] = {
            "total": round(total, 2),
            "average": round(avg, 2) if avg is not None else None,
            "days_logged": n,
            "days_hit": int((s >= goal).sum()),
            "best_day": s.idxmax().strftime("%A") if n else None,
            "worst_day": s.idxmin().strftime("%A") if n else None,
            "goal": goal,
            "progress": float(progress),
        }
    return out


# ---------- level up: which habits move together? ----------
def _strength(r: float) -> str:
    a = abs(r)
    if a < 0.2:
        return "negligible"
    if a < 0.4:
        return "weak"
    if a < 0.6:
        return "moderate"
    return "strong"


def describe(a: str, b: str, lag: int, r: float) -> str:
    la, lb = HABITS[a]["label"].lower(), HABITS[b]["label"].lower()
    direction = "higher" if r > 0 else "lower"
    when = "that same day" if lag == 0 else "the next day"
    return f"When {la} is higher, {lb} tends to be {direction} {when}."


def _corr(m: pd.DataFrame, a: str, b: str, lag: int, min_days: int):
    pair = pd.concat([m[a].shift(lag).rename("x"), m[b].rename("y")], axis=1).dropna()
    if len(pair) < min_days or pair["x"].std() == 0 or pair["y"].std() == 0:
        return None
    r = float(pair["x"].corr(pair["y"]))
    if np.isnan(r):
        return None
    return {"a": a, "b": b, "lag": lag, "r": r, "n": len(pair)}


def correlations(matrix: pd.DataFrame, min_days: int = 7) -> pd.DataFrame:
    """Same-day pairs plus 'yesterday's habit A vs today's habit B', ranked by |r|."""
    cols = ["a", "b", "lag", "r", "n", "strength", "text"]
    if matrix.empty:
        return pd.DataFrame(columns=cols)
    keys = list(HABITS)
    rows = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            rows.append(_corr(matrix, a, b, 0, min_days))
    for a in keys:
        for b in keys:
            if a != b:
                rows.append(_corr(matrix, a, b, 1, min_days))
    rows = [r for r in rows if r]
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows)
    df["strength"] = df["r"].map(_strength)
    df["text"] = [describe(r.a, r.b, r.lag, r.r) for r in df.itertuples()]
    df["abs_r"] = df["r"].abs()
    return df.sort_values("abs_r", ascending=False).drop(columns="abs_r").reset_index(drop=True)


def top_pair(corr: pd.DataFrame):
    """Strongest non-negligible pair, or None."""
    if corr.empty:
        return None
    good = corr[corr["strength"] != "negligible"]
    return good.iloc[0] if not good.empty else None
