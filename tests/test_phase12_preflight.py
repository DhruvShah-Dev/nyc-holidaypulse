from __future__ import annotations

import json
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from forecast_issue_preflight import ManifestError, instant, preflight, sha256

ISSUE = "2026-11-28T05:00:00Z"  # midnight New York


def valid():
    common = {"version": "12.1", "sha256": "a" * 64, "created_at_utc": "2026-11-27T21:00:00Z",
              "available_at_utc": "2026-11-27T21:00:00Z", "target_family": "mta_225",
              "data_availability_protocol": "publication_aware", "feature_schema_fingerprint": "schema-1",
              "source_snapshot_ids": ["source-1"], "dependencies": [], "model_policy_id": "policy-1",
              "training_labels_eligible": True, "training_label_vintage_manifest_sha256": "b" * 64,
              "provenance_mode": "prospective_capture"}
    source = {**common, "artifact_id": "source-1", "artifact_type": "source_snapshot",
              "retrieved_at_utc": "2026-11-27T20:00:00Z", "assumed_available_date": "2026-11-27",
              "availability_evidence_kind": "assumed"}
    model = {**common, "artifact_id": "model-1", "artifact_type": "model", "fit_completed_at_utc": "2026-11-27T19:00:00Z",
             "fitting_cutoff": "2026-11-27", "latest_training_label_date": "2026-11-19",
             "latest_training_label_available_at_utc": "2026-11-27T18:00:00Z"}
    prep = {**common, "artifact_id": "prep-1", "artifact_type": "preprocessing", "fit_completed_at_utc": "2026-11-27T19:00:00Z",
            "fitting_cutoff": "2026-11-27", "latest_training_label_date": "2026-11-19",
            "latest_training_label_available_at_utc": "2026-11-27T18:00:00Z"}
    feature = {**common, "artifact_id": "feature-1", "artifact_type": "feature_snapshot",
               "latest_feature_observation_at_utc": "2026-11-19T23:00:00Z",
               "latest_feature_available_at_utc": "2026-11-27T20:00:00Z"}
    return dict(issue_timestamp=ISSUE, target_series="mta_225", horizons=list(range(1, 8)),
                target_dates=["2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"],
                protocol="publication_aware", source_snapshots=[source], model=model,
                preprocessing=prep, features=feature, issue_mode="prospective")


