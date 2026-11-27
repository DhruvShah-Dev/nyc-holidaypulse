"""Hypothetical Jan 1 2026 station refits: original rows vs target-date balance."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.ensemble import HistGradientBoostingRegressor

from build_2026_forecast_features import OUT
from build_forecast_features import ROOT
from evaluate_2026_frozen_policy import KEY, check_policy, metrics
from forecast_issue_preflight import new_manifest, preflight, sha256
from train_advanced_models import design, eligible_training, label_availability, load_features, scale_map
from backtest_advanced import parse_candidate

MODEL_OUT = OUT / "refit_models"


def balanced_weights(train):
    n = train.groupby(["series_id", "target_date"]).target_date.transform("size")
    w = 1.0 / n.to_numpy(dtype=float)
    return w / w.mean()


def fit_one(train, score, candidate, weighted):
    family, strategy, group, params = parse_candidate(candidate)
    assert strategy == "pooled" and family in ("M2_hist_gradient_boosting", "M3_lightgbm")
    series = sorted(train.series_id.unique())
    scales = scale_map(train)
    x = design(train, group, True, series)
    xs = design(score, group, True, series)[x.columns]
    y = train.target_value.to_numpy(dtype=float) / train.series_id.map(scales).to_numpy(dtype=float)
    w = balanced_weights(train) if weighted else None
    if family == "M2_hist_gradient_boosting":
        model = HistGradientBoostingRegressor(**params, l2_regularization=1.0, random_state=42)
    else:
        model = LGBMRegressor(**params, random_state=42, deterministic=True, force_col_wise=True, n_jobs=1, verbosity=-1)
    model.fit(x, y, sample_weight=w)
    pred = np.maximum(0, model.predict(xs) * score.series_id.map(scales).to_numpy(dtype=float))
    return model, pred, x.columns.tolist(), scales


def main():
    check_policy()
    choices = json.loads((ROOT / "data/forecasts/advanced/champion_model_policy.json").read_text())["choices"]
    score = pd.read_parquet(OUT / "features_2026.parquet")
    feature_sha = sha256(OUT / "features_2026.parquet")
    target_sha = sha256(ROOT / "data/processed/v2026/canonical_daily_targets.parquet")
    MODEL_OUT.mkdir(parents=True, exist_ok=True)
    rows, metadata = [], []
    for protocol in ("recent_data", "publication_aware"):
        old = load_features(protocol)
        train = eligible_training(old, protocol, pd.Timestamp("2026-01-01"), pd.Timestamp("2025-12-31"), label_availability(protocol))
        train = train.loc[train.series_id.str.startswith("mta_")].copy()
        if train.label_available_on.max() > pd.Timestamp("2026-01-01") or train.forecast_origin.max() >= pd.Timestamp("2026-01-01"):
            raise ValueError("Unavailable training data")
        vintage = train[KEY + ["label_available_on"]].sort_values(KEY).astype(str).to_csv(index=False).encode()
        vintage_sha = hashlib.sha256(vintage).hexdigest()
        for candidate in sorted({c["chosen_model"] for c in choices if c["protocol"] == protocol and c["selected_advanced"]}):
            series = [c["series_id"] for c in choices if c["protocol"] == protocol and c["chosen_model"] == candidate]
            subset = score.loc[score.protocol.eq(protocol) & score.series_id.isin(series)].copy()
            for weighted in (False, True):
                model, predictions, columns, scales = fit_one(train, subset, candidate, weighted)
                variant = "balanced" if weighted else "row_weighted"
                path = MODEL_OUT / f"{protocol}_{candidate}_{variant}.joblib"
                joblib.dump({"model": model, "features": columns, "scales": scales, "fit_date": "2026-01-01", "training_vintage_sha256": vintage_sha, "weight_formula": "(1 / count(rows for series_id,target_date)) / mean(raw weights)" if weighted else "1 per eligible training row"}, path)
                d = subset[KEY + ["source_category", "target_unit", "target_value", "label_eligible", "coverage_status", "last_observation_available_date"]].copy()
                d["prediction"] = predictions
                d["actual"] = d.target_value
                d["model"] = candidate
                d["variant"] = variant
                fp = hashlib.sha256(json.dumps(columns, separators=(",", ":")).encode()).hexdigest()
                model_manifest = new_manifest(artifact_id=path.stem, artifact_type="model", version="phase13-hypothetical-refit", sha256=sha256(path), target_family="station", model_policy_id=candidate, data_availability_protocol=protocol, provenance_mode="historical_simulation", fitting_cutoff="2026-01-01", fit_completed_at_utc="2026-01-01T12:00:00Z", latest_training_label_date=str(train.target_date.max().date()), latest_training_label_assumed_available_date=str(train.label_available_on.max().date()), training_labels_eligible=True, training_label_vintage_manifest_sha256=vintage_sha, feature_schema_fingerprint=fp)
                pre = {**model_manifest, "artifact_type": "preprocessing", "artifact_id": "embedded:" + path.stem}
                statuses, reasons = [], []
                for r in d.itertuples():
                    last = pd.Timestamp(r.last_observation_available_date)
                    observed = last.tz_localize("America/New_York").isoformat() if pd.notna(last) else None
                    available_day = last + pd.Timedelta(days=1 if protocol == "recent_data" else 28)
                    available = available_day.tz_localize("America/New_York").isoformat() if pd.notna(available_day) else None
                    feature = new_manifest(artifact_id="features:" + path.stem, artifact_type="feature_snapshot", version="phase13-v1", sha256=feature_sha, target_family="station", model_policy_id=candidate, data_availability_protocol=protocol, provenance_mode="historical_simulation", feature_schema_fingerprint=fp, latest_feature_observation_at_utc=observed, latest_feature_available_at_utc=available)
                    source = new_manifest(artifact_id="reconstructed:" + r.series_id, artifact_type="source_snapshot", version="current-vintage-assumption", sha256=target_sha, provenance_mode="historical_simulation", availability_evidence_kind="assumed", assumed_available_date=str(available_day.date()), actual_project_capture="2026-11-27")
                    p = preflight(issue_timestamp=pd.Timestamp(r.forecast_origin).tz_localize("America/New_York"), target_series=r.series_id, horizons=[int(r.horizon)], protocol=protocol, source_snapshots=[source], model=model_manifest, preprocessing=pre, features=feature, issue_mode="historical_simulation", target_dates=[str(pd.Timestamp(r.target_date).date())])
                    statuses.append(p["status"]); reasons.append(";".join(p["reasons"]))
                d["preflight_status"] = statuses
                d["preflight_reasons"] = reasons
                d["eval_status"] = np.select([~d.label_eligible, d.preflight_status.ne("issue_feasible")], ["label_ineligible", "preflight_rejected"], default="scored")
                rows.append(d)
                metadata.append({"artifact": str(path.relative_to(ROOT)), "sha256": sha256(path), "protocol": protocol, "candidate": candidate, "variant": variant, "fit_date": "2026-01-01 hypothetical", "training_rows": len(train), "training_max_target": str(train.target_date.max().date()), "training_max_assumed_availability": str(train.label_available_on.max().date()), "training_vintage_sha256": vintage_sha, "historical_capture_limitation": "2025 source files were not proven captured in this project on January 1 2026"})
    result = pd.concat(rows, ignore_index=True)
    result.to_parquet(OUT / "refit_weight_predictions.parquet", index=False)
    result.groupby(["protocol", "series_id", "variant", "horizon"]).apply(metrics, include_groups=False).reset_index().to_csv(OUT / "refit_weight_horizon_metrics.csv", index=False)
    result.loc[result.horizon.eq(7)].groupby(["protocol", "series_id", "variant"]).apply(metrics, include_groups=False).reset_index().to_csv(OUT / "refit_weight_h7_metrics.csv", index=False)
    (OUT / "refit_model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return {"rows": len(result), "artifacts": len(metadata), "preflight": result.preflight_status.value_counts().to_dict()}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
