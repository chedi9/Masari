"""
SNCFT GTFS Importer — Tunisia Mobility Platform
Reads data/raw/sncft_gtfs.zip and populates data/processed/tunisia_mobility.db (SQLite)
using safe temp-DB staging, validation, and atomic swap.
Uses Python standard library only (no external dependencies, 100% free/local).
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


def import_sncft_gtfs(zip_path: str, db_path: str, report_path: str | None = None) -> ImportReport:
    """Validate and atomically import the SNCFT GTFS archive into SQLite."""
    print(f"Opening GTFS archive: {zip_path}")
    report = safe_import_gtfs_zip(zip_path, db_path, report_path=report_path)
    print_report_summary(report)
    return report


if __name__ == "__main__":
    zip_arg = sys.argv[1] if len(sys.argv) > 1 else os.path.join("data", "raw", "sncft_gtfs.zip")
    db_arg = sys.argv[2] if len(sys.argv) > 2 else os.path.join("data", "processed", "tunisia_mobility.db")
    import_sncft_gtfs(zip_arg, db_arg, report_path=f"{db_arg}.validation.json")
