"""One-time, idempotent repair script for historical data quality issues in legacy_documents.db.

Repairs three defects left by previous bugs in production:
1. Swapped applicant_name and file_path columns (rows where applicant_name looks like 'output/...docx').
2. Corrupted empty filename ('output/.docx') created for Bangla names.
3. Floating-point precision artifacts in total_amount (e.g. 0.30000000000000004 -> 0.3).

Usage:
    python3 scripts/repair_legacy_db.py documents.db --dry-run
    python3 scripts/repair_legacy_db.py documents.db
"""

import argparse
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.utils import safe_filename


def repair_database(db_path: Path, dry_run: bool = False) -> dict:
    if not db_path.is_file():
        raise FileNotFoundError(f"Database not found: {db_path}")

    if not dry_run:
        backup_path = db_path.with_suffix(db_path.suffix + ".bak")
        if not backup_path.exists():
            shutil.copy2(db_path, backup_path)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    stats = {"swapped_fixed": 0, "empty_filename_fixed": 0, "amount_rounded": 0}

    try:
        rows = conn.execute("SELECT id, applicant_name, file_path, total_amount FROM documents").fetchall()
        for row in rows:
            doc_id = row["id"]
            name = row["applicant_name"]
            fpath = row["file_path"]
            amount = row["total_amount"]

            new_name, new_fpath, new_amount = name, fpath, amount

            # 1. Detect swapped applicant_name and file_path
            if (name.endswith(".docx") or name.startswith("output/")) and not fpath.endswith(".docx"):
                new_name, new_fpath = fpath, name
                stats["swapped_fixed"] += 1

            # 2. Detect corrupted empty filename ('output/.docx' or '.docx')
            if new_fpath in ("output/.docx", ".docx") or new_fpath.endswith("/.docx"):
                new_fpath = f"output/{safe_filename(new_name)}"
                stats["empty_filename_fixed"] += 1

            # 3. Normalize floating-point drift (e.g. 0.30000000000000004 -> 0.3)
            rounded = float(Decimal(str(new_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            if rounded != new_amount:
                new_amount = rounded
                stats["amount_rounded"] += 1

            if (new_name, new_fpath, new_amount) != (name, fpath, amount):
                if not dry_run:
                    conn.execute(
                        "UPDATE documents SET applicant_name = ?, file_path = ?, total_amount = ? WHERE id = ?",
                        (new_name, new_fpath, new_amount, doc_id),
                    )
        if not dry_run:
            conn.commit()
    finally:
        conn.close()

    return stats


def main():
    parser = argparse.ArgumentParser(description="Repair historical data quality issues in documents SQLite DB.")
    parser.add_argument("db_path", type=Path, help="Path to SQLite database (e.g. documents.db)")
    parser.add_argument("--dry-run", action="store_true", help="Inspect issues without modifying the database")
    args = parser.parse_args()

    stats = repair_database(args.db_path, dry_run=args.dry_run)
    mode = "DRY-RUN" if args.dry_run else "APPLIED"
    print(f"[{mode}] Repair summary for {args.db_path}: {stats}")


if __name__ == "__main__":
    main()
