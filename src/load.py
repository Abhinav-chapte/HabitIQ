import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src.database import get_engine

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
SCHEMA = "habitiq"
ALLOWED_SCHEMAS = {"habitiq", "habitiq_demo"}
YES_NO = {"Yes": True, "No": False}


class LoadError(Exception):
    """The load cannot be committed safely."""


# Load order matters: parents first, so every foreign key finds its parent.
TABLES = [
    {"table": "dim_habit", "csv": "dim_habit.csv", "keys": ["habit_id"],
     "columns": {"Habit_ID": "habit_id", "Habit_Name": "habit_name", "Category": "category",
                 "Unit": "unit", "Daily_Target": "daily_target", "Habit_Type": "habit_type",
                 "Target_Direction": "target_direction", "Start_Date": "start_date",
                 "End_Date": "end_date", "Frequency": "frequency", "Priority": "priority",
                 "Is_Active": "is_active"},
     "yes_no": ["is_active"], "dates": ["start_date", "end_date"]},
    {"table": "dim_date", "csv": "dim_date.csv", "keys": ["full_date"],
     "columns": {"Date": "full_date", "Date_Key": "date_key", "Year": "year_number",
                 "Month": "month_number", "Month_Name": "month_name", "Day": "day_name",
                 "Is_Weekend": "is_weekend", "Week_Start": "week_start"},
     "dates": ["full_date", "week_start"]},
    {"table": "dim_habit_schedule", "csv": "dim_habit_schedule.csv",
     "keys": ["habit_id", "day_name"],
     "columns": {"Habit_ID": "habit_id", "Day": "day_name", "Is_Scheduled": "is_scheduled"},
     "yes_no": ["is_scheduled"]},
    {"table": "fact_habit_log", "csv": "fact_habit_log.csv", "keys": ["log_id"],
     "columns": {"Log_ID": "log_id", "Date": "log_date", "Habit_ID": "habit_id",
                 "Target_Value": "target_value", "Actual_Value": "actual_value",
                 "Status": "status", "Completion_Percentage": "completion_pct",
                 "Notes": "notes"},
     "dates": ["log_date"]},
    {"table": "fact_wellness", "csv": "fact_wellness.csv", "keys": ["wellness_date"],
     "columns": {"Date": "wellness_date", "Sleep_Hours": "sleep_hours",
                 "Wake_Up_Time": "wake_up_time", "Bed_Time": "bed_time",
                 "Mood_Score": "mood_score", "Energy_Score": "energy_score",
                 "Stress_Score": "stress_score", "Water_Intake_L": "water_intake_l",
                 "Screen_Time_Hours": "screen_time_hours", "Reflection": "reflection"},
     "dates": ["wellness_date"], "ints": ["mood_score", "energy_score", "stress_score"]},
    {"table": "fact_reflection", "csv": "fact_reflection.csv", "keys": ["reflection_date"],
     "columns": {"Date": "reflection_date", "Overall_Rating": "overall_rating",
                 "Biggest_Win": "biggest_win", "Main_Challenge": "main_challenge",
                 "Tomorrow_Plan": "tomorrow_plan"},
     "dates": ["reflection_date"], "ints": ["overall_rating"]},
    {"table": "fact_goals", "csv": "fact_goals.csv", "keys": ["goal_id"],
     "columns": {"Goal_ID": "goal_id", "Habit_ID": "habit_id", "Period": "period",
                 "Goal_Start_Date": "goal_start_date", "Goal_End_Date": "goal_end_date",
                 "Target_Value": "target_days", "Unit": "unit", "Goal_Status": "goal_status"},
     "dates": ["goal_start_date", "goal_end_date"], "ints": ["target_days"]},
]


def read_table_csv(path):
    # Only an empty cell counts as missing, so a note that says "NA" stays text.
    return pd.read_csv(path, keep_default_na=False, na_values=[""])


def prepare_rows(df, spec):
    prepared = pd.DataFrame(index=df.index)
    for csv_column, sql_column in spec["columns"].items():
        series = df[csv_column]
        if sql_column in spec.get("yes_no", []):
            unknown = set(series.dropna()) - set(YES_NO)
            if unknown:
                raise LoadError(f"{spec['table']}.{sql_column}: values other than Yes/No: {unknown}")
            series = series.map(YES_NO)
        elif sql_column in spec.get("dates", []):
            series = pd.to_datetime(series).dt.date
        elif sql_column in spec.get("ints", []):
            series = pd.to_numeric(series).astype("Int64")
        prepared[sql_column] = series
    # NaN is not NULL: convert every missing value to None so the database stores NULL.
    return [{key: (None if pd.isna(value) else value) for key, value in row.items()}
            for row in prepared.to_dict("records")]


def build_upsert(spec, schema=SCHEMA):
    columns = list(spec["columns"].values())
    keys = spec["keys"]
    insert_columns = ", ".join(columns)
    placeholders = ", ".join(f":{column}" for column in columns)
    updates = ", ".join(f"{column} = EXCLUDED.{column}" for column in columns if column not in keys)
    return text(
        f"INSERT INTO {schema}.{spec['table']} ({insert_columns}) VALUES ({placeholders}) "
        f"ON CONFLICT ({', '.join(keys)}) DO UPDATE SET {updates}"
    )


def count_rows(conn, table, schema=SCHEMA):
    return conn.execute(text(f"SELECT count(*) FROM {schema}.{table}")).scalar_one()


def load_all(csv_dir=PROCESSED, engine=None, schema=SCHEMA):
    if schema not in ALLOWED_SCHEMAS:
        raise ValueError(f"Unknown schema: {schema}")
    csv_dir = Path(csv_dir)
    engine = engine or get_engine()
    prepared = []
    for spec in TABLES:
        path = csv_dir / spec["csv"]
        if not path.exists():
            raise FileNotFoundError(f"Processed file not found: {path}")
        prepared.append((spec, prepare_rows(read_table_csv(path), spec)))

    summary = []
    with engine.begin() as conn:  # one transaction: commit at the end, or roll back on any error
        for spec, rows in prepared:
            before = count_rows(conn, spec["table"], schema)
            if rows:
                conn.execute(build_upsert(spec, schema), rows)
            after = count_rows(conn, spec["table"], schema)
            if after != len(rows):
                raise LoadError(
                    f"{spec['table']}: the table would hold {after} rows but the file has "
                    f"{len(rows)}. Rows may have been removed from the workbook; nothing was committed.")
            summary.append({"table": spec["table"], "csv_rows": len(rows),
                            "before": before, "after": after, "new_rows": after - before})
    return pd.DataFrame(summary)


def main():
    print(load_all().to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())