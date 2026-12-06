
"""
HabitIQ Weekly Automated Reporting

Generates:
1. Weekly Markdown report
2. Weekly habit-level CSV

Supports:
- Personal schema: habitiq
- Demo schema: habitiq_demo
"""

import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src.database import get_engine
from src.load import ALLOWED_SCHEMAS


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

LOGS = ROOT / "logs"
REPORTS = ROOT / "reports" / "weekly"

MIN_LOGGED_FOR_RANKING = 3
STALE_HOURS = 50

CSV_COLUMNS = [
    "habit_id",
    "habit_name",
    "scheduled",
    "due",
    "completed",
    "partial",
    "missed",
    "logged",
    "completion_rate",
    "logging_consistency",
]


# ==================================================
# 2. DATE AND FORMATTING HELPERS
# ==================================================

def last_complete_week_start(as_of: date) -> date:
    """Return Monday of the most recently completed week."""
    current_monday = as_of - timedelta(days=as_of.weekday())
    return current_monday - timedelta(days=7)


def validate_week_start(week_start: date) -> None:
    """Ensure the supplied date is a Monday."""
    if week_start.weekday() != 0:
        raise ValueError(
            f"{week_start} is not a Monday. "
            "Please provide a Monday as --week-start."
        )


def week_end_date(week_start: date) -> date:
    """Return Sunday of the selected week."""
    return week_start + timedelta(days=6)


def format_percentage(value) -> str:
    """Format a decimal rate as a percentage."""
    if pd.isna(value):
        return "N/A"

    return f"{float(value) * 100:.2f}%"


def format_logging_consistency(value, logged) -> str:
    """Return N/A when no entries were logged."""
    if pd.isna(logged) or int(logged) == 0:
        return "N/A"

    return format_percentage(value)


def format_percentage_point_change(current, previous) -> str:
    """Format the difference between two decimal rates in percentage points."""
    if pd.isna(current) or pd.isna(previous):
        return "N/A"

    change = (float(current) - float(previous)) * 100

    return f"{change:+.2f} pp"


def format_number(value, decimals=2) -> str:
    """Format a numeric value safely."""
    if pd.isna(value):
        return "N/A"

    return f"{float(value):.{decimals}f}"


def safe_value(value, default="N/A"):
    """Replace missing values with a readable default."""
    if pd.isna(value):
        return default

    return value


# ==================================================
# 3. DATABASE FETCHING
# ==================================================

def fetch_inputs(engine, schema: str, week_start: date) -> dict:
    """
    Fetch weekly report data from the verified SQL views.

    Schema names are restricted using ALLOWED_SCHEMAS.
    """

    if schema not in ALLOWED_SCHEMAS:
        raise ValueError(f"Unknown schema: {schema}")

    week_end = week_end_date(week_start)

    with engine.connect() as conn:

        # ------------------------------------------
        # Database as-of date
        # ------------------------------------------

        as_of = conn.execute(
            text(f"SELECT as_of FROM {schema}.vw_as_of")
        ).scalar_one()

        # ------------------------------------------
        # Weekly summary
        # ------------------------------------------

        weekly = pd.read_sql_query(
            text(f"""
                SELECT *
                FROM {schema}.vw_weekly_performance
                WHERE week_start = :week_start
            """),
            conn,
            params={"week_start": week_start}
        )

        # ------------------------------------------
        # Previous week's summary
        # ------------------------------------------

        previous_week_start = week_start - timedelta(days=7)

        previous_weekly = pd.read_sql_query(
            text(f"""
                SELECT *
                FROM {schema}.vw_weekly_performance
                WHERE week_start = :week_start
            """),
            conn,
            params={"week_start": previous_week_start}
        )

        # ------------------------------------------
        # Habit-level weekly data
        # ------------------------------------------

        habits = pd.read_sql_query(
            text(f"""
                SELECT *
                FROM {schema}.vw_habit_log_enriched
                WHERE week_start = :week_start
                  AND is_due = TRUE
                ORDER BY habit_id, log_date
            """),
            conn,
            params={"week_start": week_start}
        )

        # ------------------------------------------
        # Goal progress
        # ------------------------------------------

        goals = pd.read_sql_query(
            text(f"""
                SELECT *
                FROM {schema}.vw_goal_progress
                WHERE goal_start_date <= :week_end
                  AND goal_end_date >= :week_start
                ORDER BY goal_start_date, habit_id
            """),
            conn,
            params={
                "week_start": week_start,
                "week_end": week_end
            }
        )

        # ------------------------------------------
        # Wellness summary
        # ------------------------------------------

        wellness = pd.read_sql_query(
            text(f"""
                SELECT *
                FROM {schema}.vw_wellness_summary
                WHERE wellness_date BETWEEN :week_start AND :week_end
                ORDER BY wellness_date
            """),
            conn,
            params={
                "week_start": week_start,
                "week_end": week_end
            }
        )

        # ------------------------------------------
        # Habit streaks
        # ------------------------------------------

        streaks = pd.read_sql_query(
            text(f"""
                SELECT
                    habit_id,
                    current_streak,
                    longest_streak
                FROM {schema}.vw_habit_streaks
                ORDER BY habit_id
            """),
            conn
        )

    return {
        "as_of": as_of,
        "weekly": weekly,
        "previous_weekly": previous_weekly,
        "habits": habits,
        "goals": goals,
        "wellness": wellness,
        "streaks": streaks,
    }


