"""Versioned historical-simulation grid; labels remain evaluation-only columns."""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

from build_forecast_features import ROOT, calendar_features, load_targets, origin_history, policy_config, weekday_history

OUT = ROOT / "data/forecasts/evaluation_2026/v1"
CANONICAL = ROOT / "data/processed/v2026/canonical_daily_targets.parquet"


def targets():
    old = load_targets()
    with duckdb.connect() as con:
        new = con.execute("SELECT service_date,series_id,source_family,airport_zone_id,station_complex_id,direction,observed_demand,target_unit,coverage_status,quality_status,label_eligible,required_source_partitions FROM read_parquet(?)", [str(CANONICAL)]).df()
    new["service_date"] = pd.to_datetime(new.service_date)
    new["source"] = new.source_family.map({"TLC_YELLOW": "TLC", "MTA_SUBWAY": "MTA"})
    new["area"] = np.where(new.source.eq("TLC"), new.series_id.str[:3].str.upper(), "Manhattan station complex")
    new["direction_feature"] = new.direction.fillna("entry")
    new["target_value"] = new.observed_demand
    new["quality_flag"] = new.quality_status
    new["required_source_partitions"] = new.required_source_partitions.map(lambda x: ",".join(x) if isinstance(x, np.ndarray) else "" if x is None else str(x))
    new.loc[~new.label_eligible, "target_value"] = np.nan
    new.loc[~new.label_eligible, "coverage_status"] = "partial"
    cols = list(old.columns)
    new = new[cols + ["label_eligible"]]
    old["label_eligible"] = True
    all_targets = pd.concat([old, new], ignore_index=True)
    if all_targets.duplicated(["series_id", "service_date"]).any():
        raise ValueError("Duplicate target keys")
    return all_targets, new


def build():
    policy = policy_config()
    all_targets, new = targets()
    calendar = calendar_features("2027-01-07")
    issues = pd.date_range("2026-01-01", "2026-11-19", freq="D")
    parts = []
    for protocol in ("recent_data", "publication_aware"):
        for series_id, group in all_targets.loc[all_targets.label_eligible].groupby("series_id", sort=True):
            origin = origin_history(group, issues, protocol, policy)
            weekdays = weekday_history(group, origin, policy, calendar)
            grid = origin.merge(pd.DataFrame({"horizon": range(1, 8)}), how="cross")
            grid["target_date"] = grid.forecast_origin + pd.to_timedelta(grid.horizon - 1, unit="D")
            grid = grid.merge(weekdays, on=["protocol", "series_id", "forecast_origin", "horizon"], validate="one_to_one")
            parts.append(grid)
    frame = pd.concat(parts, ignore_index=True)
    frame = frame.merge(calendar, on="target_date", validate="many_to_one")
    labels = new.rename(columns={"service_date": "target_date"})[["target_date", "series_id", "target_value", "target_unit", "coverage_status", "quality_flag", "label_eligible", "source"]]
    frame = frame.merge(labels, on=["series_id", "target_date"], how="left", validate="many_to_one")
    frame["source"] = np.where(frame.series_id.str.startswith("mta_"), "MTA", "TLC")
    frame["target_unit"] = np.where(frame.source.eq("MTA"), "estimated_subway_entries", "recorded_yellow_taxi_trips")
    frame["source_category"] = np.where(frame.source.eq("MTA"), "subway_station", "airport_yellow_taxi")
    frame["label_eligible"] = frame.label_eligible.fillna(False).astype(bool)
    frame["history_age_days"] = (frame.forecast_origin - frame.last_observation_available_date).dt.days
    frame["feature_availability_status"] = np.where(frame.available_observation_count.gt(0), "history_available", "calendar_only_insufficient_history")
    frame["target_split"] = "2026_historical_simulation"
    frame["issue_timestamp_ny"] = frame.forecast_origin.dt.tz_localize("America/New_York").astype(str)
    frame["source_policy"] = np.where(frame.protocol.eq("recent_data"), "prior_day_hypothetical", np.where(frame.source.eq("MTA"), "mta_28_day_assumed", "tlc_month_end_plus_150_days_assumed"))
    frame["evaluation_eligible"] = frame.label_eligible & frame.target_value.notna() & frame.target_value.gt(0)
    frame["available_predictor_cutoff"] = frame.last_observation_available_date
    frame = frame.loc[frame.target_date.ge(pd.Timestamp("2026-01-01")) & frame.target_date.le(pd.Timestamp("2026-11-19"))].copy()
    if frame.duplicated(["protocol", "series_id", "forecast_origin", "horizon", "target_date"]).any():
        raise ValueError("Duplicate forecast keys")
    if frame.loc[frame.available_predictor_cutoff.notna(), "available_predictor_cutoff"].gt(frame.forecast_origin).any():
        raise ValueError("Future predictor label")
    OUT.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as con:
        con.register("grid", frame)
        con.execute(f"COPY grid TO '{(OUT / 'features_2026.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    return {"rows": len(frame), "eligible_rows": int(frame.evaluation_eligible.sum()), "first_target": str(frame.target_date.min().date()), "last_target": str(frame.target_date.max().date())}


if __name__ == "__main__":
    print(build())
