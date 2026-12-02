
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from src.archive import archive_workbook, list_archives


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    source = root / "HabitIQ_Data_Collection.xlsx"
    archive_dir = root / "archive"
    notes = archive_dir / "notes.txt"

    archive_dir.mkdir()
    notes.write_text("Do not delete this file", encoding="utf-8")

    for day in range(5):
        source.write_text(f"workbook version {day}", encoding="utf-8")

        timestamp = datetime(2026, 12, 1) + timedelta(days=day)

        result = archive_workbook(
            source,
            archive_dir,
            keep_last=3,
            now=timestamp,
        )

        archives = list_archives(archive_dir)

        print(
            f"day {day}: {result['action']}, "
            f"removed {result['removed']}, "
            f"archives now {len(archives)}"
        )

    # Same content again: no duplicate should be created.
    result = archive_workbook(
        source,
        archive_dir,
        keep_last=3,
        now=datetime(2026, 12, 6),
    )

    print(
        f"same content again: {result['action']} | "
        f"archives now {len(list_archives(archive_dir))}"
    )

    print(f"notes.txt still there: {notes.exists()}")

    dates_kept = [
        path.name.split("_")[3]
        for path in list_archives(archive_dir)
    ]

    print(f"dates kept: {dates_kept}")
