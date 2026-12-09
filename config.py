"""Central configuration: habits, paths and the Gemini model name."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

# Load GEMINI_API_KEY etc. from a local .env file if python-dotenv is installed.
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass

DB_PATH = Path(os.environ.get("HABIT_DB", BASE_DIR / "data" / "habits.db"))
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

# agg = "sum"  -> weekly goal is daily goal x 7 (study, exercise, water)
# agg = "mean" -> weekly goal is the average per logged day (sleep)
HABITS = {
    "study_hours": {
        "label": "Study", "emoji": "📚", "unit": "hours",
        "step": 0.5, "max": 16, "default_goal": 3.0, "agg": "sum",
    },
    "sleep_hours": {
        "label": "Sleep", "emoji": "😴", "unit": "hours",
        "step": 0.5, "max": 16, "default_goal": 7.5, "agg": "mean",
    },
    "exercise_minutes": {
        "label": "Exercise", "emoji": "🏃", "unit": "min",
        "step": 5, "max": 300, "default_goal": 30, "agg": "sum",
    },
    "water_glasses": {
        "label": "Water", "emoji": "💧", "unit": "glasses",
        "step": 1, "max": 20, "default_goal": 8, "agg": "sum",
    },
}
