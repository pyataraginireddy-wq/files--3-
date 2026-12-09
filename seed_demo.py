"""Fill the database with ~60 days of realistic demo data.
Usage: python seed_demo.py [--force]"""
import random
import sys
from datetime import date, timedelta

import db


def main(days: int = 60):
    db.init_db()
    if not db.get_logs().empty and "--force" not in sys.argv:
        sys.exit("The database already has data. Re-run with --force to add demo data anyway.")
    rng = random.Random(42)
    half = lambda x: round(x * 2) / 2
    today = date.today()
    for i in range(days, -1, -1):
        d = today - timedelta(days=i)
        if rng.random() < 0.08:  # a few missed days
            continue
        sleep = min(10, max(4.5, rng.gauss(7, 1.1)))
        study = max(0.0, 3 + 1.2 * (sleep - 7) + rng.gauss(0, 0.8))  # sleep drives study
        exercise = max(0.0, rng.gauss(25, 12) + (20 if d.weekday() in (1, 3, 5) else 0))
        water = max(0, round(rng.gauss(7, 2)))
        db.upsert_log(d, "sleep_hours", half(sleep))
        db.upsert_log(d, "study_hours", half(study))
        db.upsert_log(d, "exercise_minutes", round(exercise / 5) * 5)
        db.upsert_log(d, "water_glasses", water)
    print(f"Added demo data for the last {days} days. Now run: streamlit run app.py")


if __name__ == "__main__":
    main()
