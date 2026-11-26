"""Matched validation and locked-test evaluation for Phase 6."""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from backtest_advanced import baseline_rows, metric
from evaluate_baselines import period_masks
from train_advanced_models import KEY, OUT


def summary(frame: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    rows = []
    for key, g in frame.groupby(fields, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        values = metric(g.actual.to_numpy(dtype=float), g.prediction.to_numpy(dtype=float))
        rows.append({**dict(zip(fields, key)), **values})
    return pd.DataFrame(rows)


def selected_rows(split: str, policy: dict) -> pd.DataFrame:
    baseline = baseline_rows(split)
    advanced = pd.read_parquet(OUT / ("advanced_validation_predictions.parquet" if split == "validation" else "advanced_test_predictions.parquet"))
    choice = {(r["protocol"], r["series_id"]): r for r in policy["choices"]}
    out = []
    for (protocol, series), b in baseline.groupby(["protocol", "series_id"], sort=True):
        c = choice[(protocol, series)]
        b = b.copy()
        b["comparison_type"] = "frozen_baseline"
        b["selected_model"] = b.model
        out.append(b)
        if c["selected_advanced"]:
            a = advanced.loc[advanced.protocol.eq(protocol) & advanced.series_id.eq(series) & advanced.model.eq(c["chosen_model"])].copy()
            a["comparison_type"] = "selected_champion"
            a["selected_model"] = a.model
            out.append(a)
        else:
            copy = b.copy()
            copy["comparison_type"] = "selected_champion"
            out.append(copy)
    result = pd.concat(out, ignore_index=True)
    if result.duplicated(KEY + ["comparison_type"]).any():
        raise ValueError("Duplicate comparison key")
    return result


def run() -> dict:
    policy = json.loads((OUT / "champion_model_policy.json").read_text(encoding="utf-8"))
    both = pd.concat([selected_rows("validation", policy), selected_rows("test", policy)], ignore_index=True)
    both.to_parquet(OUT / "selected_comparison_predictions.parquet", index=False)
    summary(both, ["target_split", "protocol", "series_id", "comparison_type", "selected_model"]).to_csv(OUT / "model_comparison.csv", index=False)
    summary(both, ["target_split", "protocol", "source_category", "comparison_type"]).to_csv(OUT / "advanced_model_metrics.csv", index=False)
    summary(both, ["target_split", "protocol", "series_id", "horizon", "comparison_type"]).to_csv(OUT / "advanced_horizon_metrics.csv", index=False)
    holidays = []
    for period, mask in period_masks(both).items():
        if period == "all":
            continue
        s = summary(both.loc[mask], ["target_split", "protocol", "source_category", "comparison_type"])
        s.insert(0, "period", period)
        holidays.append(s)
    pd.concat(holidays, ignore_index=True).to_csv(OUT / "advanced_holiday_metrics.csv", index=False)
    validation = pd.read_parquet(OUT / "advanced_validation_predictions.parquet")
    ablation = validation.loc[validation.model.str.contains(r"M3_lightgbm_pooled_A\d_c0$", regex=True)].copy()
    ablation["ablation"] = ablation.model.str.extract(r"pooled_(A\d)")
    summary(ablation, ["protocol", "source_category", "ablation", "model"]).to_csv(OUT / "feature_ablation_results.csv", index=False)
    ablation["holiday_any_15"] = ablation[["within_7d_thanksgiving", "within_7d_christmas", "within_7d_new_year"]].any(axis=1)
    summary(ablation.loc[ablation.holiday_any_15], ["protocol", "source_category", "ablation", "model"]).to_csv(OUT / "feature_ablation_holiday_metrics.csv", index=False)
    test = both.loc[both.target_split.eq("test")]
    return {"selected_advanced": sum(x["selected_advanced"] for x in policy["choices"]), "retained_baselines": sum(not x["selected_advanced"] for x in policy["choices"]), "matched_test_rows_per_comparison": len(test)//2, "test_metrics": summary(test, ["protocol", "source_category", "comparison_type"]).to_dict(orient="records")}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
