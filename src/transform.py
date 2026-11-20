import numpy as np
import pandas as pd

STATUS_ORDER = ["Completed", "Partial", "Missed", "Not Logged"]


def build_dim_date(start, end, as_of=None):
    as_of = pd.Timestamp(as_of) if as_of is not None else pd.Timestamp.today().normalize()
    dim = pd.DataFrame({"Date": pd.date_range(start, end, freq="D")})
    dow = dim["Date"].dt.day_of_week
    dim["Date_Key"] = dim["Date"].dt.strftime("%Y%m%d").astype(int)
    dim["Year"] = dim["Date"].dt.year
    dim["Month"] = dim["Date"].dt.month
    dim["Month_Name"] = dim["Date"].dt.month_name()
    dim["Day"] = dim["Date"].dt.day_name()
    dim["Is_Weekend"] = dow >= 5
    dim["Week_Start"] = dim["Date"] - pd.to_timedelta(dow, unit="D")
    dim["Is_Due"] = dim["Date"] <= as_of
    return dim


def build_habit_fact(cleaned, dim_date):
    master = cleaned["habit_master"][["Habit_ID", "Habit_Name", "Category", "Habit_Type", "Priority"]]
    fact = cleaned["habit_log"].merge(master, on="Habit_ID", how="left", validate="many_to_one")
    fact = fact.merge(dim_date[["Date", "Day", "Is_Weekend", "Week_Start", "Is_Due"]],
                      on="Date", how="left", validate="many_to_one")
    fact["Is_Logged"] = fact["Status"] != "Not Logged"
    return fact


def build_daily_performance(fact, dim_date):
    daily = (pd.crosstab(fact["Date"], fact["Status"])
             .reindex(columns=STATUS_ORDER, fill_value=0)
             .rename(columns={"Not Logged": "Not_Logged"}))
    daily["Scheduled"] = daily.sum(axis=1)
    daily["Logged"] = daily["Completed"] + daily["Partial"] + daily["Missed"]
    daily["Completion_Rate"] = daily["Completed"] / daily["Logged"].where(daily["Logged"] > 0)
    daily["Logging_Consistency"] = daily["Logged"] / daily["Scheduled"]
    daily["Avg_Completion_Pct"] = fact.groupby("Date")["Completion_Percentage"].mean()
    daily = daily.reset_index().merge(dim_date[["Date", "Day", "Is_Weekend", "Is_Due"]],
                                      on="Date", how="left", validate="one_to_one")
    daily.loc[~daily["Is_Due"], "Logging_Consistency"] = np.nan
    return daily


def build_period_performance(fact, period_col):
    counts = (pd.crosstab(fact[period_col], fact["Status"])
              .reindex(columns=STATUS_ORDER, fill_value=0)
              .rename(columns={"Not Logged": "Not_Logged"}))
    out = counts.copy()
    out["Scheduled"] = out.sum(axis=1)
    out["Due"] = (fact[fact["Is_Due"]].groupby(period_col).size()
                  .reindex(out.index, fill_value=0))
    out["Logged"] = out["Completed"] + out["Partial"] + out["Missed"]
    out["Completion_Rate"] = out["Completed"] / out["Logged"].where(out["Logged"] > 0)
    out["Logging_Consistency"] = out["Logged"] / out["Due"].where(out["Due"] > 0)
    out["Avg_Completion_Pct"] = fact.groupby(period_col)["Completion_Percentage"].mean()
    return out.reset_index()


def build_weekly_performance(fact):
    return build_period_performance(fact, "Week_Start")


def build_monthly_performance(fact):
    f = fact.assign(Month_Start=fact["Date"].dt.to_period("M").dt.to_timestamp())
    return build_period_performance(f, "Month_Start")


def streak_lengths(statuses, break_on_not_logged=False):
    longest = current = 0
    for s in statuses:
        if s == "Completed":
            current += 1
            longest = max(longest, current)
        elif s in ("Partial", "Missed"):
            current = 0
        elif s == "Not Logged" and break_on_not_logged:
            current = 0
    return current, longest


def build_streaks(fact, break_on_not_logged=False):
    due = fact[fact["Is_Due"]].sort_values(["Habit_ID", "Date"])
    rows = []
    for habit_id in sorted(fact["Habit_ID"].unique()):
        g = due[due["Habit_ID"] == habit_id]
        current, longest = streak_lengths(g["Status"], break_on_not_logged)
        rows.append({
            "Habit_ID": habit_id,
            "Habit_Name": fact.loc[fact["Habit_ID"] == habit_id, "Habit_Name"].iloc[0],
            "Current_Streak": current,
            "Longest_Streak": longest,
            "Not_Logged_Due": int((g["Status"] == "Not Logged").sum()),
        })
    return pd.DataFrame(rows)