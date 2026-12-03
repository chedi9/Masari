"""
Safe, reversible GTFS import and validation utilities — Tunisia Mobility Platform.

Addresses AUD-004 (temp-DB staging + atomic swap preserving last-known-good DB),
AUD-005 (coordinate & row validation without silent (0, 0) fallback), and
AUD-019 (ZIP path-traversal/size checks and bounded HTTP downloads).
Uses Python standard library only (zero spend).
"""

from __future__ import annotations

import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import math
import os
import sqlite3
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable, Mapping

NORMALIZER_VERSION = "safe-gtfs-import-v2"
REQUIRED_GTFS_FILES = ("agency.txt", "routes.txt", "stops.txt", "trips.txt", "stop_times.txt")
OPTIONAL_GTFS_FILES = ("calendar.txt", "calendar_dates.txt", "fare_attributes.txt", "fare_rules.txt")
REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "agency.txt": ("agency_name",),
    "routes.txt": ("route_id",),
    "stops.txt": ("stop_id", "stop_name", "stop_lat", "stop_lon"),
    "trips.txt": ("trip_id", "route_id"),
    "stop_times.txt": ("trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"),
}
DEFAULT_MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024  # 100 MB
DEFAULT_MAX_UNCOMPRESSED_BYTES = 256 * 1024 * 1024  # 256 MB
DEFAULT_TIMEOUT_SECONDS = 30.0
MAX_DIAGNOSTIC_SAMPLES = 50


class GTFSValidationError(ValueError):
    """Raised when a GTFS archive or directory fails structural/safety validation."""


class DownloadSecurityError(ValueError):
    """Raised when a download violates scheme, size, or archive safety limits."""


@dataclass
class RejectedRowDiagnostic:
    """Diagnostic record for a single quarantined GTFS row."""

    file: str
    row_number: int
    record_id: str
    reason: str


