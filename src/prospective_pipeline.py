"""Phase 14A prospective point-forecast preparation. No issuance from this module."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from forecast_issue_preflight import instant, new_manifest, preflight, sha256

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/prospective/v1"
POLICY = ROOT / "config/prospective_policy_v1.json"
NY = ZoneInfo("America/New_York")
SERIES = ("jfk_pickup", "jfk_dropoff", "lga_pickup", "lga_dropoff", "mta_225", "mta_607", "mta_610", "mta_611")
SCHEMA = hashlib.sha256(b"prospective_calendar_weekday_v1|series_id,target_date,weekday,horizon").hexdigest()
OUTPUT_FIELDS = {"forecast_run_id", "actual_issuance_at_utc", "forecast_origin_local_date", "target_date",
    "horizon", "series_id", "source_mode", "model_id", "model_version", "model_artifact_hash",
    "preprocessing_hash", "feature_snapshot_id", "source_snapshot_dependencies", "point_forecast",
    "target_unit", "prediction_status", "interval_status", "preflight"}


def now():
    return datetime.now(timezone.utc)


def iso(value):
    return instant(value).isoformat().replace("+00:00", "Z")


def write_new(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, sort_keys=True, indent=2, allow_nan=False).encode()
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return sha256(path)


@lru_cache(maxsize=512)
def _verified_digest(path_string, modified_ns, size_bytes):
    return sha256(Path(path_string))


def artifact_bytes_valid(artifact):
    path = ROOT / artifact.get("local_path", "")
    if not path.is_file():
        return False
    info = path.stat()
    return _verified_digest(str(path), info.st_mtime_ns, info.st_size) == artifact.get("sha256")


def policy():
    result = json.loads(POLICY.read_text(encoding="utf-8"))
    if result["id"] != "prospective_policy_v1" or result["source_mode"] != "actual_snapshot":
        raise ValueError("invalid prospective policy")
    return result


def source_manifest_paths():
    paths = []
    for year in range(2026, now().astimezone(NY).year + 1):
        for family in ("tlc", "mta"):
            path = ROOT / f"data/raw/{year}/{family}_manifest.json"
            if path.is_file():
                paths.append(path)
    return paths


def source_registry():
    """Verify original captured bytes; never infer capture from HTTP Last-Modified."""
    entries = []
    for year in range(2026, now().astimezone(NY).year + 1):
      for family in ("tlc", "mta"):
        manifest_path = ROOT / f"data/raw/{year}/{family}_manifest.json"
        if not manifest_path.is_file():
            continue
        source = json.loads(manifest_path.read_text())
        for period, record in sorted(source[family].items()):
            if record.get("status") != "verified":
                continue
            objects = [record] if family == "tlc" else record["pages"]
            for obj in objects:
                path = ROOT / obj["local_path"]
                if not path.is_file() or _verified_digest(str(path), path.stat().st_mtime_ns, path.stat().st_size) != obj["sha256"]:
                    raise ValueError(f"source checksum mismatch: {path}")
                captured = instant(obj["retrieved_at_utc"])
                if captured is None:
                    raise ValueError("missing actual source capture")
                entries.append({"artifact_id": (record["source_snapshot_id"] if family == "tlc" else
                    record["source_snapshot_id"] + ":" + obj["sha256"][:12]), "artifact_type": "source_snapshot",
                    "version": "phase14a-captured-v1", "sha256": obj["sha256"], "local_path": obj["local_path"],
                    "source_url": record.get("source_url") if family == "tlc" else obj["query_url"],
                    "query_parameters": {} if family == "tlc" else {"where": record["where"], "offset": obj["offset"]},
                    "retrieved_at_utc": iso(captured), "created_at_utc": iso(captured), "available_at_utc": iso(captured),
                    "publisher_metadata": {"last_modified_http": record.get("publisher_last_modified_http"),
                                           "etag": record.get("etag")},
                    "reporting_period": period, "schema_fingerprint": record.get("schema_fingerprint") if family == "tlc" else
                        (obj.get("schema_fingerprint") or hashlib.sha256(json.dumps(sorted(json.loads(path.read_bytes())[0])).encode()).hexdigest()),
                    "observed_range": record.get("actual_observed_pickup_range") if family == "tlc" else record.get("actual_observed_timestamp_range"),
                    "row_count": record.get("row_count") if family == "tlc" else obj["rows"],
                    "quality_status": "verified_original_bytes", "coverage_status": "partition_captured_not_all_days_complete",
                    "provenance_mode": "prospective_capture", "family": family})
    historical_tlc = json.loads((ROOT / "data/validation/tlc_files.json").read_text())["records"]
    historical_mta = json.loads((ROOT / "data/validation/mta_queries.json").read_text())["queries"]
    for family, records in (("tlc", historical_tlc.values()), ("mta", historical_mta)):
        for record in records:
            if record.get("status") != "verified":
                continue
            path = ROOT / record["local_path"]
            if not path.is_file() or _verified_digest(str(path), path.stat().st_mtime_ns, path.stat().st_size) != record["sha256"]:
                raise ValueError(f"historical source checksum mismatch: {path}")
            captured = instant(record.get("downloaded_at_utc") or record.get("retrieved_at_utc"))
            if captured is None:
                raise ValueError("historical capture timestamp unknown")
            period = record["month"]
            entries.append({"artifact_id": f"historical-{family}-{period}-{record['sha256'][:12]}",
                "artifact_type": "source_snapshot", "version": "validated-historical-capture-v1",
                "sha256": record["sha256"], "local_path": record["local_path"],
                "source_url": record.get("url") or record.get("endpoint"),
                "query_parameters": record.get("params", {}), "retrieved_at_utc": iso(captured),
                "created_at_utc": iso(captured), "available_at_utc": iso(captured),
                "publisher_metadata": {"last_modified_http": record.get("last_modified_http")},
                "reporting_period": period, "schema_fingerprint": hashlib.sha256(str(pq.read_schema(path)).encode()).hexdigest() if family == "tlc" else
                    hashlib.sha256(json.dumps(sorted(json.loads(path.read_bytes())[0])).encode()).hexdigest(),
                "observed_range": None, "row_count": record.get("row_count") or record.get("rows"),
                "quality_status": "verified_original_bytes", "coverage_status": "validated_historical_target",
                "provenance_mode": "prospective_capture", "family": family})
    return entries


def targets(sources, cutoff, mode="prospective"):
    if mode != "prospective":
        raise ValueError("historical simulations use the separate Phase 13 availability pipeline")
    source_by_hash = {s["sha256"]: s for s in sources}
    historical_by_month = {(s["family"], s["reporting_period"]): s for s in sources if s["artifact_id"].startswith("historical-")}
    history = []
    taxi = pd.read_parquet(ROOT / "data/processed/tlc_airport_daily.parquet")
    for r in taxi.itertuples():
        if r.coverage_status != "complete":
            continue
        dependencies = [historical_by_month.get(("tlc", m.strip())) for m in str(r.source_partitions).split(",")]
        if any(s is None for s in dependencies):
            continue
        history.append({"series_id": r.airport.lower() + "_" + r.direction,
                        "service_date": r.service_date, "value": float(r.recorded_yellow_taxi_trips),
                        "unit": "recorded_yellow_taxi_trips", "source_ids": [s["artifact_id"] for s in dependencies],
                        "available_at_utc": max(s["retrieved_at_utc"] for s in dependencies), "eligibility": "historical_validated_target"})
    station = pd.read_parquet(ROOT / "data/processed/mta_station_daily.parquet")
    for r in station.itertuples():
        source = historical_by_month.get(("mta", str(r.source_month)))
        if source is None:
            continue
        history.append({"series_id": "mta_" + str(r.station_complex_id), "service_date": r.service_date,
                        "value": float(r.estimated_entries), "unit": "estimated_subway_entries",
                        "source_ids": [source["artifact_id"]], "available_at_utc": source["retrieved_at_utc"],
                        "eligibility": "historical_validated_target"})
    current_path = current_target_path()
    current = pd.read_parquet(current_path)
    excluded = {}
    for r in current.itertuples():
        if not r.label_eligible or r.quality_status != "pass" or r.coverage_status not in {"complete_required_files", "observed_full_hours"} or pd.isna(r.observed_demand):
            excluded["incomplete_or_quality_failed"] = excluded.get("incomplete_or_quality_failed", 0) + 1
            continue
        hashes = [h for h in set(list(r.source_checksum_set.values()) + list(r.observed_source_partitions))
                  if isinstance(h, str) and h in source_by_hash]
        if not hashes:
            excluded["source_lineage_missing"] = excluded.get("source_lineage_missing", 0) + 1
            continue
        captured = max(instant(source_by_hash[h]["retrieved_at_utc"]) for h in hashes)
        if captured > cutoff:
            excluded["source_captured_after_cutoff"] = excluded.get("source_captured_after_cutoff", 0) + 1
            continue
        history.append({"series_id": r.series_id, "service_date": r.service_date,
                        "value": float(r.observed_demand), "unit": r.target_unit,
                        "source_ids": sorted({source_by_hash[h]["artifact_id"] for h in hashes}),
                        "available_at_utc": iso(captured), "eligibility": "validated_current_capture"})
    frame = pd.DataFrame(history)
    frame["service_date"] = pd.to_datetime(frame.service_date).dt.date
    frame = frame.loc[frame.series_id.isin(SERIES) & frame.service_date.lt(cutoff.astimezone(NY).date())].copy()
    frame = frame.loc[frame.available_at_utc.map(lambda x: instant(x) <= cutoff)].copy()
    frame = frame.loc[np.isfinite(frame.value) & frame.value.ge(0)].copy()
    if frame.duplicated(["series_id", "service_date"]).any():
        raise ValueError("duplicate training target")
    return frame, excluded


def current_target_path():
    candidates = sorted((BASE / "targets").glob("*/manifest.json")) if (BASE / "targets").exists() else []
    if candidates:
        record = json.loads(candidates[-1].read_text())
        path = ROOT / record["canonical_path"]
        if record.get("status") == "validated_current_vintage" and path.is_file() and sha256(path) == record["canonical_sha256"]:
            return path
        raise ValueError("latest current target vintage failed integrity")
    return ROOT / "data/processed/v2026/canonical_daily_targets.parquet"


def fit(sources, *, cutoff=None):
    started = now()
    cutoff = instant(cutoff) if cutoff else started
    frame, excluded = targets(sources, cutoff)
    if frame.empty or set(frame.series_id) != set(SERIES):
        raise ValueError("training coverage missing")
    # B1 is the fixed selected rule; weekday medians are a predeclared train-only fallback.
    tables = {}
    for series, group in frame.groupby("series_id"):
        group = group.sort_values("service_date")
        recent = group.tail(364)
        medians = recent.groupby(recent.service_date.map(lambda d: d.weekday())).value.median()
        if len(medians) != 7:
            raise ValueError("weekday training coverage missing: " + series)
        tables[series] = {str(k): float(v) for k, v in medians.items()}
    label_rows = [{"series_id": r.series_id, "service_date": r.service_date.isoformat(),
                   "source_ids": r.source_ids, "available_at_utc": r.available_at_utc,
                   "eligibility": r.eligibility} for r in frame.itertuples()]
    completed = now()
    run_id = completed.strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8]
    directory = BASE / "models" / run_id
    training_path = directory / "training_labels.json"
    training_sha = write_new(training_path, {"mode": "prospective", "cutoff_utc": iso(cutoff),
       "manifest_written_at_utc": iso(now()),
       "rows": label_rows, "excluded_counts": excluded, "historical_target_hashes": {
       "tlc": sha256(ROOT / "data/processed/tlc_airport_daily.parquet"),
       "mta": sha256(ROOT / "data/processed/mta_station_daily.parquet"),
       "v2026": sha256(current_target_path())}})
    prep_path = directory / "preprocessing.json"
    prep_sha = write_new(prep_path, {"type": "identity_no_scaling", "feature_schema_fingerprint": SCHEMA,
       "trained_at_utc": iso(completed), "training_label_vintage_manifest_sha256": training_sha})
    prep_created = now()
    model_path = directory / "model.json"
    model_sha = write_new(model_path, {"model_type": "B1_same_weekday_latest_eligible_reference",
       "policy_sha256": sha256(POLICY), "feature_schema_fingerprint": SCHEMA,
       "random_seed": None, "hyperparameters": {"max_train_days_per_series": 364}, "tables": tables})
    model_created = now()
    ids = sorted({sid for source_ids in frame.source_ids for sid in source_ids})
    common = dict(version="1", target_family="all", model_policy_id="prospective_policy_v1",
        data_availability_protocol="actual_snapshot", provenance_mode="prospective_capture",
        source_snapshot_ids=ids, fitting_cutoff=cutoff.astimezone(NY).date().isoformat(),
        latest_training_label_date=max(frame.service_date).isoformat(),
        latest_training_label_available_at_utc=max((x for x in frame.available_at_utc if x), default=None),
        feature_schema_fingerprint=SCHEMA, fit_started_at_utc=iso(started), fit_completed_at_utc=iso(completed),
        fit_completed_at_ny=completed.astimezone(NY).isoformat(), training_labels_eligible=True,
        training_label_vintage_manifest_sha256=training_sha)
    model = new_manifest(**common, artifact_id="model:" + run_id, artifact_type="model", sha256=model_sha,
        created_at_utc=iso(model_created), available_at_utc=iso(model_created),
        local_path=str(model_path.relative_to(ROOT)).replace("\\", "/"), dependencies=["preprocessing:" + run_id],
        training_rows=len(frame), model_type="B1_same_weekday_latest_eligible_reference",
        software_versions={"python": sys.version.split()[0], "pandas": pd.__version__, "numpy": np.__version__},
        dependency_hashes={"policy": sha256(POLICY), "preprocessing": prep_sha,
                           "training_labels": training_sha, "current_targets": sha256(current_target_path())})
    prep = new_manifest(**common, artifact_id="preprocessing:" + run_id, artifact_type="preprocessing",
        created_at_utc=iso(prep_created), available_at_utc=iso(prep_created),
        sha256=prep_sha, local_path=str(prep_path.relative_to(ROOT)).replace("\\", "/"),
        dependencies=[], dependency_hashes={"training_labels": training_sha})
    manifest = {"model": model, "preprocessing": prep, "training_manifest_path": str(training_path.relative_to(ROOT)).replace("\\", "/"),
        "training_rows_by_series": frame.groupby("series_id").size().to_dict(), "excluded_counts": excluded,
        "target_date_bounds": [min(frame.service_date).isoformat(), max(frame.service_date).isoformat()],
        "source_snapshot_ids": ids, "run_status": "fitted_not_issued"}
    write_new(directory / "manifest.json", manifest)
    return manifest


def latest_fit():
    candidates = sorted((BASE / "models").glob("*/manifest.json")) if (BASE / "models").exists() else []
    for path in reversed(candidates):
        record = json.loads(path.read_text())
        try:
            for item in (record["model"], record["preprocessing"]):
                if sha256(ROOT / item["local_path"]) != item["sha256"]:
                    raise ValueError("fitted artifact checksum mismatch")
            if sha256(ROOT / record["training_manifest_path"]) != record["model"]["training_label_vintage_manifest_sha256"]:
                raise ValueError("training manifest checksum mismatch")
            model_payload = json.loads((ROOT / record["model"]["local_path"]).read_text())
            if model_payload.get("policy_sha256") != sha256(POLICY):
                raise ValueError("outdated prospective policy")
            if record["model"].get("dependency_hashes", {}).get("current_targets") != sha256(current_target_path()):
                raise ValueError("outdated target vintage")
            return record
        except (OSError, ValueError):
            continue
    return None


def feature_snapshot(issue, series, horizon, frame, fit_manifest, *, convention="prospective_actual_time"):
    if convention not in {"prospective_actual_time", "prospective_next_full_day_v1"}:
        raise ValueError("unsupported issue-time convention")
    day = issue.astimezone(NY).date() + timedelta(days=horizon - 1 + (convention == "prospective_next_full_day_v1"))
    group = frame.loc[frame.series_id.eq(series)]
    latest = max(group.service_date)
    source_ids = sorted({sid for ids in group.source_ids for sid in ids})
    available = max((instant(x) for x in group.available_at_utc if x), default=None)
    observed = datetime.combine(latest, datetime.min.time(), NY).astimezone(timezone.utc)
    payload = {"series_id": series, "forecast_origin": issue.astimezone(NY).date().isoformat(),
       "issue_at_utc": iso(issue), "target_date": day.isoformat(), "horizon": horizon,
       "weekday": day.weekday(), "latest_contributing_target_date": latest.isoformat(),
       "latest_contributing_source_availability_at_utc": iso(available) if available else None,
       "source_snapshot_ids": source_ids, "feature_schema_fingerprint": SCHEMA}
    path = BASE / "features" / (uuid.uuid4().hex + ".json")
    digest = write_new(path, payload)
    created = now()
    manifest = new_manifest(artifact_id="feature:" + path.stem, artifact_type="feature_snapshot", version="1",
        sha256=digest, local_path=str(path.relative_to(ROOT)).replace("\\", "/"),
        created_at_utc=iso(created), available_at_utc=iso(created), target_family=series,
        model_policy_id="prospective_policy_v1", data_availability_protocol="actual_snapshot",
        provenance_mode="prospective_capture", source_snapshot_ids=source_ids,
        feature_schema_fingerprint=SCHEMA, latest_feature_observation_at_utc=iso(observed),
        latest_feature_available_at_utc=iso(available) if available else None,
        dependencies=[fit_manifest["model"]["artifact_id"]])
    return payload, manifest


def predict_point(feature, frame, fit_manifest):
    """Return a temporary point prediction from source-eligible data."""
    series = feature["series_id"]
    day = datetime.fromisoformat(feature["target_date"]).date()
    issue = instant(feature["issue_at_utc"])
    eligible = frame.loc[frame.series_id.eq(series) & frame.service_date.lt(issue.astimezone(NY).date())].copy()
    eligible = eligible.loc[eligible.service_date.map(lambda d: d.weekday() == day.weekday())]
    if not eligible.empty:
        reference = eligible.sort_values("service_date").iloc[-1]
        return float(reference.value), "B1_same_weekday_latest_eligible_reference"
    model = json.loads((ROOT / fit_manifest["model"]["local_path"]).read_text())
    return float(model["tables"][series][str(day.weekday())]), "weekday_median_fallback"


def check(issue, sources, fit_manifest, feature_manifest, series, horizon, *, convention="prospective_actual_time"):
    ids = set(fit_manifest["model"]["source_snapshot_ids"] + feature_manifest["source_snapshot_ids"])
    needed = [s for s in sources if s["artifact_id"] in ids]
    for artifact in [*needed, fit_manifest["model"], fit_manifest["preprocessing"], feature_manifest]:
        if not artifact_bytes_valid(artifact):
            return {"status": "issue_infeasible", "issue_mode": "prospective", "issue_at_utc": iso(issue),
                    "target_series": series, "horizons": [horizon],
                    "reasons": ["artifact_missing_or_checksum_mismatch:" + artifact.get("artifact_id", "unknown")]}
    if len(needed) != len(ids):
        return {"status": "missing_required_artifact", "issue_mode": "prospective", "issue_at_utc": iso(issue),
                "target_series": series, "horizons": [horizon], "reasons": ["source_snapshot_manifest_missing"]}
    return preflight(issue_timestamp=issue, target_series=series, horizons=[horizon],
        protocol="actual_snapshot", source_snapshots=needed, model=fit_manifest["model"],
        preprocessing=fit_manifest["preprocessing"], features=feature_manifest,
        issue_mode="prospective", target_dates=[(issue.astimezone(NY).date() + timedelta(days=horizon - 1 + (convention == "prospective_next_full_day_v1"))).isoformat()],
        issue_convention=convention)


def package_issued(records, destination):
    """Atomic package primitive for a later authorized issuer; never called by dry run."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    stage = destination.parent / (".staging-" + uuid.uuid4().hex)
    stage.mkdir(parents=True)
    try:
        if not records or any(r.get("preflight", {}).get("status") != "issue_feasible" for r in records):
            raise ValueError("unfeasible output")
        for record in records:
            if not OUTPUT_FIELDS <= set(record):
                raise ValueError("forecast output schema incomplete")
            issue = instant(record["actual_issuance_at_utc"])
            if issue is None or record["preflight"].get("issue_at_utc") != iso(issue):
                raise ValueError("issue timestamp/preflight mismatch")
            if record["source_mode"] != "actual_snapshot" or record["interval_status"] not in {"unavailable", "calibrated"}:
                raise ValueError("invalid output source or interval status")
            if not np.isfinite(record["point_forecast"]) or record["point_forecast"] < 0:
                raise ValueError("invalid point forecast")
            if not record["source_snapshot_dependencies"]:
                raise ValueError("source dependency missing")
        data_sha = write_new(stage / "records.json", records)
        write_new(stage / "manifest.json", {"status": "issued", "records_sha256": data_sha,
            "record_count": len(records), "created_at_utc": iso(now()),
            "forecast_run_id": records[0]["forecast_run_id"],
            "records_size_bytes": (stage / "records.json").stat().st_size})
        os.replace(stage, destination)
    except Exception:
        # Failed stages remain inspectable and cannot be mistaken for issued runs.
        write_new(stage / "failure.json", {"status": "incomplete", "at_utc": iso(now())})
        raise
    return destination
