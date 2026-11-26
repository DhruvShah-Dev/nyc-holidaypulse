"""Reconcile Phase 8 exports to frozen inputs and issue-time rules."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from build_forecast_features import ROOT, available_on, calendar_features, load_targets, policy_config
from build_forecast_reporting import AUDIT, KEY, OUT, V2, group_metrics
from calibrate_intervals import champion_rows


def run() -> dict:
    checks: list[str] = []

    def check(name: str, condition: bool) -> None:
        if not bool(condition):
            raise AssertionError(name)
        checks.append(name)

    demand = pd.read_parquet(OUT / "fact_historical_demand.parquet")
    forecast = pd.read_parquet(OUT / "fact_historical_forecasts.parquet")
    uncertainty = pd.read_parquet(OUT / "fact_forecast_uncertainty.parquet")
    planning = pd.read_parquet(OUT / "fact_planning_indicators.parquet")
    holiday = pd.read_parquet(OUT / "holiday_forecast_analysis.parquet")
    holiday_actuals = pd.read_parquet(OUT / "holiday_historical_actuals.parquet")
    audit = pd.read_parquet(AUDIT / "phase8_calibration_observation_audit.parquet")
    source = champion_rows("test")
    source = pd.concat([source, champion_rows("validation").loc[lambda d: d.target_date.between("2024-10-01", "2024-12-31")]], ignore_index=True)
    original = load_targets().rename(columns={"service_date": "target_date"})
    check("eight series", demand.series_id.nunique() == 8 and forecast.series_id.nunique() == 8)
    check("two protocols", set(forecast.protocol) == {"recent_data", "publication_aware"})
    check("unique keys", all(not d.duplicated(KEY).any() for d in (forecast, uncertainty, planning)))
    check("date arithmetic", (forecast.target_date == forecast.forecast_origin + pd.to_timedelta(forecast.horizon-1, unit="D")).all())
    joined = demand.merge(original[["series_id", "target_date", "target_value", "coverage_status"]], on=["series_id", "target_date"], validate="one_to_one", suffixes=("", "_source"))
    check("actual source reconciliation", len(joined) == len(original) and np.allclose(joined.actual_demand, joined.target_value) and joined.coverage_status.equals(joined.coverage_status_source))
    merged = forecast.merge(source[KEY + ["prediction", "actual", "selected_model"]], on=KEY, validate="one_to_one", suffixes=("", "_source"))
    check("frozen forecast preservation", len(merged) == len(forecast) and np.allclose(merged.prediction, merged.prediction_source) and np.allclose(merged.actual, merged.actual_source) and merged.selected_model.equals(merged.selected_model_source))
    corrected = pd.read_parquet(V2 / "forecast_intervals_v2.parquet")
    i = uncertainty.merge(corrected[KEY + ["lower_80", "upper_80", "lower_90", "upper_90"]], on=KEY, validate="one_to_one", suffixes=("", "_source"))
    check("correct interval joins", len(i) == len(forecast) and all(np.allclose(i[c], i[c + "_source"], equal_nan=True) for c in ("lower_80", "upper_80", "lower_90", "upper_90")))
    a = uncertainty.loc[uncertainty.interval_availability_status.eq("available")]
    check("valid nested bounds", (a.lower_90.le(a.lower_80) & a.lower_80.le(a.upper_80) & a.upper_80.le(a.upper_90) & a.lower_90.ge(0)).all())
    check("missing intervals null", uncertainty.loc[uncertainty.interval_availability_status.ne("available"), ["lower_80", "upper_80", "lower_90", "upper_90"]].isna().all().all())
    check("calibration labels available", audit.loc[audit.residual_eligible].label_available_on.le(audit.loc[audit.residual_eligible].calibration_cutoff).all())
    check("calibration residual arithmetic", np.allclose(audit.absolute_residual, (audit.actual-audit.prediction).abs()))
    check("calibration predictions available", (audit.loc[audit.residual_eligible, ["model_fit_by_issue", "training_cutoff_by_issue", "reference_by_issue"]].all().all()))
    check("late 2024 TLC excluded in B", not audit.loc[audit.protocol.eq("publication_aware") & audit.source.eq("TLC") & audit.target_date.ge("2024-08-01") & audit.phase.eq("locked_2025"), "residual_eligible"].any())
    check("future fitted historical residual regression", len(audit.loc[audit.phase.eq("locked_2025") & ~audit.model_fit_by_issue]) == 147 and not audit.loc[~audit.model_fit_by_issue, "residual_eligible"].any())
    check("historical point issue feasibility isolated", (forecast.loc[~forecast.point_issue_feasible, "target_date"].dt.year.eq(2025)).all() and len(forecast.loc[~forecast.point_issue_feasible]) == 147)
    check("error arithmetic", np.allclose(forecast.forecast_error, forecast.prediction-forecast.actual) and np.allclose(forecast.absolute_error, forecast.forecast_error.abs()))
    summary = pd.read_csv(OUT / "forecast_performance_summary.csv")
    fixed = forecast.loc[forecast.target_split.eq("test") & forecast.horizon.eq(7)]
    check("fixed horizon one per date", not fixed.duplicated(["protocol", "series_id", "target_date"]).any())
    for r in summary.itertuples(index=False):
        g = fixed.loc[fixed.protocol.eq(r.protocol) & fixed.source_category.eq(r.family)]
        check(f"WAPE reconciles {r.protocol} {r.family}", np.isclose(r.wape, g.absolute_error.sum()/g.actual.sum()) and np.isclose(r.mae, g.absolute_error.mean()) and np.isclose(r.rmse, np.sqrt(g.squared_error.mean())))
    check("planning same keys", len(planning) == len(forecast))
    check("positive index denominator", planning.loc[planning.forecast_demand_index.notna(), "reference_median"].gt(0).all() and np.allclose(planning.loc[planning.forecast_demand_index.notna(), "forecast_demand_index"], 100*planning.loc[planning.forecast_demand_index.notna(), "prediction"]/planning.loc[planning.forecast_demand_index.notna(), "reference_median"]))
    check("reference before issue", planning.loc[planning.reference_rows.gt(0), "reference_latest_available_on"].le(planning.loc[planning.reference_rows.gt(0), "forecast_origin"]).all())
    sample = planning.iloc[[0, 1000, 10000, 30000, len(planning)-1]]
    target_history = load_targets().merge(calendar_features()[["target_date", "day_of_week", "holiday_season"]].rename(columns={"target_date": "service_date"}), on="service_date", validate="many_to_one")
    for r in sample.itertuples(index=False):
        h = target_history.loc[target_history.series_id.eq(r.series_id)].copy()
        h["available_on"] = h.apply(available_on, axis=1, args=(r.protocol, policy_config()))
        h = h.loc[h.service_date.lt(r.forecast_origin) & h.available_on.le(r.forecast_origin) & h.coverage_status.ne("partial") & h.day_of_week.eq(r.day_of_week)]
        same = h.loc[h.holiday_season.eq(r.holiday_season)]
        chosen = same if len(same) >= 12 else h
        check(f"reference provenance {r.protocol} {r.series_id} {r.forecast_origin.date()}", len(chosen) == r.reference_rows and np.isclose(np.median(chosen.target_value), r.reference_median) and np.isclose(np.quantile(chosen.target_value, .75), r.reference_p75))
    tiers = pd.read_csv(OUT / "demand_tier_summary.csv")
    check("tier frequencies", tiers.groupby(["protocol", "source_category"]).frequency.sum().sub(1).abs().lt(1e-10).all())
    for r in tiers.itertuples(index=False):
        g = planning.loc[planning.target_date.dt.year.eq(2025) & planning.horizon.eq(7) & planning.protocol.eq(r.protocol) & planning.source_category.eq(r.source_category) & planning.demand_tier.eq(r.demand_tier)]
        check(f"tier counts {r.protocol} {r.source_category} {r.demand_tier}", len(g) == r.forecasts)
    review = pd.read_csv(OUT / "planning_review_summary.csv")
    check("review frequencies", review.eval("review_forecasts <= eligible_forecasts").all())
    for r in review.itertuples(index=False):
        g = planning.loc[planning.target_date.dt.year.eq(2025) & planning.horizon.eq(7) & planning.protocol.eq(r.protocol) & planning.source_category.eq(r.source_category) & planning.review_status.ne("unavailable")]
        check(f"review counts {r.protocol} {r.source_category}", len(g) == r.eligible_forecasts and g.review_status.eq("review").sum() == r.review_forecasts and np.isclose(g.review_status.eq("review").mean(), r.review_frequency))
    check("holiday real dates", holiday.loc[holiday.holiday.eq("christmas") & holiday.relative_day.eq(0), "target_date"].dt.strftime("%m-%d").eq("12-25").all() and holiday.loc[holiday.holiday.eq("new_year") & holiday.relative_day.eq(0), "target_date"].dt.strftime("%m-%d").eq("01-01").all() and holiday.loc[holiday.holiday.eq("thanksgiving") & holiday.relative_day.eq(0) & holiday.season_year.eq(2025), "target_date"].dt.strftime("%Y-%m-%d").eq("2025-11-27").all())
    check("holiday actual history", set(holiday_actuals.target_date.dt.year) == {2022, 2023, 2024, 2025} and not holiday_actuals.duplicated(["series_id", "target_date", "season_year", "holiday"]).any())
    check("incomplete new year isolated", not holiday.loc[holiday.holiday.eq("new_year") & holiday.season_year.eq(2025), "evaluated_test_window_complete"].any())
    check("no join multiplication", len(forecast) == len(uncertainty) == len(planning) == len(corrected))
    check("protocol independent", all(len(g) == 25424 for _, g in forecast.groupby("protocol")))
    check("model and source metadata", forecast.selected_model.notna().all() and forecast.protocol.notna().all() and demand.quality_flag.notna().all())
    policy = json.loads((V2 / "calibration_policy_v2.json").read_text(encoding="utf-8"))
    check("frozen calibration method", policy["primary_method"] == "U1_series_horizon" and policy["fallback_order"][0] == "U1_series_horizon")
    check("no 2025 calibration labels", audit.loc[audit.residual_eligible, "target_date"].dt.year.eq(2024).all())
    meta = json.loads((OUT / "reporting_metadata.json").read_text(encoding="utf-8"))
    check("metadata hash", meta["interval_policy_sha256"] == hashlib.sha256((V2 / "calibration_policy_v2.json").read_bytes()).hexdigest())
    check("frozen champion hash", meta["frozen_champion_sha256"] == hashlib.sha256((ROOT / "data/forecasts/advanced/selected_comparison_predictions.parquet").read_bytes()).hexdigest())
    check("original interval policy preserved", meta["audit"]["original_policy_sha256"] == hashlib.sha256((ROOT / "data/forecasts/reliability/calibration_policy.json").read_bytes()).hexdigest())
    return {"passed": len(checks), "failed": 0, "checks": checks}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
