import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import issue_prospective_forecast as issuer
from forecast_issue_preflight import preflight


def row(run="r", series="mta_607", horizon=1, date="2026-11-28", value=2.0):
    return {"run_id": run, "status": issuer.LABEL, "series_id": series,
        "horizon": horizon, "target_date": date, "point_forecast": value,
        "target_unit": "estimated_subway_entries", "preflight": {"status": "issue_feasible"},
        "interval_status": "unavailable", "lower_80": None, "upper_80": None,
        "lower_90": None, "upper_90": None, "feature_schema_fingerprint": issuer.pp.SCHEMA,
        "model_policy_id": "prospective_policy_v1"}


def policy():
    return {"series": ["mta_607"], "horizons": [1],
            "calendar_last_target_date": "2027-01-07", "point_model_policy_id": "prospective_policy_v1"}


ISSUE = datetime(2026, 11, 27, 15, tzinfo=timezone.utc)


@pytest.mark.parametrize("change", [
    {"horizon": 8}, {"target_date": "2026-11-27"}, {"point_forecast": -1},
    {"point_forecast": float("nan")}, {"actual": 10}, {"lower_80": 1},
    {"interval_status": "calibrated"}, {"target_unit": "recorded_yellow_taxi_trips"},
    {"feature_schema_fingerprint": "wrong"}, {"model_policy_id": "wrong"},
    {"preflight": {"status": "issue_infeasible"}}, {"status": "issued"},
])
def test_invalid_payload(change):
    with pytest.raises(ValueError):
        issuer.validate_rows([row() | change], ISSUE, policy())


def test_duplicate_and_missing_grid():
    with pytest.raises(ValueError):
        issuer.validate_rows([row(), row()], ISSUE, policy())
    with pytest.raises(ValueError):
        issuer.validate_rows([], ISSUE, policy())


def test_next_full_day_dst_and_timezone():
    for utc, first in [("2027-03-13T15:00:00Z", "2027-03-14"),
                       ("2027-11-06T15:00:00Z", "2027-11-07")]:
        result = preflight(issue_timestamp=utc, target_series="mta_607", horizons=[1, 7],
            protocol="actual_snapshot", source_snapshots=[], model=None, preprocessing=None,
            features=None, issue_convention="prospective_next_full_day_v1",
            target_dates=[first, (datetime.fromisoformat(first).date().__add__(__import__('datetime').timedelta(days=6))).isoformat()])
        assert result["expected_target_dates"][0] == first
        assert result["status"] == "missing_required_artifact"
    with pytest.raises(ValueError):
        preflight(issue_timestamp="2026-11-27T10:00:00", target_series="mta_607",
            horizons=[1], protocol="actual_snapshot", source_snapshots=[], model=None,
            preprocessing=None, features=None)


def test_package_atomic_and_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(issuer, "verify_bytes", lambda deps: None)
    dest = tmp_path / "rehearsal"
    audit = {"convention": "prospective_next_full_day_v1"}
    issuer.package_rehearsal("r", [row()], audit, [], dest)
    manifest = json.loads((dest / "manifest.json").read_text())
    assert manifest["issued"] is False
    assert issuer.sha256(dest / "records.json") == manifest["records_sha256"]
    with pytest.raises(FileExistsError):
        issuer.package_rehearsal("r", [row()], audit, [], dest)


def test_interrupted_package_is_not_committed(tmp_path, monkeypatch):
    monkeypatch.setattr(issuer, "verify_bytes", lambda deps: (_ for _ in ()).throw(ValueError("changed")))
    dest = tmp_path / "rehearsal"
    with pytest.raises(ValueError, match="changed"):
        issuer.package_rehearsal("r", [row()], {"convention": "prospective_next_full_day_v1"}, [], dest)
    assert not dest.exists()
    assert list(tmp_path.glob(".staging-*/failure.json"))


def test_dependency_toctou(tmp_path, monkeypatch):
    monkeypatch.setattr(issuer.pp, "ROOT", tmp_path)
    path = tmp_path / "source.txt"
    path.write_text("initial")
    item = {"artifact_id": "source", "local_path": "source.txt", "sha256": issuer.sha256(path),
            "created_at_utc": "2020-01-01T00:00:00Z", "available_at_utc": "2020-01-01T00:00:00Z"}
    issuer.verify_bytes([item])
    path.write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        issuer.verify_bytes([item])


def test_pinned_manifest_update_blocks_commit(tmp_path, monkeypatch):
    monkeypatch.setattr(issuer, "verify_bytes", lambda deps: None)
    source = tmp_path / "manifest.json"
    source.write_text("first")
    old = issuer.sha256(source)
    source.write_text("updated")
    dest = tmp_path / "rehearsal"
    with pytest.raises(ValueError, match="pinned manifest changed"):
        issuer.package_rehearsal("r", [row()], {"convention": "prospective_next_full_day_v1"},
                                 [], dest, {source: old})
    assert not dest.exists()


def test_issue_mode_requires_authorization(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["issuer", "issue"])
    with pytest.raises(SystemExit):
        issuer.main()
