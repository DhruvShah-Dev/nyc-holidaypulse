"""Phase 8 historical reporting exports; never creates a future forecast."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from build_forecast_features import ROOT, available_on, calendar_features, load_targets, policy_config
from calibrate_intervals import KEY, OUT as ORIGINAL, apply_policy, build_policy, champion_rows, sha256
from evaluate_demand_alerts import alert_metrics
from evaluate_intervals import summarize

OUT = ROOT / "data/reporting"
V2 = ROOT / "data/forecasts/reliability_availability_v2"
AUDIT = ROOT / "data/validation"
PHASES = {"diagnostic_2024": ("2024-01-01", "2024-04-30", "2024-10-01"),
          "locked_2025": ("2024-01-01", "2024-12-31", "2025-01-01")}


def write_parquet(name: str, frame: pd.DataFrame) -> None:
    frame.to_parquet(OUT / name, index=False)


def json_write(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def audit_and_correct() -> tuple[pd.DataFrame, dict]:
    """Audit each candidate against source-release and prediction-issue cutoffs."""
    AUDIT.mkdir(parents=True, exist_ok=True)
    V2.mkdir(parents=True, exist_ok=True)
    validation = champion_rows("validation")
    targets = load_targets()
    records = []
    accepted_keys = set()
    for phase, (start, end, cutoff) in PHASES.items():
        for protocol in ("recent_data", "publication_aware"):
            t = targets.copy()
            t["label_available_on"] = t.apply(available_on, axis=1, args=(protocol, policy_config()))
            t = t.rename(columns={"service_date": "target_date"})
            t = t[["series_id", "target_date", "source", "required_source_partitions", "label_available_on", "coverage_status"]]
            d = validation.loc[validation.protocol.eq(protocol) & validation.target_date.between(start, end)].merge(
                t, on=["series_id", "target_date"], validate="many_to_one", suffixes=("", "_target"))
            d["phase"] = phase
            d["calibration_cutoff"] = pd.Timestamp(cutoff)
            d["label_by_cutoff"] = d.label_available_on.le(cutoff) & d.coverage_status_target.ne("partial")
            d["model_fit_by_issue"] = d.model_fit_date.isna() | d.model_fit_date.le(d.forecast_origin)
            d["training_cutoff_by_issue"] = d.train_cutoff_date.isna() | d.train_cutoff_date.le(d.forecast_origin)
            d["reference_by_issue"] = d.reference_available_on.isna() | d.reference_available_on.le(d.forecast_origin)
            d["residual_eligible"] = d.label_by_cutoff & d.model_fit_by_issue & d.training_cutoff_by_issue & d.reference_by_issue & d.label_eligible & d.actual.notna() & d.prediction.notna()
            d["absolute_residual"] = (d.actual-d.prediction).abs()
            records.append(d[["phase", *KEY, "source", "required_source_partitions", "coverage_status_target", "selected_model", "model_fit_date", "train_cutoff_date", "reference_available_on", "label_available_on", "calibration_cutoff", "actual", "prediction", "absolute_residual", "label_by_cutoff", "model_fit_by_issue", "training_cutoff_by_issue", "reference_by_issue", "residual_eligible"]])
            accepted_keys.update(tuple(x) for x in d.loc[d.residual_eligible, KEY].itertuples(index=False, name=None))
    audit = pd.concat(records, ignore_index=True)
    audit.to_parquet(AUDIT / "phase8_calibration_observation_audit.parquet", index=False)
    # A validation row can occur in both phases; retain it if issue-feasible in either.
    safe = validation.loc[[tuple(x) in accepted_keys for x in validation[KEY].itertuples(index=False, name=None)]].copy()
    original_policy = json.loads((ORIGINAL / "calibration_policy.json").read_text(encoding="utf-8"))
    policy = build_policy(safe)
    policy["revision"] = "availability_v2"
    policy["supersedes_sha256"] = sha256(ORIGINAL / "calibration_policy.json")
    policy["correction"] = "Excluded predictions with model fit or training cutoff after forecast origin; source labels checked per observation."
    json_write(V2 / "calibration_policy_v2.json", policy)
    diagnostic = validation.loc[validation.target_date.between("2024-10-01", "2024-12-31")].copy()
    diagnostic["interval_phase"] = "diagnostic_2024"
    test = champion_rows("test")
    test["interval_phase"] = "locked_2025"
    intervals = pd.concat([apply_policy(diagnostic, policy, "diagnostic_2024"), apply_policy(test, policy, "locked_2025")], ignore_index=True)
    intervals["point_issue_feasible"] = (intervals.model_fit_date.isna() | intervals.model_fit_date.le(intervals.forecast_origin)) & (intervals.train_cutoff_date.isna() | intervals.train_cutoff_date.le(intervals.forecast_origin)) & (intervals.reference_available_on.isna() | intervals.reference_available_on.le(intervals.forecast_origin))
    intervals.to_parquet(V2 / "forecast_intervals_v2.parquet", index=False)
    thresholds = pd.read_csv(ORIGINAL / "high_demand_thresholds.csv", parse_dates=["reference_max_target_date", "latest_label_available_on", "fit_cutoff"])
    alerts = intervals.copy()
    alerts["day_of_week"] = alerts.target_date.dt.dayofweek
    alerts = alerts.merge(thresholds, on=["interval_phase", "protocol", "series_id", "day_of_week", "holiday_season"], validate="many_to_one")
    early = alerts.forecast_origin.lt(alerts.fit_cutoff)
    alerts.loc[early, "threshold"] = np.nan
    alerts["threshold_availability_status"] = np.where(early, "threshold_not_yet_available_at_issue", "available")
    eligible = alerts.threshold.notna() & alerts.interval_availability_status.eq("available") & alerts.point_issue_feasible
    for name, value in (("high_demand_actual", alerts.actual.gt(alerts.threshold)), ("point_alert", alerts.prediction.gt(alerts.threshold)), ("upper90_alert", alerts.upper_90.gt(alerts.threshold)), ("lower90_alert", alerts.lower_90.gt(alerts.threshold))):
        alerts[name] = pd.Series(np.where(eligible, value, pd.NA), dtype="boolean")
    alerts.to_parquet(V2 / "demand_alerts_v2.parquet", index=False)
    summarize(intervals, ["interval_phase", "protocol", "family"]).to_csv(V2 / "interval_metrics_v2.csv", index=False)
    one = alerts.loc[alerts.horizon.eq(7)]
    alert_metrics(one, ["interval_phase", "protocol", "source_category"]).to_csv(V2 / "demand_alert_metrics_v2.csv", index=False)
    old = pd.read_parquet(ORIGINAL / "forecast_intervals.parquet")
    joined = intervals[KEY + ["lower_80", "upper_80", "lower_90", "upper_90"]].merge(old[KEY + ["lower_80", "upper_80", "lower_90", "upper_90"]], on=KEY, validate="one_to_one", suffixes=("_v2", "_v1"))
    changed = np.zeros(len(joined), dtype=bool)
    for bound in ("lower_80", "upper_80", "lower_90", "upper_90"):
        changed |= ~np.isclose(joined[f"{bound}_v2"], joined[f"{bound}_v1"], equal_nan=True)
    delta = joined.loc[changed].copy()
    delta.to_parquet(V2 / "interval_bound_changes_v1_to_v2.parquet", index=False)
    old_alert = pd.read_parquet(ORIGINAL / "demand_alerts.parquet")
    compare = alerts[KEY + ["point_alert", "upper90_alert", "lower90_alert"]].merge(old_alert[KEY + ["point_alert", "upper90_alert", "lower90_alert"]], on=KEY, validate="one_to_one", suffixes=("_v2", "_v1"))
    alert_changed = pd.Series(False, index=compare.index)
    for col in ("point_alert", "upper90_alert", "lower90_alert"):
        alert_changed |= ~(compare[f"{col}_v2"].eq(compare[f"{col}_v1"]) | (compare[f"{col}_v2"].isna() & compare[f"{col}_v1"].isna())).fillna(False)
    compare.loc[alert_changed].to_parquet(V2 / "alert_changes_v1_to_v2.parquet", index=False)
    summary = {"candidate_rows": len(audit), "accepted_residual_rows_by_phase": audit.groupby("phase").residual_eligible.sum().astype(int).to_dict(), "future_fit_rows_by_phase": audit.groupby("phase").model_fit_by_issue.apply(lambda s: int((~s).sum())).to_dict(), "future_training_cutoff_rows": int((~audit.training_cutoff_by_issue).sum()), "source_unreleased_rows_by_phase_protocol": audit.groupby(["phase", "protocol"]).label_by_cutoff.apply(lambda s: int((~s).sum())).to_dict(), "changed_interval_rows": int(changed.sum()), "changed_alert_rows": int(alert_changed.sum()), "2025_point_issue_infeasible_rows": int((intervals.interval_phase.eq("locked_2025") & ~intervals.point_issue_feasible).sum()), "original_policy_sha256": policy["supersedes_sha256"], "corrected_policy_sha256": sha256(V2 / "calibration_policy_v2.json")}
    summary["source_unreleased_rows_by_phase_protocol"] = {"|".join(k): v for k, v in summary["source_unreleased_rows_by_phase_protocol"].items()}
    json_write(AUDIT / "phase8_calibration_audit_summary.json", summary)
    return alerts, summary


def holiday_membership(dates: pd.Series) -> pd.DataFrame:
    """One row per date/holiday window, using actual civil dates."""
    rows = []
    for year in range(2022, 2027):
        nov = pd.Timestamp(year=year, month=11, day=1)
        thanksgiving = nov + pd.Timedelta(days=(3 - nov.dayofweek) % 7 + 21)
        events = [("thanksgiving", thanksgiving, 7), ("christmas", pd.Timestamp(year, 12, 25), 7), ("new_year", pd.Timestamp(year + 1, 1, 1), 7)]
        for name, center, radius in events:
            for relative in range(-radius, radius + 1):
                day = center + pd.Timedelta(days=relative)
                rows.append((day, year, name, relative, center, center - pd.Timedelta(days=radius), center + pd.Timedelta(days=radius)))
        for day in pd.date_range(pd.Timestamp(year, 11, 15), pd.Timestamp(year + 1, 1, 7)):
            rows.append((day, year, "holiday_season", (day - pd.Timestamp(year, 11, 15)).days, pd.NaT, pd.Timestamp(year, 11, 15), pd.Timestamp(year + 1, 1, 7)))
    return pd.DataFrame(rows, columns=["target_date", "season_year", "holiday", "relative_day", "holiday_date", "window_start", "window_end"])


def metrics(g: pd.DataFrame) -> dict:
    e = g.actual - g.prediction
    n = len(g)
    available = g.interval_availability_status.eq("available") & g.lower_90.notna()
    a = g.loc[available]
    return {"forecast_rows": n, "unique_target_dates": int(g.target_date.nunique()), "wape": float(e.abs().sum() / g.actual.sum()) if g.actual.sum() else np.nan, "mae": float(e.abs().mean()), "rmse": float(np.sqrt((e ** 2).mean())), "mean_forecast_bias": float((g.prediction - g.actual).mean()), "forecast_coverage": float(g.prediction.notna().mean()), "interval_coverage_90": float(a.actual.between(a.lower_90, a.upper_90).mean()) if len(a) else np.nan, "average_interval_width_90": float((a.upper_90-a.lower_90).mean()) if len(a) else np.nan, "interval_rows": len(a)}


def group_metrics(d: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame([{**dict(zip(columns, key if isinstance(key, tuple) else (key,))), **metrics(g)} for key, g in d.groupby(columns, sort=True, dropna=False)])


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    alerts, audit = audit_and_correct()
    cal = calendar_features()
    dates = cal.rename(columns={"target_date": "date"})
    write_parquet("dim_date.parquet", dates)
    targets = load_targets().rename(columns={"service_date": "target_date", "target_value": "actual_demand"})
    series = targets.sort_values("target_date").drop_duplicates("series_id")[["series_id", "source", "area", "airport_zone_id", "station_complex_id", "direction_feature", "target_unit"]]
    write_parquet("dim_series.parquet", series)
    write_parquet("fact_historical_demand.parquet", targets)
    forecast_cols = KEY + ["target_split", "source_category", "target_unit", "actual", "prediction", "selected_model", "model_fit_date", "train_cutoff_date", "training_rows", "feature_availability_status", "last_observation_available_date", "reference_date", "reference_available_on", "coverage_status", "quality_flag", "source_policy", "issue_timestamp_ny", "point_issue_feasible"]
    forecast = alerts[forecast_cols].copy()
    forecast["forecast_error"] = forecast.prediction - forecast.actual
    forecast["absolute_error"] = forecast.forecast_error.abs()
    forecast["squared_error"] = forecast.forecast_error ** 2
    write_parquet("fact_historical_forecasts.parquet", forecast)
    interval_cols = KEY + ["interval_phase", "interval_availability_status", "calibration_method", "calibration_cutoff", "calibration_sample_rows", "calibration_sample_target_dates", "lower_80", "upper_80", "lower_90", "upper_90", "lower_clipped_80", "lower_clipped_90", "point_issue_feasible"]
    uncertainty = alerts[interval_cols].copy()
    for suffix in ("80", "90"):
        uncertainty[f"interval_hit_{suffix}"] = pd.Series(np.where(uncertainty[f"lower_{suffix}"].notna(), alerts.actual.between(alerts[f"lower_{suffix}"], alerts[f"upper_{suffix}"]), pd.NA), dtype="boolean")
        uncertainty[f"interval_width_{suffix}"] = uncertainty[f"upper_{suffix}"] - uncertainty[f"lower_{suffix}"]
    write_parquet("fact_forecast_uncertainty.parquet", uncertainty)
    # Origin-specific reference: matching weekday and holiday-season, falling back to weekday.
    refs = []
    for protocol in ("recent_data", "publication_aware"):
        t = load_targets()
        t["available_on"] = t.apply(available_on, axis=1, args=(protocol, policy_config()))
        t = t.rename(columns={"service_date": "target_date", "target_value": "actual_demand"})
        t = t.merge(cal[["target_date", "day_of_week", "holiday_season"]], on="target_date", validate="many_to_one")
        refs.append(t.assign(protocol=protocol))
    history = pd.concat(refs, ignore_index=True)
    planning = alerts[KEY + ["interval_phase", "prediction", "actual", "lower_90", "upper_90", "interval_availability_status", "point_issue_feasible", "target_unit", "source_category", "selected_model", "holiday_season"]].copy()
    planning["day_of_week"] = planning.target_date.dt.dayofweek
    ref_map = {(p, s): g for (p, s), g in history.groupby(["protocol", "series_id"])}
    results = []
    for r in planning.itertuples(index=False):
        h = ref_map[(r.protocol, r.series_id)]
        h = h.loc[h.target_date.lt(r.forecast_origin) & h.available_on.le(r.forecast_origin) & h.coverage_status.ne("partial") & h.day_of_week.eq(r.day_of_week)]
        same = h.loc[h.holiday_season.eq(r.holiday_season)]
        chosen = same if len(same) >= 12 else h
        values = chosen.actual_demand.to_numpy(dtype=float)
        if len(values) < 12:
            results.append((np.nan, np.nan, np.nan, 0, pd.NaT, "insufficient_reference", np.nan))
        else:
            med = float(np.median(values))
            q25, q50, q75, q90 = np.quantile(values, [.25, .5, .75, .9])
            percentile = float(np.mean(values <= r.prediction))
            results.append((med, q75, q90, len(values), chosen.available_on.max(), "weekday_x_season" if len(same) >= 12 else "weekday", percentile))
    planning[["reference_median", "reference_p75", "reference_p90", "reference_rows", "reference_latest_available_on", "reference_rule", "forecast_historical_percentile"]] = pd.DataFrame(results, index=planning.index)
    planning["forecast_demand_index"] = np.where(planning.reference_median.gt(0), 100 * planning.prediction / planning.reference_median, np.nan)
    pct = planning.forecast_historical_percentile
    planning["demand_tier"] = np.select([pct.isna(), pct.lt(.25), pct.lt(.75), pct.lt(.9)], ["unavailable", "below_typical", "typical", "elevated"], default="unusually_high")
    planning["relative_interval_width_90"] = np.where(planning.prediction.gt(0), (planning.upper_90-planning.lower_90)/planning.prediction, np.nan)
    # The uncertainty criterion is fixed in advance; review flags are descriptive.
    planning["review_flag"] = (planning.demand_tier.isin(["elevated", "unusually_high"]) & planning.relative_interval_width_90.ge(.25) & planning.point_issue_feasible & planning.interval_availability_status.eq("available"))
    planning["review_status"] = np.where(planning.interval_availability_status.ne("available") | ~planning.point_issue_feasible | planning.reference_rows.eq(0), "unavailable", np.where(planning.review_flag, "review", "no_review"))
    planning["actual_above_reference_p75"] = planning.actual.gt(planning.reference_p75)
    write_parquet("fact_planning_indicators.parquet", planning)
    base = forecast.merge(uncertainty.drop(columns="point_issue_feasible"), on=KEY, validate="one_to_one").merge(planning[KEY + ["forecast_demand_index", "reference_median", "demand_tier", "review_status"]], on=KEY, validate="one_to_one")
    windows = holiday_membership(targets.target_date)
    holiday_actuals = targets.merge(windows, on="target_date", validate="many_to_many")
    holiday_actuals["complete_window"] = holiday_actuals.window_start.ge(targets.target_date.min()) & holiday_actuals.window_end.le(targets.target_date.max())
    write_parquet("holiday_historical_actuals.parquet", holiday_actuals)
    holiday = base.merge(windows, on="target_date", validate="many_to_many")
    first, last = targets.target_date.min(), targets.target_date.max()
    holiday["complete_window"] = holiday.window_start.ge(first) & holiday.window_end.le(last)
    holiday["evaluated_test_window_complete"] = holiday.complete_window & holiday.window_start.ge(pd.Timestamp("2025-01-01")) & holiday.window_end.le(pd.Timestamp("2025-12-31"))
    write_parquet("holiday_forecast_analysis.parquet", holiday)
    test = base.loc[base.target_split.eq("test") & base.horizon.eq(7)].copy()
    test["family"] = test.source_category
    summary = group_metrics(test, ["protocol", "family"])
    summary.to_csv(OUT / "forecast_performance_summary.csv", index=False)
    group_metrics(base.loc[base.target_split.eq("test")], ["protocol", "source_category", "horizon"]).to_csv(OUT / "forecast_horizon_summary.csv", index=False)
    group_metrics(test, ["protocol", "series_id"]).to_csv(OUT / "forecast_series_summary.csv", index=False)
    interval = summarize(alerts.loc[alerts.interval_phase.eq("locked_2025") & alerts.horizon.eq(7)], ["protocol", "source_category"])
    interval.to_csv(OUT / "forecast_interval_summary.csv", index=False)
    htest = holiday.loc[holiday.target_split.eq("test") & holiday.horizon.eq(7) & holiday.evaluated_test_window_complete]
    group_metrics(htest, ["protocol", "holiday", "relative_day"]).to_csv(OUT / "holiday_performance_summary.csv", index=False)
    planning_summary = test.merge(planning[KEY + ["demand_tier", "review_status", "actual_above_reference_p75"]], on=KEY, validate="one_to_one", suffixes=("", "_planning")) if "demand_tier" not in test else test.merge(planning[KEY + ["actual_above_reference_p75"]], on=KEY, validate="one_to_one")
    tier = planning_summary.groupby(["protocol", "source_category", "demand_tier"], dropna=False).agg(forecasts=("prediction", "size"), observed_above_p75=("actual_above_reference_p75", "sum")).reset_index()
    tier["frequency"] = tier.forecasts / tier.groupby(["protocol", "source_category"]).forecasts.transform("sum")
    tier.to_csv(OUT / "demand_tier_summary.csv", index=False)
    reviews = planning_summary.loc[planning_summary.review_status.ne("unavailable")].copy()
    records = []
    for (protocol, family), g in reviews.groupby(["protocol", "source_category"]):
        pred = g.review_status.eq("review")
        truth = g.actual_above_reference_p75
        tp = int((pred & truth).sum()); fp = int((pred & ~truth).sum()); fn = int((~pred & truth).sum())
        records.append({"protocol": protocol, "source_category": family, "eligible_forecasts": len(g), "review_forecasts": int(pred.sum()), "review_frequency": float(pred.mean()), "precision_against_observed_above_p75": tp/(tp+fp) if tp+fp else np.nan, "recall_against_observed_above_p75": tp/(tp+fn) if tp+fn else np.nan, "tp": tp, "fp": fp, "fn": fn})
    pd.DataFrame(records).to_csv(OUT / "planning_review_summary.csv", index=False)
    examples = holiday.loc[holiday.target_split.eq("test") & holiday.horizon.eq(7) & holiday.holiday.isin(["thanksgiving", "christmas", "new_year"]) & holiday.target_date.dt.year.eq(2025) & holiday.point_issue_feasible].copy()
    examples = examples.loc[examples.holiday.eq("thanksgiving") | (examples.holiday.eq("christmas") & examples.target_date.dt.strftime("%m-%d").isin(["12-24", "12-25"])) | (examples.holiday.eq("new_year") & examples.target_date.dt.strftime("%m-%d").eq("12-31"))]
    examples = examples.sort_values("absolute_error", ascending=False)
    selected = []
    for _, group in examples.groupby(["protocol", "holiday", "source_category"], sort=True):
        selected.append(group.iloc[[0]].assign(example_selection="largest_absolute_error"))
        selected.append(group.iloc[[len(group)//2]].assign(example_selection="median_rank_absolute_error"))
    picks = pd.concat(selected, ignore_index=True)
    picks[KEY + ["holiday", "season_year", "source_category", "target_unit", "complete_window", "evaluated_test_window_complete", "example_selection", "selected_model", "prediction", "actual", "forecast_error", "lower_90", "upper_90", "forecast_demand_index", "absolute_error"]].to_csv(OUT / "historical_forecast_examples.csv", index=False)
    counts = {p.stem: len(pd.read_parquet(p)) for p in sorted(OUT.glob("*.parquet"))}
    metadata = {"build_scope": "historical retrospective only", "fixed_business_horizon_days": 7, "forecast_key": KEY, "protocols": ["recent_data", "publication_aware"], "interval_policy_version": "availability_v2", "interval_policy_sha256": sha256(V2 / "calibration_policy_v2.json"), "frozen_champion_sha256": sha256(ROOT / "data/forecasts/advanced/selected_comparison_predictions.parquet"), "audit": audit, "row_counts": counts}
    json_write(OUT / "reporting_metadata.json", metadata)
    return metadata


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, default=str))
