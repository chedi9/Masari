"""
Journey Query Engine — Tunisia Mobility Platform
Queries direct scheduled journeys from a GTFS SQLite database with:
- Africa/Tunis service-date & calendar/exception evaluation (including GTFS times >= 24:00)
- Non-ambiguous stop resolution (returns candidate choices instead of LIMIT 1)
- Independent per-route/per-journey fare resolution (explicit 'unknown' when absent)
"""

from __future__ import annotations

import contextlib
import datetime as dt
import os
import re
import sqlite3
import sys
import unicodedata
from difflib import SequenceMatcher
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

WEEKDAY_COLUMNS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


def get_tunis_today() -> dt.date:
    """Return the current calendar date in Africa/Tunis."""
    try:
        tz = ZoneInfo("Africa/Tunis")
    except ZoneInfoNotFoundError:
        tz = dt.timezone(dt.timedelta(hours=1))
    return dt.datetime.now(tz).date()


def parse_service_date(service_date: dt.date | str | None) -> dt.date:
    """Parse YYYY-MM-DD or YYYYMMDD into a date, defaulting to Africa/Tunis today."""
    if service_date is None:
        return get_tunis_today()
    if isinstance(service_date, dt.date):
        return service_date
    raw = service_date.strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return dt.datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid service_date '{service_date}'; expected YYYY-MM-DD or YYYYMMDD")


def parse_time_minutes(t_str: str) -> int:
    """Parse GTFS HH:MM[:SS] (including >= 24:00:00) into minutes since service-day start."""
    parts = t_str.strip().split(":")
    if len(parts) not in (2, 3):
        raise ValueError(f"Invalid GTFS time '{t_str}'")
    hour, minute = int(parts[0]), int(parts[1])
    second = int(parts[2]) if len(parts) == 3 else 0
    if hour < 0 or not 0 <= minute < 60 or not 0 <= second < 60:
        raise ValueError(f"Invalid GTFS time '{t_str}'")
    return hour * 60 + minute


def format_gtfs_time(t_str: str) -> str:
    """Format GTFS time for display, normalizing >= 24:00 with (+1j) marker."""
    mins = parse_time_minutes(t_str)
    days, mins = divmod(mins, 24 * 60)
    hh, mm = divmod(mins, 60)
    suffix = f" (+{days}j)" if days else ""
    return f"{hh:02d}:{mm:02d}{suffix}"


def format_minutes(mins: int) -> str:
    h = mins // 60
    m = mins % 60
    if h > 0:
        return f"{h}h {m:02d}min"
    return f"{m} min"


def _table_exists(cur: sqlite3.Cursor, table_name: str) -> bool:
    row = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _has_calendar_data(cur: sqlite3.Cursor) -> bool:
    has_cal = _table_exists(cur, "calendar") and cur.execute("SELECT COUNT(*) FROM calendar").fetchone()[0] > 0
    has_exc = _table_exists(cur, "calendar_dates") and cur.execute("SELECT COUNT(*) FROM calendar_dates").fetchone()[0] > 0
    return has_cal or has_exc


def is_service_active(cur: sqlite3.Cursor, service_id: str | None, service_date: dt.date) -> bool:
    """Evaluate GTFS calendar.txt and calendar_dates.txt for a service_id on service_date."""
    if not service_id:
        return False
    ymd = service_date.strftime("%Y%m%d")

    if _table_exists(cur, "calendar_dates"):
        exc = cur.execute(
            "SELECT exception_type FROM calendar_dates WHERE service_id = ? AND date = ?",
            (service_id, ymd),
        ).fetchone()
        if exc is not None:
            return int(exc[0]) == 1

    if _table_exists(cur, "calendar"):
        weekday_col = WEEKDAY_COLUMNS[service_date.weekday()]
        row = cur.execute(
            f"""
            SELECT {weekday_col}, start_date, end_date
            FROM calendar
            WHERE service_id = ?
            """,
            (service_id,),
        ).fetchone()
        if row is not None:
            active_flag, start_date, end_date = int(row[0]), str(row[1]), str(row[2])
            return active_flag == 1 and start_date <= ymd <= end_date

    return False