# ==================================================
# 4. HABIT-LEVEL CALCULATIONS
# ==================================================

def calculate_habit_metrics(habits: pd.DataFrame) -> pd.DataFrame:
    """Calculate weekly metrics separately for each habit."""

    if habits.empty:
        return pd.DataFrame()

    rows = []

    for (habit_id, habit_name), group in habits.groupby(
        ["habit_id", "habit_name"]
    ):

        logged_group = group[group["is_logged"] == True]

        scheduled = len(group)
        logged = len(logged_group)

        completed = int(
            (group["status"] == "Completed").sum()
        )

        partial = int(
            (group["status"] == "Partial").sum()
        )

        missed = int(
            (group["status"] == "Missed").sum()
        )

        not_logged = int(
            (
                (group["is_due"] == True)
                & (group["is_logged"] == False)
            ).sum()
        )

        avg_completion = (
            logged_group["completion_pct"].mean()
            if logged > 0
            else None
        )

        rows.append({
            "habit_id": habit_id,
            "habit_name": habit_name,
            "scheduled": scheduled,
            "logged": logged,
            "completed": completed,
            "partial": partial,
            "missed": missed,
            "not_logged": not_logged,
            "avg_completion_pct": avg_completion,
        })

    result = pd.DataFrame(rows)

    # Match vw_weekly_performance definitions:
    # completion_rate = completed / logged
    # logging_consistency = logged / due
    # This query includes due entries only, so scheduled == due.

    result["completion_rate"] = (
        result["completed"]
        / result["logged"].where(result["logged"] > 0)
    )

    result["logging_consistency"] = (
        result["logged"]
        / result["scheduled"].where(result["scheduled"] > 0)
    )

    # Rank only habits with at least 3 logged occurrences.

    eligible = result["logged"] >= MIN_LOGGED_FOR_RANKING

    result["rank"] = pd.NA

    result.loc[eligible, "rank"] = (
        result.loc[eligible, "avg_completion_pct"]
        .rank(method="min", ascending=False)
        .astype("Int64")
    )

    result = result.sort_values(
        ["rank", "habit_id"],
        na_position="last"
    ).reset_index(drop=True)

    return result


# ==================================================
# 5. ETL FRESHNESS CHECK
# ==================================================

