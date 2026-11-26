"""Freeze 2024 choices, then fit and score one 2025 comparison."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from train_advanced_models import KEY, MODEL_DIR, OUT, SEARCH, eligible_training, fit_predict, label_availability, load_features, prediction_frame

BASELINE_PATH = OUT.parent / "baselines"
IMPROVEMENT = 0.005  # 0.5 WAPE percentage point, declared before 2025 scoring.
SIMILARITY = 0.002   # Within 0.2 point, prefer simpler candidate.
COMPLEXITY = {"M1_elastic_net": 0, "M2_hist_gradient_boosting": 1, "M3_lightgbm": 2}


def baseline_rows(split: str) -> pd.DataFrame:
    choices = json.loads((BASELINE_PATH / "selected_benchmarks.json").read_text(encoding="utf-8"))
    choice = {(r["protocol"], r["series_id"]): r["chosen_model"] for r in choices["choices"]}
    d = pd.read_parquet(BASELINE_PATH / "baseline_predictions.parquet")
    d = d.loc[d.target_split.eq(split)].copy()
    d = d.loc[[m == choice[(p, s)] for p, s, m in zip(d.protocol, d.series_id, d.model)]].copy()
    return d


def metric(actual: np.ndarray, prediction: np.ndarray) -> dict:
    good = np.isfinite(prediction)
    a, p = actual[good], prediction[good]
    error = p - a
    denominator = np.abs(a).sum()
    return {"coverage": float(good.mean()), "wape": float(np.abs(error).sum() / denominator), "mae": float(np.abs(error).mean()), "rmse": float(np.sqrt(np.mean(error**2))), "bias": float(error.mean()), "n": len(a)}


def select_policy() -> dict:
    validation = pd.read_parquet(OUT / "advanced_validation_predictions.parquet")
    baseline = baseline_rows("validation")
    choices = []
    for (protocol, series), b in baseline.groupby(["protocol", "series_id"], sort=True):
        b = b.sort_values(KEY)
        candidates = validation.loc[validation.protocol.eq(protocol) & validation.series_id.eq(series)]
        candidates = candidates.groupby("model", sort=True)
        base_keys = b[KEY].reset_index(drop=True)
        base_score = metric(b.actual.to_numpy(dtype=float), b.prediction.to_numpy(dtype=float))
        scores = []
        for candidate, rows in candidates:
            aligned = base_keys.merge(rows[KEY + ["prediction", "actual"]], on=KEY, how="left", validate="one_to_one")
            if not np.array_equal(aligned.actual.to_numpy(dtype=float), b.actual.to_numpy(dtype=float)):
                raise ValueError("Validation label mismatch")
            result = metric(b.actual.to_numpy(dtype=float), aligned.prediction.to_numpy(dtype=float))
            if result["coverage"] < 0.95:
                continue
            name = candidate.split("_pooled_")[0].split("_series_")[0]
            scores.append({"candidate_id": candidate, "model_family": name, "strategy": "series" if "_series_" in candidate else "pooled", "ablation": candidate.split("_A")[1][:1] if False else "A" + candidate.split("_A")[1][0], **result})
        if not scores:
            raise ValueError("No advanced candidate reaches coverage threshold")
        best = min(x["wape"] for x in scores)
        near = [x for x in scores if x["wape"] <= best + SIMILARITY]
        near.sort(key=lambda x: (COMPLEXITY[x["model_family"]], 0 if x["strategy"] == "pooled" else 1, x["wape"], x["mae"], x["candidate_id"]))
        winner = near[0]
        select = winner["wape"] <= base_score["wape"] - IMPROVEMENT
        choices.append({"protocol": protocol, "series_id": series, "chosen_model": winner["candidate_id"] if select else b.model.iloc[0], "advanced_candidate": winner["candidate_id"], "selected_advanced": bool(select), "validation_baseline_wape": base_score["wape"], "validation_advanced_wape": winner["wape"], "validation_advanced_coverage": winner["coverage"], "validation_wape_improvement": base_score["wape"] - winner["wape"], "decision": "advanced clears 0.5 percentage point minimum" if select else "frozen baseline retained", "matched_forecasts": len(b)})
    return {"locked_on": "2024 validation only", "minimum_coverage": 0.95, "minimum_absolute_wape_improvement": IMPROVEMENT, "similarity_tolerance_absolute_wape": SIMILARITY, "tie_break": "simpler family M1, M2, M3; pooled; WAPE; MAE; candidate ID", "validation_fit_date": "2024-01-01", "test_fit_date": "2025-01-01", "training_label_caps": {"validation": "2023-12-31", "test": "2024-12-31"}, "choices": choices}


def parse_candidate(candidate: str) -> tuple[str, str, str, dict]:
    name, suffix = candidate.split("_pooled_", 1) if "_pooled_" in candidate else candidate.split("_series_", 1)
    strategy = "pooled" if "_pooled_" in candidate else "series"
    group, config = suffix.split("_c")
    return name, strategy, group, SEARCH[name][int(config)]


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    policy = select_policy()
    # Policy file is written before any 2025 model fit or prediction.
    (OUT / "champion_model_policy.json").write_text(json.dumps(policy, indent=2), encoding="utf-8")
    saved, artifacts = [], []
    for protocol in ("recent_data", "publication_aware"):
        frame = load_features(protocol)
        train_all = eligible_training(frame, protocol, pd.Timestamp("2025-01-01"), pd.Timestamp("2024-12-31"), label_availability(protocol))
        test_all = frame.loc[frame.target_split.eq("test") & frame.label_eligible].copy()
        for family, series in (("airport", sorted(s for s in frame.series_id.unique() if s.startswith(("jfk_", "lga_")))), ("station", sorted(s for s in frame.series_id.unique() if s.startswith("mta_")))):
            chosen = [x for x in policy["choices"] if x["protocol"] == protocol and x["series_id"] in series and x["selected_advanced"]]
            # One pooled family model per distinct selected configuration; series models separately.
            for candidate in sorted(set(x["chosen_model"] for x in chosen)):
                name, strategy, group, params = parse_candidate(candidate)
                if strategy == "pooled":
                    train = train_all.loc[train_all.series_id.isin(series)]
                    target_series = [x["series_id"] for x in chosen if x["chosen_model"] == candidate]
                    score = test_all.loc[test_all.series_id.isin(target_series)]
                    model_series = series
                    artifact_id = f"{protocol}_{family}_{candidate}"
                else:
                    # Same candidate ID can be selected for multiple series; each gets its own model.
                    for s in [x["series_id"] for x in chosen if x["chosen_model"] == candidate]:
                        tr = train_all.loc[train_all.series_id.eq(s)]
                        te = test_all.loc[test_all.series_id.eq(s)]
                        model, pred, meta = fit_predict(tr, te, name, params, group, False, [s])
                        saved.append(prediction_frame(te, pred, candidate, pd.Timestamp("2025-01-01"), meta))
                        path = MODEL_DIR / f"{protocol}_{s}_{candidate}.joblib"
                        joblib.dump({"model": model, "metadata": {**meta, "protocol": protocol, "series": s, "candidate": candidate, "fit_date": "2025-01-01", "params": params}}, path)
                        artifacts.append(str(path.relative_to(OUT.parents[2])))
                    continue
                model, pred, meta = fit_predict(train, score, name, params, group, True, model_series)
                saved.append(prediction_frame(score, pred, candidate, pd.Timestamp("2025-01-01"), meta))
                path = MODEL_DIR / f"{artifact_id}.joblib"
                joblib.dump({"model": model, "metadata": {**meta, "protocol": protocol, "family": family, "candidate": candidate, "fit_date": "2025-01-01", "params": params}}, path)
                artifacts.append(str(path.relative_to(OUT.parents[2])))
    advanced = pd.concat(saved, ignore_index=True) if saved else pd.DataFrame()
    advanced.to_parquet(OUT / "advanced_test_predictions.parquet", index=False)
    metadata = {"policy_file": "champion_model_policy.json", "advanced_test_prediction_rows": len(advanced), "model_artifacts": artifacts, "source_policy": "Protocol A D+1; Protocol B TLC month-end+150d, MTA D+28d", "test_fit_date": "2025-01-01", "test_label_cap": "2024-12-31", "test_selection_dependency": False}
    (OUT / "model_training_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
