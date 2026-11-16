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