def test_valid_horizons_and_dst():
    a = valid()
    a["target_dates"] = ["2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]
    assert preflight(**a)["status"] == "issue_feasible"
    a["issue_timestamp"] = "2026-03-08T05:00:00Z"
    a["target_dates"] = ["2026-03-08", "2026-03-09", "2026-03-10", "2026-03-11", "2026-03-12", "2026-03-13", "2026-03-14"]
    assert preflight(**a)["issue_at_ny"].startswith("2026-03-08T00:00:00-05:00")
    a["issue_timestamp"] = "2026-11-01T04:00:00Z"
    a["target_dates"] = ["2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-07"]
    assert preflight(**a)["issue_at_ny"].startswith("2026-11-01T00:00:00-04:00")


@pytest.mark.parametrize("field,value,reason", [
    ("model.fit_completed_at_utc", "2026-11-28T06:00:00Z", "model_fit_after_issue"),
    ("model.created_at_utc", "2026-11-28T06:00:00Z", "model_artifact_created_after_issue"),
    ("source_snapshots.0.retrieved_at_utc", "2026-11-28T06:00:00Z", "source_snapshot_unavailable"),
    ("model.latest_training_label_available_at_utc", "2026-11-27T20:00:00Z", "training_label_unavailable"),
    ("features.latest_feature_observation_at_utc", "2026-11-28T06:00:00Z", "feature_observation_after_issue"),
    ("preprocessing.available_at_utc", "2026-11-28T06:00:00Z", "preprocessing_artifact_unavailable"),
    ("preprocessing.feature_schema_fingerprint", "wrong", "feature_schema_mismatch"),
    ("features.model_policy_id", "wrong", "model_policy_mismatch"),
    ("model.available_at_utc", "2026-11-27T20:00:00Z", "artifact_timeline_invalid"),
    ("model.source_snapshot_ids", ["missing-version"], "missing_required_artifact:source_snapshot:missing-version"),
])
def test_adversarial(field, value, reason):
    a = valid()
    obj = a
    for part in field.split(".")[:-1]:
        obj = obj[int(part)] if part.isdigit() else obj[part]
    obj[field.split(".")[-1]] = value
    assert reason in preflight(**a)["reasons"]


def test_missing_and_historical_vs_prospective():
    a = valid()
    a["preprocessing"] = None
    assert preflight(**a)["status"] == "missing_required_artifact"
    a = valid()
    a["model"]["created_at_utc"] = None
    a["model"]["available_at_utc"] = None
    assert preflight(**a)["status"] == "provenance_unverified"
    a["issue_mode"] = "historical_simulation"
    assert preflight(**a)["status"] == "issue_feasible"
    a["source_snapshots"][0]["assumed_available_date"] = "2026-11-29"
    assert "source_snapshot_unavailable" in preflight(**a)["reasons"]
    a = valid()
    a["model"]["provenance_mode"] = "historical_simulation"
    assert preflight(**a)["status"] == "provenance_unverified"


def test_calibration_and_invalid_dates():
    a = valid()
    a["target_dates"] = ["2026-11-28"] * 7
    assert "invalid_target_date" in preflight(**a)["reasons"]
    a["horizons"] = [8]
    assert "unsupported_horizon" in preflight(**a)["reasons"]
    a = valid()
    c = {**a["model"], "artifact_id": "cal-1", "artifact_type": "calibration",
         "residuals": [{"prediction_issue_at_utc": "2026-11-20T05:00:00Z",
                        "prediction_model_fit_completed_at_utc": "2026-11-21T05:00:00Z",
                        "label_available_at_utc": "2026-11-27T18:00:00Z", "prediction_issue_feasible": False}]}
    a.update(calibration=c, require_intervals=True)
    assert "calibration_residual_prediction_infeasible" in preflight(**a)["reasons"]
    c["fit_completed_at_utc"] = "2026-11-28T06:00:00Z"
    assert "calibration_after_issue" in preflight(**a)["reasons"]
    c["residuals"][0]["prediction_model_fit_completed_at_utc"] = "2026-11-19T05:00:00Z"
    c["residuals"][0]["prediction_issue_feasible"] = True
    c["fit_completed_at_utc"] = "2026-11-27T17:00:00Z"
    assert "calibration_residual_label_unavailable" in preflight(**a)["reasons"]


def test_timezone_required():
    with pytest.raises(ManifestError):
        instant("2026-11-28T00:00:00")
    a = valid()
    a["issue_timestamp"] = "2026-11-28T05:01:00Z"
    assert "non_midnight_issue" in preflight(**a)["reasons"]


def test_missing_training_label_proof_fails_closed():
    a = valid()
    a["model"].pop("training_label_vintage_manifest_sha256")
    assert preflight(**a)["status"] == "provenance_unverified"


def test_frozen_and_source_evidence():
    evidence = json.loads((ROOT / "data/validation/phase12/evidence_summary_v1.json").read_text())
    for path, digest in evidence["frozen_hashes"].items():
        assert sha256(ROOT / path) == digest
    all_hashes = json.loads((ROOT / "data/validation/phase12/all_frozen_artifact_hashes_v1.json").read_text())
    assert all(sha256(ROOT / path) == digest for path, digest in all_hashes.items())
    summary = json.loads((ROOT / "data/validation/phase12/2025_boundary_summary_v1.json").read_text())
    rows = pd.read_parquet(ROOT / "data/validation/phase12/2025_champion_issue_audit_v1.parquet")
    assert int(rows.proven_timing_violation.sum()) == summary["proven_timing_violation_rows"]
    assert rows.loc[rows.proven_timing_violation, "model_fit_date"].gt(rows.loc[rows.proven_timing_violation, "forecast_origin"]).all()
    assert evidence["source_checksum_failures"] == 0
    for source in json.loads((ROOT / "data/validation/phase12/2026_source_snapshots_v1.json").read_text()):
        assert sha256(ROOT / source["path"]) == source["recorded_sha256"]
    targets = pd.read_parquet(ROOT / "data/processed/v2026/canonical_daily_targets.parquet")
    assert int((~targets.label_eligible).sum()) == evidence["2026_target_ineligible"]


def test_actual_2026_capture_cannot_support_same_day_midnight():
    manifest = json.loads((ROOT / "data/raw/2026/tlc_manifest.json").read_text())["tlc"]["2026-08"]
    a = valid()
    source = a["source_snapshots"][0]
    source["artifact_id"] = manifest["source_snapshot_id"]
    source["sha256"] = manifest["sha256"]
    source["retrieved_at_utc"] = manifest["retrieved_at_utc"]
    source["created_at_utc"] = manifest["retrieved_at_utc"]
    source["available_at_utc"] = manifest["retrieved_at_utc"]
    for item in (a["model"], a["preprocessing"], a["features"]):
        item["source_snapshot_ids"] = [manifest["source_snapshot_id"]]
    a["issue_timestamp"] = "2026-11-27T05:00:00Z"
    a["target_dates"] = ["2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]
    assert "source_snapshot_unavailable" in preflight(**a)["reasons"]
