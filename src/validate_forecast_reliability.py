"""Phase 7 reproducibility, origin-time, alignment, and metric checks."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from calibrate_intervals import ADV, KEY, OUT, POLICY, apply_policy, build_policy, champion_rows, sha256
from evaluate_demand_alerts import alert_metrics, threshold_records
from evaluate_intervals import interval_metric
from build_holiday_calendar import thanksgiving


def run() -> dict:
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    assert policy == build_policy(champion_rows("validation")), "Policy must derive from 2024 only"
    assert sha256(POLICY) == json.loads((OUT / "reliability_metadata.json").read_text(encoding="utf-8"))["policy_sha256"]
    assert sha256(ADV / "champion_model_policy.json") == policy["model_policy_sha256"]
    intervals = pd.read_parquet(OUT / "forecast_intervals.parquet")
    alerts = pd.read_parquet(OUT / "demand_alerts.parquet")
    assert len(intervals) == len(alerts) == 50848
    assert not intervals.duplicated(KEY + ["interval_phase"]).any()
    assert set(intervals.series_id) == {"jfk_pickup", "jfk_dropoff", "lga_pickup", "lga_dropoff", "mta_225", "mta_607", "mta_610", "mta_611"}
    assert set(intervals.protocol) == {"recent_data", "publication_aware"}
    assert intervals.horizon.between(1,7).all()
    assert (intervals.target_date-intervals.forecast_origin).dt.days.eq(intervals.horizon-1).all()
    assert intervals.label_eligible.all() and intervals.actual.notna().all()
    original = pd.read_parquet(ADV / "selected_comparison_predictions.parquet")
    original = original.loc[original.comparison_type.eq("selected_champion")]
    matched = intervals.merge(original[KEY + ["target_split", "actual", "prediction", "selected_model", "model_fit_date", "train_cutoff_date"]], on=KEY + ["target_split"], validate="one_to_one", suffixes=("", "_frozen"))
    assert len(matched) == len(intervals)
    assert np.array_equal(matched.actual.to_numpy(), matched.actual_frozen.to_numpy())
    assert np.array_equal(matched.prediction.to_numpy(), matched.prediction_frozen.to_numpy())
    assert matched.selected_model.eq(matched.selected_model_frozen).all()
    assert matched.model_fit_date.equals(matched.model_fit_date_frozen)
    assert matched.train_cutoff_date.equals(matched.train_cutoff_date_frozen)
    champion = json.loads((ADV / "champion_model_policy.json").read_text(encoding="utf-8"))
    choice = {(x["protocol"], x["series_id"]): x["chosen_model"] for x in champion["choices"]}
    assert all(m == choice[(p,s)] for p,s,m in zip(intervals.protocol, intervals.series_id, intervals.selected_model))
    available = intervals.loc[intervals.interval_availability_status.eq("available")]
    missing = intervals.loc[intervals.interval_availability_status.ne("available")]
    assert available.forecast_origin.ge(available.calibration_cutoff).all()
    assert available.calibration_sample_rows.ge(policy["minimum_sample_rows"]).all()
    assert available.calibration_sample_target_dates.ge(policy["minimum_distinct_target_dates"]).all()
    assert available[["lower_80", "upper_80", "lower_90", "upper_90"]].notna().all().all()
    assert missing[["lower_80", "upper_80", "lower_90", "upper_90"]].isna().all().all()
    assert available.lower_90.ge(0).all() and available.lower_90.le(available.lower_80).all()
    assert available.lower_80.le(available.prediction).all() and available.prediction.le(available.upper_80).all()
    assert available.upper_80.le(available.upper_90).all()
    assert not intervals.loc[intervals.forecast_origin.lt(intervals.calibration_cutoff), "interval_availability_status"].eq("available").any()
    for phase in policy["phases"].values():
        for record in phase["quantiles"]:
            assert record["latest_label_available_on"] <= record["calibration_cutoff"]
            assert record["sample_rows"] >= record["sample_target_dates"]
    for phase in ("diagnostic_2024", "locked_2025"):
        g = intervals.loc[intervals.interval_phase.eq(phase)]
        original_phase = champion_rows("validation" if phase == "diagnostic_2024" else "test")
        if phase == "diagnostic_2024":
            original_phase = original_phase.loc[original_phase.target_date.between("2024-10-01", "2024-12-31")]
        reproduced = apply_policy(original_phase, policy, phase)
        reproduced = reproduced.sort_values(KEY).reset_index(drop=True)
        saved = g.sort_values(KEY).reset_index(drop=True)
        np.testing.assert_allclose(saved[["lower_80", "upper_80", "lower_90", "upper_90"]], reproduced[["lower_80", "upper_80", "lower_90", "upper_90"]], rtol=0, atol=0, equal_nan=True)
    metrics = pd.read_csv(OUT / "interval_metrics.csv")
    for row in metrics.itertuples():
        g = intervals.loc[intervals.interval_phase.eq(row.interval_phase) & intervals.protocol.eq(row.protocol) & intervals.family.eq(row.family)]
        result = interval_metric(g, row.nominal_coverage)
        assert result["interval_forecasts"] == row.interval_forecasts
        assert abs(result["empirical_coverage"] - row.empirical_coverage) < 1e-12
        assert abs(result["average_width"] - row.average_width) < 1e-8
    thresholds = pd.read_csv(OUT / "high_demand_thresholds.csv")
    expected_thresholds = threshold_records()
    assert np.array_equal(thresholds.threshold.to_numpy(), expected_thresholds.threshold.to_numpy())
    assert np.array_equal(thresholds.reference_rows.to_numpy(), expected_thresholds.reference_rows.to_numpy())
    assert thresholds.latest_label_available_on.le(thresholds.fit_cutoff).all()
    assert thresholds.reference_max_target_date.le("2024-12-31").all()
    assert thresholds.reference_rows.ge(12).all()
    assert alerts.loc[alerts.forecast_origin.lt(pd.to_datetime(alerts.fit_cutoff)), "threshold"].isna().all()
    for year in (2024, 2025):
        expected = thanksgiving(year)
        subset = intervals.loc[intervals.target_date.dt.year.eq(year)]
        assert subset.within_7d_thanksgiving.eq((subset.target_date-expected).dt.days.abs().le(7)).all()
    alert_score = pd.read_csv(OUT / "demand_alert_metrics.csv")
    unique = alerts.sort_values("horizon").drop_duplicates(["interval_phase", "protocol", "series_id", "target_date"])
    recomputed = alert_metrics(unique, ["interval_phase", "protocol", "source_category"])
    saved = alert_score.loc[alert_score.evaluation_grain.eq("one_forecast_per_target_date") & alert_score.source_category.notna() & alert_score.series_id.isna() & alert_score.horizon.isna()]
    joined = saved.merge(recomputed, on=["interval_phase", "protocol", "source_category", "alert_method"], validate="one_to_one", suffixes=("_saved", "_new"))
    assert len(joined) == len(saved) == len(recomputed)
    assert joined.tp_saved.eq(joined.tp_new).all() and joined.fp_saved.eq(joined.fp_new).all()
    assert joined.fn_saved.eq(joined.fn_new).all() and joined.tn_saved.eq(joined.tn_new).all()
    a = intervals.loc[intervals.protocol.eq("recent_data")]
    b = intervals.loc[intervals.protocol.eq("publication_aware")]
    paired = a.merge(b, on=["series_id", "forecast_origin", "horizon", "target_date", "interval_phase"], validate="one_to_one", suffixes=("_a", "_b"))
    assert len(paired) == len(a) == len(b) and np.array_equal(paired.actual_a, paired.actual_b)
    # Outcomes after the diagnostic calibration window cannot alter its earlier intervals.
    future = champion_rows("validation").copy()
    future.loc[future.target_date.gt("2024-04-30"), "actual"] = 1e9
    assert build_policy(future)["phases"]["diagnostic_2024"] == policy["phases"]["diagnostic_2024"]
    return {"result": "PASS", "interval_rows": len(intervals), "available_intervals": len(available), "missing_intervals": len(missing), "threshold_rows": len(thresholds), "alert_rows": len(alerts), "checked": "frozen points, keys, chronology, source release, nested bounds, calibration and metrics, thresholds, matched protocols, deterministic interval reproduction"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
