"""
TRANSTU GTFS Importer — Tunisia Mobility Platform
Imports a GTFS zip (e.g., data/raw/transtu_gtfs.zip) into a SQLite DB (data/processed/transtu.db)
using safe temp-DB staging, validation, and atomic swap.
"""

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.data_pipeline.validation.safe_gtfs_import import (
    ImportReport,
    print_report_summary,
    safe_import_gtfs_zip,
)


def import_gtfs(zip_path: str, db_path: str, report_path: str | None = None) -> ImportReport:
    """Validate and atomically import a GTFS ZIP archive into SQLite."""
    print(f"Opening GTFS archive: {zip_path}")
    report = safe_import_gtfs_zip(zip_path, db_path, report_path=report_path)
    print_report_summary(report)
    return report


if __name__ == "__main__":
    zip_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join("data", "raw", "transtu_gtfs.zip")
    db_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join("data", "processed", "transtu.db")
    import_gtfs(zip_path, db_path, report_path=f"{db_path}.validation.json")
