"""Plotly figures: calendar heatmap, weekly bars, week comparison, scatter."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from config import HABITS

GREEN, AMBER = "#2e9e5b", "#e0a030"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def calendar_heatmap(values: pd.Series, today: date, title: str, weeks: int = 26, zmax=None):
    """GitHub-style grid: columns = weeks, rows = weekdays."""
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    z = np.full((7, weeks), np.nan)
    text = [[""] * weeks for _ in range(7)]
    d = start
    while d <= today:
        w, r = (d - start).days // 7, d.weekday()
        v = values.get(pd.Timestamp(d), np.nan) if len(values) else np.nan
        if pd.notna(v):
            z[r, w] = v
            text[r][w] = f"{d:%a %d %b %Y}: {v:.1f}"
        else:
            text[r][w] = f"{d:%a %d %b %Y}: not logged"
        d += timedelta(days=1)
    zmax = zmax or (float(np.nanmax(z)) if np.isfinite(z).any() else 1.0) or 1.0
    fig = go.Figure(go.Heatmap(
        z=z, x=[start + timedelta(weeks=w) for w in range(weeks)], y=DAYS,
        text=text, hoverinfo="text", hoverongaps=True, showscale=False,
        zmin=0, zmax=zmax, xgap=3, ygap=3,
        colorscale=[[0, "#d9f0e0"], [1, "#1b7f43"]],
    ))
    fig.update_yaxes(autorange="reversed", fixedrange=True)
    fig.update_xaxes(tickformat="%b", dtick="M1", showgrid=False, fixedrange=True)
    fig.update_layout(title=title, height=250, margin=dict(l=10, r=10, t=40, b=10))
    return fig


def week_bar(matrix: pd.DataFrame, habit: str, monday: date, goal: float):
    cfg = HABITS[habit]
    days = pd.date_range(monday, periods=7)
    vals = matrix[habit].reindex(days) if not matrix.empty else pd.Series(np.nan, index=days)
    y = [None if pd.isna(v) else float(v) for v in vals]
    colors = [GREEN if (v is not None and v >= goal) else AMBER for v in y]
    fig = go.Figure(go.Bar(x=DAYS, y=y, marker_color=colors))
    fig.add_hline(y=goal, line_dash="dash", annotation_text=f"goal {goal:g}")
    fig.update_layout(
        title=f"{cfg['emoji']} {cfg['label']} ({cfg['unit']})",
        height=260, margin=dict(l=10, r=10, t=40, b=10), showlegend=False,
    )
    return fig


def week_compare(this: dict, last: dict):
    labels = [f"{c['emoji']} {c['label']}" for c in HABITS.values()]
    fig = go.Figure([
        go.Bar(name="Last week", x=labels, y=[round(last[k]["progress"] * 100) for k in HABITS], marker_color="#9aa0a6"),
        go.Bar(name="This week", x=labels, y=[round(this[k]["progress"] * 100) for k in HABITS], marker_color=GREEN),
    ])
    fig.add_hline(y=100, line_dash="dash", annotation_text="goal")
    fig.update_layout(
        title="Goal progress: this week vs last week (%)", barmode="group",
        height=300, margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def scatter_pair(matrix: pd.DataFrame, a: str, b: str, lag: int):
    ca, cb = HABITS[a], HABITS[b]
    df = pd.concat([matrix[a].shift(lag).rename("x"), matrix[b].rename("y")], axis=1).dropna()
    fig = go.Figure(go.Scatter(
        x=df["x"], y=df["y"], mode="markers", name="days",
        text=[d.strftime("%d %b") for d in df.index],
        hovertemplate="%{text}<br>x=%{x}, y=%{y}<extra></extra>",
    ))
    if len(df) >= 2 and df["x"].std() > 0:
        m, c = np.polyfit(df["x"], df["y"], 1)
        xs = np.array([df["x"].min(), df["x"].max()])
        fig.add_trace(go.Scatter(x=xs, y=m * xs + c, mode="lines", name="trend"))
    prev = " (previous day)" if lag else ""
    fig.update_layout(
        xaxis_title=f"{ca['label']} ({ca['unit']}){prev}",
        yaxis_title=f"{cb['label']} ({cb['unit']})",
        height=340, margin=dict(l=10, r=10, t=20, b=10), showlegend=False,
    )
    return fig