def last_run_line(now: datetime) -> str:
    """Describe the latest ETL run and flag stale data."""

    history_path = LOGS / "etl_run_history.csv"

    if not history_path.exists():
        return (
            "WARNING: ETL run history file was not found. "
            "Data freshness could not be verified."
        )

    try:
        history = pd.read_csv(history_path)

        if history.empty:
            return "WARNING: ETL run history contains no records."

        latest = history.iloc[-1]

        run_time = pd.to_datetime(latest["run_time"])
        status = str(latest["status"]).strip()

        age_hours = (
            now - run_time.to_pydatetime()
        ).total_seconds() / 3600

        message = (
            f"Latest ETL run: {run_time} | "
            f"Status: {status} | "
            f"Age: {age_hours:.1f} hours"
        )

        if status != "SUCCESS":
            message += " | WARNING: Latest ETL run was not successful."

        elif age_hours > STALE_HOURS:
            message += (
                f" | WARNING: Data is stale "
                f"(older than {STALE_HOURS} hours)."
            )

        else:
            message += " | Data freshness: OK."

        return message

    except Exception as exc:
        return f"WARNING: Could not read ETL history: {exc}"


# ==================================================
# 6. WELLNESS SUMMARY
# ==================================================

def build_wellness_summary(wellness: pd.DataFrame) -> list:
    """Calculate wellness averages using available sample days."""

    if wellness.empty:
        return []

    columns = [
        ("sleep_hours", "Sleep (hours)"),
        ("mood_score", "Mood score"),
        ("energy_score", "Energy score"),
        ("stress_score", "Stress score"),
        ("water_intake_l", "Water intake (litres)"),
        ("screen_time_hours", "Screen time (hours)"),
        ("exercise_minutes", "Exercise (minutes)"),
        ("study_hours", "Study (hours)"),
        ("overall_rating", "Overall rating"),
    ]

    summaries = []

    for column, label in columns:

        if column not in wellness.columns:
            continue

        values = pd.to_numeric(
            wellness[column], errors="coerce"
        ).dropna()

        if values.empty:
            continue

        summaries.append({
            "label": label,
            "average": values.mean(),
            "days": len(values),
        })

    return summaries


# ==================================================
# 7. MARKDOWN REPORT GENERATION
# ==================================================

