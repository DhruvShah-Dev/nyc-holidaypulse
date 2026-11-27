"""Score the frozen Phase 6 policy on a versioned 2026 historical simulation."""
import hashlib
import json
import sys
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pandas as pd

from backtest_baselines import prior_year_reference
from build_2026_forecast_features import OUT, targets
from build_forecast_features import ROOT, available_on, policy_config
from forecast_issue_preflight import legacy_model_manifest, new_manifest, preflight, sha256
from train_advanced_models import eligible_training, label_availability, load_features
from train_baselines import fit_calendar_ridge, predict_calendar_ridge

KEY = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
MODELS = ["B0_last_available", "B1_same_weekday", "B2_weekday_median", "B3_prior_year_reference"]


def check_policy():
    p = OUT / "evaluation_policy.json"
    if sha256(p) != (OUT / "evaluation_policy.sha256").read_text().strip():
        raise ValueError("Evaluation policy checksum mismatch")
    policy = json.loads(p.read_text())
    for name, rel in [("champion_policy", "data/forecasts/advanced/champion_model_policy.json"), ("baseline_policy", "data/forecasts/baselines/selected_benchmarks.json"), ("canonical_2026_targets", "data/processed/v2026/canonical_daily_targets.parquet")]:
        if sha256(ROOT / rel) != policy["frozen_inputs_sha256"][name]:
            raise ValueError("Frozen dependency changed: " + name)
    return policy


def historical_training_proof(protocol):
    frame = load_features(protocol)
    train = eligible_training(frame, protocol, pd.Timestamp("2025-01-01"), pd.Timestamp("2024-12-31"), label_availability(protocol))
    station = train.loc[train.series_id.str.startswith("mta_")].copy()
    keys = station[KEY + ["label_available_on"]].sort_values(KEY).astype(str).to_csv(index=False).encode()
    return {"rows": len(station), "max_target": station.target_date.max().date().isoformat(), "max_available": station.label_available_on.max().date().isoformat(), "sha256": hashlib.sha256(keys).hexdigest()}


def manifests(model_id, protocol, series, latest_day, available_day, proof, artifact=None):
    if artifact is None:
        digest = sha256(ROOT / "data/forecasts/advanced/champion_model_policy.json")
        model = new_manifest(artifact_id="rule:" + model_id, artifact_type="model", version="phase5-frozen-rule", sha256=digest, target_family=series, model_policy_id=model_id, data_availability_protocol=protocol, provenance_mode="historical_simulation", no_fit_required=True, feature_schema_fingerprint="deterministic-baseline-v1")
    else:
        path, meta = artifact
        model = legacy_model_manifest(path, meta, protocol=protocol, series="station")
        valid = (meta["training_rows"] == proof["rows"] and meta["train_cutoff_date"] == proof["max_target"] and meta["latest_label_available_on"] == proof["max_available"])
        if valid:
            model.update(training_labels_eligible=True, training_label_vintage_manifest_sha256=proof["sha256"])
    pre = {**model, "artifact_type": "preprocessing", "artifact_id": "embedded:" + model["artifact_id"]}
    observed = pd.Timestamp(latest_day).tz_localize("America/New_York").isoformat() if pd.notna(latest_day) else None
    available = pd.Timestamp(available_day).tz_localize("America/New_York").isoformat() if pd.notna(available_day) else None
    features = new_manifest(artifact_id="feature:" + model_id, artifact_type="feature_snapshot", version="phase13-v1", sha256=sha256(OUT / "features_2026.parquet"), target_family=series, model_policy_id=model_id, data_availability_protocol=protocol, provenance_mode="historical_simulation", feature_schema_fingerprint=model["feature_schema_fingerprint"], latest_feature_observation_at_utc=observed, latest_feature_available_at_utc=available)
    assumed_day = str(pd.Timestamp(available_day).date()) if pd.notna(available_day) else "2025-01-01"
    source = new_manifest(artifact_id="reconstructed:" + series, artifact_type="source_snapshot", version="current-vintage-assumption", sha256=sha256(ROOT / "data/processed/v2026/canonical_daily_targets.parquet"), provenance_mode="historical_simulation", availability_evidence_kind="assumed", assumed_available_date=assumed_day, actual_project_capture="2026-11-27")
    return model, pre, features, source


