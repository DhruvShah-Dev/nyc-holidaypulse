import hashlib
import json
from datetime import date
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest

from src.availability import assumed_available_on, eligible_at_issue
from src.build_airport_targets import coverage_and_count
from src.holiday_coverage import thanksgiving

ROOT = Path(__file__).resolve().parents[1]
TLCR = json.loads((ROOT / "data/validation/tlc_files.json").read_text(encoding="utf-8"))["records"]
VALIDATION = json.loads((ROOT / "data/validation/source_validation.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((ROOT / "data/source_manifest.json").read_text(encoding="utf-8"))


def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@pytest.mark.parametrize("month", sorted(TLCR))
def test_tlc_file_integrity_and_core_schema(month):
    info = TLCR[month]
    assert info["status"] == "verified"
    path = ROOT / info["local_path"]
    assert path.stat().st_size == info["bytes"] == info["remote_bytes"]
    assert hash_file(path) == info["sha256"]
    meta = pq.read_metadata(path)
    assert meta.num_rows == info["row_count"]
    fields = {meta.schema.column(i).name.lower() for i in range(meta.num_columns)}
    assert {"tpep_pickup_datetime", "tpep_dropoff_datetime", "pulocationid", "dolocationid"} <= fields


@pytest.mark.parametrize("month", ["2022-02", "2023-12", "2024-11", "2025-12"])
def test_pilot_airport_counts_reconcile_to_valid_source_rows(month):
    path = (ROOT / TLCR[month]["local_path"]).as_posix()
    year, mon = map(int, month.split("-"))
    import calendar
    end = calendar.monthrange(year, mon)[1]
    con = duckdb.connect()
    values = con.execute(f"""
        SELECT
          COUNT(*) FILTER (WHERE PULocationID=132),
          COUNT(*) FILTER (WHERE DOLocationID=132 AND tpep_dropoff_datetime < TIMESTAMP '2026-01-01'),
          COUNT(*) FILTER (WHERE PULocationID=138),
          COUNT(*) FILTER (WHERE DOLocationID=138 AND tpep_dropoff_datetime < TIMESTAMP '2026-01-01')
        FROM read_parquet('{path}')
        WHERE tpep_pickup_datetime BETWEEN TIMESTAMP '{month}-01'
          AND TIMESTAMP '{month}-{end:02d} 23:59:59.999999'
          AND tpep_dropoff_datetime BETWEEN tpep_pickup_datetime
          AND tpep_pickup_datetime + INTERVAL '24 hours'
    """).fetchone()
    lineage = con.execute("""
        SELECT airport,direction,SUM(recorded_yellow_taxi_trips)
        FROM 'data/processed/tlc_airport_daily_by_partition.parquet'
        WHERE source_partition=?
        GROUP BY airport,direction
    """, [month]).fetchall()
    found = {(airport, direction): n for airport, direction, n in lineage}
    assert values == (found[("JFK", "pickup")], found[("JFK", "dropoff")],
                      found[("LGA", "pickup")], found[("LGA", "dropoff")])


def test_airport_zone_mapping_from_official_lookup():
    probe = json.loads((ROOT / "data/validation/source_probe.json").read_text(encoding="utf-8"))
    zones = {r["Zone"]: r["LocationID"] for r in probe["probes"]["taxi_zones"]["airport_rows"]}
    assert zones == {"JFK Airport": "132", "LaGuardia Airport": "138"}


def test_unique_daily_airport_keys_and_reconciliation():
    con = duckdb.connect()
    rows = con.execute("SELECT service_date,airport_zone_id,direction,recorded_yellow_taxi_trips,coverage_status FROM 'data/processed/tlc_airport_daily.parquet'").fetchall()
    assert len(rows) == 4 * 1461
    assert len({r[:3] for r in rows}) == len(rows)
    assert all(n is None or n >= 0 for _, _, _, n, _ in rows)
    target_total = sum(n or 0 for _, _, _, n, _ in rows)
    lineage_total = con.execute("SELECT SUM(recorded_yellow_taxi_trips) FROM 'data/processed/tlc_airport_daily_by_partition.parquet'").fetchone()[0]
    assert target_total == lineage_total


def test_missing_vs_zero_is_explicit():
    assert coverage_and_count(date(2022, 1, 1), "dropoff", {"2022-01"}, None)[1:] == ("partial", None)
    assert coverage_and_count(date(2023, 1, 1), "dropoff", {"2022-12", "2023-01"}, None)[1:] == ("complete", 0)
    assert coverage_and_count(date(2023, 2, 2), "pickup", set(), None)[1:] == ("unavailable", None)


def test_invalid_timestamps_are_measured_and_excluded():
    values = VALIDATION["tlc"].values()
    assert sum(x["inverted_time"] for x in values) > 0
    assert sum(x["airport_pickup_outside_partition"] for x in values) > 0
    assert all(x["null_pickup_time"] == 0 and x["null_dropoff_time"] == 0 for x in values)
    con = duckdb.connect()
    assert con.execute("SELECT COUNT(*) FROM 'data/processed/tlc_airport_daily.parquet' WHERE service_date NOT BETWEEN DATE '2022-01-01' AND DATE '2025-12-31'").fetchone()[0] == 0


def test_mta_station_mapping_daily_continuity_and_boundary():
    mta = VALIDATION["mta"]
    reference = json.loads((ROOT / "data/validation/mta_station_reference.json").read_text(encoding="utf-8"))
    assert {x["station_complex_id"] for x in reference["stations"]} == {"225", "607", "610", "611"}
    assert all(set(x["samples"]) == {"wujg-7c2s", "5wq4-mkjj"} for x in reference["stations"])
    assert mta["station_days"] == 4 * 1461
    assert mta["duplicate_keys"] == 0 and mta["negative_entries"] == 0
    assert all(not dates for dates in mta["missing_dates_by_station"].values())
    assert set(mta["missing_dates_by_station"]) == {"225", "607", "610", "611"}
    assert all(all(dates.values()) for dates in mta["boundary_dates"].values())


def test_mta_raw_and_server_aggregation_match_at_boundary():
    evidence = json.loads((ROOT / "data/validation/mta_aggregation_checks.json").read_text(encoding="utf-8"))
    assert {x["date"] for x in evidence} == {"2024-12-31", "2025-01-01"}
    for item in evidence:
        assert item["raw_sum"] == float(item["server_result"][0]["entries"])
        assert item["raw_rows"] == int(item["server_result"][0]["source_rows"])
        assert item["duplicate_hour_fare_keys"] == 0


def test_manifest_has_real_file_checksums_only():
    artifacts = MANIFEST["phase2_artifacts"]
    assert len(artifacts["tlc_yellow_files"]) == 48
    assert len(artifacts["mta_station_day_queries"]) == 48
    assert {x["month"] for x in artifacts["tlc_yellow_files"]} == set(TLCR)
    assert all(x["sha256"] == TLCR[x["month"]]["sha256"] for x in artifacts["tlc_yellow_files"])
    assert all((ROOT / x["local_path"]).exists() for x in artifacts["mta_station_day_queries"])
    assert all(x.get("download_sha256") is None for x in MANIFEST["sources"])


def test_forecast_availability_rule_blocks_recent_labels():
    assert assumed_available_on("2024-12") == date(2025, 5, 30)
    assert not eligible_at_issue("2024-12", date(2025, 1, 7))
    assert eligible_at_issue("2024-12", date(2025, 5, 30))


def test_holiday_calendar_and_coverage():
    assert [thanksgiving(y).isoformat() for y in range(2022, 2026)] == [
        "2022-11-24", "2023-11-23", "2024-11-28", "2025-11-27"]
    windows = json.loads((ROOT / "data/validation/holiday_coverage.json").read_text(encoding="utf-8"))["windows"]
    assert len(windows) == 16
    assert all(w["tlc_yellow_daily"]["status"] == "complete" and w["mta_station_daily"]["status"] == "complete"
               for w in windows if w["season"] != "2025-2026")
    assert all(w["tlc_yellow_daily"]["status"] == "partial" for w in windows
               if w["season"] == "2025-2026" and w["window"] in ("new_year_transition", "seasonal_study"))