def build_report(
    inputs: dict,
    habit_metrics: pd.DataFrame,
    week_start: date,
    schema: str,
    now: datetime
):

    weekly = inputs["weekly"]
    previous_weekly = inputs["previous_weekly"]
    goals = inputs["goals"]
    streaks = inputs["streaks"]
    wellness = inputs["wellness"]

    if weekly.empty:
        return None

    summary = weekly.iloc[0]

    week_end = week_end_date(week_start)
    as_of = inputs["as_of"]

    elapsed_days = max(
        0,
        min(7, (as_of - week_start).days + 1)
    )

    is_complete = as_of >= week_end

    if is_complete:
        period_label = "Complete week"
    else:
        period_label = f"Partial week ({elapsed_days}/7 days elapsed)"

    lines = []

    lines.append("# HabitIQ Weekly Performance Report")
    lines.append("")
    lines.append(f"**Schema:** `{schema}`")
    lines.append(f"**Week:** {week_start} to {week_end}")
    lines.append(f"**Period type:** {period_label}")
    lines.append(f"**Database as-of date:** {as_of}")
    lines.append(f"**Generated:** {now:%Y-%m-%d %H:%M:%S}")
    lines.append("")

    # ----------------------------------------------
    # Weekly overview
    # ----------------------------------------------

    lines.append("## 1. Weekly Overview")
    lines.append("")

    lines.append(f"- Scheduled: {summary['scheduled']}")
    lines.append(f"- Logged: {summary['logged']}")
    lines.append(f"- Completed: {summary['completed']}")
    lines.append(f"- Partial: {summary['partial']}")
    lines.append(f"- Missed: {summary['missed']}")
    lines.append(f"- Not logged: {summary['not_logged']}")

    lines.append(
        f"- Completion rate: "
        f"{format_percentage(summary['completion_rate'])}"
    )

    lines.append(
        f"- Logging consistency: "
        f"{format_logging_consistency(summary['logging_consistency'], summary['logged'])}"
    )

    lines.append(
        f"- Average completion: "
        f"{format_percentage(summary['avg_completion_pct'])}"
    )

    lines.append("")

    lines.append(
        "> Not logged means the habit has no recorded entry. "
        "It is not automatically a failure."
    )

    lines.append("")

    # ----------------------------------------------
    # Week-over-week comparison
    # ----------------------------------------------

    lines.append("## 2. Week-over-Week Comparison")
    lines.append("")

    if previous_weekly.empty:
        lines.append("No previous-week data is available for comparison.")

    else:
        previous = previous_weekly.iloc[0]

        lines.append(
            f"Previous week: "
            f"{week_start - timedelta(days=7)} to "
            f"{week_start - timedelta(days=1)}"
        )

        lines.append("")

        lines.append("| Metric | Previous Week | Current Week | Change |")
        lines.append("|---|---:|---:|---:|")

        count_metrics = [
            ("Scheduled", "scheduled"),
            ("Logged", "logged"),
            ("Completed", "completed"),
            ("Partial", "partial"),
            ("Missed", "missed"),
            ("Not logged", "not_logged"),
        ]

        for label, column in count_metrics:

            if is_complete:
                change = int(summary[column]) - int(previous[column])
                change_text = f"{change:+d}"

            else:
                change_text = "N/A (partial week)"

            lines.append(
                f"| {label} | {int(previous[column])} | "
                f"{int(summary[column])} | {change_text} |"
            )

        rate_metrics = [
            ("Completion rate", "completion_rate"),
            ("Logging consistency", "logging_consistency"),
            ("Average completion", "avg_completion_pct"),
        ]

        for label, column in rate_metrics:

            previous_value = previous[column]
            current_value = summary[column]

            if column == "logging_consistency":

                previous_display = format_logging_consistency(
                    previous_value, previous["logged"]
                )

                current_display = format_logging_consistency(
                    current_value, summary["logged"]
                )

                if (
                    int(previous["logged"]) == 0
                    or int(summary["logged"]) == 0
                ):
                    change_text = "N/A"

                else:
                    change_text = format_percentage_point_change(
                        current_value, previous_value
                    )

            else:

                previous_display = format_percentage(previous_value)
                current_display = format_percentage(current_value)

                change_text = format_percentage_point_change(
                    current_value, previous_value
                )

            lines.append(
                f"| {label} | "
                f"{previous_display} | "
                f"{current_display} | "
                f"{change_text} |"
            )

        lines.append("")

        if not is_complete:
            lines.append(
                "> Count changes are not compared because the current "
                "week is incomplete. Percentage-point changes are "
                "shown as partial-to-complete week comparisons."
            )

            lines.append("")

    # ----------------------------------------------
    # Habit performance
    # ----------------------------------------------

    lines.append("## 3. Habit-Level Performance")
    lines.append("")

    if habit_metrics.empty:

        lines.append("No habit-level records were available.")

    else:

        lines.append(
            "| Habit | Scheduled | Logged | Completed | "
            "Partial | Missed | Not logged | Avg completion | Rank |"
        )

        lines.append(
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
        )

        for _, row in habit_metrics.iterrows():

            rank = (
                str(int(row["rank"]))
                if pd.notna(row["rank"])
                else "Not ranked"
            )

            lines.append(
                f"| {row['habit_name']} "
                f"| {row['scheduled']} "
                f"| {row['logged']} "
                f"| {row['completed']} "
                f"| {row['partial']} "
                f"| {row['missed']} "
                f"| {row['not_logged']} "
                f"| {format_percentage(row['avg_completion_pct'])} "
                f"| {rank} |"
            )

    lines.append("")

    lines.append(
        f"> Ranking requires at least "
        f"{MIN_LOGGED_FOR_RANKING} logged occurrences. "
        "Average completion is calculated only from logged entries."
    )

    lines.append("")

    # ----------------------------------------------
    # Goals
    # ----------------------------------------------

    lines.append("## 4. Goal Progress")
    lines.append("")

    lines.append(
        "> These are full goal-period totals for goals whose date ranges "
        "overlap this reporting week; they are not week-only totals."
    )

    lines.append("")

    if goals.empty:

        lines.append("No goals overlap this reporting week.")

    else:

        lines.append(
            "| Goal ID | Habit ID | Period | Target days | "
            "Completed days | Scheduled days | Not logged due | Result |"
        )

        lines.append(
            "|---|---|---|---:|---:|---:|---:|---|"
        )

        for _, row in goals.iterrows():

            lines.append(
                f"| {row['goal_id']} "
                f"| {row['habit_id']} "
                f"| {row['period']} "
                f"| {row['target_days']} "
                f"| {row['completed_days']} "
                f"| {row['scheduled_days']} "
                f"| {row['not_logged_due']} "
                f"| {row['result']} |"
            )

    lines.append("")

    # ----------------------------------------------
    # Missing entries
    # ----------------------------------------------

    lines.append("## 5. Entries Requiring Attention")
    lines.append("")

    if habit_metrics.empty:

        lines.append("No habit data available.")

    else:

        attention = habit_metrics[
            habit_metrics["not_logged"] > 0
        ]

        if attention.empty:

            lines.append("No due entries are currently unlogged.")

        else:

            lines.append(
                "| Habit | Due entries not logged |"
            )

            lines.append("|---|---:|")

            for _, row in attention.iterrows():

                lines.append(
                    f"| {row['habit_name']} "
                    f"| {row['not_logged']} |"
                )

    lines.append("")

    # ----------------------------------------------
    # Wellness
    # ----------------------------------------------

    lines.append("## 6. Wellness Summary")
    lines.append("")

    wellness_summary = build_wellness_summary(wellness)

    if not wellness_summary:

        lines.append("No wellness data available for this week.")

    else:

        lines.append("| Metric | Average | Sample days |")
        lines.append("|---|---:|---:|")

        for item in wellness_summary:

            lines.append(
                f"| {item['label']} "
                f"| {item['average']:.2f} "
                f"| {item['days']} |"
            )

    lines.append("")

    # ----------------------------------------------
    # Streaks
    # ----------------------------------------------

    lines.append("## 7. Habit Streaks")
    lines.append("")

    if streaks.empty:

        lines.append("No streak data available.")

    else:

        name_map = {}

        if not habit_metrics.empty:
            name_map = dict(
                zip(
                    habit_metrics["habit_id"],
                    habit_metrics["habit_name"]
                )
            )

        lines.append(
            "| Habit | Current streak | Longest streak |"
        )

        lines.append("|---|---:|---:|")

        for _, row in streaks.iterrows():

            habit_name = name_map.get(
                row["habit_id"],
                row["habit_id"]
            )

            lines.append(
                f"| {habit_name} "
                f"| {row['current_streak']} "
                f"| {row['longest_streak']} |"
            )

    lines.append("")

    # ----------------------------------------------
    # Data freshness
    # ----------------------------------------------

    lines.append("## 8. Data Freshness")
    lines.append("")

    lines.append(last_run_line(now))
    lines.append("")

    # ----------------------------------------------
    # Interpretation notes
    # ----------------------------------------------

    lines.append("## 9. Interpretation Notes")
    lines.append("")

    if not is_complete:

        lines.append(
            "- This is a partial week. Avoid comparing its counts "
            "directly with complete weeks."
        )

    lines.append(
        "- Unlogged entries represent unknown outcomes, "
        "not confirmed habit failures."
    )

    lines.append(
        "- Wellness averages are based only on recorded values. "
        "Sample-day counts are shown."
    )

    lines.append(
        "- Goal progress shows full goal-period totals for goals "
        "overlapping the selected reporting week."
    )

    lines.append(
        "- Habit-level completion rate is completed divided by logged; "
        "logging consistency is logged divided by due entries."
    )

    lines.append(
        "- Rankings are descriptive and do not establish "
        "the causes of habit performance."
    )

    lines.append("")

    lines.append("---")
    lines.append("*Generated automatically by HabitIQ.*")

    return "\n".join(lines)


