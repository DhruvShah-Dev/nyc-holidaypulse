import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import export_prospective_public as public
import prospective_issuance as tx
from validate_public_prospective import validate

ISSUE = datetime(2026, 12, 2, 14, 5, tzinfo=timezone.utc)
SERIES = ["jfk_pickup", "jfk_dropoff", "lga_pickup", "lga_dropoff",
          "mta_225", "mta_607", "mta_610", "mta_611"]


def committed_package(base):
    path = base / "issued" / "issue-test"
    path.mkdir(parents=True)
    rows = []
    for series in SERIES:
        for horizon in range(1, 8):
            rows.append({"issuance_id": "issue-test", "status": "ISSUED",
                         "actual_issuance_at_utc": tx.pp.iso(ISSUE), "series_id": series,
                         "horizon": horizon, "target_date": (ISSUE.date() + timedelta(days=horizon)).isoformat(),
                         "point_forecast": 100.0 + horizon,
                         "target_unit": "estimated_subway_entries" if series.startswith("mta_") else "recorded_yellow_taxi_trips",
                         "method": "B1_same_weekday_latest_eligible_reference",
                         "reference_service_date": "2026-11-20", "preflight": {"status": "issue_feasible"},
                         "interval_status": "unavailable", "lower_80": None, "upper_80": None,
                         "lower_90": None, "upper_90": None})
    records_sha = tx.pp.write_new(path / "records.json", rows)
    audit_sha = tx.pp.write_new(path / "audit.json", {})
    manifest = {"lifecycle_status": "ISSUED", "interval_status": "unavailable",
                "request_id": "request-test", "issuance_id": "issue-test",
                "issued_at_utc": tx.pp.iso(ISSUE), "issued_at_ny": ISSUE.astimezone(tx.pp.NY).isoformat(),
                "row_count": 56, "series": SERIES, "horizons": list(range(1, 8)),
                "convention": tx.CONVENTION, "model_id": "model:test", "model_sha256": "modelhash",
                "freshness": {s: {"latest_complete_observation_date": "2026-11-20", "history_age_days": 12} for s in SERIES},
                "contents_sha256": {"records.json": records_sha, "audit.json": audit_sha}}
    tx.pp.write_new(path / "manifest.json", manifest)
    db = tx.connect(base)
    db.execute("INSERT INTO issuance VALUES (?,?,?,?,?,?,?,?)",
               ("request-test", "requesthash", "issue-test", tx.pp.iso(ISSUE), str(path),
                tx.sha256(path / "manifest.json"), records_sha, "ISSUED"))
    db.close()
    return path


def test_public_export_requires_committed_validated_issue(tmp_path):
    with pytest.raises(ValueError, match="no committed"):
        public.build_snapshot(tmp_path)
    package = committed_package(tmp_path)
    output = tmp_path / "public"
    result = public.export(output, tmp_path)
    assert result["rows"] == 56
    snapshot = validate(output / "prospective_latest.json")
    assert snapshot["issuance_id"] == "issue-test"
    assert not any("actual" in row for row in snapshot["rows"])
    assert (output / "issues" / "issue-test.json").read_bytes() == (output / "prospective_latest.json").read_bytes()
    (package / "records.json").write_text("[]")
    with pytest.raises(ValueError, match="checksum"):
        public.build_snapshot(tmp_path)


def test_nonfuture_and_missing_grid_rejected(tmp_path):
    committed_package(tmp_path)
    package = tmp_path / "issued" / "issue-test"
    records = tx.read(package / "records.json")
    records[0]["target_date"] = "2026-12-02"
    (package / "records.json").write_text(json.dumps(records))
    # Even if an attacker recomputes package hashes, the independent export contract rejects it.
    manifest = tx.read(package / "manifest.json")
    manifest["contents_sha256"]["records.json"] = tx.sha256(package / "records.json")
    (package / "manifest.json").write_text(json.dumps(manifest))
    db = sqlite3.connect(tmp_path / "issuance_ledger.sqlite3")
    db.execute("DROP TRIGGER issuance_no_update")
    db.execute("UPDATE issuance SET records_sha256=?, manifest_sha256=?", (tx.sha256(package / "records.json"), tx.sha256(package / "manifest.json")))
    db.commit(); db.close()
    with pytest.raises(ValueError, match="invalid issued public row"):
        public.build_snapshot(tmp_path)


