from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.validate import LIST_RULES, STATUS_VALUES, TYPE_RULES

CLEAN_COLUMNS = ["step", "severity", "sheet", "excel_row", "column",
                 "old_value", "new_value", "message"]


def show(value):
    """Text form of a value, in quotes so hidden spaces are visible."""
    return None if pd.isna(value) else repr(str(value))


def log_change(log, step, severity, sheet, index, column, old, new, message):
    log.append({
        "step": step,
        "severity": severity,
        "sheet": sheet,
        "excel_row": None if index is None else int(index) + 2,
        "column": column,
        "old_value": show(old),
        "new_value": show(new),
        "message": message,
    })


def log_to_frame(log):
    return pd.DataFrame(log, columns=CLEAN_COLUMNS)


def drop_empty_unnamed(df, sheet, log):
    for col in [c for c in df.columns if str(c).startswith("Unnamed")]:
        if df[col].isna().all():
            df = df.drop(columns=col)
            log_change(log, "drop_empty_column", "INFO", sheet, None, col, col, None,
                       "Column has no header and no values; dropped")
        else:
            log_change(log, "keep_unnamed_column", "WARNING", sheet, None, col, col, col,
                       "Column has no header but contains values; kept for review")
    return df


def trim_text(df, sheet, log):
    for col in df.columns:
        if not (pd.api.types.is_string_dtype(df[col]) or pd.api.types.is_object_dtype(df[col])):
            continue
        for idx, value in list(df[col].items()):
            if isinstance(value, str) and value.strip() != value:
                stripped = value.strip()
                if stripped == "":
                    df.at[idx, col] = np.nan
                    log_change(log, "trim_text", "INFO", sheet, idx, col, value, None,
                               "Whitespace-only text set to missing")
                else:
                    df.at[idx, col] = stripped
                    log_change(log, "trim_text", "INFO", sheet, idx, col, value, stripped,
                               "Leading or trailing spaces removed")
    return df


def standardise_category(df, sheet, column, allowed, log):
    allowed = [str(v) for v in pd.Series(allowed).dropna()]
    by_lower = {}
    for v in allowed:
        by_lower.setdefault(v.lower(), []).append(v)
    for idx, value in list(df[column].items()):
        if isinstance(value, str) and value not in allowed:
            matches = by_lower.get(value.lower(), [])
            if len(matches) == 1:
                df.at[idx, column] = matches[0]
                log_change(log, "standardise_category", "INFO", sheet, idx, column,
                           value, matches[0], "Letter case changed to match the allowed list")
    return df


def convert_types(df, sheet, column, kind, log):
    series = df[column]
    present = series.notna()
    never = pd.Series(False, index=series.index)

    if kind == "date":
        if pd.api.types.is_datetime64_any_dtype(series):
            return df
        if pd.api.types.is_numeric_dtype(series):
            converted = pd.to_datetime(pd.Series(pd.NaT, index=series.index))
        else:
            converted = pd.to_datetime(series, errors="coerce")
    else:
        if pd.api.types.is_numeric_dtype(series):
            return df
        converted = pd.to_numeric(series, errors="coerce")

    failed = present & converted.isna()
    for idx in converted.index[failed]:
        log_change(log, "convert_type", "WARNING", sheet, idx, column, series.loc[idx], None,
                   f"Could not be read as a {kind}; set to missing")
    if str(converted.dtype) != str(series.dtype):
        log_change(log, "convert_type", "INFO", sheet, None, column,
                   str(series.dtype), str(converted.dtype), f"Column converted to {kind} type")
    df[column] = converted
    return df


def clean_workbook(data):
    """Return (cleaned dict of DataFrames, cleaning log). The input is never modified."""
    log = []
    cleaned = {name: df.copy() for name, df in data.items()}

    for name in cleaned:
        cleaned[name] = drop_empty_unnamed(cleaned[name], name, log)
    for name in cleaned:
        cleaned[name] = trim_text(cleaned[name], name, log)

    lists = cleaned["lists"]
    for sheet, column, list_column in LIST_RULES:
        cleaned[sheet] = standardise_category(cleaned[sheet], sheet, column,
                                              lists[list_column].dropna(), log)
    cleaned["habit_log"] = standardise_category(cleaned["habit_log"], "habit_log",
                                                "Status", STATUS_VALUES, log)

    for sheet, column, kind in TYPE_RULES:
        cleaned[sheet] = convert_types(cleaned[sheet], sheet, column, kind, log)

    return cleaned, log_to_frame(log)


def save_cleaning_log(changes, folder, run_time=None):
    run_time = run_time or datetime.now()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"cleaning_log_{run_time:%Y%m%d_%H%M%S}.csv"
    changes.to_csv(path, index=False)
    return path