# ==================================================
# 8. CSV REPORT GENERATION
# ==================================================

def build_csv_report(habit_metrics: pd.DataFrame) -> pd.DataFrame:
    """
    Prepare the required 10-column weekly habit CSV.

    The habit metrics query contains due entries only,
    so scheduled and due have the same value.
    """

    if habit_metrics.empty:
        return pd.DataFrame(columns=CSV_COLUMNS)

    csv_report = habit_metrics.copy()

    csv_report["due"] = csv_report["scheduled"]

    csv_report["completion_rate"] = (
        csv_report["completion_rate"].round(4)
    )

    csv_report["logging_consistency"] = (
        csv_report["logging_consistency"].round(4)
    )

    csv_report = csv_report.sort_values(
        "habit_id"
    ).reset_index(drop=True)

    return csv_report[CSV_COLUMNS]


# ==================================================
# 9. COMMAND-LINE ARGUMENTS
# ==================================================

def parse_arguments():

    parser = argparse.ArgumentParser(
        description="Generate HabitIQ weekly performance reports."
    )

    parser.add_argument(
        "--schema",
        choices=sorted(ALLOWED_SCHEMAS),
        default="habitiq",
        help="Database schema to report on."
    )

    parser.add_argument(
        "--week-start",
        type=date.fromisoformat,
        help="Optional Monday date in YYYY-MM-DD format."
    )

    return parser.parse_args()


