"""Actual-clock rehearsal and explicitly owner-authorized prospective issuer."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import uuid
from collections import Counter
from datetime import timedelta
from pathlib import Path

import pandas as pd

from forecast_issue_preflight import instant, sha256
import prospective_pipeline as pp
import prospective_issuance as txn

LABEL = "NON-ISSUED REHEARSAL — NOT PROSPECTIVE EVIDENCE"
ISSUANCE_POLICY = pp.ROOT / "config/prospective_issuance_policy_v1.json"


def stamp():
    value = pp.now()
    return {"utc": pp.iso(value), "ny": value.astimezone(pp.NY).isoformat()}


def verify_bytes(items):
    """Uncached byte verification at the final commit boundary."""
    for item in items:
        path = pp.ROOT / item["local_path"]
        if not path.is_file() or sha256(path) != item["sha256"]:
            raise ValueError("dependency missing or changed: " + item["artifact_id"])
        if instant(item.get("created_at_utc")) > pp.now() or instant(item.get("available_at_utc")) > pp.now():
            raise ValueError("future dependency: " + item["artifact_id"])


def load_model():
    manifest = pp.latest_fit()
    if manifest is None:
        raise ValueError("no verified current fitted model")
    model, prep = manifest["model"], manifest["preprocessing"]
    verify_bytes([model, prep])
    training = pp.ROOT / manifest["training_manifest_path"]
    if sha256(training) != model["training_label_vintage_manifest_sha256"]:
        raise ValueError("training label manifest changed")
    payload = json.loads((pp.ROOT / model["local_path"]).read_text())
    if (payload["policy_sha256"] != sha256(pp.POLICY) or
        model["dependency_hashes"]["preprocessing"] != prep["sha256"] or
        model["dependency_hashes"]["training_labels"] != sha256(training) or
        model["dependency_hashes"]["current_targets"] != sha256(pp.current_target_path()) or
        model["feature_schema_fingerprint"] != pp.SCHEMA or
        prep["feature_schema_fingerprint"] != pp.SCHEMA or
        manifest["run_status"] != "fitted_not_issued" or
        model["model_policy_id"] != "prospective_policy_v1" or
        model["training_rows"] <= 0):
        raise ValueError("fitted model dependencies or schema changed")
    return manifest


def validate_rows(rows, issue, policy):
    expected = {(s, h) for s in policy["series"] for h in policy["horizons"]}
    if len(rows) != len(expected) or {(r["series_id"], r["horizon"]) for r in rows} != expected:
        raise ValueError("forecast grid incomplete or duplicated")
    keys = [(r["run_id"], r["series_id"], r["horizon"], r["target_date"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate forecast key")
    issue_day = issue.astimezone(pp.NY).date()
    for r in rows:
        h = r["horizon"]
        expected_day = issue_day + timedelta(days=h)
        if (type(h) is not int or h not in policy["horizons"] or
            r["target_date"] != expected_day.isoformat() or
            expected_day <= issue_day):
            raise ValueError("invalid target-date arithmetic or calendar range")
        if not math.isfinite(r["point_forecast"]) or r["point_forecast"] < 0:
            raise ValueError("invalid point forecast")
        if r["target_unit"] != ("estimated_subway_entries" if r["series_id"].startswith("mta_") else "recorded_yellow_taxi_trips"):
            raise ValueError("target unit mismatch")
        if (r["preflight"]["status"] != "issue_feasible" or
            r["interval_status"] != "unavailable" or
            r["lower_80"] is not None or r["upper_80"] is not None or
            r["lower_90"] is not None or r["upper_90"] is not None or
            r["feature_schema_fingerprint"] != pp.SCHEMA or
            r["model_policy_id"] != policy["point_model_policy_id"] or
            r["status"] != LABEL or any("actual" in k or "observed_outcome" in k or "future_label" in k for k in r)):
            raise ValueError("invalid forecast payload")


def package_rehearsal(run_id, rows, audit, deps, destination, pinned_files=None):
    if destination.exists():
        raise FileExistsError(destination)
    stage = destination.parent / (".staging-" + uuid.uuid4().hex)
    stage.mkdir(parents=True, exist_ok=False)
    try:
        records_sha = pp.write_new(stage / "records.json", rows)
        audit_sha = pp.write_new(stage / "audit.json", audit)
        verify_bytes(deps)
        for path, expected in (pinned_files or {}).items():
            if not Path(path).is_file() or sha256(Path(path)) != expected:
                raise ValueError("pinned manifest changed before commit: " + str(path))
        manifest = {"run_id": run_id, "status": LABEL, "issued": False,
                    "records_sha256": records_sha, "audit_sha256": audit_sha,
                    "dependency_hashes": {d["artifact_id"]: d["sha256"] for d in deps},
                    "row_count": len(rows), "convention": audit["convention"],
                    "interval_status": "unavailable", "committed_at": stamp(),
                    "software_versions": {"python": sys.version.split()[0], "pandas": pd.__version__}}
        pp.write_new(stage / "manifest.json", manifest)
        if destination.exists():
            raise FileExistsError(destination)
        os.rename(stage, destination)
        return destination
    except Exception as exc:
        pp.write_new(stage / "failure.json", {"status": "FAILED", "reason": str(exc), "at": stamp()})
        raise


def compute_forecast(*, commit_rehearsal=True):
    started_clock = time.perf_counter()
    started = stamp()
    run_id = pp.now().strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8]
    destination = pp.BASE / "rehearsals" / run_id
    audit = {"run_id": run_id, "status": LABEL, "issued": False, "mode": "rehearse",
             "events": [{"state": "PREPARING", "at": started}], "started_at": started}
    try:
        policy = json.loads(ISSUANCE_POLICY.read_text(encoding="utf-8"))
        base_policy = pp.policy()
        if (policy["id"] != "prospective_issuance_policy_v1" or
            policy["convention"] != "prospective_next_full_day_v1" or
            policy["point_model_policy_id"] != base_policy["id"] or
            policy["series"] != list(pp.SERIES) or policy["horizons"] != list(range(1, 8))):
            raise ValueError("issuance policy/grid unsupported")
        audit["convention"] = policy["convention"]
        t = time.perf_counter()
        sources = pp.source_registry()
        pinned = {path: sha256(path) for path in [pp.POLICY, ISSUANCE_POLICY, *pp.source_manifest_paths(),
            pp.ROOT / "data/validation/tlc_files.json", pp.ROOT / "data/validation/mta_queries.json"]}
        audit["source_snapshot_captured_at"] = max(s["retrieved_at_utc"] for s in sources)
        audit["source_registry_verified_at"] = stamp()
        audit["source_snapshot_ids"] = [s["artifact_id"] for s in sources]
        audit["source_verification_seconds"] = round(time.perf_counter() - t, 3)
        fit = load_model()
        fitted_manifest_path = pp.BASE / "models" / fit["model"]["artifact_id"].removeprefix("model:") / "manifest.json"
        pinned[fitted_manifest_path] = sha256(fitted_manifest_path)
        target_path = pp.current_target_path()
        pinned[target_path] = sha256(target_path)
        audit["model_loaded_at"] = stamp()
        audit["model_fit_completed_at_utc"] = fit["model"]["fit_completed_at_utc"]
        issue = pp.now()
        frame, excluded = pp.targets(sources, issue)
        latest_tlc = max((s["reporting_period"] for s in sources if s["family"] == "tlc"), default=None)
        latest_mta = max((s["observed_range"][1] for s in sources if s["family"] == "mta" and s["observed_range"]), default=None)
        taxi_latest = frame.loc[~frame.series_id.str.startswith("mta_")].service_date.max()
        canonical = pd.read_parquet(pp.current_target_path(), columns=["source_family", "service_date"])
        transformed_mta_latest = canonical.loc[canonical.source_family.eq("MTA_SUBWAY")].service_date.max()
        if (latest_tlc is None or latest_mta is None or taxi_latest.strftime("%Y-%m") < latest_tlc or
            str(transformed_mta_latest) < latest_mta[:10]):
            raise ValueError("captured source coverage has not been transformed into quality-gated targets")
        audit["source_coverage"] = {"latest_tlc_month": latest_tlc,
            "latest_mta_observed_at": latest_mta, "latest_transformed_mta_date": str(transformed_mta_latest)}
        audit["training_rows"] = len(frame)
        audit["excluded_counts"] = excluded
        audit["model_id"] = fit["model"]["artifact_id"]
        audit["model_sha256"] = fit["model"]["sha256"]
        audit["preprocessing_sha256"] = fit["preprocessing"]["sha256"]
        audit["training_manifest_sha256"] = fit["model"]["training_label_vintage_manifest_sha256"]
        audit["feature_snapshot_created_at"] = None
        rows, features, references = [], [], {}
        for series in policy["series"]:
            group = frame.loc[frame.series_id.eq(series)]
            if group.empty:
                raise ValueError("series has no eligible observation: " + series)
            latest = max(group.service_date)
            family = "station" if series.startswith("mta_") else "airport"
            age = (issue.astimezone(pp.NY).date() - latest).days
            if age > base_policy["required_freshness_days"][family]:
                raise ValueError("hard label freshness gate exceeded: " + series)
            references[series] = {"latest_eligible_observation_date": latest.isoformat(),
                "feature_history_age_days": age,
                "freshness_hard_gate_days": base_policy["required_freshness_days"][family],
                "quality_status": "pass", "source_coverage_status": "eligible_complete",
                "latest_available_source_snapshot_id": group.iloc[-1].source_ids,
                "latest_source_capture_at_utc": group.available_at_utc.max(),
                "same_weekday_reference_exists": {}}
            for horizon in policy["horizons"]:
                feature, manifest = pp.feature_snapshot(issue, series, horizon, frame, fit, convention=policy["convention"])
                features.append(manifest)
                if audit["feature_snapshot_created_at"] is None:
                    audit["feature_snapshot_created_at"] = stamp()
                result = pp.check(pp.now(), sources, fit, manifest, series, horizon, convention=policy["convention"])
                if result["status"] != "issue_feasible":
                    raise ValueError(f"preflight {series}/{horizon}: {result['status']} {result['reasons']}")
                target_date = feature["target_date"]
                reference = group.loc[group.service_date.map(lambda d: d.weekday() == pd.Timestamp(target_date).weekday())]
                references[series]["same_weekday_reference_exists"][str(horizon)] = not reference.empty
                value, method = pp.predict_point(feature, frame, fit)
                contributing = reference.sort_values("service_date").iloc[-1] if not reference.empty else None
                rows.append({"run_id": run_id, "status": LABEL, "series_id": series, "horizon": horizon,
                    "target_date": target_date, "point_forecast": value,
                    "target_unit": "estimated_subway_entries" if family == "station" else "recorded_yellow_taxi_trips",
                    "model_policy_id": base_policy["id"], "model_id": fit["model"]["artifact_id"],
                    "model_artifact_hash": fit["model"]["sha256"],
                    "feature_schema_fingerprint": pp.SCHEMA,
                    "feature_snapshot_id": manifest["artifact_id"], "feature_sha256": manifest["sha256"],
                    "source_snapshot_dependencies": feature["source_snapshot_ids"],
                    "reference_service_date": contributing.service_date.isoformat() if contributing is not None else None,
                    "reference_source_ids": contributing.source_ids if contributing is not None else [],
                    "method": method, "preflight": result,
                    "interval_status": "unavailable", "interval_reason": "no independent eligible calibration policy",
                    "lower_80": None, "upper_80": None, "lower_90": None, "upper_90": None})
        audit["preflight_completed_at"] = stamp()
        audit["preflight_counts"] = dict(Counter(r["preflight"]["status"] for r in rows))
        audit["events"].append({"state": "PREFLIGHT_PASSED", "at": stamp()})
        audit["point_predictions_generated_at"] = stamp()
        validate_rows(rows, issue, policy)
        audit["package_validated_at"] = stamp()
        audit["events"].append({"state": "PREDICTIONS_VALIDATED", "at": stamp()})
        audit["references"] = references
        audit["method_counts"] = dict(Counter(r["method"] for r in rows))
        audit["row_count"] = len(rows)
        audit["interval_status"] = "unavailable"
        audit["completed_at"] = stamp()
        audit["runtime_seconds"] = round(time.perf_counter() - started_clock, 3)
        deps = [*sources, fit["model"], fit["preprocessing"], *features]
        if not commit_rehearsal:
            return {"run_id": run_id, "rows": rows, "audit": audit, "dependencies": deps,
                    "pinned": pinned, "model": fit, "sources": sources, "policy": policy,
                    "origin_utc": pp.iso(issue)}
        package_rehearsal(run_id, rows, audit, deps, destination, pinned)
        manifest = json.loads((destination / "manifest.json").read_text())
        audit["package_size_bytes"] = sum(p.stat().st_size for p in destination.iterdir())
        return {"status": LABEL, "path": str(destination), "run_id": run_id,
                "row_count": len(rows), "preflight_counts": audit["preflight_counts"],
                "runtime_seconds": round(time.perf_counter() - started_clock, 3),
                "package_size_bytes": audit["package_size_bytes"], "manifest_sha256": sha256(destination / "manifest.json")}
    except Exception as exc:
        audit["events"].append({"state": "FAILED", "at": stamp(), "reason": str(exc)})
        audit["completed_at"] = stamp()
        audit["runtime_seconds"] = round(time.perf_counter() - started_clock, 3)
        failure_path = pp.BASE / "rehearsal_failures" / (run_id + ".json")
        pp.write_new(failure_path, audit)
        raise


def rehearse():
    return compute_forecast(commit_rehearsal=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["rehearse", "prepare-authorization", "approve-authorization", "approve-service", "issue", "issue-service", "recover", "verify"])
    parser.add_argument("request_id", nargs="?")
    parser.add_argument("request_sha256", nargs="?")
    parser.add_argument("--package")
    args = parser.parse_args()
    if args.mode == "rehearse":
        result = rehearse()
    elif args.mode == "prepare-authorization":
        result = txn.prepare(sys.modules[__name__])
    elif args.mode == "approve-authorization":
        if not args.request_id or not args.request_sha256:
            parser.error("approve-authorization requires request ID and exact request SHA-256")
        result = txn.approve(args.request_id, args.request_sha256)
    elif args.mode == "approve-service":
        if not args.request_id or not args.request_sha256:
            parser.error("approve-service requires exact service-policy SHA-256 and service account")
        result = txn.approve_service(args.request_id, args.request_sha256)
    elif args.mode == "issue":
        if not args.request_id:
            parser.error("issue requires an approved request ID")
        result = txn.issue(sys.modules[__name__], args.request_id)
    elif args.mode == "issue-service":
        if not args.request_id:
            parser.error("issue-service requires a prepared request ID")
        result = txn.issue(sys.modules[__name__], args.request_id, service=True)
    elif args.mode == "recover":
        result = txn.recover()
    else:
        if not args.package:
            parser.error("verify requires --package")
        result = txn.verify_package(Path(args.package))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
