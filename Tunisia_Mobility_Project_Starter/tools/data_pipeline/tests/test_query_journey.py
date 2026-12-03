"""Automated tests for GTFS calendar filtering, stop disambiguation, and fare correctness (TUM-ENG-003)."""

from __future__ import annotations

import contextlib
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.data_pipeline.query_journey import find_journeys, search_journeys
from tools.data_pipeline.validation.safe_gtfs_import import safe_import_gtfs_zip


def _write_gtfs_zip(path: Path, files: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return path


class TestQueryJourneyCorrectness(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        self.db_path = self.root / "transit.db"

        files = {
            "agency.txt": "agency_id,agency_name,agency_url,agency_timezone,agency_lang\nAG1,SNCFT,https://sncft.com.tn,Africa/Tunis,fr\n",
            "routes.txt": (
                "route_id,agency_id,route_short_name,route_long_name,route_type\n"
                "R_WITH_FARE,AG1,BS,Tunis - Borj Cedria,2\n"
                "R_NO_FARE,AG1,GL,Tunis - Sousse Express,2\n"
            ),
            "stops.txt": (
                "stop_id,stop_name,stop_lat,stop_lon,zone_id\n"
                "S_TUNIS,Tunis Ville,36.7950,10.1806,Z_TUN\n"
                "S_BORJ,Borj Cedria,36.7010,10.4210,Z_BORJ\n"
                "S_SOUSSE_1,Sousse Ville,35.8256,10.6369,Z_SOU\n"
                "S_SOUSSE_2,Sousse Sud,35.8010,10.6250,Z_SOU\n"
            ),
            "calendar.txt": (
                "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                "SVC_WEEKDAY,1,1,1,1,1,0,0,20261201,20261231\n"
                "SVC_SUNDAY,0,0,0,0,0,0,1,20261201,20261231\n"
            ),
            "calendar_dates.txt": (
                "service_id,date,exception_type\n"
                # Remove weekday service on Wed 2026-12-09 (holiday)
                "SVC_WEEKDAY,20261209,2\n"
                # Add Sunday service on Wed 2026-12-09
                "SVC_SUNDAY,20261209,1\n"
            ),
            "trips.txt": (
                "trip_id,route_id,service_id,trip_headsign\n"
                "T_WEEKDAY_1,R_WITH_FARE,SVC_WEEKDAY,Borj Cedria\n"
                "T_WEEKDAY_LATE,R_WITH_FARE,SVC_WEEKDAY,Late Borj Cedria\n"
                "T_SUNDAY_1,R_NO_FARE,SVC_SUNDAY,Borj Cedria\n"
                "T_OUT_OF_RANGE,R_WITH_FARE,SVC_EXPIRED,Expired\n"
            ),
            "stop_times.txt": (
                "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                "T_WEEKDAY_1,08:00:00,08:00:00,S_TUNIS,1\n"
                "T_WEEKDAY_1,08:40:00,08:40:00,S_BORJ,2\n"
                # After-midnight GTFS trip on weekday service (24:30 = 00:30 next calendar day)
                "T_WEEKDAY_LATE,24:30:00,24:30:00,S_TUNIS,1\n"
                "T_WEEKDAY_LATE,25:05:00,25:05:00,S_BORJ,2\n"
                # Sunday trip on R_NO_FARE (which has NO fare rule!)
                "T_SUNDAY_1,09:00:00,09:00:00,S_TUNIS,1\n"
                "T_SUNDAY_1,09:50:00,09:50:00,S_BORJ,2\n"
                # Expired/unknown service_id trip
                "T_OUT_OF_RANGE,10:00:00,10:00:00,S_TUNIS,1\n"
                "T_OUT_OF_RANGE,10:40:00,10:40:00,S_BORJ,2\n"
            ),
            "fare_attributes.txt": "fare_id,price,currency_type,payment_method,transfers,agency_id\nF_BS,0.800,TND,0,0,AG1\n",
            "fare_rules.txt": "fare_id,route_id,origin_id,destination_id\nF_BS,R_WITH_FARE,,\n",
        }
        zpath = _write_gtfs_zip(self.root / "gtfs.zip", files)
        report = safe_import_gtfs_zip(str(zpath), str(self.db_path))
        self.assertEqual(report.accepted_counts["calendar"], 2)
        self.assertEqual(report.accepted_counts["calendar_dates"], 2)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_weekday_vs_weekend_and_exceptions(self) -> None:
        # 2026-12-03 is Thursday -> SVC_WEEKDAY active (T_WEEKDAY_1); T_WEEKDAY_LATE is 24:30 so belongs to prev_date (Wed 2026-12-02, also weekday)
        thu = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-03")
        self.assertEqual(thu["status"], "OK")
        self.assertEqual({j["trip_id"] for j in thu["journeys"]}, {"T_WEEKDAY_1", "T_WEEKDAY_LATE"})

        # 2026-12-05 is Saturday -> neither weekday nor sunday is active on Sat,
        # BUT Friday 2026-12-04's after-midnight 24:30 trip (T_WEEKDAY_LATE) runs at 00:30 on Saturday!
        sat = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-05")
        self.assertEqual(sat["status"], "OK")
        self.assertEqual([j["trip_id"] for j in sat["journeys"]], ["T_WEEKDAY_LATE"])
        self.assertEqual(sat["journeys"][0]["departure"], "00:30 (+1j)")
        self.assertEqual(sat["journeys"][0]["duration_minutes"], 35)

        # 2026-12-06 is Sunday -> SVC_SUNDAY active (no after-midnight from Saturday)
        sun = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-06")
        self.assertEqual(sun["status"], "OK")
        self.assertEqual([j["trip_id"] for j in sun["journeys"]], ["T_SUNDAY_1"])

        # 2026-12-09 is Wednesday with exception: SVC_WEEKDAY removed, SVC_SUNDAY added.
        # Note: Tue 2026-12-08 was weekday, so T_WEEKDAY_LATE from Tue night also rolls into Wed 00:30.
        exc_day = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-09")
        self.assertEqual({j["trip_id"] for j in exc_day["journeys"]}, {"T_SUNDAY_1", "T_WEEKDAY_LATE"})

        # 2027-01-15 is outside start_date..end_date -> NO_SERVICE
        out = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2027-01-15")
        self.assertEqual(out["status"], "NO_SERVICE")
        self.assertEqual(out["journeys"], [])

    def test_ambiguous_stop_returns_candidates_instead_of_limit_1(self) -> None:
        res = search_journeys("Tunis Ville", "Sousse", db_path=str(self.db_path), service_date="2026-12-03")
        self.assertEqual(res["status"], "AMBIGUOUS_STOP")
        self.assertEqual(res["journeys"], [])
        self.assertEqual({c["stop_id"] for c in res["destination_candidates"]}, {"S_SOUSSE_1", "S_SOUSSE_2"})
        self.assertEqual(find_journeys("Tunis Ville", "Sousse", db_path=str(self.db_path), service_date="2026-12-03"), [])

    def test_per_route_fare_and_explicit_unknown_never_reuses_first_trip(self) -> None:
        # Activate both R_WITH_FARE and R_NO_FARE on 2026-12-09 (T_SUNDAY_1 on R_NO_FARE + T_WEEKDAY_LATE on R_WITH_FARE)
        res = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-09")
        by_trip = {j["trip_id"]: j for j in res["journeys"]}

        self.assertEqual(by_trip["T_WEEKDAY_LATE"]["fare_status"], "KNOWN_UNVERIFIED")
        self.assertEqual(by_trip["T_WEEKDAY_LATE"]["fare_millimes"], 800)

        self.assertEqual(by_trip["T_SUNDAY_1"]["fare_status"], "UNKNOWN")
        self.assertIsNone(by_trip["T_SUNDAY_1"]["fare_millimes"])
        self.assertEqual(by_trip["T_SUNDAY_1"]["fare"], "unknown")

    def test_invalid_calendar_rows_quarantined_on_import(self) -> None:
        bad_cal = (
            "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
            "SVC_OK,1,1,1,1,1,0,0,20261201,20261231\n"
            "SVC_BAD_RANGE,1,1,1,1,1,0,0,20261231,20261201\n"
        )
        zpath = _write_gtfs_zip(
            self.root / "bad_cal.zip",
            {
                "agency.txt": "agency_id,agency_name,agency_url,agency_timezone,agency_lang\nAG1,SNCFT,https://sncft.com.tn,Africa/Tunis,fr\n",
                "routes.txt": "route_id,agency_id,route_short_name,route_long_name,route_type\nR1,AG1,L1,Line 1,2\n",
                "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nS1,A,36.8,10.1\nS2,B,36.9,10.2\n",
                "trips.txt": "trip_id,route_id,service_id,trip_headsign\nT1,R1,SVC_OK,B\n",
                "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,08:00:00,08:00:00,S1,1\nT1,08:10:00,08:10:00,S2,2\n",
                "calendar.txt": bad_cal,
            },
        )
        out_db = self.root / "cal_check.db"
        report = safe_import_gtfs_zip(str(zpath), str(out_db))
        self.assertEqual(report.accepted_counts["calendar"], 1)
        self.assertEqual(report.rejected_counts["calendar.txt"], 1)
        with contextlib.closing(sqlite3.connect(str(out_db))) as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM calendar").fetchone()[0]
        self.assertEqual(cnt, 1)

    def test_fare_rules_use_stop_zones_and_reject_non_tnd_currency(self) -> None:
        with contextlib.closing(sqlite3.connect(str(self.db_path))) as conn:
            conn.execute("INSERT INTO fare_attributes (fare_id, price_tnd, price_millimes, currency_type) VALUES ('F_ZONE', 1.250, 1250, 'TND')")
            conn.execute("INSERT INTO fare_rules (fare_id, route_id, origin_id, destination_id) VALUES ('F_ZONE', 'R_WITH_FARE', 'Z_TUN', 'Z_BORJ')")
            conn.execute("INSERT INTO fare_attributes (fare_id, price_tnd, price_millimes, currency_type) VALUES ('F_EUR', NULL, NULL, 'EUR')")
            conn.execute("INSERT INTO fare_rules (fare_id, route_id, origin_id, destination_id) VALUES ('F_EUR', 'R_NO_FARE', NULL, NULL)")
            conn.commit()
        res = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-03")
        trip = next(j for j in res["journeys"] if j["trip_id"] == "T_WEEKDAY_1")
        self.assertEqual(trip["fare_millimes"], 1250)
        self.assertEqual(trip["fare_status"], "KNOWN_UNVERIFIED")
        no_tnd = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-06")
        sunday_trip = no_tnd["journeys"][0]
        self.assertEqual(sunday_trip["fare_status"], "UNKNOWN")
        self.assertIsNone(sunday_trip["fare_millimes"])

    def test_gtfs_times_beyond_midnight_use_correct_service_date(self) -> None:
        # 25:05 is service time for the previous local calendar day.
        late = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-05")
        trip = late["journeys"][0]
        self.assertEqual(trip["service_date"], "2026-12-04")
        self.assertEqual(trip["arrival"], "01:05 (+1j)")

    def test_stop_matching_normalizes_punctuation_and_arabic_diacritics(self) -> None:
        with contextlib.closing(sqlite3.connect(str(self.db_path))) as conn:
            conn.execute("UPDATE stops SET stop_name='Tunis-Ville' WHERE stop_id='S_TUNIS'")
            conn.execute("UPDATE stops SET stop_name='بُرْج قِرْدَان' WHERE stop_id='S_BORJ'")
            conn.commit()
        result = search_journeys("tunis ville", "برج قردان", db_path=str(self.db_path), service_date="2026-12-03")
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["origin"]["stop_id"], "S_TUNIS")
        self.assertEqual(result["destination"]["stop_id"], "S_BORJ")
        self.assertIn("SNCFT", result["origin"]["operators"])

    def test_missing_calendar_does_not_claim_trip_is_active(self) -> None:
        with contextlib.closing(sqlite3.connect(str(self.db_path))) as conn:
            conn.execute("DROP TABLE calendar")
            conn.execute("DROP TABLE calendar_dates")
            conn.commit()
        result = search_journeys("Tunis Ville", "Borj Cedria", db_path=str(self.db_path), service_date="2026-12-03")
        self.assertEqual(result["status"], "CALENDAR_UNAVAILABLE")
        self.assertEqual(result["journeys"], [])


if __name__ == "__main__":
    unittest.main()
