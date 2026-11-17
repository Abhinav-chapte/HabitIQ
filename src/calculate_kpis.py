import numpy as np
import pandas as pd

from src.transform import STATUS_ORDER, build_streaks


def calculate_overall_kpis(fact):
    due = fact[fact["Is_Due"]]
    completed = int((due["Status"] == "Completed").sum())
    partial = int((due["Status"] == "Partial").sum())
    missed = int((due["Status"] == "Missed").sum())
    not_logged = int((due["Status"] == "Not Logged").sum())
    logged = completed + partial + missed
    return pd.Series({
        "Scheduled_Total": len(fact),
        "Due_To_Date": len(due),
        "Logged": logged,
        "Completed": completed,
        "Partial": partial,
        "Missed": missed,
        "Not_Logged_Due": not_logged,
        "Completion_Rate": completed / logged if logged else np.nan,
        "Partial_Rate": partial / logged if logged else np.nan,
        "Logging_Consistency": logged / len(due) if len(due) else np.nan,
    })


def calculate_habit_kpis(fact, break_on_not_logged=False):
    due = fact[fact["Is_Due"]]
    ids = sorted(fact["Habit_ID"].unique())
    counts = (pd.crosstab(due["Habit_ID"], due["Status"])
              .reindex(index=ids, columns=STATUS_ORDER, fill_value=0))
    out = counts.rename(columns={"Not Logged": "Not_Logged_Due"})
    out["Due"] = out.sum(axis=1)
    out["Logged"] = out["Completed"] + out["Partial"] + out["Missed"]
    out["Completion_Rate"] = out["Completed"] / out["Logged"].where(out["Logged"] > 0)
    out["Logging_Consistency"] = out["Logged"] / out["Due"].where(out["Due"] > 0)
    streaks = build_streaks(fact, break_on_not_logged).set_index("Habit_ID")
    out = out.join(streaks[["Habit_Name", "Current_Streak", "Longest_Streak"]])
    return out.reset_index()


def calculate_wellness_averages(wellness):
    measures = ["Sleep_Hours", "Study_Hours", "Mood_Score", "Energy_Score", "Stress_Score"]
    return pd.DataFrame({
        "Measure": measures,
        "Average": [wellness[m].mean() for m in measures],
        "Days_With_Data": [int(wellness[m].notna().sum()) for m in measures],
    })


def calculate_goal_progress(goals, fact, as_of):
    as_of = pd.Timestamp(as_of)
    rows = []
    for g in goals.itertuples(index=False):
        window = fact[(fact["Habit_ID"] == g.Habit_ID)
                      & (fact["Date"] >= g.Goal_Start_Date)
                      & (fact["Date"] <= g.Goal_End_Date)]
        due = window[window["Is_Due"]]
        completed = int((window["Status"] == "Completed").sum())
        if g.Goal_Status != "Active":
            result = "Inactive"
        elif completed >= g.Target_Value:
            result = "Achieved"
        elif g.Goal_End_Date >= as_of:
            result = "In progress"
        else:
            result = "Not achieved"
        rows.append({
            "Goal_ID": g.Goal_ID, "Habit_ID": g.Habit_ID, "Period": g.Period,
            "Goal_Start_Date": g.Goal_Start_Date, "Goal_End_Date": g.Goal_End_Date,
            "Target_Days": g.Target_Value, "Completed_Days": completed,
            "Scheduled_Days": len(window),
            "Not_Logged_Due": int((due["Status"] == "Not Logged").sum()),
            "Result": result,
        })
    return pd.DataFrame(rows)