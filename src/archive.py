import hashlib
import re
import shutil
from datetime import datetime
from pathlib import Path


ARCHIVE_PATTERN = re.compile(
    r"^HabitIQ_Data_Collection_(\d{8})_(\d{6})_([0-9a-f]{8})\.xlsx$"
)


def file_hash(path):
    digest = hashlib.sha256()

    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()[:8]


def list_archives(folder):
    folder = Path(folder)

    if not folder.exists():
        return []

    return sorted(
        p for p in folder.iterdir()
        if ARCHIVE_PATTERN.match(p.name)
    )


def archive_workbook(workbook, folder, keep_last=120, now=None):
    """Copy the workbook into the archive folder unless the newest copy is identical."""

    if keep_last < 1:
        raise ValueError("keep_last must be at least 1")

    workbook = Path(workbook)
    folder = Path(folder)
    now = now or datetime.now()

    folder.mkdir(parents=True, exist_ok=True)

    short = file_hash(workbook)
    archives = list_archives(folder)

    if archives and ARCHIVE_PATTERN.match(archives[-1].name).group(3) == short:
        return {
            "action": "unchanged",
            "file": archives[-1].name,
            "removed": 0
        }

    target = folder / (
        f"HabitIQ_Data_Collection_{now:%Y%m%d_%H%M%S}_{short}.xlsx"
    )

    shutil.copy2(workbook, target)

    archives = list_archives(folder)
    removed = 0

    if len(archives) > keep_last:
        for old in archives[:-keep_last]:
            old.unlink()
            removed += 1

    return {
        "action": "archived",
        "file": target.name,
        "removed": removed
    }