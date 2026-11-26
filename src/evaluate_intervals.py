"""Coverage, width, holiday, horizon, and retrospective sensitivity diagnostics."""
from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd

from calibrate_intervals import OUT, POLICY, apply_policy, calibration_rows, champion_rows, quantile_records
from backtest_advanced import metric as point_metric
from evaluate_baselines import period_masks


def interval_metric(g: pd.DataFrame, nominal: float) -> dict:
    suffix = "80" if nominal == 0.8 else "90"
    lower_col, upper_col = f"lower_{suffix}", f"upper_{suffix}"
    available = g.loc[g.interval_availability_status.eq("available") & g[lower_col].notna() & g[upper_col].notna() & g.actual.notna()]
    n = len(available)
    base = {"eligible_forecasts": len(g), "interval_forecasts": n, "missing_intervals": len(g)-n, "interval_availability": n/len(g) if len(g) else np.nan, "unique_target_dates": int(available.target_date.nunique())}
    if not n:
        return {**base, **{k: np.nan for k in ("empirical_coverage", "average_width", "median_width", "width_relative_typical_demand", "undercoverage_gap", "overcoverage_gap", "lower_miss_rate", "upper_miss_rate", "winkler_score", "lower_clipped_rate")}}
    actual = available.actual.to_numpy(dtype=float)
    lower = available[lower_col].to_numpy(dtype=float)
    upper = available[upper_col].to_numpy(dtype=float)
    below, above = actual < lower, actual > upper
    coverage = 1 - float(np.mean(below | above))
    width = upper-lower
    alpha = 1-nominal
    score = width + 2/alpha * np.where(below, lower-actual, 0) + 2/alpha * np.where(above, actual-upper, 0)
    typical = float(np.median(actual))
    return {**base, "empirical_coverage": coverage, "average_width": float(width.mean()), "median_width": float(np.median(width)), "width_relative_typical_demand": float(width.mean()/typical) if typical > 0 else np.nan, "undercoverage_gap": max(nominal-coverage,0), "overcoverage_gap": max(coverage-nominal,0), "lower_miss_rate": float(below.mean()), "upper_miss_rate": float(above.mean()), "winkler_score": float(score.mean()), "lower_clipped_rate": float(available[f"lower_clipped_{suffix}"].mean())}


