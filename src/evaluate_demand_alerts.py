"""Training-only high-demand thresholds and matched historical alert scores."""
from __future__ import annotations

import json
from math import ceil

import numpy as np
import pandas as pd

from build_forecast_features import calendar_features, load_targets
from calibrate_intervals import OUT, POLICY, KEY, source_available_labels
from evaluate_baselines import period_masks

MIN_CONTEXT = 12
MIN_WEEKDAY = 50


def reference_rows(protocol: str, phase: str) -> pd.DataFrame:
    cutoff = pd.Timestamp("2024-10-01" if phase == "diagnostic_2024" else "2025-01-01")
    cap = pd.Timestamp("2023-12-31" if phase == "diagnostic_2024" else "2024-12-31")
    t = load_targets().rename(columns={"service_date": "target_date"})
    t = t.merge(source_available_labels(protocol)[["series_id", "target_date", "label_available_on"]], on=["series_id", "target_date"], validate="one_to_one")
    t = t.loc[t.target_date.le(cap) & t.label_available_on.le(cutoff) & t.coverage_status.ne("partial")].copy()
    calendar = calendar_features()[["target_date", "holiday_season"]]
    t = t.merge(calendar, on="target_date", validate="many_to_one")
    t["day_of_week"] = t.target_date.dt.dayofweek
    return t


def threshold(values: pd.Series) -> float:
    v = np.sort(values.to_numpy(dtype=float))
    return float(v[ceil(0.9 * len(v)) - 1])


def threshold_records() -> pd.DataFrame:
    records = []
    for phase in ("diagnostic_2024", "locked_2025"):
        cutoff = "2024-10-01" if phase == "diagnostic_2024" else "2025-01-01"
        for protocol in ("recent_data", "publication_aware"):
            t = reference_rows(protocol, phase)
            for series, s in t.groupby("series_id", sort=True):
                for weekday in range(7):
                    for season in (False, True):
                        context = s.loc[s.day_of_week.eq(weekday) & s.holiday_season.eq(season)]
                        weekday_rows = s.loc[s.day_of_week.eq(weekday)]
                        if len(context) >= MIN_CONTEXT:
                            chosen, fallback = context, "weekday_x_holiday_season"
                        elif len(weekday_rows) >= MIN_WEEKDAY:
                            chosen, fallback = weekday_rows, "weekday"
                        else:
                            chosen, fallback = s, "series_all_days"
                        records.append({"interval_phase": phase, "protocol": protocol, "series_id": series, "day_of_week": weekday, "holiday_season": season, "threshold": threshold(chosen.target_value), "reference_rows": len(chosen), "reference_unique_dates": chosen.target_date.nunique(), "reference_max_target_date": str(chosen.target_date.max().date()), "latest_label_available_on": str(chosen.label_available_on.max().date()), "fit_cutoff": cutoff, "context_rule": fallback, "quantile": 0.9})
    return pd.DataFrame(records)


