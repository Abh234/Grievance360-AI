"""Phase 1 Dataset Inspector for Grievance360 AI.

Place the 3 official CSV files inside data/raw/ and run:
    python inspect_datasets.py

Never invents column names, category labels, SLA values, or department mappings.
"""
import csv
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent / "data" / "raw"
REQUIRED_FILES = [
    "department_directory.csv",
    "grievance_category_master.csv",
    "mock_grievance_history.csv",
]


def inspect_file(path: Path) -> None:
    print("=" * 70)
    print(f"FILE: {path.name}")
    if not path.exists():
        print("STATUS: MISSING")
        print(f"ACTION: Copy '{path.name}' into '{RAW_DIR}'")
        return

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        rows = list(reader)

    print(f"STATUS: FOUND")
    print(f"ROW COUNT: {len(rows)}")
    print(f"HEADERS ({len(headers)}): {headers}")

    if rows:
        missing_counts = {h: sum(1 for r in rows if not str(r.get(h, "")).strip()) for h in headers}
        non_zero_missing = {k: v for k, v in missing_counts.items() if v > 0}
        print(f"MISSING VALUES: {non_zero_missing if non_zero_missing else 'None'}")
        print("SAMPLE ROWS (up to 3):")
        for i, row in enumerate(rows[:3], start=1):
            print(f"  [{i}] {row}")
    else:
        print("WARNING: File has headers only (0 data rows).")


def main() -> None:
    print("Grievance360 AI — Phase 1 Dataset Inspection")
    print(f"Scanning directory: {RAW_DIR}")
    for name in REQUIRED_FILES:
        inspect_file(RAW_DIR / name)
    print("=" * 70)


if __name__ == "__main__":
    main()
