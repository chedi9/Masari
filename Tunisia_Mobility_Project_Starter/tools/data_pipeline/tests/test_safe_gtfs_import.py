"""Fault-injection and validation tests for safe GTFS import (TUM-ENG-002)."""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

from tools.data_pipeline.sources.rfr_importer import import_gtfs_folder
from tools.data_pipeline.sources.sncft_importer import import_sncft_gtfs
from tools.data_pipeline.sources.transtu_importer import import_gtfs
from tools.data_pipeline.validation.safe_gtfs_import import (
    DownloadSecurityError,
    GTFSValidationError,
    bounded_download_file,
    safe_import_gtfs_zip,
)


def _build_gtfs_files(
    *,
    stops_csv: str | None = None,
    stop_times_csv: str | None = None,
    omit_files: set[str] | None = None,
) -> dict[str, str]:
    files = {
        "agency.txt": "agency_id,agency_name,agency_url,agency_timezone,agency_lang\nAG1,Test Transit,https://example.tn,Africa/Tunis,fr\n",
        "routes.txt": "route_id,agency_id,route_short_name,route_long_name,route_type\nR1,AG1,L1,Tunis - Marsa,2\n",
        "stops.txt": stops_csv
        if stops_csv is not None
        else (
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "S1,Tunis Marine,36.8002,10.1870\n"
            "S2,La Marsa,36.8782,10.3247\n"
        ),
        "trips.txt": "trip_id,route_id,service_id,trip_headsign\nT1,R1,WK,La Marsa\n",
        "stop_times.txt": stop_times_csv
        if stop_times_csv is not None
        else (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "T1,08:00:00,08:00:00,S1,1\n"
            "T1,08:30:00,08:30:00,S2,2\n"
        ),
        "fare_attributes.txt": "fare_id,price,currency_type,payment_method,transfers,agency_id\nF1,0.800,TND,0,0,AG1\n",
        "fare_rules.txt": "fare_id,route_id,origin_id,destination_id\nF1,R1,,\n",
    }
    for name in omit_files or set():
        files.pop(name, None)
    return files