@dataclass
class ImportReport:
    """Structured summary of a GTFS import and validation run."""

    source_path: str
    db_path: str
    source_sha256: str
    imported_at_utc: str
    normalizer_version: str = NORMALIZER_VERSION
    status: str = "PENDING"
    accepted_counts: dict[str, int] = field(default_factory=dict)
    rejected_counts: dict[str, int] = field(default_factory=dict)
    rejected_samples: list[RejectedRowDiagnostic] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def add_rejection(self, file_name: str, row_number: int, record_id: str, reason: str) -> None:
        self.rejected_counts[file_name] = self.rejected_counts.get(file_name, 0) + 1
        if len(self.rejected_samples) < MAX_DIAGNOSTIC_SAMPLES:
            self.rejected_samples.append(
                RejectedRowDiagnostic(
                    file=file_name,
                    row_number=row_number,
                    record_id=record_id,
                    reason=reason,
                )
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_folder(folder: Path) -> str:
    h = hashlib.sha256()
    for name in sorted(REQUIRED_GTFS_FILES + OPTIONAL_GTFS_FILES):
        p = folder / name
        if p.is_file():
            h.update(name.encode("utf-8"))
            h.update(_sha256_file(p).encode("ascii"))
    return h.hexdigest()


def _is_safe_archive_member(name: str) -> bool:
    """Return True only for relative archive paths without traversal or drive letters."""
    if not name or "\x00" in name:
        return False
    if name.startswith(("/", "\\")):
        return False
    normalized = name.replace("\\", "/")
    if len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha():
        return False
    parts = PurePosixPath(normalized).parts
    if ".." in parts:
        return False
    return True


def _validate_coordinate(raw_lat: Any, raw_lon: Any) -> tuple[float, float]:
    """Parse and validate WGS84 coordinates; never substitute (0, 0)."""
    if raw_lat is None or raw_lon is None:
        raise ValueError("missing coordinate")
    lat_s = str(raw_lat).strip()
    lon_s = str(raw_lon).strip()
    if not lat_s or not lon_s:
        raise ValueError("empty coordinate")
    lat = float(lat_s)
    lon = float(lon_s)
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError("non-finite coordinate")
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError(f"out-of-range coordinate ({lat}, {lon})")
    if lat == 0.0 and lon == 0.0:
        raise ValueError("invalid (0, 0) coordinate")
    return lat, lon


def _create_schema(cur: sqlite3.Cursor) -> None:
    cur.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE agencies (
            agency_id TEXT PRIMARY KEY,
            agency_name TEXT NOT NULL,
            agency_url TEXT,
            agency_timezone TEXT,
            agency_lang TEXT
        );

        CREATE TABLE routes (
            route_id TEXT PRIMARY KEY,
            agency_id TEXT,
            route_short_name TEXT,
            route_long_name TEXT,
            route_type INTEGER,
            FOREIGN KEY (agency_id) REFERENCES agencies(agency_id)
        );

        CREATE TABLE stops (
            stop_id TEXT PRIMARY KEY,
            stop_name TEXT NOT NULL,
            zone_id TEXT,
            stop_lat REAL NOT NULL,
            stop_lon REAL NOT NULL
        );

        CREATE TABLE trips (
            trip_id TEXT PRIMARY KEY,
            route_id TEXT NOT NULL,
            service_id TEXT,
            trip_headsign TEXT,
            FOREIGN KEY (route_id) REFERENCES routes(route_id)
        );

        CREATE TABLE stop_times (
            trip_id TEXT NOT NULL,
            arrival_time TEXT NOT NULL,
            departure_time TEXT NOT NULL,
            stop_id TEXT NOT NULL,
            stop_sequence INTEGER NOT NULL,
            PRIMARY KEY (trip_id, stop_sequence),
            FOREIGN KEY (trip_id) REFERENCES trips(trip_id),
            FOREIGN KEY (stop_id) REFERENCES stops(stop_id)
        );

        CREATE TABLE fare_attributes (
            fare_id TEXT PRIMARY KEY,
            price_tnd REAL,
            price_millimes INTEGER,
            currency_type TEXT,
            payment_method INTEGER,
            transfers INTEGER,
            agency_id TEXT
        );

        CREATE TABLE fare_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fare_id TEXT NOT NULL,
            route_id TEXT,
            origin_id TEXT,
            destination_id TEXT,
            FOREIGN KEY (fare_id) REFERENCES fare_attributes(fare_id)
        );

        CREATE TABLE calendar (
            service_id TEXT PRIMARY KEY,
            monday INTEGER NOT NULL CHECK (monday IN (0, 1)),
            tuesday INTEGER NOT NULL CHECK (tuesday IN (0, 1)),
            wednesday INTEGER NOT NULL CHECK (wednesday IN (0, 1)),
            thursday INTEGER NOT NULL CHECK (thursday IN (0, 1)),
            friday INTEGER NOT NULL CHECK (friday IN (0, 1)),
            saturday INTEGER NOT NULL CHECK (saturday IN (0, 1)),
            sunday INTEGER NOT NULL CHECK (sunday IN (0, 1)),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL
        );

        CREATE TABLE calendar_dates (
            service_id TEXT NOT NULL,
            date TEXT NOT NULL,
            exception_type INTEGER NOT NULL CHECK (exception_type IN (1, 2)),
            PRIMARY KEY (service_id, date)
        );

        CREATE TABLE import_metadata (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            source_path TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            imported_at_utc TEXT NOT NULL,
            normalizer_version TEXT NOT NULL,
            report_json TEXT NOT NULL
        );

        CREATE INDEX idx_stop_times_trip ON stop_times(trip_id);
        CREATE INDEX idx_stop_times_stop ON stop_times(stop_id);
        CREATE INDEX idx_stops_name ON stops(stop_name COLLATE NOCASE);
        CREATE INDEX idx_trips_route ON trips(route_id);
        """
    )


def _validate_headers(file_name: str, fieldnames: Iterable[str] | None) -> None:
    required = REQUIRED_COLUMNS.get(file_name, ())
    present = set(fieldnames or ())
    missing = [col for col in required if col not in present]
    if missing:
        raise GTFSValidationError(f"{file_name} missing required column(s): {', '.join(missing)}")


def _ingest_tables(
    open_csv: Callable[[str], io.TextIOWrapper | None],
    conn: sqlite3.Connection,
    report: ImportReport,
    default_route_type: int | None = None,
) -> None:
    cur = conn.cursor()
    _create_schema(cur)

    # 1. agencies
    agency_ids: list[str] = []
    stream = open_csv("agency.txt")
    if stream is None:
        raise GTFSValidationError("Missing required GTFS file: agency.txt")
    with stream:
        reader = csv.DictReader(stream)
        _validate_headers("agency.txt", reader.fieldnames)
        for row_num, r in enumerate(reader, start=2):
            agency_name = (r.get("agency_name") or "").strip()
            agency_id = (r.get("agency_id") or "").strip() or agency_name
            if not agency_name:
                report.add_rejection("agency.txt", row_num, agency_id, "missing agency_name")
                continue
            cur.execute(
                "INSERT OR REPLACE INTO agencies (agency_id, agency_name, agency_url, agency_timezone, agency_lang) VALUES (?,?,?,?,?)",
                (agency_id, agency_name, r.get("agency_url"), r.get("agency_timezone"), r.get("agency_lang")),
            )
            agency_ids.append(agency_id)
    report.accepted_counts["agencies"] = len(agency_ids)
    if not agency_ids:
        raise GTFSValidationError("agency.txt produced 0 valid agencies")

    fallback_agency_id = agency_ids[0] if len(agency_ids) == 1 else None
    known_agencies = set(agency_ids)

    # 2. routes
    known_routes: set[str] = set()
    stream = open_csv("routes.txt")
    if stream is None:
        raise GTFSValidationError("Missing required GTFS file: routes.txt")
    with stream:
        reader = csv.DictReader(stream)
        _validate_headers("routes.txt", reader.fieldnames)
        for row_num, r in enumerate(reader, start=2):
            route_id = (r.get("route_id") or "").strip()
            agency_id = (r.get("agency_id") or "").strip() or fallback_agency_id
            if not route_id:
                report.add_rejection("routes.txt", row_num, "", "missing route_id")
                continue
            if agency_id is not None and agency_id not in known_agencies:
                report.add_rejection("routes.txt", row_num, route_id, f"unknown agency_id '{agency_id}'")
                continue
            raw_type = (r.get("route_type") or "").strip()
            try:
                route_type = int(raw_type) if raw_type else default_route_type
            except ValueError:
                report.add_rejection("routes.txt", row_num, route_id, f"invalid route_type '{raw_type}'")
                continue
            cur.execute(
                "INSERT OR REPLACE INTO routes (route_id, agency_id, route_short_name, route_long_name, route_type) VALUES (?,?,?,?,?)",
                (route_id, agency_id, r.get("route_short_name"), r.get("route_long_name"), route_type),
            )
            known_routes.add(route_id)
    report.accepted_counts["routes"] = len(known_routes)
    if not known_routes:
        raise GTFSValidationError("routes.txt produced 0 valid routes")

    # 3. stops (reject invalid/missing/(0,0) coordinates — never substitute (0,0))
    known_stops: set[str] = set()
    stream = open_csv("stops.txt")
    if stream is None:
        raise GTFSValidationError("Missing required GTFS file: stops.txt")
    with stream:
        reader = csv.DictReader(stream)
        _validate_headers("stops.txt", reader.fieldnames)
        for row_num, r in enumerate(reader, start=2):
            stop_id = (r.get("stop_id") or "").strip()
            stop_name = (r.get("stop_name") or "").strip()
            if not stop_id or not stop_name:
                report.add_rejection("stops.txt", row_num, stop_id, "missing stop_id or stop_name")
                continue
            try:
                lat, lon = _validate_coordinate(r.get("stop_lat"), r.get("stop_lon"))
            except ValueError as exc:
                report.add_rejection("stops.txt", row_num, stop_id, str(exc))
                continue
            cur.execute(
                "INSERT OR REPLACE INTO stops (stop_id, stop_name, zone_id, stop_lat, stop_lon) VALUES (?,?,?,?,?)",
                (stop_id, stop_name, (r.get("zone_id") or "").strip() or None, lat, lon),
            )
            known_stops.add(stop_id)
    report.accepted_counts["stops"] = len(known_stops)
    if not known_stops:
        raise GTFSValidationError("stops.txt produced 0 valid stops")

    # 4. trips
    known_trips: set[str] = set()
    stream = open_csv("trips.txt")
    if stream is None:
        raise GTFSValidationError("Missing required GTFS file: trips.txt")
    with stream:
        reader = csv.DictReader(stream)
        _validate_headers("trips.txt", reader.fieldnames)
        for row_num, r in enumerate(reader, start=2):
            trip_id = (r.get("trip_id") or "").strip()
            route_id = (r.get("route_id") or "").strip()
            if not trip_id or not route_id:
                report.add_rejection("trips.txt", row_num, trip_id, "missing trip_id or route_id")
                continue
            if route_id not in known_routes:
                report.add_rejection("trips.txt", row_num, trip_id, f"unknown route_id '{route_id}'")
                continue
            cur.execute(
                "INSERT OR REPLACE INTO trips (trip_id, route_id, service_id, trip_headsign) VALUES (?,?,?,?)",
                (trip_id, route_id, r.get("service_id"), r.get("trip_headsign")),
            )
            known_trips.add(trip_id)
    report.accepted_counts["trips"] = len(known_trips)
    if not known_trips:
        raise GTFSValidationError("trips.txt produced 0 valid trips")

    # 5. stop_times
    accepted_stop_times = 0
    stream = open_csv("stop_times.txt")
    if stream is None:
        raise GTFSValidationError("Missing required GTFS file: stop_times.txt")
    with stream:
        reader = csv.DictReader(stream)
        _validate_headers("stop_times.txt", reader.fieldnames)
        batch: list[tuple[str, str, str, str, int]] = []
        for row_num, r in enumerate(reader, start=2):
            trip_id = (r.get("trip_id") or "").strip()
            stop_id = (r.get("stop_id") or "").strip()
            arr = (r.get("arrival_time") or "").strip()
            dep = (r.get("departure_time") or "").strip()
            seq_raw = (r.get("stop_sequence") or "").strip()
            if not trip_id or not stop_id or not arr or not dep or not seq_raw:
                report.add_rejection("stop_times.txt", row_num, trip_id, "missing required stop_times field")
                continue
            if trip_id not in known_trips:
                report.add_rejection("stop_times.txt", row_num, trip_id, f"unknown trip_id '{trip_id}'")
                continue
            if stop_id not in known_stops:
                report.add_rejection("stop_times.txt", row_num, trip_id, f"unknown or rejected stop_id '{stop_id}'")
                continue
            try:
                stop_seq = int(seq_raw)
            except ValueError:
                report.add_rejection("stop_times.txt", row_num, trip_id, f"invalid stop_sequence '{seq_raw}'")
                continue
            batch.append((trip_id, arr, dep, stop_id, stop_seq))
            accepted_stop_times += 1
            if len(batch) >= 1000:
                cur.executemany(
                    "INSERT OR REPLACE INTO stop_times (trip_id, arrival_time, departure_time, stop_id, stop_sequence) VALUES (?,?,?,?,?)",
                    batch,
                )
                batch.clear()
        if batch:
            cur.executemany(
                "INSERT OR REPLACE INTO stop_times (trip_id, arrival_time, departure_time, stop_id, stop_sequence) VALUES (?,?,?,?,?)",
                batch,
            )
    report.accepted_counts["stop_times"] = accepted_stop_times
    if accepted_stop_times == 0:
        raise GTFSValidationError("stop_times.txt produced 0 valid stop_times")

    # 6. Optional fare_attributes
    known_fares: set[str] = set()
    stream = open_csv("fare_attributes.txt")
    if stream is not None:
        with stream:
            reader = csv.DictReader(stream)
            for row_num, r in enumerate(reader, start=2):
                fare_id = (r.get("fare_id") or "").strip()
                price_raw = (r.get("price") or "").strip()
                if not fare_id or not price_raw:
                    report.add_rejection("fare_attributes.txt", row_num, fare_id, "missing fare_id or price")
                    continue
                try:
                    amount = Decimal(price_raw)
                except InvalidOperation:
                    report.add_rejection("fare_attributes.txt", row_num, fare_id, f"invalid price '{price_raw}'")
                    continue
                if not amount.is_finite() or amount < 0:
                    report.add_rejection("fare_attributes.txt", row_num, fare_id, f"negative/non-finite price '{price_raw}'")
                    continue
                currency = (r.get("currency_type") or "").strip().upper() or None
                # Only convert to TND millimes when the feed explicitly declares TND.
                p_mill = int(amount * 1000) if currency == "TND" else None
                p_tnd = float(amount) if currency == "TND" else None
                cur.execute(
                    "INSERT OR REPLACE INTO fare_attributes (fare_id, price_tnd, price_millimes, currency_type, payment_method, transfers, agency_id) VALUES (?,?,?,?,?,?,?)",
                    (fare_id, p_tnd, p_mill, currency, r.get("payment_method"), r.get("transfers"), r.get("agency_id")),
                )
                known_fares.add(fare_id)
    report.accepted_counts["fare_attributes"] = len(known_fares)

    # 7. Optional fare_rules
    accepted_fare_rules = 0
    stream = open_csv("fare_rules.txt")
    if stream is not None:
        with stream:
            reader = csv.DictReader(stream)
            batch_rules: list[tuple[str, str | None, str | None, str | None]] = []
            for row_num, r in enumerate(reader, start=2):
                fare_id = (r.get("fare_id") or "").strip()
                if not fare_id or fare_id not in known_fares:
                    report.add_rejection("fare_rules.txt", row_num, fare_id, f"unknown fare_id '{fare_id}'")
                    continue
                batch_rules.append((fare_id, r.get("route_id"), r.get("origin_id"), r.get("destination_id")))
                accepted_fare_rules += 1
                if len(batch_rules) >= 1000:
                    cur.executemany(
                        "INSERT INTO fare_rules (fare_id, route_id, origin_id, destination_id) VALUES (?,?,?,?)",
                        batch_rules,
                    )
                    batch_rules.clear()
            if batch_rules:
                cur.executemany(
                    "INSERT INTO fare_rules (fare_id, route_id, origin_id, destination_id) VALUES (?,?,?,?)",
                    batch_rules,
                )
    report.accepted_counts["fare_rules"] = accepted_fare_rules

    # 8. Optional calendar.txt
    accepted_calendar = 0
    stream = open_csv("calendar.txt")
    if stream is not None:
        with stream:
            reader = csv.DictReader(stream)
            days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
            for row_num, r in enumerate(reader, start=2):
                service_id = (r.get("service_id") or "").strip()
                start_raw = (r.get("start_date") or "").strip()
                end_raw = (r.get("end_date") or "").strip()
                if not service_id or not start_raw or not end_raw:
                    report.add_rejection("calendar.txt", row_num, service_id, "missing service_id, start_date, or end_date")
                    continue
                try:
                    start_dt = dt.datetime.strptime(start_raw, "%Y%m%d").date()
                    end_dt = dt.datetime.strptime(end_raw, "%Y%m%d").date()
                except ValueError:
                    report.add_rejection("calendar.txt", row_num, service_id, f"invalid date range {start_raw}..{end_raw}")
                    continue
                if start_dt > end_dt:
                    report.add_rejection("calendar.txt", row_num, service_id, f"start_date {start_raw} > end_date {end_raw}")
                    continue
                try:
                    masks = [int((r.get(d) or "").strip()) for d in days]
                except ValueError:
                    report.add_rejection("calendar.txt", row_num, service_id, "non-integer weekday mask")
                    continue
                if any(m not in (0, 1) for m in masks):
                    report.add_rejection("calendar.txt", row_num, service_id, "weekday mask must be 0 or 1")
                    continue
                cur.execute(
                    """
                    INSERT OR REPLACE INTO calendar (
                        service_id, monday, tuesday, wednesday, thursday, friday, saturday, sunday, start_date, end_date
                    ) VALUES (?,?,?,?,?,?,?,?,?,?)
                    """,
                    (service_id, *masks, start_raw, end_raw),
                )
                accepted_calendar += 1
    report.accepted_counts["calendar"] = accepted_calendar

    # 9. Optional calendar_dates.txt
    accepted_calendar_dates = 0
    stream = open_csv("calendar_dates.txt")
    if stream is not None:
        with stream:
            reader = csv.DictReader(stream)
            for row_num, r in enumerate(reader, start=2):
                service_id = (r.get("service_id") or "").strip()
                date_raw = (r.get("date") or "").strip()
                exc_raw = (r.get("exception_type") or "").strip()
                if not service_id or not date_raw or not exc_raw:
                    report.add_rejection("calendar_dates.txt", row_num, service_id, "missing service_id, date, or exception_type")
                    continue
                try:
                    dt.datetime.strptime(date_raw, "%Y%m%d")
                    exc_type = int(exc_raw)
                except ValueError:
                    report.add_rejection("calendar_dates.txt", row_num, service_id, f"invalid date '{date_raw}' or exception_type '{exc_raw}'")
                    continue
                if exc_type not in (1, 2):
                    report.add_rejection("calendar_dates.txt", row_num, service_id, f"exception_type must be 1 or 2, got {exc_type}")
                    continue
                cur.execute(
                    "INSERT OR REPLACE INTO calendar_dates (service_id, date, exception_type) VALUES (?,?,?)",
                    (service_id, date_raw, exc_type),
                )
                accepted_calendar_dates += 1
    report.accepted_counts["calendar_dates"] = accepted_calendar_dates

    report.status = "PASSED"
    cur.execute(
        "INSERT INTO import_metadata (id, source_path, source_sha256, imported_at_utc, normalizer_version, report_json) VALUES (1,?,?,?,?,?)",
        (
            report.source_path,
            report.source_sha256,
            report.imported_at_utc,
            report.normalizer_version,
            json.dumps(report.to_dict(), ensure_ascii=False),
        ),
    )

    # Integrity checks on staged DB before swap
    integrity = cur.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise GTFSValidationError(f"SQLite integrity_check failed: {integrity}")
    fk_violations = cur.execute("PRAGMA foreign_key_check").fetchall()
    if fk_violations:
        raise GTFSValidationError(f"SQLite foreign_key_check failed ({len(fk_violations)} violations)")

    conn.commit()


def _stage_and_swap(
    source_path: str,
    source_sha256: str,
    db_path: str,
    open_csv: Callable[[str], io.TextIOWrapper | None],
    report_path: str | None = None,
    default_route_type: int | None = None,
) -> ImportReport:
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    report = ImportReport(
        source_path=source_path,
        db_path=str(target),
        source_sha256=source_sha256,
        imported_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
    )

    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.stem}.", suffix=".tmp.db", dir=str(target.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            _ingest_tables(open_csv, conn, report, default_route_type=default_route_type)
        finally:
            conn.close()

        # Atomic swap: preserves existing db_path if any step above failed.
        os.replace(str(tmp_path), str(target))
    except Exception as exc:
        report.status = "FAILED"
        report.errors.append(str(exc))
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        if report_path is not None:
            Path(report_path).parent.mkdir(parents=True, exist_ok=True)
            Path(report_path).write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        raise

    if report_path is not None:
        Path(report_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_path).write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def safe_import_gtfs_zip(
    zip_path: str,
    db_path: str,
    *,
    max_uncompressed_bytes: int = DEFAULT_MAX_UNCOMPRESSED_BYTES,
    report_path: str | None = None,
) -> ImportReport:
    """Validate and atomically import a GTFS ZIP archive into SQLite."""
    zpath = Path(zip_path)
    if not zpath.is_file():
        raise FileNotFoundError(f"GTFS archive not found at: {zip_path}")

    source_sha = _sha256_file(zpath)

    try:
        zf = zipfile.ZipFile(str(zpath), "r")
    except zipfile.BadZipFile as exc:
        raise GTFSValidationError(f"Corrupt or invalid ZIP archive: {zip_path}") from exc

    with zf:
        total_size = 0
        member_by_basename: dict[str, str] = {}
        for info in zf.infolist():
            if not _is_safe_archive_member(info.filename):
                raise GTFSValidationError(f"Unsafe archive entry path detected: {info.filename}")
            if info.is_dir():
                continue
            total_size += info.file_size
            if total_size > max_uncompressed_bytes:
                raise GTFSValidationError(
                    f"Archive uncompressed size exceeds limit ({total_size} > {max_uncompressed_bytes} bytes)"
                )
            base = PurePosixPath(info.filename.replace("\\", "/")).name
            if base in REQUIRED_GTFS_FILES or base in OPTIONAL_GTFS_FILES:
                if base in member_by_basename:
                    raise GTFSValidationError(f"Duplicate GTFS table in archive: {base}")
                member_by_basename[base] = info.filename

        missing_files = [f for f in REQUIRED_GTFS_FILES if f not in member_by_basename]
        if missing_files:
            raise GTFSValidationError(f"Missing required GTFS file(s): {', '.join(missing_files)}")

        def open_csv(name: str) -> io.TextIOWrapper | None:
            member = member_by_basename.get(name)
            if member is None:
                return None
            return io.TextIOWrapper(zf.open(member, "r"), encoding="utf-8-sig", newline="")

        return _stage_and_swap(
            source_path=str(zpath),
            source_sha256=source_sha,
            db_path=db_path,
            open_csv=open_csv,
            report_path=report_path,
        )


def safe_import_gtfs_folder(
    folder_path: str,
    db_path: str,
    *,
    report_path: str | None = None,
    default_route_type: int | None = 2,
) -> ImportReport:
    """Validate and atomically import an uncompressed GTFS directory into SQLite."""
    fpath = Path(folder_path)
    if not fpath.is_dir():
        raise FileNotFoundError(f"Folder not found: {folder_path}")

    missing_files = [f for f in REQUIRED_GTFS_FILES if not (fpath / f).is_file()]
    if missing_files:
        raise GTFSValidationError(f"Missing required GTFS file(s): {', '.join(missing_files)}")

    source_sha = _sha256_folder(fpath)

    def open_csv(name: str) -> io.TextIOWrapper | None:
        candidate = fpath / name
        if not candidate.is_file():
            return None
        return candidate.open("r", encoding="utf-8-sig", newline="")

    return _stage_and_swap(
        source_path=str(fpath),
        source_sha256=source_sha,
        db_path=db_path,
        open_csv=open_csv,
        report_path=report_path,
        default_route_type=default_route_type,
    )


def bounded_download_file(
    url: str,
    dest_path: str,
    *,
    retries: int = 3,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_bytes: int = DEFAULT_MAX_DOWNLOAD_BYTES,
    opener: Callable[..., Any] = urllib.request.urlopen,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Path:
    """Download a file safely with URL-scheme validation, timeout, size cap, transient-only retries, and atomic swap."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise DownloadSecurityError(f"Unsupported or invalid download URL scheme: {url}")

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    for attempt in range(1, retries + 1):
        fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".part", dir=str(dest.parent))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TunisiaMobilityPipeline/1.0"})
            with opener(req, timeout=timeout_seconds) as resp:
                headers = getattr(resp, "headers", None)
                raw_len = headers.get("Content-Length") if headers else None
                if raw_len:
                    try:
                        declared_len = int(raw_len)
                    except ValueError:
                        declared_len = 0
                    if declared_len > max_bytes:
                        raise DownloadSecurityError(
                            f"Declared Content-Length {declared_len} exceeds max_bytes {max_bytes}"
                        )

                downloaded = 0
                with tmp_path.open("wb") as out_fh:
                    while True:
                        chunk = resp.read(8192)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > max_bytes:
                            raise DownloadSecurityError(
                                f"Downloaded size exceeded max_bytes limit ({max_bytes} bytes)"
                            )
                        out_fh.write(chunk)

            if not zipfile.is_zipfile(str(tmp_path)):
                raise GTFSValidationError("Downloaded file is not a valid ZIP archive")

            os.replace(str(tmp_path), str(dest))
            return dest
        except (DownloadSecurityError, GTFSValidationError):
            tmp_path.unlink(missing_ok=True)
            raise
        except urllib.error.HTTPError as exc:
            tmp_path.unlink(missing_ok=True)
            # Retry only transient 429/5xx HTTP errors
            if exc.code not in (429, 500, 502, 503, 504) or attempt == retries:
                raise
        except (urllib.error.URLError, TimeoutError, OSError):
            tmp_path.unlink(missing_ok=True)
            if attempt == retries:
                raise
        sleep_fn(min(2 ** attempt, 8))

    raise RuntimeError("Download failed unexpectedly")


def print_report_summary(report: ImportReport) -> None:
    """Print a concise import summary matching existing CLI conventions."""
    print("\n--- DATABASE SUMMARY ---")
    for table in ("agencies", "routes", "stops", "trips", "stop_times", "fare_attributes", "fare_rules"):
        cnt = report.accepted_counts.get(table, 0)
        print(f"  {table:16}: {cnt:,} records")
    total_rejected = sum(report.rejected_counts.values())
    print(f"  rejected_rows   : {total_rejected:,} records")
    print(f"\nDatabase successfully built at: {report.db_path}")
