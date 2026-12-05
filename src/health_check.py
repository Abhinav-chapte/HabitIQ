
import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src.alert import FLAG, LOGS
from src.database import get_engine
from src.extract import WORKBOOK_PATH
from src.load import ALLOWED_SCHEMAS, PROCESSED, TABLES

ROOT = Path(__file__).resolve().parents[1]

CSV_DIRS = {
    "habitiq": PROCESSED,
    "habitiq_demo": ROOT / "data" / "demo",
}

EXPECTED_HOURS = 26
STALE_HOURS = 50

LEVEL_ORDER = {
    "PASS": 0,
    "INFO": 0,
    "WARN": 1,
    "FAIL": 2,
}


def result(level, name, detail):
    return {
        "level": level,
        "check": name,
        "detail": detail,
    }


def read_history():
    path = LOGS / "etl_run_history.csv"

    if not path.exists():
        return None

    history = pd.read_csv(path)

    if history.empty:
        return None

    history["run_time"] = pd.to_datetime(history["run_time"])
    return history


def check_history(history):
    if history is None:
        return [
            result("FAIL", "run history", "no runs recorded yet")
        ]

    return [
        result("PASS", "run history", f"{len(history)} runs recorded")
    ]


def check_last_run(history, now):
    last = history.iloc[-1]

    ok = last["status"] == "SUCCESS"
    detail = f"{last['status']} at {last['run_time']:%Y-%m-%d %H:%M}"

    if not ok:
        detail += f" - {last['message']}"

    out = [
        result("PASS" if ok else "FAIL", "last run status", detail)
    ]

    age = (now - last["run_time"]).total_seconds() / 3600

    level = (
        "PASS" if age <= EXPECTED_HOURS
        else "WARN" if age <= STALE_HOURS
        else "FAIL"
    )

    out.append(
        result(
            level,
            "last run age",
            f"{age:.1f} hours ago (expected <= {EXPECTED_HOURS})",
        )
    )

    failures = 0

    for status in reversed(history["status"].tolist()):
        if status == "SUCCESS":
            break
        failures += 1

    level = (
        "PASS" if failures == 0
        else "WARN" if failures == 1
        else "FAIL"
    )

    out.append(
        result(
            "PASS" if failures == 0 else level,
            "consecutive failed runs",
            str(failures),
        )
    )

    return out


def check_alert_flag():
    if FLAG.exists():
        return result(
            "FAIL",
            "alert flag",
            f"{FLAG.name} exists: a recent run failed",
        )

    return result("PASS", "alert flag", "none")


def check_workbook(history, workbook=WORKBOOK_PATH):
    if not workbook.exists():
        return result(
            "FAIL",
            "workbook vs last load",
            "workbook file not found",
        )

    modified = datetime.fromtimestamp(workbook.stat().st_mtime)

    successes = history[history["status"] == "SUCCESS"]

    if successes.empty:
        return result(
            "WARN",
            "workbook vs last load",
            "no successful run yet",
        )

    last_ok = successes.iloc[-1]["run_time"]

    if modified > last_ok:
        return result(
            "WARN",
            "workbook vs last load",
            f"edited {modified:%Y-%m-%d %H:%M}, after last successful run "
            f"({last_ok:%Y-%m-%d %H:%M}); loads at next run",
        )

    return result(
        "PASS",
        "workbook vs last load",
        f"last edited {modified:%Y-%m-%d %H:%M}, before last successful run",
    )


def db_table_counts(schema):
    engine = get_engine()

    with engine.connect() as conn:
        return {
            spec["table"]: conn.execute(
                text(f"SELECT count(*) FROM {schema}.{spec['table']}")
            ).scalar_one()
            for spec in TABLES
        }


def db_latest_entry(schema):
    engine = get_engine()

    with engine.connect() as conn:
        return conn.execute(
            text(
                f"SELECT max(log_date) FROM {schema}.fact_habit_log "
                "WHERE status <> 'Not Logged'"
            )
        ).scalar_one()


