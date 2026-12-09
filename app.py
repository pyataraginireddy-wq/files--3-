"""Habit Coach – run with:  streamlit run app.py"""
from datetime import date

import pandas as pd
import streamlit as st

import analytics as an
import charts
import db
import review
from config import GEMINI_MODEL, HABITS

st.set_page_config(page_title="Habit Coach", page_icon="🔥", layout="wide")
db.init_db()

today = date.today()
logs = db.get_logs()
goals = db.get_goals()
matrix = an.to_matrix(logs)

st.title("🔥 Habit Coach")
st.caption("Log your day, watch your streaks, and get a coach-style review every Sunday.")

tab_log, tab_dash, tab_goals, tab_review, tab_insights = st.tabs(
    ["📝 Log", "📊 Dashboard", "🎯 Goals", "🧠 Weekly review", "🔗 Insights"]
)

# ------------------------------------------------------------------ LOG
with tab_log:
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    st.subheader("Log your day")
    day = st.date_input("Date", value=today, max_value=today)
    existing = db.get_day_values(day)

    with st.form("log_form"):
        cols = st.columns(len(HABITS))
        inputs = {}
        for col, (key, cfg) in zip(cols, HABITS.items()):
            with col:
                inputs[key] = st.number_input(
                    f"{cfg['emoji']} {cfg['label']} ({cfg['unit']})",
                    min_value=0.0, max_value=float(cfg["max"]),
                    value=float(existing.get(key, 0.0)), step=float(cfg["step"]),
                    key=f"in_{key}_{day}",
                )
        submitted = st.form_submit_button("Save")
    st.caption("Habits left at 0 are skipped for new days, so they don't count as logged.")

    if submitted:
        for key, val in inputs.items():
            if val > 0 or key in existing:
                db.upsert_log(day, key, val)
        st.session_state["flash"] = f"Saved entries for {day:%A, %d %b %Y} ✅"
        st.rerun()

    if not matrix.empty:
        st.markdown("**Last 7 days**")
        recent = matrix.tail(7).iloc[::-1].copy()
        recent.index = [d.strftime("%a %d %b") for d in recent.index]
        recent.columns = [f"{c['label']} ({c['unit']})" for c in HABITS.values()]
        st.dataframe(recent, width="stretch")

# ------------------------------------------------------------------ DASHBOARD
with tab_dash:
    if matrix.empty:
        st.info("Nothing logged yet. Add your first entry in the Log tab, or run `python seed_demo.py` for demo data.")
    else:
        st.subheader("Streaks")
        cols = st.columns(len(HABITS))
        for col, (key, cfg) in zip(cols, HABITS.items()):
            cur, best = an.streaks(an.hit_days(matrix, key, goals[key]), today)
            col.metric(f"{cfg['emoji']} {cfg['label']}", f"{cur} day{'s' if cur != 1 else ''} 🔥")
            col.caption(f"Best: {best} · Goal: {goals[key]:g} {cfg['unit']}/day")

        st.subheader("Calendar heatmap")
        options = ["Overall (share of goals met)"] + list(HABITS)
        choice = st.selectbox(
            "Show", options,
            format_func=lambda o: o if o not in HABITS else f"{HABITS[o]['emoji']} {HABITS[o]['label']}",
        )
        if choice in HABITS:
            fig = charts.calendar_heatmap(
                matrix[choice].dropna(), today, f"{HABITS[choice]['label']} ({HABITS[choice]['unit']}), last 26 weeks",
                zmax=max(goals[choice], float(matrix[choice].max() or 0)),
            )
        else:
            fig = charts.calendar_heatmap(an.overall_share(matrix, goals), today, "Share of habit goals met per day", zmax=1.0)
        st.plotly_chart(fig, width="stretch")

        st.subheader("Weekly summary")
        picked = st.date_input("Week containing", value=today, max_value=today, key="week_pick")
        monday, _ = an.week_bounds(picked)
        this = an.week_summary(matrix, goals, monday)
        last = an.week_summary(matrix, goals, monday - pd.Timedelta(days=7))
        st.caption(f"Week of {monday:%d %b %Y} · green bars met the daily goal")
        for row in (list(HABITS)[:2], list(HABITS)[2:]):
            cols = st.columns(2)
            for col, key in zip(cols, row):
                col.plotly_chart(charts.week_bar(matrix, key, monday, goals[key]), width="stretch")
        st.plotly_chart(charts.week_compare(this, last), width="stretch")

