"""Read-only Phase 12 evidence collection; writes only data/validation/phase12."""
from __future__ import annotations

import json
import hashlib
import calendar
from datetime import date, timedelta
from pathlib import Path

import joblib
import pandas as pd
import pyarrow.parquet as pq

from forecast_issue_preflight import new_manifest, sha256

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/validation/phase12"
FROZEN = [
    "data/forecasts/advanced/selected_comparison_predictions.parquet",
    "data/forecasts/advanced/champion_model_policy.json",
    "data/forecasts/reliability_availability_v2/calibration_policy_v2.json",
    "data/forecasts/reliability_availability_v2/forecast_intervals_v2.parquet",
    "data/processed/v2026/canonical_daily_targets.parquet",
]
FROZEN_TREES = ["data/forecasts", "data/reporting", "data/features", "models", "dashboards/app/public/data"]


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    hashes = {p: sha256(ROOT / p) for p in FROZEN}
    (OUT / "frozen_hashes.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
    all_paths = sorted(path for tree in FROZEN_TREES for path in (ROOT / tree).rglob("*") if path.is_file())
    all_hashes = {path.relative_to(ROOT).as_posix(): sha256(path) for path in all_paths}
    (OUT / "all_frozen_artifact_hashes_v1.json").write_text(json.dumps(all_hashes, indent=2) + "\n", encoding="utf-8")
    d = pd.read_parquet(ROOT / FROZEN[0])
    d = d.loc[d.target_split.eq("test") & d.comparison_type.eq("selected_champion")].copy()
    if d.empty:
        d = pd.read_parquet(ROOT / FROZEN[0])
        d = d.loc[d.target_split.eq("test") & d.model.eq(d.selected_model)].copy()
    d["model_fit_after_issue"] = d.model_fit_date.notna() & d.model_fit_date.gt(d.forecast_origin)
    d["training_cutoff_after_issue"] = d.train_cutoff_date.notna() & d.train_cutoff_date.gt(d.forecast_origin)
    d["reference_after_issue"] = d.reference_available_on.notna() & d.reference_available_on.gt(d.forecast_origin)
    d["proven_timing_violation"] = d[["model_fit_after_issue", "training_cutoff_after_issue", "reference_after_issue"]].any(axis=1)
    d["historical_status"] = d.proven_timing_violation.map({True: "issue_infeasible", False: "provenance_unverified"})
    d["reason_codes"] = d.apply(lambda r: ",".join(k for k in ("model_fit_after_issue", "training_cutoff_after_issue", "reference_after_issue") if r[k]), axis=1)
    cols = ["protocol", "series_id", "forecast_origin", "target_date", "horizon", "selected_model", "model_fit_date",
            "train_cutoff_date", "reference_available_on", "prediction", "actual", "proven_timing_violation", "historical_status", "reason_codes"]
    d[cols].to_parquet(OUT / "2025_champion_issue_audit_v1.parquet", index=False)
    groups = []
    for key, g in d.groupby(["protocol", "source_category"], dropna=False):
        ok = g.loc[~g.proven_timing_violation]
        def metric(x):
            return float((x.actual - x.prediction).abs().sum() / x.actual.sum()) if x.actual.sum() else None
        groups.append({"protocol": key[0], "source_category": key[1], "rows": len(g), "proven_timing_violations": int(g.proven_timing_violation.sum()),
                       "wape_all": metric(g), "wape_without_proven_violations": metric(ok)})
    bad = d.loc[d.proven_timing_violation]
    summary = {"selected_rows": len(d), "proven_timing_violation_rows": len(bad),
               "horizon7_station_violations": int((bad.horizon.eq(7) & bad.source_category.eq("subway_station")).sum()),
               "model_fit_after_issue_rows": int(d.model_fit_after_issue.sum()),
               "training_cutoff_after_issue_rows": int(d.training_cutoff_after_issue.sum()),
               "reference_after_issue_rows": int(d.reference_after_issue.sum()),
               "affected_origins": sorted(bad.forecast_origin.dt.strftime("%Y-%m-%d").unique().tolist()),
               "affected_series": sorted(bad.series_id.unique().tolist()),
               "affected_protocols": sorted(bad.protocol.unique().tolist()), "metrics": groups,
               "limitation": "Rows without a proven violation still lack complete historic source and artifact creation provenance."}
    (OUT / "2025_boundary_summary_v1.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    tlc = json.loads((ROOT / "data/raw/2026/tlc_manifest.json").read_text(encoding="utf-8"))["tlc"]
    mta = json.loads((ROOT / "data/raw/2026/mta_manifest.json").read_text(encoding="utf-8"))["mta"]
    source_rows = []
    for family, items in (("TLC", tlc), ("MTA", mta)):
        for month, item in items.items():
            parts = [item] if family == "TLC" else item["pages"]
            for part in parts:
                source_rows.append({"family": family, "reporting_month": month, "snapshot_id": item["source_snapshot_id"],
                    "path": part["local_path"], "recorded_sha256": part["sha256"],
                    "computed_sha256": sha256(ROOT / part["local_path"]), "retrieved_at_utc": part.get("retrieved_at_utc"),
                    "observation_range": item.get("actual_observed_pickup_range") or item.get("actual_observed_timestamp_range")})
    source = pd.DataFrame(source_rows)
    source["checksum_valid"] = source.recorded_sha256.eq(source.computed_sha256)
    source.to_json(OUT / "2026_source_snapshots_v1.json", orient="records", indent=2)
    artifact_inventory = []
    for path in sorted((ROOT / "models/advanced").glob("*.joblib")):
        protocol = "publication_aware" if path.name.startswith("publication_aware") else "recent_data"
        meta = joblib.load(path)["metadata"]
        fingerprint = hashlib.sha256(json.dumps(meta["features"], separators=(",", ":")).encode()).hexdigest()
        artifact_inventory.append(new_manifest(artifact_id=path.stem, artifact_type="model", version="legacy-phase6",
            source_snapshot_ids=[], sha256=sha256(path), created_at_utc=None, available_at_utc=None,
            fitting_cutoff=meta["fit_date"], latest_training_label_date=meta["train_cutoff_date"],
            latest_training_label_available_at_utc=None, feature_schema_fingerprint=fingerprint,
            target_family=meta.get("family", meta.get("series")), model_policy_id=meta["candidate"], data_availability_protocol=protocol,
            dependencies=[], provenance_mode="historical_simulation", fitting_completion_precision="date_only_unknown_time",
            latest_training_label_assumed_available_date=meta["latest_label_available_on"], feature_columns=meta["features"],
            path=str(path.relative_to(ROOT)).replace("\\", "/")))
        artifact_inventory.append(new_manifest(artifact_id=path.stem + ":embedded-preprocessing", artifact_type="preprocessing",
            version="legacy-phase6", source_snapshot_ids=[], sha256=sha256(path), created_at_utc=None, available_at_utc=None,
            fitting_cutoff=meta["fit_date"], latest_training_label_date=meta["train_cutoff_date"],
            latest_training_label_available_at_utc=None, feature_schema_fingerprint=fingerprint,
            target_family=meta.get("family", meta.get("series")), model_policy_id=meta["candidate"],
            data_availability_protocol=protocol, dependencies=[], provenance_mode="historical_simulation",
            latest_training_label_assumed_available_date=meta["latest_label_available_on"],
            embedded_in_artifact_id=path.stem, embedded_components="normalization medians; estimator-specific fitted preprocessing",
            path=str(path.relative_to(ROOT)).replace("\\", "/")))
    for protocol, name in (("recent_data", "features_recent_data.parquet"), ("publication_aware", "features_publication_aware.parquet")):
        path = ROOT / "data/features" / name
        artifact_inventory.append(new_manifest(artifact_id=path.stem, artifact_type="feature_snapshot", version="legacy-phase4",
            source_snapshot_ids=[], sha256=sha256(path), created_at_utc=None, available_at_utc=None,
            fitting_cutoff=None, latest_training_label_date=None, latest_training_label_available_at_utc=None,
            feature_schema_fingerprint=None, target_family="all", model_policy_id="phase4-feature-policy",
            data_availability_protocol=protocol, dependencies=[], provenance_mode="historical_simulation",
            path=str(path.relative_to(ROOT)).replace("\\", "/")))
    for kind, relative, version in (("calibration", "data/forecasts/reliability_availability_v2/calibration_policy_v2.json", "availability_v2"),
                                     ("forecast_output", FROZEN[0], "legacy-phase6"),
                                     ("forecast_output", "data/forecasts/reliability_availability_v2/forecast_intervals_v2.parquet", "availability_v2")):
        path = ROOT / relative
        artifact_inventory.append(new_manifest(artifact_id=path.stem, artifact_type=kind, version=version,
            source_snapshot_ids=[], sha256=sha256(path), created_at_utc=None, available_at_utc=None,
            fitting_cutoff=None, latest_training_label_date=None, latest_training_label_available_at_utc=None,
            feature_schema_fingerprint=None, target_family="all", model_policy_id="phase6-champion",
            data_availability_protocol="mixed", dependencies=[], provenance_mode="historical_simulation",
            path=relative))
    for row in source_rows:
        artifact_inventory.append(new_manifest(artifact_id=row["snapshot_id"] + ":" + Path(row["path"]).stem,
            artifact_type="source_snapshot", version="v2026.1", source_snapshot_ids=[],
            sha256=row["recorded_sha256"], created_at_utc=row["retrieved_at_utc"], available_at_utc=row["retrieved_at_utc"],
            fitting_cutoff=None, latest_training_label_date=None, latest_training_label_available_at_utc=None,
            feature_schema_fingerprint=None, target_family="all", model_policy_id=None,
            data_availability_protocol="captured_snapshot", dependencies=[], provenance_mode="prospective_capture",
            retrieved_at_utc=row["retrieved_at_utc"], reporting_month=row["reporting_month"], path=row["path"]))
    (OUT / "artifact_inventory_v1.json").write_text(json.dumps({"schema_version": "12.1", "artifacts": artifact_inventory}, indent=2) + "\n", encoding="utf-8")
    target = pd.read_parquet(ROOT / FROZEN[-1])
    quality = target.groupby(["source_family", "coverage_status", "label_eligible"], dropna=False).size().reset_index(name="rows")
    quality.to_json(OUT / "2026_target_eligibility_v1.json", orient="records", indent=2)
    as_of = date(2026, 11, 27)
    def tlc_assumed(month):
        year, number = map(int, month.split("-"))
        return date(year, number, calendar.monthrange(year, number)[1]) + timedelta(days=150)
    eligible = target.loc[target.label_eligible]
    taxi = eligible.loc[eligible.source_family.eq("TLC_YELLOW")]
    station = eligible.loc[eligible.source_family.eq("MTA_SUBWAY")]
    simulated = {"as_of_issue_date_ny": as_of.isoformat(), "protocol_a": {
        "TLC_YELLOW": sum(day + timedelta(days=1) <= as_of for day in taxi.service_date),
        "MTA_SUBWAY": sum(day + timedelta(days=1) <= as_of for day in station.service_date)},
        "protocol_b": {"TLC_YELLOW": sum(all(tlc_assumed(month) <= as_of for month in months) for months in taxi.required_source_partitions),
                       "MTA_SUBWAY": sum(day + timedelta(days=28) <= as_of for day in station.service_date)},
        "scope": "label availability under scenario assumptions; not actual historical capture or forecast feasibility"}
    (OUT / "2026_simulated_label_availability_v1.json").write_text(json.dumps(simulated, indent=2) + "\n", encoding="utf-8")
    request = []
    for month in ("2026-06", "2026-07", "2026-08", "2026-09"):
        item = tlc[month]
        table = pq.read_table(ROOT / item["local_path"], columns=["request_source", "PULocationID", "DOLocationID"])
        frame = table.to_pandas()
        airport = frame.PULocationID.isin([132, 138]) | frame.DOLocationID.isin([132, 138])
        for subset, f in (("all", frame), ("airport_endpoint", frame.loc[airport])):
            request.append({"month": month, "subset": subset, "rows": len(f), "null_rows": int(f.request_source.isna().sum()),
                            "values": {str(k): int(v) for k, v in f.request_source.value_counts(dropna=False).items()}})
    (OUT / "request_source_profile_v1.json").write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
    evidence = {"boundary": summary, "source_objects": len(source), "source_checksum_failures": int((~source.checksum_valid).sum()),
                "august_tlc_sha256": tlc["2026-08"]["sha256"], "august_tlc_checksum_valid": bool(source.loc[(source.family.eq("TLC")) & source.reporting_month.eq("2026-08"), "checksum_valid"].all()),
                "2026_target_eligible": int(target.label_eligible.sum()), "2026_target_ineligible": int((~target.label_eligible).sum()),
                "frozen_hashes": hashes}
    (OUT / "evidence_summary_v1.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return evidence


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
