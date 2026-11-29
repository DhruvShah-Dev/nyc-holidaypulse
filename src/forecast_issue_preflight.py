"""Version 12 issue-time gate. All machine timestamps are explicit UTC instants."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
STATUSES = {"issue_feasible", "issue_infeasible", "provenance_unverified", "missing_required_artifact"}
TYPES = {"model", "preprocessing", "source_snapshot", "feature_snapshot", "calibration", "forecast_output"}
REQUIRED = ("artifact_id", "artifact_type", "version", "source_snapshot_ids", "sha256", "created_at_utc",
            "available_at_utc", "fitting_cutoff", "latest_training_label_date", "latest_training_label_available_at_utc",
            "feature_schema_fingerprint", "target_family", "model_policy_id", "data_availability_protocol",
            "dependencies", "provenance_mode")


class ManifestError(ValueError):
    """Malformed manifest; ordinary missing evidence is returned as a result."""


def instant(value):
    if value is None or value == "unknown":
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ManifestError("timezone_aware_timestamp_required")
    return value.astimezone(timezone.utc)


def calendar_date(value):
    if value is None or value == "unknown":
        return None
    if isinstance(value, datetime):
        raise ManifestError("date_field_must_be_calendar_date")
    return date.fromisoformat(value) if isinstance(value, str) else value


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def new_manifest(**fields):
    """Produce a complete schema; missing evidence remains explicit null."""
    result = {key: None for key in REQUIRED}
    result.update({"source_snapshot_ids": [], "dependencies": []})
    result.update(fields)
    if result["artifact_type"] not in TYPES:
        raise ManifestError("invalid_artifact_type")
    for key in ("created_at_utc", "available_at_utc", "latest_training_label_available_at_utc"):
        if result[key] is not None:
            result[key] = instant(result[key]).isoformat().replace("+00:00", "Z")
    return result


def legacy_model_manifest(path: Path, metadata: dict, *, protocol: str, series: str):
    """Dates in Phase 6 metadata are nominal simulation dates, never creation times."""
    return new_manifest(artifact_id=path.stem, artifact_type="model", version="legacy-phase6",
        sha256=sha256(path), source_snapshot_ids=[], created_at_utc=None, available_at_utc=None,
        fitting_cutoff=metadata.get("fit_date"), latest_training_label_date=metadata.get("train_cutoff_date"),
        latest_training_label_available_at_utc=None, feature_schema_fingerprint=(hashlib.sha256(json.dumps(metadata["features"], separators=(",", ":")).encode()).hexdigest() if metadata.get("features") else None),
        target_family=series, model_policy_id=metadata.get("candidate"), data_availability_protocol=protocol,
        dependencies=[], provenance_mode="historical_simulation", feature_columns=metadata.get("features"),
        latest_training_label_assumed_available_date=metadata.get("latest_label_available_on"),
        fitting_completion_precision="date_only_unknown_time")


def preflight(*, issue_timestamp, target_series, horizons, protocol, source_snapshots, model,
              preprocessing, features, calibration=None, issue_mode="prospective", target_dates=None,
              require_intervals=False, issue_convention="historical_midnight"):
    issue = instant(issue_timestamp)
    if issue is None:
        raise ManifestError("issue_timestamp_required")
    if issue_mode not in {"prospective", "historical_simulation"}:
        raise ManifestError("invalid_issue_mode")
    reasons, missing, unknown = set(), set(), set()
    issue_local = issue.astimezone(NY)
    issue_day = issue_local.date()
    if issue_convention not in {"historical_midnight", "prospective_actual_time", "prospective_next_full_day_v1"}:
        raise ManifestError("invalid_issue_convention")
    if issue_convention in {"prospective_actual_time", "prospective_next_full_day_v1"} and issue_mode != "prospective":
        reasons.add("issue_convention_mode_mismatch")
    if issue_convention == "historical_midnight" and issue_local.time().isoformat() != "00:00:00":
        reasons.add("non_midnight_issue")
    horizons = list(horizons)
    if not horizons or any(type(h) is not int or h < 1 or h > 7 for h in horizons):
        reasons.add("unsupported_horizon")
    offset = 1 if issue_convention == "prospective_next_full_day_v1" else 0
    if target_dates is not None and (len(target_dates) != len(horizons) or any(
            calendar_date(d) != issue_day + timedelta(days=h - 1 + offset) for h, d in zip(horizons, target_dates) if 1 <= h <= 7)):
        reasons.add("invalid_target_date")

    artifacts = {"model": model, "preprocessing": preprocessing, "feature_snapshot": features}
    if require_intervals:
        artifacts["calibration"] = calibration
    for name, item in artifacts.items():
        if item is None:
            missing.add(name)
    sources = {s.get("artifact_id"): s for s in (source_snapshots or []) if s}
    if not sources:
        missing.add("source_snapshot")
    for name, item in artifacts.items():
        if item is None:
            continue
        if item.get("artifact_type") != name or not item.get("artifact_id") or not item.get("version") or not item.get("sha256") or not item.get("model_policy_id"):
            unknown.add("ambiguous_provenance")
        if issue_mode == "prospective" and item.get("provenance_mode") not in {"prospective_capture", "prospective_issued"}:
            unknown.add("ambiguous_provenance")
        if item.get("target_family") not in (target_series, "all", "station", "airport"):
            reasons.add("target_series_mismatch")
        if item.get("data_availability_protocol") != protocol:
            reasons.add("protocol_mismatch")
        created, available = instant(item.get("created_at_utc")), instant(item.get("available_at_utc"))
        if created and available and available < created:
            reasons.add("artifact_timeline_invalid")
        if issue_mode == "prospective":
            if created is None or available is None:
                unknown.add("ambiguous_provenance")
            if created and created > issue:
                reasons.add(f"{name}_artifact_created_after_issue")
            if available and available > issue:
                reasons.add(f"{name}_artifact_unavailable")
        fit = instant(item.get("fit_completed_at_utc"))
        fit_day = calendar_date(item.get("fitting_cutoff"))
        if name in {"model", "preprocessing", "calibration"}:
            if fit and fit > issue:
                reasons.add("calibration_after_issue" if name == "calibration" else "model_fit_after_issue" if name == "model" else "preprocessing_fit_after_issue")
            elif fit_day and fit_day > issue_day:
                reasons.add("calibration_after_issue" if name == "calibration" else "model_fit_after_issue" if name == "model" else "preprocessing_fit_after_issue")
            elif fit is None and fit_day is None and not item.get("no_fit_required"):
                unknown.add("fit_completion_unknown")
            elif issue_mode == "prospective" and fit is None and not item.get("no_fit_required"):
                unknown.add("fit_completion_unknown")
        if name in {"model", "preprocessing"} and not item.get("no_fit_required"):
            if item.get("training_labels_eligible") is not True or not item.get("training_label_vintage_manifest_sha256"):
                unknown.add("training_label_provenance_unknown")
        label_day = calendar_date(item.get("latest_training_label_date"))
        if name in {"model", "preprocessing"} and not item.get("no_fit_required") and label_day is None:
            unknown.add("training_label_provenance_unknown")
        if label_day and fit_day and label_day > fit_day:
            reasons.add("training_label_after_fit")
        label_time = instant(item.get("latest_training_label_available_at_utc"))
        if label_time and fit and label_time > fit:
            reasons.add("training_label_unavailable")
        elif issue_mode == "historical_simulation" and fit_day and item.get("latest_training_label_assumed_available_date"):
            if calendar_date(item["latest_training_label_assumed_available_date"]) > fit_day:
                reasons.add("training_label_unavailable")
        elif name == "model" and not item.get("no_fit_required") and label_time is None and not item.get("latest_training_label_assumed_available_date"):
            unknown.add("training_label_provenance_unknown")
        if issue_mode == "prospective" and name in {"model", "preprocessing"} and not item.get("no_fit_required") and label_time is None:
            unknown.add("training_label_provenance_unknown")
        for dep in item.get("source_snapshot_ids") or []:
            if dep not in sources:
                missing.add("source_snapshot:" + dep)
        for dep in item.get("dependencies") or []:
            if dep not in {x.get("artifact_id") for x in artifacts.values() if x} and dep not in sources:
                missing.add("dependency:" + dep)
    if model and preprocessing and model.get("feature_schema_fingerprint") != preprocessing.get("feature_schema_fingerprint"):
        reasons.add("feature_schema_mismatch")
    if model and features and model.get("feature_schema_fingerprint") != features.get("feature_schema_fingerprint"):
        reasons.add("feature_schema_mismatch")
    if model and not model.get("feature_schema_fingerprint"):
        unknown.add("feature_schema_unknown")
    for item in (preprocessing, features, calibration):
        if model and item and item.get("model_policy_id") != model.get("model_policy_id"):
            reasons.add("model_policy_mismatch")
    if features:
        observed = instant(features.get("latest_feature_observation_at_utc"))
        available = instant(features.get("latest_feature_available_at_utc"))
        if observed and observed > issue:
            reasons.add("feature_observation_after_issue")
        if available and available > issue:
            reasons.add("feature_unavailable")
        if observed is None or available is None:
            unknown.add("feature_provenance_unknown")
    for sid, source in sources.items():
        if not sid or source.get("artifact_type") != "source_snapshot" or not source.get("version") or not source.get("sha256"):
            unknown.add("ambiguous_provenance")
        if issue_mode == "prospective" and source.get("provenance_mode") != "prospective_capture":
            unknown.add("ambiguous_provenance")
        capture = instant(source.get("retrieved_at_utc") or source.get("created_at_utc"))
        available = instant(source.get("available_at_utc"))
        if capture and available and available < capture:
            reasons.add("source_timeline_invalid")
        if issue_mode == "prospective":
            if capture is None or available is None:
                unknown.add("source_capture_unknown")
            if capture and capture > issue or available and available > issue:
                reasons.add("source_snapshot_unavailable")
        else:
            assumed = calendar_date(source.get("assumed_available_date"))
            if source.get("availability_evidence_kind") not in {"assumed", "verified_publication"} or assumed is None:
                unknown.add("source_availability_unverified")
            elif assumed > issue_day:
                reasons.add("source_snapshot_unavailable")
    if protocol not in {"recent_data", "publication_aware", "actual_snapshot"}:
        reasons.add("undefined_source_availability_policy")
    if issue_mode == "prospective" and issue_convention in {"prospective_actual_time", "prospective_next_full_day_v1"} and protocol != "actual_snapshot":
        reasons.add("prospective_requires_actual_snapshot_protocol")
    if calibration:
        for residual in calibration.get("residuals", []):
            r_issue = instant(residual.get("prediction_issue_at_utc"))
            r_fit = instant(residual.get("prediction_model_fit_completed_at_utc"))
            r_label = instant(residual.get("label_available_at_utc"))
            cutoff = instant(calibration.get("fit_completed_at_utc"))
            if not all((r_issue, r_fit, r_label, cutoff)):
                unknown.add("calibration_residual_provenance_unknown")
            else:
                if r_fit > r_issue or residual.get("prediction_issue_feasible") is not True:
                    reasons.add("calibration_residual_prediction_infeasible")
                if r_label > cutoff:
                    reasons.add("calibration_residual_label_unavailable")
    status = ("issue_infeasible" if reasons else "missing_required_artifact" if missing else
              "provenance_unverified" if unknown else "issue_feasible")
    return {"status": status, "issue_mode": issue_mode, "issue_at_utc": issue.isoformat().replace("+00:00", "Z"),
            "issue_at_ny": issue_local.isoformat(), "target_series": target_series,
            "horizons": horizons, "expected_target_dates": [(issue_day + timedelta(days=h - 1 + offset)).isoformat() if type(h) is int and 1 <= h <= 7 else None for h in horizons],
            "reasons": sorted(reasons | {"missing_required_artifact:" + x for x in missing} | unknown)}
