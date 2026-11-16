import pandas as pd

ISSUE_COLUMNS = ["check", "severity", "sheet", "excel_row", "column", "value", "message"]

REQUIRED_COLUMNS = {
    "habit_master": ["Habit_ID", "Habit_Name", "Category", "Unit", "Daily_Target",
                     "Habit_Type", "Target_Direction", "Start_Date",
                     "Frequency", "Priority", "Is_Active"],
    "habit_log": ["Log_ID", "Date", "Habit_ID"],
    "wellness": ["Date"],
    "goals": ["Goal_ID", "Habit_ID", "Period", "Goal_Start_Date",
              "Goal_End_Date", "Target_Value", "Unit", "Goal_Status"],
    "schedule": ["Habit_ID", "Day", "Is_Scheduled"],
    "reflection": ["Date"],
}


def make_issue(check, severity, sheet, index, column, value, message):
    """Build one data-quality issue. Excel row = pandas index + 2 (row 1 is the header)."""
    return {
        "check": check,
        "severity": severity,
        "sheet": sheet,
        "excel_row": int(index) + 2,
        "column": column,
        "value": None if value is None or pd.isna(value) else repr(str(value)),
        "message": message,
    }


def issues_to_frame(issues):
    return pd.DataFrame(issues, columns=ISSUE_COLUMNS)


def check_required(df, sheet, columns):
    issues = []
    for col in columns:
        for idx in df.index[df[col].isna()]:
            issues.append(make_issue("missing_required_value", "ERROR", sheet,
                                     idx, col, None, "Required value is empty"))
    return issues


def check_duplicates(df, sheet, key_columns, check_name):
    issues = []
    is_dup = df.duplicated(subset=key_columns, keep=False)
    for idx, row in df[is_dup].iterrows():
        value = " | ".join(str(row[c]) for c in key_columns)
        issues.append(make_issue(check_name, "ERROR", sheet, idx,
                                 ", ".join(key_columns), value,
                                 "Duplicate key: this combination appears more than once"))
    return issues


def check_foreign_key(df, sheet, column, valid_values, check_name):
    issues = []
    bad = df.loc[~df[column].isin(valid_values), column]
    for idx, value in bad.items():
        issues.append(make_issue(check_name, "ERROR", sheet, idx, column, value,
                                 "Value not found in the parent table"))
    return issues


def validate_keys_and_required(data):
    """Run the key and required-value checks on the dict from extract_workbook()."""
    issues = []
    for name, cols in REQUIRED_COLUMNS.items():
        issues += check_required(data[name], name, cols)

    issues += check_duplicates(data["habit_master"], "habit_master", ["Habit_ID"], "duplicate_key")
    issues += check_duplicates(data["habit_log"], "habit_log", ["Log_ID"], "duplicate_key")
    issues += check_duplicates(data["habit_log"], "habit_log", ["Habit_ID", "Date"], "duplicate_habit_date")
    issues += check_duplicates(data["goals"], "goals", ["Goal_ID"], "duplicate_key")
    issues += check_duplicates(data["schedule"], "schedule", ["Habit_ID", "Day"], "duplicate_key")
    issues += check_duplicates(data["wellness"], "wellness", ["Date"], "duplicate_key")
    issues += check_duplicates(data["reflection"], "reflection", ["Date"], "duplicate_key")

    master_ids = data["habit_master"]["Habit_ID"]
    for name in ["habit_log", "schedule", "goals"]:
        issues += check_foreign_key(data[name], name, "Habit_ID", master_ids, "invalid_habit_id")

    return issues_to_frame(issues)
TYPE_RULES = [
    ("habit_master", "Daily_Target", "number"),
    ("habit_master", "Start_Date", "date"),
    ("habit_master", "End_Date", "date"),
    ("habit_log", "Date", "date"),
    ("habit_log", "Target_Value", "number"),
    ("habit_log", "Actual_Value", "number"),
    ("habit_log", "Completion_Percentage", "number"),
    ("wellness", "Date", "date"),
    ("wellness", "Sleep_Hours", "number"),
    ("wellness", "Mood_Score", "number"),
    ("wellness", "Energy_Score", "number"),
    ("wellness", "Stress_Score", "number"),
    ("wellness", "Water_Intake_L", "number"),
    ("wellness", "Screen_Time_Hours", "number"),
    ("wellness", "Exercise_Minutes", "number"),
    ("wellness", "Study_Hours", "number"),
    ("goals", "Goal_Start_Date", "date"),
    ("goals", "Goal_End_Date", "date"),
    ("goals", "Target_Value", "number"),
    ("reflection", "Date", "date"),
    ("reflection", "Overall_Rating", "number"),
]

