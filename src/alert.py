import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"
FLAG = LOGS / "ALERT_PIPELINE_FAILED.txt"

MEANING = {
    1: "BLOCKED: data errors remain after cleaning, so nothing was loaded. Open the newest logs\\data_quality_after_cleaning_*.csv.",
    2: "FAILED: unexpected error. Read logs\\scheduler_output.txt and the newest logs\\etl_*.log.",
}


def last_history_row():
    path = LOGS / "etl_run_history.csv"

    if not path.exists():
        return "no run history file"

    history = pd.read_csv(path)

    if history.empty:
        return "run history is empty"

    return history.iloc[-1].to_dict()


def write_alert(exit_code):
    LOGS.mkdir(parents=True, exist_ok=True)

    lines = [
        f"HabitIQ pipeline problem at {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Exit code: {exit_code}",
        MEANING.get(exit_code, "Unknown exit code. Read logs\\scheduler_output.txt."),
        f"Last history row: {last_history_row()}",
        "This file is deleted automatically after the next successful run.",
    ]

    FLAG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return FLAG


def clear_alert():
    if FLAG.exists():
        FLAG.unlink()
        return True
    return False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    exit_code = int(argv[0]) if argv else 0

    if exit_code == 0:
        print("alert cleared" if clear_alert() else "no alert to clear")
    else:
        print(f"alert written: {write_alert(exit_code)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
