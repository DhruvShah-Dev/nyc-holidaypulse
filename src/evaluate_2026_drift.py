"""Descriptive, matched-calendar 2025/2026 demand checks; no causal attribution."""
import json
import numpy as np
import pandas as pd
from build_2026_forecast_features import OUT, targets


def main():
    all_targets, _ = targets()
    d = all_targets.loc[all_targets.label_eligible & all_targets.target_value.notna()].copy()
    d["year"] = d.service_date.dt.year
    d["month"] = d.service_date.dt.month
    d["weekday"] = d.service_date.dt.dayofweek
    d = d.loc[d.year.isin([2025, 2026])]
    # Match only calendar month and weekday cells with observations in both years.
    group = d.groupby(["series_id", "year", "month", "weekday"]).target_value.agg(["mean", "std", "count"]).reset_index()
    a = group.loc[group.year.eq(2025)].drop(columns="year").rename(columns={"mean": "mean_2025", "std": "std_2025", "count": "n_2025"})
    b = group.loc[group.year.eq(2026)].drop(columns="year").rename(columns={"mean": "mean_2026", "std": "std_2026", "count": "n_2026"})
    matched = a.merge(b, on=["series_id", "month", "weekday"], validate="one_to_one")
    matched["pct_change"] = 100 * (matched.mean_2026 / matched.mean_2025 - 1)
    matched["variance_ratio"] = np.square(matched.std_2026) / np.square(matched.std_2025)
    matched.to_csv(OUT / "matched_calendar_drift.csv", index=False)
    summary = matched.groupby("series_id").apply(lambda x: pd.Series({"matched_cells": len(x), "mean_pct_change": np.average(x["pct_change"].to_numpy(), weights=np.minimum(x.n_2025.to_numpy(), x.n_2026.to_numpy())), "median_variance_ratio": x.variance_ratio.median()}), include_groups=False).reset_index()
    summary.to_csv(OUT / "drift_summary.csv", index=False)
    missing = all_targets.loc[all_targets.service_date.dt.year.eq(2026)].groupby(["source", "series_id", "coverage_status", "label_eligible"], dropna=False).size().rename("days").reset_index()
    missing.to_csv(OUT / "source_quality_counts.csv", index=False)
    return summary.to_dict("records")


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