@pytest.mark.parametrize("change", ["missing", "duplicate", "rehearsal", "interval"])
def test_export_rejects_incomplete_or_nonissued_records(tmp_path, change):
    package = committed_package(tmp_path)
    records = tx.read(package / "records.json")
    if change == "missing":
        records.pop()
    elif change == "duplicate":
        records[-1] = records[0].copy()
    elif change == "rehearsal":
        records[0]["status"] = "rehearsal_not_issued"
    else:
        records[0]["interval_status"] = "available"
    (package / "records.json").write_text(json.dumps(records))
    manifest = tx.read(package / "manifest.json")
    manifest["contents_sha256"]["records.json"] = tx.sha256(package / "records.json")
    manifest["row_count"] = len(records)
    (package / "manifest.json").write_text(json.dumps(manifest))
    db = sqlite3.connect(tmp_path / "issuance_ledger.sqlite3")
    db.execute("DROP TRIGGER issuance_no_update")
    db.execute("UPDATE issuance SET records_sha256=?, manifest_sha256=?",
               (tx.sha256(package / "records.json"), tx.sha256(package / "manifest.json")))
    db.commit(); db.close()
    with pytest.raises(ValueError):
        public.build_snapshot(tmp_path)


def test_service_grant_is_explicit_and_window_bounded(tmp_path, monkeypatch):
    at = datetime(2026, 12, 2, 14, 30, tzinfo=timezone.utc)
    request = {"body": {"series": SERIES, "horizons": list(range(1, 8))}}
    with pytest.raises(FileNotFoundError):
        tx.verify_service(request, at, base=tmp_path)
    tx.approve_service(tx.sha256(tx.SERVICE_POLICY), tx.getpass.getuser(), base=tmp_path, clock=at)
    tx.verify_service(request, at, base=tmp_path)
    with pytest.raises(ValueError, match="window"):
        tx.verify_service(request, at + timedelta(hours=1), base=tmp_path)


def test_next_full_day_grid_crosses_year_and_dst():
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    assert tx.grid(datetime(2026, 12, 31, 15, tzinfo=timezone.utc),
                   {"horizons": list(range(1, 8))}) == {
                       str(h): (datetime(2026, 12, 31, 15, tzinfo=timezone.utc).astimezone(ny).date() + timedelta(days=h)).isoformat()
                       for h in range(1, 8)}
    spring = datetime(2027, 3, 13, 14, tzinfo=timezone.utc)
    grid = tx.grid(spring, {"horizons": list(range(1, 8))})
    assert grid["1"] == "2027-03-14" and grid["7"] == "2027-03-20"


def test_annual_source_namespace_is_not_fixed_to_2026():
    import phase11b_sources as capture
    import build_2026_targets as targets
    try:
        capture.configure_year(2027)
        targets.configure_year(2027)
        assert capture.TLC_URL.format(1).endswith("yellow_tripdata_2027-01.parquet")
        assert capture.RAW.name == targets.RAW.name == "2027"
    finally:
        capture.configure_year(2026)
        targets.configure_year(2026)


def test_backup_verifies_every_committed_package_before_publish(tmp_path, monkeypatch):
    import run_daily_prospective as daily
    private = tmp_path / "private"
    committed_package(private)
    (private / "authorization").mkdir()
    (private / "service_authorization.json").write_text("{}")
    monkeypatch.setattr(daily.pp, "BASE", private)
    backup = daily.backup_issued(tmp_path / "off_host", "issue-test")
    assert daily.verify_backup(backup, "issue-test") == backup
    (backup / "issued" / "issue-test" / "records.json").write_text("[]")
    with pytest.raises(ValueError, match="checksum"):
        daily.verify_backup(backup, "issue-test")
