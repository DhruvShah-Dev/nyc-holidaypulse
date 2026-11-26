"""Validation-only, bounded Phase 6 model search and ablation."""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from train_advanced_models import OUT, SEARCH, eligible_training, fit_predict, label_availability, load_features, prediction_frame, registry_check


def score(actual: pd.Series, prediction: np.ndarray) -> tuple[float, float]:
    error = np.abs(actual.to_numpy(dtype=float) - prediction)
    return float(error.sum() / np.abs(actual.to_numpy(dtype=float)).sum()), float(error.mean())


def run() -> dict:
    registry_check()
    OUT.mkdir(parents=True, exist_ok=True)
    rows, predictions, effort = [], [], []
    for protocol in ("recent_data", "publication_aware"):
        frame = load_features(protocol)
        train_all = eligible_training(frame, protocol, pd.Timestamp("2024-01-01"), pd.Timestamp("2023-12-31"), label_availability(protocol))
        valid_all = frame.loc[frame.target_split.eq("validation") & frame.label_eligible].copy()
        for family, prefix in (("airport", "jfk_"), ("station", "mta_")):
            series = sorted(s for s in frame.series_id.unique() if s.startswith(prefix) or (family == "airport" and s.startswith("lga_")))
            train = train_all.loc[train_all.series_id.isin(series)]
            valid = valid_all.loc[valid_all.series_id.isin(series)]
            # Bounded hyperparameter search on the full 2024 chronological validation block.
            for name, configs in SEARCH.items():
                for config_id, params in enumerate(configs):
                    started = time.perf_counter()
                    model, pred, meta = fit_predict(train, valid, name, params, "A4", True, series)
                    elapsed = time.perf_counter() - started
                    wape, mae = score(valid.target_value, pred)
                    candidate = f"{name}_pooled_A4_c{config_id}"
                    rows.append({"protocol": protocol, "family": family, "model": name, "strategy": "pooled", "ablation": "A4", "config_id": config_id, "candidate_id": candidate, "wape": wape, "mae": mae, "coverage": 1.0, "training_rows": meta["training_rows"], "fit_seconds": elapsed, "params": json.dumps(params, sort_keys=True)})
                    predictions.append(prediction_frame(valid, pred, candidate, pd.Timestamp("2024-01-01"), meta))
                    effort.append({"protocol": protocol, "family": family, "candidate": candidate, "seconds": elapsed})
                    print(protocol, family, candidate, f"WAPE={wape:.4f}", flush=True)
            # Controlled A0-A3 ablation with the first, predeclared LightGBM configuration.
            for group in ("A0", "A1", "A2", "A3"):
                started = time.perf_counter()
                candidate = f"M3_lightgbm_pooled_{group}_c0"
                model, pred, meta = fit_predict(train, valid, "M3_lightgbm", SEARCH["M3_lightgbm"][0], group, True, series)
                wape, mae = score(valid.target_value, pred)
                rows.append({"protocol": protocol, "family": family, "model": "M3_lightgbm", "strategy": "pooled", "ablation": group, "config_id": 0, "candidate_id": candidate, "wape": wape, "mae": mae, "coverage": 1.0, "training_rows": meta["training_rows"], "fit_seconds": time.perf_counter()-started, "params": json.dumps(SEARCH["M3_lightgbm"][0], sort_keys=True)})
                predictions.append(prediction_frame(valid, pred, candidate, pd.Timestamp("2024-01-01"), meta))
                print(protocol, family, candidate, f"WAPE={wape:.4f}", flush=True)
            # Series-specific M3 tests the pooling decision, with the same A4 features and config.
            for s in series:
                subset_train = train.loc[train.series_id.eq(s)]
                subset_valid = valid.loc[valid.series_id.eq(s)]
                for config_id, params in enumerate(SEARCH["M3_lightgbm"]):
                    started = time.perf_counter()
                    candidate = f"M3_lightgbm_series_A4_c{config_id}"
                    model, pred, meta = fit_predict(subset_train, subset_valid, "M3_lightgbm", params, "A4", False, [s])
                    wape, mae = score(subset_valid.target_value, pred)
                    rows.append({"protocol": protocol, "family": family, "series_id": s, "model": "M3_lightgbm", "strategy": "series", "ablation": "A4", "config_id": config_id, "candidate_id": candidate, "wape": wape, "mae": mae, "coverage": 1.0, "training_rows": meta["training_rows"], "fit_seconds": time.perf_counter()-started, "params": json.dumps(params, sort_keys=True)})
                    predictions.append(prediction_frame(subset_valid, pred, candidate, pd.Timestamp("2024-01-01"), meta))
                    print(protocol, s, candidate, f"WAPE={wape:.4f}", flush=True)
    result = pd.concat(predictions, ignore_index=True)
    result.to_parquet(OUT / "advanced_validation_predictions.parquet", index=False)
    pd.DataFrame(rows).to_csv(OUT / "validation_search_results.csv", index=False)
    pd.DataFrame(effort).to_csv(OUT / "pooled_training_effort.csv", index=False)
    metadata = {"selection_split": "2024 validation only", "validation_fit_date": "2024-01-01", "validation_label_cap": "2023-12-31", "search_space": SEARCH, "validation_prediction_rows": len(result), "validation_fits": len(rows), "training_schedule": "fixed fit at 2024-01-01; source-available labels only", "seed": 42}
    (OUT / "tuning_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