def db_unlogged_summary(schema):
    engine = get_engine()

    with engine.connect() as conn:
        row = conn.execute(
            text(
                f"SELECT COALESCE(sum(due), 0), "
                f"COALESCE(sum(not_logged_due), 0) "
                f"FROM {schema}.vw_habit_performance"
            )
        ).one()

    return int(row[0]), int(row[1])


def check_database(schema, now):
    try:
        counts = db_table_counts(schema)

    except Exception as exc:
        first_line = str(exc).splitlines()[0][:110] if str(exc) else ""

        return [
            result(
                "FAIL",
                "database reachable",
                f"{type(exc).__name__}: {first_line}",
            )
        ]

    out = [
        result(
            "PASS",
            "database reachable",
            f"{schema}: {len(counts)} tables read",
        )
    ]

    mismatches = []

    for spec in TABLES:
        path = CSV_DIRS[schema] / spec["csv"]

        if not path.exists():
            mismatches.append(f"{spec['csv']} missing")
            continue

        rows = len(
            pd.read_csv(
                path,
                keep_default_na=False,
                na_values=[""],
            )
        )

        if rows != counts[spec["table"]]:
            mismatches.append(
                f"{spec['table']}: database {counts[spec['table']]} "
                f"vs file {rows}"
            )

    out.append(
        result(
            "PASS" if not mismatches else "FAIL",
            "database mirrors latest CSV files",
            f"all {len(TABLES)} tables match"
            if not mismatches
            else "; ".join(mismatches),
        )
    )

    latest = db_latest_entry(schema)

    if latest is None:
        out.append(
            result(
                "WARN",
                "latest logged entry",
                "no habit has been logged yet",
            )
        )
    else:
        days = (now.date() - latest).days

        if days < 0:
            out.append(
                result(
                    "PASS",
                    "latest logged entry",
                    f"{latest} (in the future: demo data)",
                )
            )
        elif days <= 1:
            out.append(
                result(
                    "PASS",
                    "latest logged entry",
                    f"{latest} ({days} day(s) ago)",
                )
            )
        else:
            out.append(
                result(
                    "WARN",
                    "latest logged entry",
                    f"{latest} ({days} days ago): time to log?",
                )
            )

    try:
        due, missing = db_unlogged_summary(schema)

        out.append(
            result(
                "INFO",
                "unlogged due habits",
                f"{missing} of {due} due occurrences have no entry",
            )
        )

    except Exception as exc:
        out.append(
            result(
                "WARN",
                "unlogged due habits",
                f"view unavailable: {type(exc).__name__}",
            )
        )

    return out


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="HabitIQ pipeline health check (read-only)"
    )

    parser.add_argument(
        "--schema",
        default="habitiq",
        choices=sorted(ALLOWED_SCHEMAS),
    )

    parser.add_argument(
        "--now",
        help="Pretend it is this moment, YYYY-MM-DD HH:MM (testing only)",
    )

    args = parser.parse_args(argv)

    now = (
        datetime.fromisoformat(args.now)
        if args.now
        else datetime.now()
    )

    history = read_history()

    results = check_history(history)

    if history is not None:
        results += check_last_run(history, now)

    results.append(check_alert_flag())

    if history is not None:
        results.append(check_workbook(history))

    results += check_database(args.schema, now)

    width = max(len(item["check"]) for item in results)

    print(
        f"HabitIQ health check | schema={args.schema} "
        f"| now={now:%Y-%m-%d %H:%M}"
    )

    for item in results:
        print(
            f"{item['level']:<5} "
            f"{item['check']:<{width}}  "
            f"{item['detail']}"
        )

    worst = max(
        LEVEL_ORDER[item["level"]]
        for item in results
    )

    print(
        f"RESULT: {['OK', 'WARNINGS', 'FAILURES'][worst]}"
    )

    return worst


if __name__ == "__main__":
    sys.exit(main())
