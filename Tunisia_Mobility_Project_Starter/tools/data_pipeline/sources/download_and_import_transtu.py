"""
TRANSTU GTFS Downloader & Importer — Tunisia Mobility Platform

Downloads a public GTFS archive with bounded timeouts, size caps, transient-only
retries, and temporary-file staging, then validates and atomically imports it
into SQLite using the shared safe_gtfs_import module.
Uses Python standard library only (zero spend).
"""

import argparse
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.data_pipeline.validation.safe_gtfs_import import (
    DEFAULT_MAX_DOWNLOAD_BYTES,
    DEFAULT_TIMEOUT_SECONDS,
    ImportReport,
    bounded_download_file,
    print_report_summary,
    safe_import_gtfs_zip,
)

DEFAULT_GTFS_URL = (
    "https://catalogue-data.transport.tn/dataset/horaires-des-voyages-de-la-transtu-gtfs/"
    "resource/fe6c29b8-86c8-44cd-b36d-d41b70fab3f2/download/horaires-des-voyages-de-la-transtu-gtfs.zip"
)


def download_gtfs(
    url: str,
    dest_path: str,
    retries: int = 3,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_bytes: int = DEFAULT_MAX_DOWNLOAD_BYTES,
) -> Path:
    """Download a GTFS zip safely with bounded timeout, size cap, and atomic swap."""
    print(f"Downloading GTFS from {url} (timeout={timeout_seconds}s, max={max_bytes // (1024 * 1024)} MB)")
    result = bounded_download_file(
        url,
        dest_path,
        retries=retries,
        timeout_seconds=timeout_seconds,
        max_bytes=max_bytes,
    )
    print(f"Download completed: {result}")
    return result


def import_gtfs(zip_path: str, db_path: str, report_path: str | None = None) -> ImportReport:
    """Validate and atomically import a GTFS ZIP archive into SQLite."""
    print(f"Opening GTFS archive: {zip_path}")
    report = safe_import_gtfs_zip(zip_path, db_path, report_path=report_path)
    print_report_summary(report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Download TRANSTU GTFS and import to SQLite")
    parser.add_argument("--url", default=DEFAULT_GTFS_URL, help="GTFS download URL")
    parser.add_argument("--zip", default=os.path.join("data", "raw", "transtu_gtfs.zip"), help="Destination zip file")
    parser.add_argument("--db", default=os.path.join("data", "processed", "transtu.db"), help="SQLite DB output")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS, help="HTTP timeout in seconds")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_DOWNLOAD_BYTES, help="Max download size in bytes")
    args = parser.parse_args()

    zip_path = Path(args.zip)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        download_gtfs(args.url, str(zip_path), timeout_seconds=args.timeout, max_bytes=args.max_bytes)
    except Exception as exc:
        print(f"Failed to download GTFS: {exc}")
        sys.exit(1)
    try:
        import_gtfs(str(zip_path), args.db, report_path=f"{args.db}.validation.json")
    except Exception as exc:
        print(f"Import failed: {exc}")
        sys.exit(2)


if __name__ == "__main__":
    main()
