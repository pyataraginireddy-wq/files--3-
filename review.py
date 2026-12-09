"""Sunday coach review: builds a stats summary and asks Gemini to write it.
Falls back to a simple rule-based review if there is no API key or the call fails."""
import json
import os
from datetime import date, timedelta

import analytics as an
from config import GEMINI_MODEL, HABITS

SYSTEM = (
    "You are a warm, practical habit coach. You write short, specific weekly reviews "
    "for a student. You only use the numbers you are given and never invent data."
)


def get_api_key():
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key:
        return key
    try:  # optional: .streamlit/secrets.toml
        import streamlit as st

        return st.secrets.get("GEMINI_API_KEY")
    except Exception:
        return None


def build_stats(matrix, goals, today: date) -> dict:
    monday, sunday = an.week_bounds(today)
    this = an.week_summary(matrix, goals, monday)
    last = an.week_summary(matrix, goals, monday - timedelta(days=7))
    elapsed = (today - monday).days + 1

    habits = []
    for key, cfg in HABITS.items():
        pick = "total" if cfg["agg"] == "sum" else "average"
        cur, best = an.streaks(an.hit_days(matrix, key, goals[key]), today)
        t = this[key]
        habits.append({
            "habit": cfg["label"],
            "unit": cfg["unit"],
            "daily_goal": goals[key],
            "measure": "weekly total" if cfg["agg"] == "sum" else "daily average",
            "this_week_value": t[pick],
            "last_week_value": last[key][pick],
            "days_logged": t["days_logged"],
            "days_goal_met": t["days_hit"],
            "best_day": t["best_day"],
            "worst_day": t["worst_day"],
            "goal_progress_pct": round(t["progress"] * 100),
            "current_streak_days": cur,
            "longest_streak_days": best,
        })

    top = an.top_pair(an.correlations(matrix))
    pattern = None
    if top is not None:
        pattern = {
            "description": top["text"],
            "correlation_r": round(float(top["r"]), 2),
            "days_of_data": int(top["n"]),
            "strength": top["strength"],
        }
    return {
        "week": f"{monday.isoformat()} to {sunday.isoformat()}",
        "days_elapsed_in_week": elapsed,
        "habits": habits,
        "pattern_found": pattern,
    }


def build_prompt(stats: dict) -> str:
    return (
        "Here are this week's logged habit numbers as JSON:\n\n"
        f"{json.dumps(stats, indent=2)}\n\n"
        "Write the weekly review in markdown, under 170 words, with exactly these three "
        "sections and nothing else:\n"
        "**🏆 Wins** (1-3 bullets)\n"
        "**⚠️ Problems** (1-3 bullets)\n"
        "**🎯 One small goal for next week** (a single, small, measurable goal)\n\n"
        "Rules: quote real numbers from the JSON (compare with last week where it helps); "
        "if days_elapsed_in_week is below 7 the week is still in progress, so do not compare "
        "weekly totals with last week; mention pattern_found only if it is useful, and as a "
        "pattern, not proof; if nothing was logged, encourage the user to start logging; "
        "keep the tone friendly and direct."
    )


def fallback_review(stats: dict) -> str:
    wins, problems = [], []
    full_week = stats["days_elapsed_in_week"] == 7
    weakest, weakest_pct = None, 10**9
    for h in stats["habits"]:
        name = h["habit"]
        if h["days_logged"] == 0:
            problems.append(f"No {name.lower()} logged this week.")
            weakest, weakest_pct = h, -1
            continue
        if h["days_goal_met"] >= 5:
            wins.append(f"{name}: goal met on {h['days_goal_met']} of {h['days_logged']} logged days.")
        elif h["days_goal_met"] <= 2:
            problems.append(
                f"{name}: goal of {h['daily_goal']:g} {h['unit']}/day met on only "
                f"{h['days_goal_met']} of {h['days_logged']} logged days."
            )
        cur, last = h["this_week_value"], h["last_week_value"]
        comparable = h["measure"] == "daily average" or full_week
        if comparable and cur is not None and last:
            change = (cur - last) / last * 100
            if change >= 5:
                wins.append(f"{name} {h['measure']} is up {change:.0f}% on last week ({last:g} → {cur:g} {h['unit']}).")
            elif change <= -5:
                problems.append(f"{name} {h['measure']} is down {abs(change):.0f}% on last week ({last:g} → {cur:g} {h['unit']}).")
        if h["current_streak_days"] >= 3:
            wins.append(f"{name} streak: {h['current_streak_days']} days in a row.")
        if h["goal_progress_pct"] < weakest_pct:
            weakest, weakest_pct = h, h["goal_progress_pct"]
    wins = wins or ["You're tracking your habits, which is the first step."]
    problems = problems or ["Nothing stands out as a problem this week."]
    if weakest:
        goal = (
            f"Meet your {weakest['habit'].lower()} goal ({weakest['daily_goal']:g} "
            f"{weakest['unit']}) on {weakest['days_goal_met'] + 1} day(s) next week, "
            "one more than this week."
        )
    else:
        goal = "Log every habit on at least 5 days next week."
    bullets = lambda items: "\n".join(f"- {i}" for i in items[:3])
    return (
        f"**🏆 Wins**\n{bullets(wins)}\n\n**⚠️ Problems**\n{bullets(problems)}\n\n"
        f"**🎯 One small goal for next week**\n{goal}"
    )


def generate_review(stats: dict):
    """Returns (text, source, note). note is a warning string or None."""
    key = get_api_key()
    if not key:
        return (
            fallback_review(stats), "rule-based",
            "No GEMINI_API_KEY found, so this is a simple rule-based review. "
            "Add your key to .env to get Gemini's version.",
        )
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)
        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=build_prompt(stats),
            config=types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.6),
        )
        text = (resp.text or "").strip()
        if not text:
            raise ValueError("empty response")
        return text, f"Gemini ({GEMINI_MODEL})", None
    except Exception as exc:  # network, quota, bad key, model name...
        return (
            fallback_review(stats), "rule-based",
            f"Gemini call failed ({exc.__class__.__name__}: {exc}). Showing a rule-based review instead.",
        )
