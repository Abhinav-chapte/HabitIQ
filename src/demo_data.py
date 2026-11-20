from datetime import time

import numpy as np
import pandas as pd

from src.clean import clean_workbook
from src.extract import extract_workbook
from src.load import load_all
from src.main import ROOT, build_outputs, write_outputs
from src.validate import validate_all

DEMO_DIR = ROOT / "data" / "demo"
SEED = 42
AS_OF = "2026-12-15"

WINS = ["Finished a study block", "Kept the routine", "Good workout", "Early start", "Stayed focused"]
CHALLENGES = ["Low energy", "Too much screen time", "Late night", "Distractions", "Short on time"]
PLANS = ["Plan study blocks", "Early bedtime", "Workout first", "Less phone", "Review notes"]


def quarter(values):
    return np.round(np.asarray(values, dtype=float) * 4) / 4


def to_time(hours):
    steps = int(round(hours * 4)) % 96          # 15-minute steps in a day
    return time(steps // 4, (steps % 4) * 15)


def status_and_pct(actual, target, direction, tolerance):
    if pd.isna(actual):
        return "Not Logged", np.nan
    if direction == "At Least":
        pct = min(actual / target, 1.0)
        if actual >= target:
            return "Completed", pct
        return ("Partial" if actual > 0 else "Missed"), pct
    pct = max(0.0, min(1.0, (target + tolerance - actual) / tolerance))
    if actual <= target:
        return "Completed", pct
    return ("Partial" if actual <= target + tolerance else "Missed"), pct


def build_demo(cleaned, seed=SEED):
    """Return a copy of the cleaned workbook data with SYNTHETIC log, wellness and reflection values."""
    rng = np.random.default_rng(seed)
    log, well, refl = (cleaned[k].copy() for k in ("habit_log", "wellness", "reflection"))
    tol_row = cleaned["lists"].loc[cleaned["lists"]["Setting"] == "Partial_Tolerance", "Value"]
    tolerance = float(tol_row.iloc[0])
    n = len(well)
    weekend = (well["Date"].dt.day_of_week >= 5).to_numpy()

    sleep = quarter(np.clip(rng.normal(7.2, 0.9, n), 4.5, 9.5))
    screen = quarter(np.clip(rng.normal(4.3, 1.2, n) + np.where(weekend, 0.8, 0), 1, 8))
    energy = np.clip(np.round(1 + (sleep - 4.5) / 1.25 + rng.normal(0, 0.6, n)), 1, 5)
    mood = np.clip(np.round(energy * 0.6 + 1.5 + rng.normal(0, 0.6, n)), 1, 5)
    stress = np.clip(np.round(5 - energy * 0.5 + rng.normal(0, 0.7, n)), 1, 5)
    water = np.round(np.clip(rng.normal(2.3, 0.5, n), 0.8, 4.0), 1)
    sleep_logged = rng.random(n) < 0.95
    screen_logged = rng.random(n) < 0.95
    wake = 6.5 + rng.normal(0, 0.4, n) + np.where(weekend, 1.0, 0)
    bed = wake - sleep

    index_of = {d: i for i, d in enumerate(well["Date"])}
    actual = []
    for habit, d in zip(log["Habit_ID"], log["Date"]):
        i = index_of[d]
        if habit == "H01":
            v = sleep[i] if sleep_logged[i] else np.nan
        elif habit == "H08":
            v = screen[i] if screen_logged[i] else np.nan
        elif rng.random() > 0.92:
            v = np.nan
        elif habit == "H02":
            v = rng.choice([0, 15, 30, 40, 45, 60], p=[.08, .12, .35, .2, .15, .1]) * (1 if energy[i] >= 3 else 0.6)
        elif habit == "H03":
            v = np.round(np.clip(rng.normal(8200 + 600 * (energy[i] - 3), 1800), 1500, 16000), -2)
        elif habit == "H04":
            v = np.round(np.clip(rng.normal(215 + 25 * (sleep[i] - 7.2) - 12 * (screen[i] - 4.3), 45), 0, 420) / 5) * 5
        elif habit == "H05":
            v = rng.choice([0, 15, 30, 45], p=[.1, .2, .5, .2])
        elif habit == "H06":
            v = rng.choice([0, 10, 15, 20], p=[.15, .15, .55, .15])
        else:
            v = rng.choice([0, 10, 15, 20], p=[.1, .1, .6, .2])
        actual.append(float(v) if not pd.isna(v) else np.nan)

    results = [status_and_pct(a, t, dr, tolerance)
               for a, t, dr in zip(actual, log["Target_Value"], log["Direction"])]
    log["Actual_Value"] = actual
    log["Status"] = [r[0] for r in results]
    log["Completion_Percentage"] = [r[1] for r in results]

    daily = log.pivot_table(index="Date", columns="Habit_ID", values="Actual_Value", aggfunc="first")
    well["Sleep_Hours"] = np.where(sleep_logged, sleep, np.nan)
    well["Screen_Time_Hours"] = np.where(screen_logged, screen, np.nan)
    well["Wake_Up_Time"] = pd.Series([to_time(h) for h in wake], index=well.index, dtype=object)
    well["Bed_Time"] = pd.Series([to_time(h) for h in bed], index=well.index, dtype=object)
    well["Mood_Score"], well["Energy_Score"], well["Stress_Score"] = mood, energy, stress
    well["Water_Intake_L"] = water
    well["Exercise_Minutes"] = well["Date"].map(daily["H02"]).to_numpy()
    well["Study_Hours"] = (well["Date"].map(daily["H04"]) / 60).round(2).to_numpy()

    refl["Overall_Rating"] = np.clip(np.round((mood + energy) / 2 + rng.normal(0, 0.5, n)), 1, 5)
    refl["Biggest_Win"] = rng.choice(WINS, n)
    refl["Main_Challenge"] = rng.choice(CHALLENGES, n)
    refl["Tomorrow_Plan"] = rng.choice(PLANS, n)
    return {**cleaned, "habit_log": log, "wellness": well, "reflection": refl}


def main():
    cleaned, _ = clean_workbook(extract_workbook())
    demo = build_demo(cleaned)
    issues = validate_all(demo)
    if len(issues):
        print(issues.to_string())
        raise SystemExit("The demo data breaks the rules; nothing was written.")
    write_outputs(build_outputs(demo, AS_OF), DEMO_DIR)
    print(load_all(DEMO_DIR, schema="habitiq_demo").to_string(index=False))


if __name__ == "__main__":
    main()