# ==================================================
# 10. MAIN EXECUTION
# ==================================================

def main():

    args = parse_arguments()

    schema = args.schema
    engine = None

    try:

        print("=" * 55)
        print("HabitIQ Weekly Report Generator")
        print("=" * 55)

        print(f"Schema: {schema}")

        engine = get_engine()

        # Read database as-of date first.

        with engine.connect() as conn:

            as_of = conn.execute(
                text(f"SELECT as_of FROM {schema}.vw_as_of")
            ).scalar_one()

        # Select reporting week.

        if args.week_start:

            week_start = args.week_start
            validate_week_start(week_start)

        else:

            week_start = last_complete_week_start(as_of)

        week_end = week_end_date(week_start)

        print(f"Reporting week: {week_start} to {week_end}")
        print(f"Database as-of date: {as_of}")

        # Fetch report inputs.

        inputs = fetch_inputs(
            engine,
            schema,
            week_start
        )

        if inputs["weekly"].empty:

            print(
                "ERROR: No weekly summary data found "
                "for the selected week."
            )

            return 1

        # Calculate habit metrics.

        habit_metrics = calculate_habit_metrics(
            inputs["habits"]
        )

        # Build Markdown report.

        now = datetime.now()

        report = build_report(
            inputs,
            habit_metrics,
            week_start,
            schema,
            now
        )

        if report is None:
            print("ERROR: Could not generate report.")
            return 1

        # ------------------------------------------
        # Output directory
        # ------------------------------------------

        output_dir = REPORTS / schema

        output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        # ------------------------------------------
        # Output filenames
        # ------------------------------------------

        date_suffix = week_start.isoformat()

        markdown_path = (
            output_dir /
            f"weekly_report_{date_suffix}.md"
        )

        csv_path = (
            output_dir /
            f"weekly_habits_{date_suffix}.csv"
        )

        # ------------------------------------------
        # Save Markdown report
        # ------------------------------------------

        markdown_path.write_text(
            report,
            encoding="utf-8"
        )

        # ------------------------------------------
        # Save CSV report
        # ------------------------------------------

        csv_report = build_csv_report(habit_metrics)

        csv_report.to_csv(
            csv_path,
            index=False,
            encoding="utf-8-sig"
        )

        print("")
        print("SUCCESS: Weekly report generated.")
        print(f"Markdown: {markdown_path}")
        print(f"CSV:      {csv_path}")
        print("")

        return 0

    except ValueError as exc:

        print(f"ERROR: {exc}")
        return 2

    except Exception as exc:

        print(f"ERROR: Weekly report generation failed: {exc}")
        return 2

    finally:

        if engine is not None:
            engine.dispose()


# ==================================================
# 11. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":
    sys.exit(main())
