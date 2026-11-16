from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKBOOK_PATH = PROJECT_ROOT / "data" / "raw" / "HabitIQ_Data_Collection.xlsx"

SHEETS = {
    "habit_master": "01_Habit_Master",
    "habit_log": "02_Daily_Habit_Log",
    "wellness": "03_Daily_Wellness",
    "goals": "04_Goals",
    "schedule": "05_Habit_Schedule",
    "reflection": "06_Daily_Reflection",
    "lists": "07_Lists_Settings",
}


def extract_workbook(path=WORKBOOK_PATH):
    """Read every sheet of the workbook and return a dict of DataFrames."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Workbook not found: {path}")

    raw = pd.read_excel(path, sheet_name=list(SHEETS.values()))
    return {key: raw[sheet] for key, sheet in SHEETS.items()}


if __name__ == "__main__":
    data = extract_workbook()
    for name, df in data.items():
        missing = int(df.isna().sum().sum())
        print(f"{name:<13} rows={df.shape[0]:<4} cols={df.shape[1]:<3} missing_cells={missing}")