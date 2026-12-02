
import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.alerts import send_failure_alert
from src import calculate_kpis as kpi
from src import transform
from src.clean import clean_workbook, save_cleaning_log
from src.archive import archive_workbook
from src.extract import WORKBOOK_PATH, extract_workbook
from src.load import load_all
from src.validate import save_issue_log, summarize_issues, validate_all

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
LOGS = ROOT / "logs"
ARCHIVE_DIR = ROOT / "data" / "archive" / "runs"

EXIT_CODES = {"SUCCESS": 0, "BLOCKED": 1, "FAILED": 2}

logger = logging.getLogger("habitiq")


class DataQualityStop(Exception):
    """Errors remain after cleaning, so no outputs may be published."""


def setup_logging(run_time):
    LOGS.mkdir(parents=True, exist_ok=True)

    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)

    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(message)s"
    )

    handlers = [
        logging.FileHandler(
            LOGS / f"etl_{run_time:%Y%m%d_%H%M%S}.log",
            encoding="utf-8",
        ),
        logging.StreamHandler(sys.stdout),
    ]

    for handler in handlers:
        handler.setFormatter(formatter)
        logger.addHandler(handler)


def build_outputs(cleaned, as_of):
    habit_log = cleaned["habit_log"]

    dim_date = transform.build_dim_date(
        habit_log["Date"].min(),
        habit_log["Date"].max(),
        as_of,
    )

    fact = transform.build_habit_fact(cleaned, dim_date)

    overall = (
        kpi.calculate_overall_kpis(fact)
        .rename("Value")
        .rename_axis("Measure")
        .reset_index()
    )

    return {
        "dim_habit": cleaned["habit_master"],
        "dim_date": dim_date,
        "dim_habit_schedule": cleaned["schedule"],
        "fact_habit_log": fact,
        "fact_wellness": cleaned["wellness"],
        "fact_goals": cleaned["goals"],
        "fact_reflection": cleaned["reflection"],
        "daily_performance": transform.build_daily_performance(fact, dim_date),
        "weekly_performance": transform.build_weekly_performance(fact),
        "monthly_performance": transform.build_monthly_performance(fact),
        "habit_kpis": kpi.calculate_habit_kpis(fact),
        "goal_progress": kpi.calculate_goal_progress(
            cleaned["goals"], fact, as_of
        ),
        "wellness_averages": kpi.calculate_wellness_averages(
            cleaned["wellness"]
        ),
        "overall_kpis": overall,
    }