def metrics(d):
    scored = d.loc[d.eval_status.eq("scored") & d.prediction.notna()].copy()
    if scored.empty:
        return pd.Series({"n": 0, "wape_pct": np.nan, "mae": np.nan, "rmse": np.nan, "bias": np.nan, "coverage": 0, "preflight_rejected": int(d.eval_status.eq("preflight_rejected").sum())})
    error = scored.prediction.to_numpy() - scored.actual.to_numpy()
    return pd.Series({"n": len(scored), "wape_pct": 100 * np.abs(error).sum() / scored.actual.sum(), "mae": np.abs(error).mean(), "rmse": np.sqrt(np.square(error).mean()), "bias": error.mean(), "coverage": len(scored) / max(1, int(d.label_eligible.sum())), "preflight_rejected": int(d.eval_status.eq("preflight_rejected").sum())})


def main():
    policy = check_policy()
    frame = pd.read_parquet(OUT / "features_2026.parquet")
    frame = frame.loc[frame.target_date.ge("2026-01-01")].copy()
    all_targets, _ = targets()
    availability = {}
    for protocol in ("recent_data", "publication_aware"):
        t = all_targets.loc[all_targets.label_eligible].copy()
        t["available_on"] = t.apply(available_on, axis=1, args=(protocol, policy_config()))
        availability[protocol] = {(r.series_id, pd.Timestamp(r.service_date)): (r.target_value, r.available_on) for r in t.itertuples()}
    champion = {(r["protocol"], r["series_id"]): r["chosen_model"] for r in json.loads((ROOT / "data/forecasts/advanced/champion_model_policy.json").read_text())["choices"]}
    benchmark = {(r["protocol"], r["series_id"]): r["chosen_model"] for r in json.loads((ROOT / "data/forecasts/baselines/selected_benchmarks.json").read_text())["choices"]}
    proofs = {p: historical_training_proof(p) for p in ("recent_data", "publication_aware")}
    artifacts = {}
    for path in sorted((ROOT / "models/advanced").glob("*.joblib")):
        data = joblib.load(path)
        meta = data["metadata"]
        if sha256(path) != policy["frozen_inputs_sha256"]["model_artifacts"][path.name]:
            raise ValueError("Artifact hash mismatch")
        artifacts[(meta["protocol"], meta["candidate"])] = (path, data)
    rows = []
    for (protocol, series), g in frame.groupby(["protocol", "series_id"], sort=True):
        g = g.copy()
        lookup = availability[protocol]
        model_ids = MODELS + sorted({champion[(protocol, series)]} - set(MODELS))
        if benchmark[(protocol, series)] == "B4_calendar_ridge":
            model_ids.append("B4_calendar_ridge")
        for model_id in model_ids:
            d = g.copy()
            d["model"] = model_id
            d["prediction"] = np.nan
            d["reference_date"] = pd.NaT
            d["reference_available_on"] = pd.NaT
            artifact = None
            if model_id == "B0_last_available":
                d["prediction"] = d.last_available_value
                d["reference_date"] = d.last_observation_available_date
            elif model_id == "B2_weekday_median":
                d["prediction"] = d.historical_same_weekday_median
            elif model_id in ("B1_same_weekday", "B3_prior_year_reference"):
                if model_id == "B1_same_weekday":
                    offset = (d.last_observation_available_date.dt.dayofweek - d.target_date.dt.dayofweek) % 7
                    d["reference_date"] = d.last_observation_available_date - pd.to_timedelta(offset, unit="D")
                else:
                    refs = {day: prior_year_reference(pd.Timestamp(day)) for day in d.target_date.unique()}
                    d["reference_date"] = d.target_date.map(refs)
                values = [lookup.get((series, day), (np.nan, pd.NaT)) for day in d.reference_date]
                d["reference_available_on"] = [x[1] for x in values]
                d["prediction"] = [v if pd.notna(a) and a <= o else np.nan for (v, a), o in zip(values, d.forecast_origin)]
            elif model_id == "B4_calendar_ridge":
                history = all_targets.loc[all_targets.series_id.eq(series) & all_targets.service_date.le("2025-12-31")].copy()
                history["available_on"] = history.apply(available_on, axis=1, args=(protocol, policy_config()))
                b4_eligibility = {}
                b4_dir = OUT / "b4_models"
                b4_dir.mkdir(exist_ok=True)
                d["fit_month"] = d.forecast_origin.dt.to_period("M").dt.to_timestamp()
                for fit_date, indices in d.groupby("fit_month").groups.items():
                    fitted, meta = fit_calendar_ridge(history, protocol, pd.Timestamp(fit_date), "test", policy_config(), training_cap=pd.Timestamp("2025-12-31"))
                    eligible = history.loc[history.available_on.le(fit_date) & history.coverage_status.ne("partial")]
                    b4_path = b4_dir / f"{protocol}_{series}_{fit_date:%Y-%m}.joblib"
                    if fitted is not None:
                        joblib.dump({"model": fitted, "metadata": meta, "fit_date": str(fit_date.date())}, b4_path)
                    b4_eligibility[fit_date] = (str(eligible.service_date.max().date()), str(eligible.available_on.max().date()), hashlib.sha256(eligible[["service_date", "series_id", "available_on"]].astype(str).to_csv(index=False).encode()).hexdigest(), b4_path)
                    if fitted is not None:
                        prediction, _ = predict_calendar_ridge(fitted, d.loc[indices])
                        d.loc[indices, "prediction"] = prediction
            else:
                found = artifacts.get((protocol, model_id))
                if found:
                    path, payload = found
                    meta = payload["metadata"]
                    cols = meta["features"]
                    x = d[[c for c in cols if not c.startswith("series_")]].astype(float).copy()
                    for col in cols:
                        if col.startswith("series_"):
                            x[col] = float(col == "series_" + series)
                    x = x[cols].replace([np.inf, -np.inf], np.nan)
                    d["prediction"] = np.maximum(0, payload["model"].predict(x) * meta["scales"][series])
                    artifact = (path, meta)
            model_manifest_cache = {}
            results = []
            for r in d.itertuples():
                latest_release = lookup.get((series, r.last_observation_available_date), (np.nan, pd.NaT))[1]
                cache_key = (r.last_observation_available_date, latest_release, model_id)
                if cache_key not in model_manifest_cache:
                    model_manifest_cache[cache_key] = manifests(model_id, protocol, series, r.last_observation_available_date, latest_release, proofs[protocol], artifact)
                model, pre, features, source = model_manifest_cache[cache_key]
                if model_id == "B4_calendar_ridge":
                    # This monthly estimator is a reconstructed recipe, with a nominal
                    # completion after midnight; the first day of each month is rejected.
                    fit_day = pd.Timestamp(r.fit_month)
                    fit_at = fit_day.tz_localize("America/New_York") + pd.Timedelta(hours=7)
                    latest_target, latest_available, label_sha, b4_path = b4_eligibility[r.fit_month]
                    model.update(artifact_id=b4_path.stem, sha256=sha256(b4_path), no_fit_required=False, fitting_cutoff=str(fit_day.date()), fit_completed_at_utc=fit_at.tz_convert("UTC").isoformat(), latest_training_label_date=latest_target, latest_training_label_assumed_available_date=latest_available, training_labels_eligible=True, training_label_vintage_manifest_sha256=label_sha)
                    pre = {**model, "artifact_type": "preprocessing", "artifact_id": "embedded:" + model["artifact_id"]}
                result = preflight(issue_timestamp=pd.Timestamp(r.forecast_origin).tz_localize("America/New_York"), target_series=series, horizons=[int(r.horizon)], protocol=protocol, source_snapshots=[source], model=model, preprocessing=pre, features=features, issue_mode="historical_simulation", target_dates=[str(pd.Timestamp(r.target_date).date())])
                results.append(result)
            d["preflight_status"] = [x["status"] for x in results]
            d["preflight_reasons"] = [";".join(x["reasons"]) for x in results]
            d["actual"] = d.target_value
            d["track"] = "A_frozen_policy" if model_id == champion[(protocol, series)] else "baseline_diagnostic"
            d["is_selected"] = model_id == champion[(protocol, series)]
            d["is_benchmark"] = model_id == benchmark[(protocol, series)]
            d["eval_status"] = np.select([~d.evaluation_eligible, d.preflight_status.ne("issue_feasible"), d.prediction.isna()], ["label_ineligible", "preflight_rejected", "prediction_unavailable"], default="scored")
            rows.append(d[KEY + ["source_category", "target_unit", "quality_flag", "coverage_status", "label_eligible", "actual", "prediction", "model", "track", "is_selected", "is_benchmark", "preflight_status", "preflight_reasons", "eval_status", "reference_date", "reference_available_on", "last_observation_available_date", "within_7d_thanksgiving", "within_7d_christmas", "within_7d_new_year"]])
    result = pd.concat(rows, ignore_index=True)
    if result.duplicated(KEY + ["model"]).any():
        raise ValueError("Forecast key duplication")
    result.to_parquet(OUT / "historical_simulation_predictions.parquet", index=False)
    selected = result.loc[result.is_selected].copy()
    selected["month"] = selected.target_date.dt.strftime("%Y-%m")
    for name, group in [("series_metrics", ["protocol", "source_category", "series_id"]), ("horizon_metrics", ["protocol", "source_category", "series_id", "horizon"]), ("monthly_metrics", ["protocol", "source_category", "series_id", "month"]), ("family_metrics", ["protocol", "source_category"]), ("holiday_metrics", ["protocol", "source_category", "series_id", "within_7d_thanksgiving", "within_7d_christmas", "within_7d_new_year"])]:
        selected.groupby(group, dropna=False).apply(metrics, include_groups=False).reset_index().to_csv(OUT / (name + ".csv"), index=False)
    fixed = selected.loc[selected.horizon.eq(7)]
    if fixed.duplicated(["protocol", "series_id", "target_date"]).any():
        raise ValueError("Fixed horizon duplicate")
    fixed.groupby(["protocol", "source_category", "series_id"]).apply(metrics, include_groups=False).reset_index().to_csv(OUT / "primary_h7_metrics.csv", index=False)
    result.groupby(["protocol", "source_category", "series_id", "horizon", "coverage_status", "eval_status"], dropna=False).size().rename("rows").reset_index().to_csv(OUT / "coverage.csv", index=False)
    comparison = result.loc[result.is_selected | result.is_benchmark].copy()
    comparison.groupby(["protocol", "source_category", "series_id", "model"]).apply(metrics, include_groups=False).reset_index().to_csv(OUT / "benchmark_metrics.csv", index=False)
    metadata = {"policy_sha256": sha256(OUT / "evaluation_policy.json"), "training_reconstruction": proofs, "row_counts": result.eval_status.value_counts().to_dict(), "preflight_status_counts": result.preflight_status.value_counts().to_dict(), "interval_status": "unavailable: Phase 8 v2 residual and model artifact chronology not certified for 2026 simulation", "track_b_status": "separate hypothetical January 1 2026 refit; see refit_model_metadata.json; not an archived January model"}
    (OUT / "model_track_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