LIST_RULES = [
    ("habit_master", "Target_Direction", "Target_Direction"),
    ("habit_master", "Habit_Type", "Habit_Type"),
    ("habit_master", "Frequency", "Frequency"),
    ("habit_master", "Priority", "Priority"),
    ("habit_master", "Is_Active", "Is_Active"),
    ("habit_log", "Direction", "Target_Direction"),
    ("schedule", "Day", "Day"),
    ("schedule", "Is_Scheduled", "Is_Scheduled"),
    ("goals", "Period", "Period"),
    ("goals", "Unit", "Goal_Unit"),
    ("goals", "Goal_Status", "Goal_Status"),
]

STATUS_VALUES = ["Completed", "Partial", "Missed", "Not Logged"]

# (sheet, column, low, high, low_is_strict)
RANGE_RULES = [
    ("habit_master", "Daily_Target", 0, None, True),
    ("habit_log", "Target_Value", 0, None, True),
    ("habit_log", "Actual_Value", 0, None, False),
    ("habit_log", "Completion_Percentage", 0, 1, False),
    ("wellness", "Sleep_Hours", 0, 24, False),
    ("wellness", "Mood_Score", 1, 5, False),
    ("wellness", "Energy_Score", 1, 5, False),
    ("wellness", "Stress_Score", 1, 5, False),
    ("wellness", "Water_Intake_L", 0, 10, False),
    ("wellness", "Screen_Time_Hours", 0, 24, False),
    ("wellness", "Exercise_Minutes", 0, 1440, False),
    ("wellness", "Study_Hours", 0, 24, False),
    ("goals", "Target_Value", 1, None, False),
    ("reflection", "Overall_Rating", 1, 5, False),
]


def check_types(df, sheet, column, kind):
    issues = []
    present = df[column].notna()
    if kind == "date" and pd.api.types.is_numeric_dtype(df[column]):
        bad_index = df.index[present]          # a plain number is not a date
    else:
        if kind == "date":
            converted = pd.to_datetime(df[column], errors="coerce")
        else:
            converted = pd.to_numeric(df[column], errors="coerce")
        bad_index = df.index[present & converted.isna()]
    for idx in bad_index:
        issues.append(make_issue("invalid_type", "ERROR", sheet, idx, column,
                                 df.loc[idx, column], f"Value cannot be read as a {kind}"))
    return issues


def check_allowed(df, sheet, column, allowed, check_name):
    issues = []
    allowed = set(allowed)
    present = df[column].notna()
    bad = df.loc[present & ~df[column].isin(allowed), column]
    for idx, value in bad.items():
        issues.append(make_issue(check_name, "ERROR", sheet, idx, column, value,
                                 "Value is not in the allowed list"))
    return issues


def check_range(df, sheet, column, low=None, high=None, low_strict=False):
    issues = []
    values = pd.to_numeric(df[column], errors="coerce")
    too_low = pd.Series(False, index=df.index)
    too_high = pd.Series(False, index=df.index)
    if low is not None:
        too_low = (values <= low) if low_strict else (values < low)
    if high is not None:
        too_high = values > high
    for idx in df.index[too_low | too_high]:
        issues.append(make_issue("out_of_range", "ERROR", sheet, idx, column,
                                 df.loc[idx, column],
                                 f"Value outside the allowed range (low={low}, high={high})"))
    return issues


def check_unscheduled(log, schedule):
    issues = []
    off_days = set(zip(schedule.loc[schedule["Is_Scheduled"] == "No", "Habit_ID"],
                       schedule.loc[schedule["Is_Scheduled"] == "No", "Day"]))
    weekday = pd.to_datetime(log["Date"], errors="coerce").dt.day_name()
    for idx, habit, day in zip(log.index, log["Habit_ID"], weekday):
        if (habit, day) in off_days:
            issues.append(make_issue("unscheduled_entry", "ERROR", "habit_log", idx,
                                     "Habit_ID, Date", f"{habit} | {day}",
                                     "A log row exists on a day this habit is not scheduled"))
    return issues


def validate_rules(data):
    issues = []
    for sheet, column, kind in TYPE_RULES:
        issues += check_types(data[sheet], sheet, column, kind)

    lists = data["lists"]
    for sheet, column, list_column in LIST_RULES:
        issues += check_allowed(data[sheet], sheet, column,
                                lists[list_column].dropna(), "invalid_category")
    issues += check_allowed(data["habit_log"], "habit_log", "Status", STATUS_VALUES, "invalid_status")

    for sheet, column, low, high, strict in RANGE_RULES:
        issues += check_range(data[sheet], sheet, column, low, high, strict)

    issues += check_unscheduled(data["habit_log"], data["schedule"])
    return issues_to_frame(issues)


def validate_all(data):
    frames = [f for f in (validate_keys_and_required(data), validate_rules(data)) if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else issues_to_frame([])