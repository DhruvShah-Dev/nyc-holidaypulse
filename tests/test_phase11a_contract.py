"""Lightweight checks for Phase 11A evidence and frozen local artifacts."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
PROBE = json.loads((ROOT / "data/validation/phase11a_source_probe.json").read_text())
BASELINE = {
    "data/processed/tlc_airport_daily.parquet": "d6aa17072d1b373673268bc6e4323e5ef9c166eb84d6dccb5176f7f70171bcc5",
    "data/processed/tlc_airport_daily_by_partition.parquet": "14773de5fc6dc7f04840c03b136f04fd6c72278c4715a66cd211b5a91573da73",
    "data/processed/mta_station_daily.parquet": "95eaa579ebf4d9b467154cad7343ec7a46a581f291bf2a5295ed65845acf902f",
    "data/features/features_publication_aware.parquet": "88a98d0040d08d7244ad55fcfb3aacd45e37cc1da6072773ff5f0e33f2c9b186",
    "data/features/features_recent_data.parquet": "5cbfbff84c77b75d383e04d9625c2360dc74ca22670d77f768172108fe5dcab6",
    "data/forecasts/advanced/selected_comparison_predictions.parquet": "fca9abca2d28e15b9902b8a939118b9bd61e1ac79ffc2018ba118ff754251591",
    "data/forecasts/advanced/champion_model_policy.json": "4a8db2dac3b5c7dbdb2fee32958a3989e1cfc6ce9d9ab1751bbfba29b08b3953",
    "data/forecasts/reliability_availability_v2/calibration_policy_v2.json": "dd0cebeeabe4918e1ba443b7bcdbc20d757cf3c2d15ee2df00bc6878300b15f4",
}


def issue_date(target: date, horizon: int) -> date:
    assert 1 <= horizon <= 7
    return target - timedelta(days=horizon - 1)


def issue_feasible(issue: date, model_fit: date, train_cutoff: date,
                   feature_available: date, interval_policy: date) -> bool:
    return all(x <= issue for x in (model_fit, train_cutoff, feature_available, interval_policy))


def test_frozen_artifact_hashes():
    for path, expected in BASELINE.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path


def test_tlc_schema_assumptions_and_coverage():
    assert [x["month"] for x in PROBE["tlc"]] == [f"2026-{m:02d}" for m in range(1, 10)]
    assert all(x["head_status"] == 200 and x["footer_range_status"] == 206 and x["metadata_range_status"] == 206 for x in PROBE["tlc"])
    for row in PROBE["tlc"]:
        schema = row["schema"]
        assert all(field in schema for field in ("tpep_pickup_datetime", "tpep_dropoff_datetime", "PULocationID", "DOLocationID"))
        assert "isAdjustedToUTC=false" in schema
    assert "request_source" not in PROBE["tlc"][4]["schema"]
    assert "request_source" in PROBE["tlc"][5]["schema"]


def test_holidays_and_seven_day_horizon():
    assert date(2026, 11, 26).weekday() == 3
    assert issue_date(date(2026, 12, 25), 7) == date(2026, 12, 19)
    assert issue_date(date(2026, 12, 31), 7) == date(2026, 12, 25)
    assert issue_date(date(2027, 1, 1), 7) == date(2026, 12, 26)
    assert issue_date(date(2026, 12, 25), 1) == date(2026, 12, 25)


def test_fit_after_issue_fails_preflight():
    assert not issue_feasible(date(2024, 12, 30), date(2025, 1, 1), date(2024, 7, 31), date(2024, 12, 1), date(2024, 12, 1))
    assert issue_feasible(date(2026, 12, 19), date(2026, 12, 18), date(2026, 9, 30), date(2026, 12, 18), date(2026, 12, 18))


def test_existing_v2_flags_future_fit_rows():
    path = ROOT / "data/forecasts/reliability_availability_v2/forecast_intervals_v2.parquet"
    rows = pq.read_table(path, columns=["interval_phase", "forecast_origin", "model_fit_date", "point_issue_feasible", "interval_availability_status"]).to_pandas()
    test = rows.loc[rows.interval_phase.eq("locked_2025")]
    future_fit = test.model_fit_date.notna() & test.model_fit_date.gt(test.forecast_origin)
    assert future_fit.sum() == 147
    assert not test.loc[future_fit, "point_issue_feasible"].any()
    assert not test.loc[future_fit, "interval_availability_status"].eq("available").any()


def test_source_update_is_not_observation_date_or_completeness():
    mta = PROBE["mta"]
    maximum = datetime.fromisoformat(mta["max_timestamp"]["rows"][0]["max_timestamp"])
    updated = datetime.fromtimestamp(mta["metadata"]["rowsUpdatedAt"], timezone.utc)
    assert maximum.date() == date(2026, 11, 19)
    assert updated.date() == date(2026, 11, 25)
    assert len(mta["daily_hour_profile"]["rows"]) == 20
    assert all(int(r["observed_hours"]) == 24 for r in mta["daily_hour_profile"]["rows"])
    assert all(r["service_date"][:10] <= "2026-11-19" for r in mta["daily_hour_profile"]["rows"])


def test_historical_daily_keys_and_units():
    airport = pq.read_table(ROOT / "data/processed/tlc_airport_daily.parquet", columns=["service_date", "airport_zone_id", "direction"]).to_pandas()
    station = pq.read_table(ROOT / "data/processed/mta_station_daily.parquet", columns=["service_date", "station_complex_id"]).to_pandas()
    assert len(airport) == len(airport.drop_duplicates(["service_date", "airport_zone_id", "direction"])) == 5844
    assert len(station) == len(station.drop_duplicates(["service_date", "station_complex_id"])) == 5844
    assert set(airport.airport_zone_id) == {132, 138}
    assert set(station.station_complex_id) == {"225", "607", "610", "611"}
    contract = (ROOT / "docs/2026_CANONICAL_TARGET_SCHEMA.md").read_text()
    assert "recorded_yellow_taxi_trips" in contract and "estimated_subway_entries" in contract


def test_source_release_assumptions_explicit():
    policy = json.loads((ROOT / "config/feature_availability_policy.json").read_text())
    assert policy["publication_aware"]["tlc_month_end_lag_days"] == 150
    assert policy["publication_aware"]["mta_daily_lag_days"] == 28
    assert "assumption" in policy["publication_aware"]["mta_status"]