# ------------------------------------------------------------------ GOALS
with tab_goals:
    st.subheader("Progress")
    monday, _ = an.week_bounds(today)
    this = an.week_summary(matrix, goals, monday)
    today_vals = db.get_day_values(today)

    st.markdown("**Today**")
    for key, cfg in HABITS.items():
        v = today_vals.get(key, 0.0)
        st.progress(min(v / goals[key], 1.0) if goals[key] else 0.0,
                    text=f"{cfg['emoji']} {cfg['label']}: {v:g} / {goals[key]:g} {cfg['unit']}")

    st.markdown("**This week**")
    for key, cfg in HABITS.items():
        t = this[key]
        if cfg["agg"] == "sum":
            label = f"{cfg['emoji']} {cfg['label']}: {t['total']:g} / {goals[key] * 7:g} {cfg['unit']} this week"
        else:
            avg = t["average"] if t["average"] is not None else 0
            label = f"{cfg['emoji']} {cfg['label']}: {avg:g} avg / {goals[key]:g} {cfg['unit']} per day"
        st.progress(min(t["progress"], 1.0), text=label)

    st.subheader("Set your daily goals")
    with st.form("goal_form"):
        cols = st.columns(len(HABITS))
        new_goals = {}
        for col, (key, cfg) in zip(cols, HABITS.items()):
            with col:
                new_goals[key] = st.number_input(
                    f"{cfg['emoji']} {cfg['label']} ({cfg['unit']}/day)",
                    min_value=0.5, max_value=float(cfg["max"]),
                    value=float(goals[key]), step=float(cfg["step"]), key=f"goal_{key}",
                )
        if st.form_submit_button("Save goals"):
            for key, val in new_goals.items():
                db.set_goal(key, val)
            st.session_state["flash"] = "Goals updated – streaks now use the new targets."
            st.rerun()
    st.caption("A day counts toward a streak when you reach the daily goal.")

# ------------------------------------------------------------------ WEEKLY REVIEW
with tab_review:
    st.subheader("Your coach's weekly review")
    monday, sunday = an.week_bounds(today)
    week_key = monday.isoformat()
    saved = db.get_review(week_key)
    is_sunday = today.weekday() == 6
    note = None

    def run_review():
        stats = review.build_stats(matrix, goals, today)
        text, source, warn = review.generate_review(stats)
        db.save_review(week_key, text, source)
        return warn

    if matrix.empty:
        st.info("Log a few days first and your coach will have something to review.")
    else:
        if is_sunday and saved is None:
            with st.spinner("It's Sunday 🎉 – your coach is writing this week's review…"):
                note = run_review()
            saved = db.get_review(week_key)

        label = "Regenerate review" if saved else ("Generate review" if is_sunday else "Preview this week's review")
        if st.button(label):
            with st.spinner("Asking the coach…"):
                note = run_review()
            saved = db.get_review(week_key)

        if note:
            st.warning(note)
        if saved:
            st.markdown(saved["text"])
            st.caption(f"Week of {monday:%d %b} · written by {saved['source']} on {saved['created_at']}")
        elif not is_sunday:
            st.caption("The review is written automatically on Sunday. You can preview it any time with the button above.")

        past = [r for r in db.list_reviews() if r["week_start"] != week_key]
        if past:
            with st.expander("Past reviews"):
                for r in past:
                    st.markdown(f"**Week of {r['week_start']}**  \n{r['text']}")
                    st.divider()

# ------------------------------------------------------------------ INSIGHTS
with tab_insights:
    st.subheader("Which habits move together?")
    corr = an.correlations(matrix)
    if corr.empty:
        st.info("Log at least 7 days where two habits overlap and your strongest pattern will show up here.")
    else:
        top = an.top_pair(corr)
        if top is not None:
            st.success(f"**{top['text']}**  \nr = {top['r']:+.2f} ({top['strength']}) over {top['n']} days.")
        else:
            st.info("No habit pair moves together clearly yet. Keep logging.")

        show = corr.copy()
        show["Pair"] = [f"{HABITS[r.a]['label']} → {HABITS[r.b]['label']}" for r in show.itertuples()]
        show["Timing"] = show["lag"].map({0: "same day", 1: "next day"})
        st.dataframe(
            show[["Pair", "Timing", "r", "strength", "n"]].rename(columns={"r": "correlation", "n": "days"}).round(2),
            width="stretch", hide_index=True,
        )

        idx = st.selectbox(
            "Plot a pair", list(range(len(corr))),
            format_func=lambda i: f"{corr.loc[i, 'a']} → {corr.loc[i, 'b']} ({'same day' if corr.loc[i, 'lag'] == 0 else 'next day'}), r={corr.loc[i, 'r']:+.2f}",
        )
        row = corr.loc[idx]
        st.plotly_chart(charts.scatter_pair(matrix, row["a"], row["b"], int(row["lag"])), width="stretch")
        st.caption("Correlation shows habits that go together, not that one causes the other. More days of data make it more reliable.")

st.sidebar.markdown(f"**Today:** {today:%A, %d %b %Y}")
st.sidebar.caption(f"Coach model: `{GEMINI_MODEL}`")
st.sidebar.caption("Gemini key found ✅" if review.get_api_key() else "No Gemini key – using rule-based review ⚠️")
