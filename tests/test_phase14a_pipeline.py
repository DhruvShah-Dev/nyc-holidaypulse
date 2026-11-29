import json
from pathlib import Path
import sys

import pytest
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from forecast_issue_preflight import preflight
from prospective_pipeline import SCHEMA, package_issued, predict_point, write_new
from phase11b_sources import capture_id


def artifact(kind, issue="2026-12-19T14:00:00Z"):
    x = {"artifact_id": kind, "artifact_type": kind, "version": "1", "sha256": "a" * 64,
         "created_at_utc": "2026-12-18T15:00:00Z", "available_at_utc": "2026-12-18T15:00:00Z",
         "provenance_mode": "prospective_capture", "target_family": "mta_607",
         "data_availability_protocol": "actual_snapshot", "model_policy_id": "prospective_policy_v1",
         "source_snapshot_ids": ["source"], "dependencies": [], "feature_schema_fingerprint": SCHEMA}
    if kind in {"model", "preprocessing"}:
        x.update(fit_completed_at_utc="2026-12-18T14:00:00Z", fitting_cutoff="2026-12-18",
                 latest_training_label_date="2026-12-17", latest_training_label_available_at_utc="2026-12-18T13:00:00Z",
                 training_labels_eligible=True, training_label_vintage_manifest_sha256="b" * 64)
    if kind == "source_snapshot":
        x["artifact_id"] = "source"
        x["retrieved_at_utc"] = "2026-12-18T12:00:00Z"
    if kind == "feature_snapshot":
        x["latest_feature_observation_at_utc"] = "2026-12-17T05:00:00Z"
        x["latest_feature_available_at_utc"] = "2026-12-18T12:00:00Z"
    return x


def flight(**changes):
    inputs = dict(issue_timestamp="2026-12-19T14:00:00Z", target_series="mta_607", horizons=[1, 7],
        protocol="actual_snapshot", source_snapshots=[artifact("source_snapshot")], model=artifact("model"),
        preprocessing=artifact("preprocessing"), features=artifact("feature_snapshot"),
        issue_mode="prospective", issue_convention="prospective_actual_time",
        target_dates=["2026-12-19", "2026-12-25"])
    inputs.update(changes)
    return preflight(**inputs)


def test_actual_time_calendar_horizons_and_timezone():
    assert flight()["status"] == "issue_feasible"
    assert flight(target_dates=["2026-12-19", "2026-12-26"])["status"] == "issue_infeasible"
    with pytest.raises(ValueError, match="timezone_aware"):
        flight(issue_timestamp="2026-12-19T09:00:00")


@pytest.mark.parametrize("kind,field,reason", [
    ("model", "fit_completed_at_utc", "model_fit_after_issue"),
    ("model", "created_at_utc", "model_artifact_created_after_issue"),
    ("preprocessing", "created_at_utc", "preprocessing_artifact_created_after_issue"),
    ("source_snapshot", "retrieved_at_utc", "source_snapshot_unavailable"),
    ("feature_snapshot", "latest_feature_available_at_utc", "feature_unavailable")])
def test_future_dependencies_rejected(kind, field, reason):
    item = artifact(kind)
    item[field] = "2026-12-20T14:00:00Z"
    key = "source_snapshots" if kind == "source_snapshot" else "features" if kind == "feature_snapshot" else kind
    assert reason in flight(**{key: [item] if kind == "source_snapshot" else item})["reasons"]


def test_schema_provenance_and_mode_rejected():
    feature = artifact("feature_snapshot")
    feature["feature_schema_fingerprint"] = "wrong"
    assert "feature_schema_mismatch" in flight(features=feature)["reasons"]
    model = artifact("model")
    model["provenance_mode"] = "historical_simulation"
    assert flight(model=model)["status"] != "issue_feasible"
    model = artifact("model")
    model.pop("training_label_vintage_manifest_sha256")
    assert "training_label_provenance_unknown" in flight(model=model)["reasons"]


def test_calibration_optional_but_future_calibration_rejected():
    assert flight(calibration=None, require_intervals=False)["status"] == "issue_feasible"
    calibration = artifact("calibration")
    calibration["fit_completed_at_utc"] = "2026-12-20T14:00:00Z"
    assert "calibration_after_issue" in flight(calibration=calibration, require_intervals=True)["reasons"]


def test_atomic_package_immutable_and_failed_stage(tmp_path):
    target = tmp_path / "issued"
    with pytest.raises(ValueError):
        package_issued([{"preflight": {"status": "issue_infeasible"}}], target)
    assert not target.exists()
    assert list(tmp_path.glob(".staging-*/failure.json"))
    record = {"forecast_run_id": "test-run", "actual_issuance_at_utc": "2026-12-19T14:00:00Z",
        "forecast_origin_local_date": "2026-12-19", "target_date": "2026-12-25", "horizon": 7,
        "series_id": "mta_607", "source_mode": "actual_snapshot", "model_id": "model:test",
        "model_version": "1", "model_artifact_hash": "a" * 64, "preprocessing_hash": "b" * 64,
        "feature_snapshot_id": "feature:test", "source_snapshot_dependencies": ["source:test"],
        "point_forecast": 10.0, "target_unit": "estimated_subway_entries",
        "prediction_status": "point_available", "interval_status": "unavailable",
        "preflight": {"status": "issue_feasible", "issue_at_utc": "2026-12-19T14:00:00Z"}}
    package_issued([record], target)
    manifest = json.loads((target / "manifest.json").read_text())
    assert manifest["status"] == "issued"
    with pytest.raises(FileExistsError):
        package_issued([record], target)


def test_write_new_is_immutable(tmp_path):
    path = tmp_path / "x.json"
    write_new(path, {"a": 1})
    with pytest.raises(FileExistsError):
        write_new(path, {"a": 2})


def test_capture_ids_version_on_bytes_or_time():
    first = capture_id("tlc", "https://official.example/data", "a" * 64, "2026-11-27T15:00:00Z")
    assert first != capture_id("tlc", "https://official.example/data", "b" * 64, "2026-11-27T15:00:00Z")
    assert first != capture_id("tlc", "https://official.example/data", "a" * 64, "2026-11-27T15:01:00Z")


def test_same_weekday_reference_uses_only_preissue_rows(tmp_path):
    data = pd.DataFrame({"series_id": ["mta_607"] * 3,
        "service_date": [pd.Timestamp("2026-12-04").date(), pd.Timestamp("2026-12-11").date(), pd.Timestamp("2026-12-25").date()],
        "value": [100.0, 110.0, 999.0]})
    feature = {"series_id": "mta_607", "target_date": "2026-12-25", "issue_at_utc": "2026-12-19T14:00:00Z"}
    fit_manifest = {"model": {"local_path": "unused"}}
    assert predict_point(feature, data, fit_manifest) == (110.0, "B1_same_weekday_latest_eligible_reference")
    assert predict_point(feature, data, fit_manifest) == (110.0, "B1_same_weekday_latest_eligible_reference")


def test_predeclared_median_fallback(monkeypatch, tmp_path):
    import prospective_pipeline as pipeline
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    model = tmp_path / "model.json"
    model.write_text(json.dumps({"tables": {"mta_607": {"4": 77.0}}}))
    frame = pd.DataFrame({"series_id": ["mta_607"], "service_date": [pd.Timestamp("2026-12-17").date()], "value": [100.0]})
    feature = {"series_id": "mta_607", "target_date": "2026-12-25", "issue_at_utc": "2026-12-19T14:00:00Z"}
    assert pipeline.predict_point(feature, frame, {"model": {"local_path": "model.json"}}) == (77.0, "weekday_median_fallback")
