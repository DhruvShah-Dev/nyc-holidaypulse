"""Integration dry run. It never writes an issued forecast or prediction value."""
import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pandas as pd

from prospective_pipeline import (BASE, NY, SERIES, check, current_target_path, feature_snapshot, fit, iso, predict_point,
                                  latest_fit, now, policy, source_registry, targets, write_new)


def next_issue(moment):
    local = moment.astimezone(NY)
    proposed = datetime.combine(local.date(), datetime.min.time(), NY).replace(hour=9)
    if proposed <= local:
        proposed += timedelta(days=1)
    return proposed.astimezone(timezone.utc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refit", action="store_true", help="fit a new immutable candidate even if a fit exists")
    args = parser.parse_args()
    timings = {}
    t = time.perf_counter()
    p = policy()
    sources = source_registry()
    timings["source_integrity_seconds"] = round(time.perf_counter() - t, 3)
    issue = next_issue(now())
    t = time.perf_counter()
    frame, excluded = targets(sources, issue)
    timings["training_assembly_seconds"] = round(time.perf_counter() - t, 3)
    current = latest_fit()
    source_ids = sorted({sid for ids in frame.source_ids for sid in ids if not sid.startswith("historical_")})
    need_fit = args.refit or current is None or current["source_snapshot_ids"] != source_ids
    t = time.perf_counter()
    if need_fit:
        current = fit(sources)
    timings["model_fit_seconds"] = round(time.perf_counter() - t, 3)
    results = []
    t = time.perf_counter()
    for series in SERIES:
        for horizon in range(1, 8):
            feature, manifest = feature_snapshot(issue, series, horizon, frame, current)
            results.append({"series_id": series, "horizon": horizon, "target_date": feature["target_date"],
                            "feature_snapshot_id": manifest["artifact_id"], "feature_sha256": manifest["sha256"],
                            "feature_manifest": manifest})
    timings["feature_generation_seconds"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    for row in results:
        row["preflight"] = check(issue, sources, current, row.pop("feature_manifest"), row["series_id"], row["horizon"])
    timings["preflight_seconds"] = round(time.perf_counter() - t, 3)
    failures = [r for r in results if r["preflight"]["status"] != "issue_feasible"]
    # Integration exercise only: predictions remain in memory and are never serialized.
    prediction_methods = {}
    for row in results:
        if row["preflight"]["status"] == "issue_feasible":
            feature = {"series_id": row["series_id"], "target_date": row["target_date"], "issue_at_utc": iso(issue)}
            value, method = predict_point(feature, frame, current)
            if not 0 <= value < float("inf"):
                raise ValueError("nonfinite temporary prediction")
            prediction_methods[method] = prediction_methods.get(method, 0) + 1
    latest_tlc = max((s["reporting_period"] for s in sources if s["family"] == "tlc"), default=None)
    latest_mta = max((s["observed_range"][1] for s in sources if s["family"] == "mta" and s["observed_range"]), default=None)
    freshness = {"latest_tlc_reporting_month": latest_tlc, "latest_mta_observed_timestamp": latest_mta,
                 "source_capture_latest_utc": max(s["retrieved_at_utc"] for s in sources)}
    # Integration success and operational readiness are separate decisions.
    blockers = []
    if failures:
        blockers.append("prospective preflight rejected rows")
    if latest_tlc is None or latest_mta is None:
        blockers.append("required source family absent")
    taxi_latest = frame.loc[~frame.series_id.str.startswith("mta_")].service_date.max()
    mta_latest = frame.loc[frame.series_id.str.startswith("mta_")].service_date.max()
    if latest_tlc and taxi_latest.strftime("%Y-%m") < latest_tlc:
        blockers.append("new TLC capture has not been transformed into eligible targets")
    canonical = pd.read_parquet(current_target_path(), columns=["source_family", "service_date"])
    transformed_mta_latest = max(canonical.loc[canonical.source_family.eq("MTA_SUBWAY")].service_date)
    if latest_mta and str(transformed_mta_latest) < latest_mta[:10]:
        blockers.append("new MTA capture has not been transformed into target quality rows")
    if mta_latest < issue.astimezone(NY).date() - timedelta(days=p["required_freshness_days"]["station"]):
        blockers.append("MTA eligible labels exceed station freshness limit")
    if taxi_latest < issue.astimezone(NY).date() - timedelta(days=p["required_freshness_days"]["airport"]):
        blockers.append("TLC eligible labels exceed airport freshness limit")
    report = {"status": "ready_for_controlled_issuance" if not blockers else "blocked",
        "dry_run_only": True, "issued": False, "prediction_values_saved": False,
        "created_at_utc": iso(now()), "proposed_issue_at_utc": iso(issue),
        "proposed_issue_at_ny": issue.astimezone(NY).isoformat(), "policy_id": p["id"],
        "policy_stage": p["stage"], "source_mode": "actual_snapshot", "source_freshness": freshness,
        "source_snapshot_count": len(sources), "training_rows": len(frame),
        "training_date_bounds": [frame.service_date.min().isoformat(), frame.service_date.max().isoformat()],
        "training_rows_by_series": current["training_rows_by_series"], "excluded_counts": excluded,
        "model_id": current["model"]["artifact_id"], "model_sha256": current["model"]["sha256"],
        "model_fit_completed_at_utc": current["model"]["fit_completed_at_utc"],
        "preprocessing_sha256": current["preprocessing"]["sha256"],
        "feature_schema_fingerprint": current["model"]["feature_schema_fingerprint"],
        "preflight_counts": {s: sum(r["preflight"]["status"] == s for r in results) for s in {r["preflight"]["status"] for r in results}},
        "preflight_failures": failures, "interval_status": "unavailable", "blockers": blockers,
        "temporary_prediction_method_counts": prediction_methods,
        "timings_seconds": timings, "output_schema_checked": all(set(r) == {"series_id", "horizon", "target_date", "feature_snapshot_id", "feature_sha256", "preflight"} for r in results),
        "prospective_record_count_tested": len(results)}
    path = BASE / "dry_runs" / (now().strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    write_new(path, report)
    report["audit_path"] = str(path)
    return report


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