def alert_metrics(d: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    results = []
    for key, group in d.groupby(fields, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        for method, col in (("point_exceeds_threshold", "point_alert"), ("upper90_exceeds_threshold", "upper90_alert"), ("lower90_exceeds_threshold", "lower90_alert")):
            g = group.loc[group[col].notna() & group.high_demand_actual.notna()]
            truth = g.high_demand_actual.astype(bool).to_numpy()
            alarm = g[col].astype(bool).to_numpy()
            tp = int((truth & alarm).sum()); fp = int((~truth & alarm).sum())
            fn = int((truth & ~alarm).sum()); tn = int((~truth & ~alarm).sum())
            precision = tp / (tp + fp) if tp + fp else np.nan
            recall = tp / (tp + fn) if tp + fn else np.nan
            results.append({**dict(zip(fields, key)), "alert_method": method, "eligible_forecasts": len(g), "eligible_unique_target_dates": int(g.target_date.nunique()), "true_high_forecasts": int(truth.sum()), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": 2*precision*recall/(precision+recall) if pd.notna(precision) and pd.notna(recall) and precision+recall else np.nan, "false_positive_rate": fp/(fp+tn) if fp+tn else np.nan, "false_negative_rate": fn/(fn+tp) if fn+tp else np.nan, "alert_frequency": float(alarm.mean()) if len(alarm) else np.nan})
    return pd.DataFrame(results)


def run() -> dict:
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    if not policy["frozen_before_test_evaluation"]:
        raise ValueError("Calibration policy is not frozen")
    intervals = pd.read_parquet(OUT / "forecast_intervals.parquet")
    thresholds = threshold_records()
    thresholds.to_csv(OUT / "high_demand_thresholds.csv", index=False)
    d = intervals.copy()
    d["day_of_week"] = d.target_date.dt.dayofweek
    d = d.merge(thresholds, on=["interval_phase", "protocol", "series_id", "day_of_week", "holiday_season"], how="left", validate="many_to_one")
    premature = d.forecast_origin.lt(pd.to_datetime(d.fit_cutoff))
    d.loc[premature, "threshold"] = np.nan
    d["threshold_availability_status"] = np.where(premature, "threshold_not_yet_available_at_issue", np.where(d.threshold.notna(), "available", "insufficient_reference"))
    eligible = d.threshold.notna() & d.interval_availability_status.eq("available")
    d["high_demand_actual"] = pd.Series(np.where(eligible, d.actual.gt(d.threshold), pd.NA), dtype="boolean")
    d["point_alert"] = pd.Series(np.where(eligible, d.prediction.gt(d.threshold), pd.NA), dtype="boolean")
    d["upper90_alert"] = pd.Series(np.where(eligible, d.upper_90.gt(d.threshold), pd.NA), dtype="boolean")
    d["lower90_alert"] = pd.Series(np.where(eligible, d.lower_90.gt(d.threshold), pd.NA), dtype="boolean")
    d.to_parquet(OUT / "demand_alerts.parquet", index=False)
    unique_dates = d.sort_values("horizon").drop_duplicates(["interval_phase", "protocol", "series_id", "target_date"])
    unique_family = alert_metrics(unique_dates, ["interval_phase", "protocol", "source_category"])
    unique_series = alert_metrics(unique_dates, ["interval_phase", "protocol", "series_id"])
    horizon_metrics = alert_metrics(d.loc[d.interval_phase.eq("locked_2025")], ["interval_phase", "protocol", "source_category", "horizon"])
    unique_family["evaluation_grain"] = "one_forecast_per_target_date"
    unique_series["evaluation_grain"] = "one_forecast_per_target_date"
    horizon_metrics["evaluation_grain"] = "origin_horizon_forecast"
    metrics = pd.concat([unique_family, unique_series, horizon_metrics], ignore_index=True)
    metrics.to_csv(OUT / "demand_alert_metrics.csv", index=False)
    holiday_scores = []
    masks = period_masks(unique_dates)
    masks["christmas_eve"] = unique_dates.target_date.dt.month.eq(12) & unique_dates.target_date.dt.day.eq(24)
    masks["new_year_eve"] = unique_dates.target_date.dt.month.eq(12) & unique_dates.target_date.dt.day.eq(31)
    for period in ("thanksgiving_15", "thanksgiving_day", "christmas_eve", "christmas_day", "new_year_eve", "new_year_day", "holiday_season"):
        subset = unique_dates.loc[masks[period]]
        if subset.empty:
            continue
        table = alert_metrics(subset, ["interval_phase", "protocol", "series_id"])
        table.insert(0, "period", period)
        holiday_scores.append(table)
    pd.concat(holiday_scores, ignore_index=True).to_csv(OUT / "holiday_alert_metrics.csv", index=False)
    return {"threshold_rows": len(thresholds), "alert_rows": len(d), "eligible_test_target_dates": int(unique_dates.loc[unique_dates.interval_phase.eq("locked_2025") & unique_dates.threshold.notna()].target_date.nunique()), "methods": ["point", "upper90 risk-sensitive", "lower90 high-confidence"]}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
