"""
GTFS Folder Importer — Tunisia Mobility Platform
Imports an uncompressed GTFS directory (e.g. RFR Tunis) into SQLite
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
    safe_import_gtfs_folder,
)


def import_gtfs_folder(folder_path: str, db_path: str, report_path: str | None = None) -> ImportReport:
    """Validate and atomically import an uncompressed GTFS directory into SQLite."""
    print(f"Opening GTFS folder: {folder_path}")
    report = safe_import_gtfs_folder(folder_path, db_path, report_path=report_path, default_route_type=2)
    print_report_summary(report)
    return report


if __name__ == "__main__":
    if os.path.exists(os.path.join("tunisia_transport_data", "rfr_tunis", "gtfs")):
        default_src = os.path.join("tunisia_transport_data", "rfr_tunis", "gtfs")
        default_dst = os.path.join("..", "..", "..", "data", "processed", "rfr_tunis.db")
    else:
        default_src = os.path.join("tools", "data_pipeline", "sources", "tunisia_transport_data", "rfr_tunis", "gtfs")
        default_dst = os.path.join("data", "processed", "rfr_tunis.db")

    src = sys.argv[1] if len(sys.argv) > 1 else default_src
    dst = sys.argv[2] if len(sys.argv) > 2 else default_dst
    import_gtfs_folder(src, dst, report_path=f"{dst}.validation.json")
