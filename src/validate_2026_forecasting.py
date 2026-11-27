"""Recompute Phase 13 alignment, matched comparisons, and integrity checks."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from build_2026_forecast_features import OUT
from build_forecast_features import ROOT
from evaluate_2026_frozen_policy import KEY, check_policy, metrics
from forecast_issue_preflight import sha256


def run():
    policy = check_policy()
    frozen = json.loads((ROOT / "data/validation/phase12/frozen_hashes.json").read_text())
    bad = [path for path, digest in frozen.items() if sha256(ROOT / path) != digest]
    if bad:
        raise ValueError("Frozen artifact hash mismatch: " + ", ".join(bad))
    pred = pd.read_parquet(OUT / "historical_simulation_predictions.parquet")
    if pred.duplicated(KEY + ["model"]).any():
        raise ValueError("Duplicate forecast key")
    if (pred.target_date - pred.forecast_origin).dt.days.ne(pred.horizon - 1).any():
        raise ValueError("Horizon arithmetic mismatch")
    if pred.loc[pred.eval_status.eq("scored"), "preflight_status"].ne("issue_feasible").any():
        raise ValueError("Preflight rejected row scored")
    if pred.loc[pred.eval_status.eq("scored"), "actual"].isna().any():
        raise ValueError("Missing label scored")
    if pred.loc[pred.eval_status.eq("scored") & pred.reference_available_on.notna(), "reference_available_on"].gt(pred.forecast_origin).any():
        raise ValueError("Unavailable baseline reference")
    h7 = pred.loc[pred.horizon.eq(7) & pred.is_selected]
    if h7.duplicated(["protocol", "series_id", "target_date"]).any():
        raise ValueError("Duplicate primary target")
    # Pair every comparison by the exact issue, horizon, series and target key.
    left = pred.loc[pred.is_selected & pred.eval_status.eq("scored"), KEY + ["source_category", "actual", "prediction", "model"]].rename(columns={"prediction": "selected_prediction", "model": "selected_model"})
    right = pred.loc[pred.is_benchmark & pred.eval_status.eq("scored"), KEY + ["actual", "prediction", "model"]].rename(columns={"actual": "benchmark_actual", "prediction": "benchmark_prediction", "model": "benchmark_model"})
    paired = left.merge(right, on=KEY, validate="one_to_one")
    if not np.allclose(paired.actual, paired.benchmark_actual):
        raise ValueError("Matched actual mismatch")
    paired["selected_abs_error"] = (paired.actual - paired.selected_prediction).abs()
    paired["benchmark_abs_error"] = (paired.actual - paired.benchmark_prediction).abs()
    paired.to_parquet(OUT / "matched_benchmark_rows.parquet", index=False)
    comparison = paired.groupby(["protocol", "source_category", "series_id", "selected_model", "benchmark_model"]).apply(lambda d: pd.Series({"matched_n": len(d), "selected_wape_pct": 100*d.selected_abs_error.sum()/d.actual.sum(), "benchmark_wape_pct": 100*d.benchmark_abs_error.sum()/d.actual.sum(), "delta_selected_minus_benchmark_pct_points": 100*(d.selected_abs_error.sum()-d.benchmark_abs_error.sum())/d.actual.sum()}), include_groups=False).reset_index()
    comparison.to_csv(OUT / "matched_benchmark_comparison.csv", index=False)
    pred["month"] = pred.target_date.dt.strftime("%Y-%m")
    pred.groupby(["protocol", "source_category", "series_id", "month", "horizon", "coverage_status", "quality_flag", "label_eligible", "eval_status"], dropna=False).size().rename("rows").reset_index().to_csv(OUT / "coverage_by_month_horizon.csv", index=False)
    # Calendar-week bootstrap retains all repeated origins of a target date in one block.
    rng = np.random.default_rng(1307)
    ci = []
    for (protocol, family), g in h7.loc[h7.eval_status.eq("scored")].groupby(["protocol", "source_category"]):
        g = g.copy(); g["block"] = g.target_date.dt.to_period("W-SUN").astype(str)
        blocks = [x for _, x in g.groupby("block")]
        if len(blocks) < 12:
            continue
        values = []
        for _ in range(400):
            indices = rng.integers(0, len(blocks), len(blocks))
            actual = sum(blocks[i].actual.sum() for i in indices)
            error = sum((blocks[i].actual - blocks[i].prediction).abs().sum() for i in indices)
            values.append(100 * error / actual)
        ci.append({"protocol": protocol, "source_category": family, "horizon": 7, "calendar_week_blocks": len(blocks), "wape_ci_low": float(np.quantile(values, .025)), "wape_ci_high": float(np.quantile(values, .975))})
    pd.DataFrame(ci).to_csv(OUT / "primary_h7_week_block_ci.csv", index=False)
    checks = {"frozen_hashes_matched": len(frozen), "selected_h7_rows": len(h7), "selected_h7_scored": int(h7.eval_status.eq("scored").sum()), "paired_benchmark_rows": len(paired), "preflight_rejected_selected": int(pred.loc[pred.is_selected, "preflight_status"].ne("issue_feasible").sum()), "policy_sha256": sha256(OUT / "evaluation_policy.json"), "prediction_rows_sha256": sha256(OUT / "historical_simulation_predictions.parquet")}
    (OUT / "validation_checks.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    return checks


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