def _write_zip(path: Path, members: dict[str, str | bytes]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return path


class _FakeHTTPResponse:
    def __init__(self, payload: bytes, content_length: int | None = None) -> None:
        self._buf = io.BytesIO(payload)
        self.headers = {}
        if content_length is not None:
            self.headers["Content-Length"] = str(content_length)

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestSafeGTFSImport(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _seed_good_db(self, db_path: Path) -> bytes:
        good_zip = _write_zip(self.root / "good.zip", _build_gtfs_files())
        report_file = self.root / "good.validation.json"
        report = safe_import_gtfs_zip(str(good_zip), str(db_path), report_path=str(report_file))
        self.assertEqual(report.status, "PASSED")
        self.assertTrue(report_file.is_file())
        return db_path.read_bytes()

    def test_valid_zip_import_and_wrappers(self) -> None:
        db1 = self.root / "sncft.db"
        db2 = self.root / "transtu.db"
        good_zip = _write_zip(self.root / "feed.zip", _build_gtfs_files())

        r1 = import_sncft_gtfs(str(good_zip), str(db1), report_path=str(self.root / "r1.json"))
        r2 = import_gtfs(str(good_zip), str(db2), report_path=str(self.root / "r2.json"))

        self.assertEqual(r1.accepted_counts["stops"], 2)
        self.assertEqual(r2.accepted_counts["fare_attributes"], 1)
        with contextlib.closing(sqlite3.connect(str(db1))) as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM stops").fetchone()[0]
            meta = conn.execute("SELECT normalizer_version FROM import_metadata WHERE id = 1").fetchone()[0]
        self.assertEqual(cnt, 2)
        self.assertEqual(meta, "safe-gtfs-import-v2")

    def test_valid_folder_import(self) -> None:
        folder = self.root / "gtfs_dir"
        folder.mkdir()
        for name, text in _build_gtfs_files().items():
            (folder / name).write_text(text, encoding="utf-8")
        db_path = self.root / "rfr.db"
        report = import_gtfs_folder(str(folder), str(db_path))
        self.assertEqual(report.status, "PASSED")
        self.assertEqual(report.accepted_counts["stops"], 2)

    def test_invalid_coordinates_quarantined_never_zero_zero(self) -> None:
        stops_csv = (
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "S1,Tunis Marine,36.8002,10.1870\n"
            "S2,La Marsa,36.8782,10.3247\n"
            "BAD_EMPTY,Missing Coords,,\n"
            "BAD_ZERO,Null Island,0,0\n"
            "BAD_RANGE,Out Of Range,95.5,10.0\n"
            "BAD_NAN,NaN Stop,nan,10.0\n"
        )
        stop_times_csv = (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "T1,08:00:00,08:00:00,S1,1\n"
            "T1,08:15:00,08:15:00,BAD_ZERO,2\n"
            "T1,08:30:00,08:30:00,S2,3\n"
        )
        zpath = _write_zip(
            self.root / "mixed_coords.zip",
            _build_gtfs_files(stops_csv=stops_csv, stop_times_csv=stop_times_csv),
        )
        db_path = self.root / "mixed.db"
        report = safe_import_gtfs_zip(str(zpath), str(db_path))

        self.assertEqual(report.accepted_counts["stops"], 2)
        self.assertEqual(report.rejected_counts["stops.txt"], 4)
        self.assertEqual(report.rejected_counts["stop_times.txt"], 1)
        with contextlib.closing(sqlite3.connect(str(db_path))) as conn:
            rows = conn.execute("SELECT stop_id, stop_lat, stop_lon FROM stops").fetchall()
        self.assertEqual({r[0] for r in rows}, {"S1", "S2"})
        for _, lat, lon in rows:
            self.assertFalse(lat == 0.0 and lon == 0.0)

    def test_corrupt_zip_preserves_last_known_good_db(self) -> None:
        db_path = self.root / "prod.db"
        before_bytes = self._seed_good_db(db_path)

        corrupt_zip = self.root / "corrupt.zip"
        corrupt_zip.write_bytes(b"not a zip archive")

        with self.assertRaises(GTFSValidationError):
            safe_import_gtfs_zip(str(corrupt_zip), str(db_path))

        self.assertEqual(db_path.read_bytes(), before_bytes)
        self.assertEqual(list(self.root.glob("*.tmp.db")), [])

    def test_missing_required_file_preserves_last_known_good_db(self) -> None:
        db_path = self.root / "prod.db"
        before_bytes = self._seed_good_db(db_path)

        bad_zip = _write_zip(self.root / "missing_stop_times.zip", _build_gtfs_files(omit_files={"stop_times.txt"}))
        with self.assertRaises(GTFSValidationError):
            safe_import_gtfs_zip(str(bad_zip), str(db_path))

        self.assertEqual(db_path.read_bytes(), before_bytes)

    def test_missing_required_column_preserves_last_known_good_db(self) -> None:
        db_path = self.root / "prod.db"
        before_bytes = self._seed_good_db(db_path)

        bad_stops = "stop_id,stop_name,stop_lat\nS1,Tunis,36.8\n"
        bad_zip = _write_zip(self.root / "bad_header.zip", _build_gtfs_files(stops_csv=bad_stops))
        with self.assertRaises(GTFSValidationError):
            safe_import_gtfs_zip(str(bad_zip), str(db_path))

        self.assertEqual(db_path.read_bytes(), before_bytes)

    def test_all_invalid_stops_preserves_last_known_good_db(self) -> None:
        db_path = self.root / "prod.db"
        before_bytes = self._seed_good_db(db_path)

        bad_stops = "stop_id,stop_name,stop_lat,stop_lon\nS1,Broken,0,0\n"
        bad_zip = _write_zip(self.root / "all_bad.zip", _build_gtfs_files(stops_csv=bad_stops))
        with self.assertRaises(GTFSValidationError):
            safe_import_gtfs_zip(str(bad_zip), str(db_path))

        self.assertEqual(db_path.read_bytes(), before_bytes)

    def test_interrupted_import_preserves_last_known_good_db(self) -> None:
        db_path = self.root / "prod.db"
        before_bytes = self._seed_good_db(db_path)
        good_zip = _write_zip(self.root / "next.zip", _build_gtfs_files())

        with mock.patch(
            "tools.data_pipeline.validation.safe_gtfs_import.os.replace",
            side_effect=OSError("simulated disk interruption"),
        ):
            with self.assertRaises(OSError):
                safe_import_gtfs_zip(str(good_zip), str(db_path), report_path=str(self.root / "fail.json"))

        self.assertEqual(db_path.read_bytes(), before_bytes)
        self.assertEqual(list(self.root.glob("*.tmp.db")), [])
        fail_report = json.loads((self.root / "fail.json").read_text(encoding="utf-8"))
        self.assertEqual(fail_report["status"], "FAILED")

    def test_zip_path_traversal_and_size_limit_rejected(self) -> None:
        traversal_zip = _write_zip(
            self.root / "traversal.zip",
            {**_build_gtfs_files(), "../escape.txt": "bad"},
        )
        with self.assertRaises(GTFSValidationError):
            safe_import_gtfs_zip(str(traversal_zip), str(self.root / "out1.db"))

        normal_zip = _write_zip(self.root / "normal.zip", _build_gtfs_files())
        with self.assertRaises(GTFSValidationError):
            safe_import_gtfs_zip(str(normal_zip), str(self.root / "out2.db"), max_uncompressed_bytes=50)

    def test_bounded_download_rejects_bad_scheme_oversize_and_permanent_404(self) -> None:
        dest = self.root / "dl.zip"
        with self.assertRaises(DownloadSecurityError):
            bounded_download_file("file:///etc/passwd", str(dest))

        # Oversized Content-Length
        def oversize_opener(req: object, timeout: float = 0) -> _FakeHTTPResponse:
            return _FakeHTTPResponse(b"abc", content_length=1024)

        with self.assertRaises(DownloadSecurityError):
            bounded_download_file(
                "https://example.tn/gtfs.zip",
                str(dest),
                max_bytes=100,
                opener=oversize_opener,
            )
        self.assertEqual(list(self.root.glob("*.part")), [])

        # Permanent 404 is not retried
        calls = 0

        def not_found_opener(req: object, timeout: float = 0) -> _FakeHTTPResponse:
            nonlocal calls
            calls += 1
            raise urllib.error.HTTPError("https://example.tn/gtfs.zip", 404, "Not Found", {}, None)

        with self.assertRaises(urllib.error.HTTPError):
            bounded_download_file(
                "https://example.tn/gtfs.zip",
                str(dest),
                retries=3,
                opener=not_found_opener,
                sleep_fn=lambda _: None,
            )
        self.assertEqual(calls, 1)

    def test_bounded_download_retries_transient_503_and_saves_valid_zip(self) -> None:
        valid_zip_path = _write_zip(self.root / "src.zip", _build_gtfs_files())
        payload = valid_zip_path.read_bytes()
        dest = self.root / "downloaded.zip"
        attempts = 0

        def flaky_opener(req: object, timeout: float = 0) -> _FakeHTTPResponse:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise urllib.error.HTTPError("https://example.tn/gtfs.zip", 503, "Unavailable", {}, None)
            return _FakeHTTPResponse(payload, content_length=len(payload))

        out = bounded_download_file(
            "https://example.tn/gtfs.zip",
            str(dest),
            retries=3,
            opener=flaky_opener,
            sleep_fn=lambda _: None,
        )
        self.assertEqual(attempts, 2)
        self.assertEqual(out.read_bytes(), payload)
        self.assertEqual(list(self.root.glob("*.part")), [])


if __name__ == "__main__":
    unittest.main()