def summarize(d: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    records = []
    for key, g in d.groupby(fields, sort=True, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        for nominal in (0.8, 0.9):
            records.append({**dict(zip(fields, key)), "nominal_coverage": nominal, **interval_metric(g, nominal)})
    return pd.DataFrame(records)


def point_summary(d: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    rows = []
    for key, g in d.groupby(fields, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        rows.append({**dict(zip(fields, key)), **point_metric(g.actual.to_numpy(dtype=float), g.prediction.to_numpy(dtype=float))})
    return pd.DataFrame(rows)


def bootstrap_week_blocks(test: pd.DataFrame, replicates: int = 400) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    records = []
    for (protocol, family), g in test.groupby(["protocol", "family"]):
        g = g.loc[g.interval_availability_status.eq("available")].copy()
        g["week_start"] = g.target_date - pd.to_timedelta(g.target_date.dt.dayofweek, unit="D")
        for nominal, suffix in ((0.8, "80"), (0.9, "90")):
            g["hit"] = g.actual.ge(g[f"lower_{suffix}"]) & g.actual.le(g[f"upper_{suffix}"])
            blocks = g.groupby("week_start").hit.agg(["sum", "count"]).to_numpy(dtype=float)
            samples = rng.integers(0, len(blocks), size=(replicates, len(blocks)))
            chosen = blocks[samples]
            rates = chosen[:, :, 0].sum(axis=1)/chosen[:, :, 1].sum(axis=1)
            records.append({"protocol": protocol, "family": family, "nominal_coverage": nominal, "calendar_week_blocks": len(blocks), "bootstrap_replicates": replicates, "coverage_ci_low": float(np.quantile(rates, .025)), "coverage_ci_high": float(np.quantile(rates, .975))})
    return pd.DataFrame(records)


def matched_protocol_comparison(test: pd.DataFrame, replicates: int = 400) -> pd.DataFrame:
    keys = ["series_id", "forecast_origin", "horizon", "target_date"]
    a = test.loc[test.protocol.eq("recent_data"), keys + ["family", "actual", "interval_availability_status", "lower_90", "upper_90", "prediction"]]
    b = test.loc[test.protocol.eq("publication_aware"), keys + ["actual", "interval_availability_status", "lower_90", "upper_90", "prediction"]]
    paired = a.merge(b, on=keys, validate="one_to_one", suffixes=("_a", "_b"))
    if len(paired) != len(a) or not np.array_equal(paired.actual_a, paired.actual_b):
        raise ValueError("Protocol comparison must use identical outcomes")
    paired = paired.loc[paired.interval_availability_status_a.eq("available") & paired.interval_availability_status_b.eq("available")].copy()
    paired["hit_a"] = paired.actual_a.between(paired.lower_90_a, paired.upper_90_a)
    paired["hit_b"] = paired.actual_b.between(paired.lower_90_b, paired.upper_90_b)
    paired["width_a"] = paired.upper_90_a-paired.lower_90_a
    paired["width_b"] = paired.upper_90_b-paired.lower_90_b
    paired["week_start"] = paired.target_date - pd.to_timedelta(paired.target_date.dt.dayofweek, unit="D")
    rng = np.random.default_rng(42)
    results = []
    for family, g in paired.groupby("family"):
        blocks = g.groupby("week_start")[["hit_a", "hit_b", "width_a", "width_b"]].sum().to_numpy(dtype=float)
        counts = g.groupby("week_start").size().to_numpy(dtype=float)
        picks = rng.integers(0, len(blocks), size=(replicates, len(blocks)))
        sampled = blocks[picks].sum(axis=1)
        n = counts[picks].sum(axis=1)
        coverage_diff = (sampled[:,1]-sampled[:,0])/n
        results.append({"family": family, "matched_forecasts": len(g), "matched_target_dates": g.target_date.nunique(), "a_coverage90": float(g.hit_a.mean()), "b_coverage90": float(g.hit_b.mean()), "b_minus_a_coverage90": float(g.hit_b.mean()-g.hit_a.mean()), "coverage_difference_ci_low": float(np.quantile(coverage_diff,.025)), "coverage_difference_ci_high": float(np.quantile(coverage_diff,.975)), "a_average_width90": float(g.width_a.mean()), "b_average_width90": float(g.width_b.mean()), "bootstrap_calendar_week_blocks": len(blocks), "bootstrap_replicates": replicates})
    return pd.DataFrame(results)


def candidate_comparison(policy: dict, diagnostic: pd.DataFrame) -> pd.DataFrame:
    rows = []
    base = diagnostic.drop(columns=[c for c in diagnostic.columns if c.startswith(("lower_", "upper_", "calibration_", "interval_availability_"))], errors="ignore")
    for method in ("U0_series_absolute", "U1_series_horizon", "U2_family_horizon_scaled"):
        changed = copy.deepcopy(policy)
        changed["fallback_order"] = [method]
        evaluated = apply_policy(base, changed, "diagnostic_2024")
        s = summarize(evaluated, ["protocol", "family"])
        s.insert(0, "method", method)
        rows.append(s)
    return pd.concat(rows, ignore_index=True)


def robustness(policy: dict, test: pd.DataFrame) -> pd.DataFrame:
    base = test.drop(columns=[c for c in test.columns if c.startswith(("lower_", "upper_", "calibration_", "interval_availability_"))], errors="ignore")
    rows = []
    for method in ("U0_series_absolute", "U1_series_horizon", "U2_family_horizon_scaled"):
        changed = copy.deepcopy(policy)
        changed["fallback_order"] = [method]
        evaluated = apply_policy(base, changed, "locked_2025")
        s = summarize(evaluated, ["protocol", "family"])
        s.insert(0, "sensitivity", "method_" + method)
        rows.append(s)
    # Same U1 rule, shorter Jan-Apr source-available calibration window. Retrospective only.
    changed = copy.deepcopy(policy)
    validation = champion_rows("validation")
    frames = [calibration_rows(validation, p, "2024-01-01", "2024-04-30", "2025-01-01") for p in ("recent_data", "publication_aware")]
    changed["phases"]["locked_2025"]["quantiles"] = quantile_records(pd.concat(frames, ignore_index=True), "2025-01-01", "2024-04-30")
    evaluated = apply_policy(base, changed, "locked_2025")
    s = summarize(evaluated, ["protocol", "family"])
    s.insert(0, "sensitivity", "shorter_Jan_Apr_calibration_U1")
    rows.append(s)
    return pd.concat(rows, ignore_index=True)


def run() -> dict:
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    intervals = pd.read_parquet(OUT / "forecast_intervals.parquet")
    intervals["family"] = np.where(intervals.series_id.str.startswith("mta_"), "station", "airport")
    summarize(intervals, ["interval_phase", "protocol", "family"]).to_csv(OUT / "interval_metrics.csv", index=False)
    summarize(intervals, ["interval_phase", "protocol", "series_id"]).to_csv(OUT / "interval_metrics_by_series.csv", index=False)
    summarize(intervals, ["interval_phase", "protocol", "family", "horizon"]).to_csv(OUT / "interval_metrics_by_horizon.csv", index=False)
    test = intervals.loc[intervals.interval_phase.eq("locked_2025")]
    points = point_summary(test, ["protocol", "family", "horizon"])
    interval90 = summarize(test, ["protocol", "family", "horizon"])
    interval90 = interval90.loc[interval90.nominal_coverage.eq(0.9)]
    points.merge(interval90, on=["protocol", "family", "horizon"], validate="one_to_one", suffixes=("_point", "_interval")).to_csv(OUT / "horizon_reliability.csv", index=False)
    holiday = []
    masks = period_masks(intervals)
    masks["christmas_eve"] = intervals.target_date.dt.month.eq(12) & intervals.target_date.dt.day.eq(24)
    masks["new_year_eve"] = intervals.target_date.dt.month.eq(12) & intervals.target_date.dt.day.eq(31)
    for period, mask in masks.items():
        if period == "all":
            continue
        subset = intervals.loc[mask]
        if subset.empty:
            continue
        table = summarize(subset, ["interval_phase", "protocol", "series_id"])
        table.insert(0, "period", period)
        table["complete_15_day_window"] = period == "thanksgiving_15" and True if period.endswith("_15") else pd.NA
        if period in ("christmas_15", "new_year_15"):
            table["complete_15_day_window"] = False
        holiday.append(table)
    pd.concat(holiday, ignore_index=True).to_csv(OUT / "holiday_interval_metrics.csv", index=False)
    holiday_points = []
    for period, mask in masks.items():
        if period == "all" or not mask.any():
            continue
        table = point_summary(intervals.loc[mask], ["interval_phase", "protocol", "series_id"])
        table.insert(0, "period", period)
        holiday_points.append(table)
    pd.concat(holiday_points, ignore_index=True).to_csv(OUT / "holiday_point_metrics.csv", index=False)
    alerts = pd.read_parquet(OUT / "demand_alerts.parquet")
    high = intervals.merge(alerts[["interval_phase"] + ["protocol", "series_id", "forecast_origin", "horizon", "target_date", "high_demand_actual"]], on=["interval_phase", "protocol", "series_id", "forecast_origin", "horizon", "target_date"], validate="one_to_one")
    high = high.loc[high.high_demand_actual.notna()].copy()
    high["demand_class"] = np.where(high.high_demand_actual.astype(bool), "high", "normal")
    summarize(high, ["interval_phase", "protocol", "family", "demand_class"]).to_csv(OUT / "interval_metrics_by_demand_class.csv", index=False)
    bootstrap_week_blocks(test).to_csv(OUT / "interval_coverage_block_bootstrap.csv", index=False)
    matched_protocol_comparison(test).to_csv(OUT / "matched_protocol_intervals.csv", index=False)
    diagnostic = intervals.loc[intervals.interval_phase.eq("diagnostic_2024")]
    candidate_comparison(policy, diagnostic).to_csv(OUT / "interval_method_comparison.csv", index=False)
    robustness(policy, test).to_csv(OUT / "robustness_comparisons.csv", index=False)
    return {"interval_rows": len(intervals), "test_interval_available": int(test.interval_availability_status.eq("available").sum()), "test_interval_missing": int(test.interval_availability_status.ne("available").sum()), "method_comparison_period": "2024-10-01 through 2024-12-31; descriptive", "bootstrap": "400 calendar-week block replicates"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