def resolve_stop_candidates(cur: sqlite3.Cursor, query: str) -> list[dict[str, Any]]:
    """Normalize stop names, return exact matches first, then ranked plausible choices."""
    cleaned = query.strip()
    if not cleaned:
        return []
    def normalize(value: str) -> str:
        value = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", value).casefold())
        value = "".join(ch for ch in value if not unicodedata.combining(ch))
        value = value.translate(str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي", "ة":"ه"}))
        return " ".join(re.findall(r"[\w]+", value, flags=re.UNICODE))

    needle = normalize(cleaned)
    if not needle:
        return []
    rows = cur.execute(
        "SELECT stop_id, stop_name, stop_lat, stop_lon FROM stops ORDER BY stop_id ASC"
    ).fetchall()
    scored: list[tuple[int, float, dict[str, Any]]] = []
    for row in rows:
        candidate = dict(row)
        name = normalize(candidate["stop_name"] or "")
        if not name:
            continue
        if name == needle:
            score = 100
        elif needle in name:
            score = 80 if name.startswith(needle) else 70
        else:
            ratio = SequenceMatcher(None, needle, name).ratio()
            if ratio < 0.72:
                continue
            score = 60
            scored.append((score, ratio, candidate))
            continue
        scored.append((score, 1.0, candidate))
    if not scored:
        return []
    best_score = max(item[0] for item in scored)
    if best_score >= 70:
        scored = [item for item in scored if item[0] == best_score]
    else:
        best_ratio = max(item[1] for item in scored)
        scored = [item for item in scored if item[1] >= best_ratio - 0.08]
    for _, _, candidate in scored:
        context = cur.execute(
            """SELECT GROUP_CONCAT(DISTINCT a.agency_name), GROUP_CONCAT(DISTINCT r.route_type)
               FROM stop_times st JOIN trips t ON t.trip_id=st.trip_id
               JOIN routes r ON r.route_id=t.route_id
               LEFT JOIN agencies a ON a.agency_id=r.agency_id
               WHERE st.stop_id=?""",
            (candidate["stop_id"],),
        ).fetchone()
        candidate["operators"] = context[0].split(",") if context and context[0] else []
        candidate["modes"] = context[1].split(",") if context and context[1] else []
    return [item[2] for item in scored]


def resolve_fare_for_route(
    cur: sqlite3.Cursor,
    route_id: str,
    origin_stop_id: str | None = None,
    dest_stop_id: str | None = None,
) -> dict[str, Any]:
    """Resolve fare independently for a specific route/OD pair; return explicit unknown when absent."""
    unknown = {"status": "UNKNOWN", "price_millimes": None, "price_tnd": None, "display": "unknown",
               "source": None, "as_of": None, "confidence": "UNKNOWN"}
    if not (_table_exists(cur, "fare_rules") and _table_exists(cur, "fare_attributes")):
        return unknown

    def col_exists(table: str, col: str) -> bool:
        return any(info[1] == col for info in cur.execute(f"PRAGMA table_info({table})"))

    zone_col = col_exists("stops", "zone_id") and origin_stop_id and dest_stop_id
    origin_zone = dest_zone = None
    if zone_col:
        zones = cur.execute("SELECT stop_id, zone_id FROM stops WHERE stop_id IN (?,?)", (origin_stop_id, dest_stop_id)).fetchall()
        by_id = {r["stop_id"]: r["zone_id"] for r in zones}
        origin_zone, dest_zone = by_id.get(origin_stop_id), by_id.get(dest_stop_id)

    candidates: list[sqlite3.Row] = []
    if origin_zone and dest_zone:
        candidates = cur.execute(
            """SELECT fa.price_tnd, fa.price_millimes, fa.currency_type, fr.origin_id, fr.destination_id,
                      fr.route_id, fr.fare_id
               FROM fare_rules fr JOIN fare_attributes fa ON fa.fare_id=fr.fare_id
               WHERE (fr.route_id=? OR fr.route_id IS NULL OR fr.route_id='')
                 AND fr.origin_id=? AND fr.destination_id=?
               ORDER BY CASE WHEN fr.route_id=? THEN 0 ELSE 1 END, fr.fare_id""",
            (route_id, origin_zone, dest_zone, route_id),
        ).fetchall()
    if not candidates:
        candidates = cur.execute(
            """SELECT fa.price_tnd, fa.price_millimes, fa.currency_type, fr.origin_id, fr.destination_id,
                      fr.route_id, fr.fare_id
               FROM fare_rules fr JOIN fare_attributes fa ON fa.fare_id=fr.fare_id
               WHERE (fr.route_id=? OR fr.route_id IS NULL OR fr.route_id='')
                 AND (fr.origin_id IS NULL OR fr.origin_id='')
                 AND (fr.destination_id IS NULL OR fr.destination_id='')
               ORDER BY CASE WHEN fr.route_id=? THEN 0 ELSE 1 END, fr.fare_id""",
            (route_id, route_id),
        ).fetchall()
    if not candidates:
        return unknown
    # Multiple equally applicable fare rules are ambiguous and must not be guessed.
    best_route_specificity = 0 if candidates[0]["route_id"] == route_id else 1
    candidates = [r for r in candidates if (0 if r["route_id"] == route_id else 1) == best_route_specificity]
    distinct = {(r["fare_id"], r["currency_type"], r["price_millimes"]) for r in candidates}
    if len(distinct) != 1 or candidates[0]["currency_type"] != "TND" or candidates[0]["price_millimes"] is None:
        return unknown
    row = candidates[0]
    source = None
    if _table_exists(cur, "import_metadata"):
        source_row = cur.execute("SELECT source_path FROM import_metadata WHERE id=1").fetchone()
        source = source_row[0] if source_row else None
    return {"status": "KNOWN_UNVERIFIED", "price_millimes": int(row["price_millimes"]),
            "price_tnd": float(row["price_tnd"]), "display": f"{row['price_millimes']} millimes ({row['price_tnd']:.3f} TND)",
            "source": source, "as_of": None, "confidence": "UNVERIFIED"}


def search_journeys(
    origin_query: str,
    dest_query: str,
    db_path: str | None = None,
    service_date: dt.date | str | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    """Search direct journeys with calendar filtering, stop disambiguation, and per-route fares."""
    resolved_db = db_path or os.path.join("data", "processed", "tunisia_mobility.db")
    if not os.path.exists(resolved_db):
        return {
            "status": "DB_NOT_FOUND",
            "service_date": None,
            "origin_candidates": [],
            "destination_candidates": [],
            "journeys": [],
        }

    target_date = parse_service_date(service_date)

    with contextlib.closing(sqlite3.connect(resolved_db)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        origin_candidates = resolve_stop_candidates(cur, origin_query)
        dest_candidates = resolve_stop_candidates(cur, dest_query)

        if not origin_candidates or not dest_candidates:
            return {
                "status": "STOP_NOT_FOUND",
                "service_date": target_date.isoformat(),
                "origin_candidates": origin_candidates,
                "destination_candidates": dest_candidates,
                "journeys": [],
            }

        if len(origin_candidates) > 1 or len(dest_candidates) > 1:
            return {
                "status": "AMBIGUOUS_STOP",
                "service_date": target_date.isoformat(),
                "origin_candidates": origin_candidates,
                "destination_candidates": dest_candidates,
                "journeys": [],
            }

        origin = origin_candidates[0]
        dest = dest_candidates[0]
        has_cal = _has_calendar_data(cur)

        raw_trips = cur.execute(
            """
            SELECT
                r.route_id,
                r.route_short_name,
                r.route_long_name,
                a.agency_name,
                t.trip_id,
                t.service_id,
                st_orig.departure_time AS dep_time,
                st_dest.arrival_time AS arr_time,
                st_orig.stop_sequence AS orig_seq,
                st_dest.stop_sequence AS dest_seq
            FROM stop_times st_orig
            JOIN stop_times st_dest ON st_orig.trip_id = st_dest.trip_id
            JOIN trips t ON t.trip_id = st_orig.trip_id
            JOIN routes r ON r.route_id = t.route_id
            LEFT JOIN agencies a ON a.agency_id = r.agency_id
            WHERE st_orig.stop_id = ?
              AND st_dest.stop_id = ?
              AND st_orig.stop_sequence < st_dest.stop_sequence
            ORDER BY st_orig.departure_time ASC
            """,
            (origin["stop_id"], dest["stop_id"]),
        ).fetchall()

        journeys: list[dict[str, Any]] = []
        for trip in raw_trips:
            dep_m = parse_time_minutes(trip["dep_time"])
            arr_m = parse_time_minutes(trip["arr_time"])
            duration = arr_m - dep_m
            if duration < 0:
                continue

            service_day_offset, _ = divmod(dep_m, 24 * 60)
            is_after_midnight = service_day_offset > 0
            effective_service_date = target_date - dt.timedelta(days=service_day_offset)

            if has_cal:
                if not is_service_active(cur, trip["service_id"], effective_service_date):
                    continue
                calendar_status = "VERIFIED"
            else:
                # Without a calendar there is no evidence the trip operates on the requested date.
                continue

            fare = resolve_fare_for_route(cur, trip["route_id"], origin["stop_id"], dest["stop_id"])

            intermediate = cur.execute(
                """
                SELECT s.stop_name, st.arrival_time
                FROM stop_times st
                JOIN stops s ON s.stop_id = st.stop_id
                WHERE st.trip_id = ? AND st.stop_sequence BETWEEN ? AND ?
                ORDER BY st.stop_sequence ASC
                """,
                (trip["trip_id"], trip["orig_seq"], trip["dest_seq"]),
            ).fetchall()

            journeys.append(
                {
                    "trip_id": trip["trip_id"],
                    "route_id": trip["route_id"],
                    "service_id": trip["service_id"],
                    "service_date": effective_service_date.isoformat(),
                    "after_midnight_rollover": is_after_midnight,
                    "calendar_status": calendar_status,
                    "agency": trip["agency_name"] or "Unknown agency",
                    "route": f"{trip['route_short_name']} - {trip['route_long_name']}",
                    "departure": format_gtfs_time(trip["dep_time"]),
                    "arrival": format_gtfs_time(trip["arr_time"]),
                    "raw_departure_time": trip["dep_time"],
                    "raw_arrival_time": trip["arr_time"],
                    "duration_minutes": duration,
                    "stops": [s["stop_name"] for s in intermediate],
                    "fare": fare["display"],
                    "fare_status": fare["status"],
                    "fare_millimes": fare["price_millimes"],
                    "fare_source": fare["source"],
                    "fare_as_of": fare["as_of"],
                    "fare_confidence": fare["confidence"],
                }
            )
            if len(journeys) >= limit:
                break

        status = "OK" if journeys else ("NO_SERVICE" if has_cal else "CALENDAR_UNAVAILABLE")
        return {
            "status": status,
            "service_date": target_date.isoformat(),
            "origin": origin,
            "destination": dest,
            "origin_candidates": origin_candidates,
            "destination_candidates": dest_candidates,
            "journeys": journeys,
        }


def find_journeys(
    origin_query: str,
    dest_query: str,
    db_path: str | None = None,
    limit: int = 5,
    service_date: dt.date | str | None = None,
) -> list[dict[str, Any]]:
    """CLI-compatible wrapper printing formatted journeys or disambiguation candidates."""
    res = search_journeys(
        origin_query,
        dest_query,
        db_path=db_path,
        service_date=service_date,
        limit=limit,
    )
    status = res["status"]

    if status == "DB_NOT_FOUND":
        print(f"Error: Database not found at {db_path or os.path.join('data', 'processed', 'tunisia_mobility.db')}.")
        return []
    if status == "STOP_NOT_FOUND":
        if not res["origin_candidates"]:
            print(f"Origin stop matching '{origin_query}' not found.")
        if not res["destination_candidates"]:
            print(f"Destination stop matching '{dest_query}' not found.")
        return []
    if status == "AMBIGUOUS_STOP":
        if len(res["origin_candidates"]) > 1:
            print(f"Ambiguous origin '{origin_query}'. Candidates:")
            for c in res["origin_candidates"]:
                print(f"  - {c['stop_id']}: {c['stop_name']} ({c['stop_lat']:.4f}, {c['stop_lon']:.4f})")
        if len(res["destination_candidates"]) > 1:
            print(f"Ambiguous destination '{dest_query}'. Candidates:")
            for c in res["destination_candidates"]:
                print(f"  - {c['stop_id']}: {c['stop_name']} ({c['stop_lat']:.4f}, {c['stop_lon']:.4f})")
        return []

    origin = res["origin"]
    dest = res["destination"]
    print("\n=======================================================")
    print(f"🔍 ITINÉRAIRE RECHERCHÉ : {origin['stop_name']} ➔ {dest['stop_name']} ({res['service_date']})")
    print(f"   Origine : {origin['stop_name']} (GPS: {origin['stop_lat']:.4f}, {origin['stop_lon']:.4f})")
    print(f"   Destination : {dest['stop_name']} (GPS: {dest['stop_lat']:.4f}, {dest['stop_lon']:.4f})")
    print("=======================================================\n")

    journeys = res["journeys"]
    if not journeys:
        print(f"Aucun trajet direct actif trouvé entre {origin['stop_name']} et {dest['stop_name']} le {res['service_date']}.")
        return []

    print(f"Trouvé {len(journeys)} départs directs :\n")
    for idx, j in enumerate(journeys, 1):
        stop_count = len(j["stops"]) - 1
        print(f"Option #{idx} [{j['agency']}]")
        print(f"  Ligne       : {j['route']}")
        print(f"  Départ      : {j['departure']} ➔ Arrivée : {j['arrival']} (Durée : {format_minutes(j['duration_minutes'])})")
        print(f"  Arrêts      : {stop_count} arrêts")
        print(f"  Tarif       : {j['fare']}")
        print(f"  Itinéraire  : {' ➔ '.join(j['stops'])}")
        print("-" * 55)

    return journeys


if __name__ == "__main__":
    orig = sys.argv[1] if len(sys.argv) > 1 else "Tunis Ville"
    dest = sys.argv[2] if len(sys.argv) > 2 else "Borj Cedria"
    database = sys.argv[3] if len(sys.argv) > 3 else None
    svc_date = sys.argv[4] if len(sys.argv) > 4 else None
    find_journeys(orig, dest, db_path=database, service_date=svc_date)