def write_outputs(outputs, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    for name, df in outputs.items():
        temp = folder / f"{name}.csv.tmp"
        df.to_csv(temp, index=False)
        temp.replace(folder / f"{name}.csv")


def append_history(row):
    path = LOGS / "etl_run_history.csv"
    header = ",".join(row.keys())

    if path.exists():
        content = path.read_text(encoding="utf-8")
        first_line = content.splitlines()[0] if content else ""

        if first_line != header:
            path.replace(
                LOGS / f"etl_run_history_{datetime.now():%Y%m%d_%H%M%S}.csv"
            )

    pd.DataFrame([row]).to_csv(
        path,
        mode="a",
        header=not path.exists(),
        index=False,
    )


def run_pipeline(
    workbook_path=WORKBOOK_PATH,
    as_of=None,
    output_dir=PROCESSED,
    load=True,
    archive=True,
):
    started = datetime.now()
    setup_logging(started)

    stats = {
        "raw_issues": 0,
        "cleaning_changes": 0,
        "remaining_errors": 0,
        "warnings": 0,
        "files_written": 0,
        "rows_loaded": 0,
    }

    status, message, as_of_text = "FAILED", "", str(as_of)
    archive_name = ""

    try:
        as_of = (
            pd.Timestamp(as_of)
            if as_of
            else pd.Timestamp.today().normalize()
        )

        as_of_text = str(as_of.date())

        logger.info(
            "Run started | workbook=%s | as_of=%s",
            workbook_path,
            as_of_text,
        )

        # 1. Extract
        data = extract_workbook(workbook_path)

        logger.info(
            "Extract: %d sheets, %d rows in total",
            len(data),
            sum(len(df) for df in data.values()),
        )

        # 2. Validate raw data
        raw_issues = validate_all(data)
        stats["raw_issues"] = len(raw_issues)

        logger.info(
            "Validate (raw data): %d issues",
            len(raw_issues),
        )

        if len(raw_issues):
            logger.info(
                "\n%s",
                summarize_issues(raw_issues).to_string(),
            )

            logger.info(
                "Saved %s",
                save_issue_log(raw_issues, LOGS, "raw", started).name,
            )

        # 3. Clean
        cleaned, changes = clean_workbook(data)
        stats["cleaning_changes"] = len(changes)

        logger.info(
            "Clean: %d changes recorded",
            len(changes),
        )

        if len(changes):
            logger.info(
                "Saved %s",
                save_cleaning_log(changes, LOGS, started).name,
            )

        # 4. Validate cleaned data
        issues = validate_all(cleaned)

        errors = issues[issues["severity"] == "ERROR"]

        stats["remaining_errors"] = len(errors)
        stats["warnings"] = len(issues) - len(errors)

        logger.info(
            "Validate (cleaned data): %d errors, %d warnings",
            stats["remaining_errors"],
            stats["warnings"],
        )

        if len(issues):
            save_issue_log(
                issues,
                LOGS,
                "after_cleaning",
                started,
            )

        if len(errors):
            raise DataQualityStop(
                f"{len(errors)} ERROR issue(s) remain after cleaning; "
                "no outputs were written"
            )

        # 5. Transform and calculate KPIs
        outputs = build_outputs(cleaned, as_of)

        # 6. Write CSV outputs
        write_outputs(outputs, output_dir)
        stats["files_written"] = len(outputs)

        logger.info(
            "Transform and KPIs done; %d files written to %s",
            len(outputs),
            output_dir,
        )

        # 7. Load data into PostgreSQL
        if load:
            try:
                loaded = load_all(output_dir)

            except Exception as exc:
                raise RuntimeError(
                    "Database load failed; the CSV files were written "
                    f"but the database was not changed "
                    f"({type(exc).__name__})"
                ) from exc

            stats["rows_loaded"] = int(
                loaded["csv_rows"].sum()
            )

            logger.info(
                "Load: %d rows upserted into %d tables (%d new)",
                stats["rows_loaded"],
                len(loaded),
                int(loaded["new_rows"].sum()),
            )

            logger.info(
                "\n%s",
                loaded.to_string(index=False),
            )

            # 8. Archive workbook only after a successful database load
            if archive:
                try:
                    info = archive_workbook(
                        workbook_path,
                        ARCHIVE_DIR,
                    )

                    archive_name = info["file"]

                    logger.info(
                        "Archive: %s (%s, %d old copies removed)",
                        info["file"],
                        info["action"],
                        info["removed"],
                    )

                except Exception as exc:
                    logger.warning(
                        "Archive failed (the run itself succeeded): %s",
                        exc,
                    )
            else:
                logger.info("Archive skipped (--no-archive)")

        else:
            logger.info(
                "Load skipped (--no-load); archive skipped"
            )

        status = "SUCCESS"

    except DataQualityStop as exc:
        status, message = "BLOCKED", str(exc)
        logger.error(message)

    except Exception as exc:
        status = "FAILED"
        message = f"{type(exc).__name__}: {exc}"
        logger.exception("Unexpected error")

    finally:
        seconds = round(
            (datetime.now() - started).total_seconds(),
            1,
        )

        logger.info(
            "Run finished | status=%s | %.1f s",
            status,
            seconds,
        )

        # 9. Record run history
        append_history({
            "run_time": started.strftime("%Y-%m-%d %H:%M:%S"),
            "status": status,
            "as_of": as_of_text,
            **stats,
            "seconds": seconds,
            "message": message,
            "archive": archive_name,
        })

        # 10. Send failure alert if needed
        try:
            send_failure_alert(
                status=status,
                message=message,
                run_time=started.strftime("%Y-%m-%d %H:%M:%S"),
            )

        except Exception:
            logger.exception(
                "Failure alert system encountered an unexpected error."
            )

    return status


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the HabitIQ ETL pipeline"
    )

    parser.add_argument(
        "--as-of",
        help="Cut-off date, YYYY-MM-DD (default: today)",
    )

    parser.add_argument(
        "--workbook",
        default=str(WORKBOOK_PATH),
        help="Path to the Excel workbook",
    )

    parser.add_argument(
        "--no-load",
        action="store_true",
        help="Write the CSV files but skip the database load",
    )

    parser.add_argument(
        "--no-archive",
        action="store_true",
        help="Skip workbook archiving",
    )

    args = parser.parse_args(argv)

    status = run_pipeline(
        args.workbook,
        args.as_of,
        load=not args.no_load,
        archive=not args.no_archive,
    )

    return EXIT_CODES[status]


if __name__ == "__main__":
    sys.exit(main())
