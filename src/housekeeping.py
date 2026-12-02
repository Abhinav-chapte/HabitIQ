
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"

ROTATE_BYTES = 1_000_000
ROTATE_KEEP = 5
LOG_MAX_AGE_DAYS = 90

OLD_LOG_PATTERNS = [
    "etl_2*.log",
    "data_quality_*.csv",
    "cleaning_log_*.csv",
]


def rotate_file(path, max_bytes=ROTATE_BYTES, keep=ROTATE_KEEP):
    """Rotate a file once it exceeds the maximum size."""
    path = Path(path)

    if not path.exists() or path.stat().st_size <= max_bytes:
        return False

    for number in range(keep, 0, -1):
        source = path.with_name(
            f"{path.stem}.{number}{path.suffix}"
        )

        if number == keep:
            source.unlink(missing_ok=True)
        elif source.exists():
            source.rename(
                path.with_name(
                    f"{path.stem}.{number + 1}{path.suffix}"
                )
            )

    path.rename(path.with_name(f"{path.stem}.1{path.suffix}"))
    return True


def old_log_files(folder, max_age_days=LOG_MAX_AGE_DAYS, now=None):
    now = time.time() if now is None else now
    cutoff = now - max_age_days * 86400

    found = []

    for pattern in OLD_LOG_PATTERNS:
        found += [
            path
            for path in Path(folder).glob(pattern)
            if path.stat().st_mtime < cutoff
        ]

    return sorted(found)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Rotate and clean HabitIQ logs"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without changing anything",
    )

    args = parser.parse_args(argv)

    output = LOGS / "scheduler_output.txt"

    # Rotate scheduler output if it exceeds 1 MB.
    if output.exists() and output.stat().st_size > ROTATE_BYTES:
        if args.dry_run:
            print(
                f"would rotate {output.name} "
                f"({output.stat().st_size} bytes)"
            )
        else:
            rotate_file(output)
            print(f"rotated {output.name}")
    else:
        print(f"{output.name}: no rotation needed")

    # Delete only eligible old log files.
    old = old_log_files(LOGS)

    for path in old:
        if args.dry_run:
            print(f"would delete {path.name}")
        else:
            path.unlink()
            print(f"deleted {path.name}")

    action = "found" if args.dry_run else "removed"
    print(
        f"{len(old)} log file(s) older than "
        f"{LOG_MAX_AGE_DAYS} days {action}"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
