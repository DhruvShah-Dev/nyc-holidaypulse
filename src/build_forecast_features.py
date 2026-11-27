"""Phase 4: origin-safe daily modeling data; no model fitting or scoring."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from availability import assumed_available_on
from build_holiday_calendar import build_calendar

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "features"
POLICY_FILE = ROOT / "config" / "feature_availability_policy.json"
FIRST = pd.Timestamp("2022-01-01")
LAST = pd.Timestamp("2025-12-31")


def policy_config(path: Path = POLICY_FILE) -> dict:
    policy = json.loads(path.read_text(encoding="utf-8"))
    if policy["recent_data"]["daily_lag_days"] != 1:
        raise ValueError("Protocol A is defined as prior-day observation availability")
    if policy["publication_aware"]["tlc_month_end_lag_days"] != 150:
        raise ValueError("TLC lag must match Phase 2's documented 150-day assumption")
    if policy["publication_aware"]["mta_daily_lag_days"] < 1:
        raise ValueError("MTA assumed lag must be at least one day")
    return policy


def load_targets() -> pd.DataFrame:
    con = duckdb.connect()
    airport_path = (ROOT / "data" / "processed" / "tlc_airport_daily.parquet").as_posix()
    station_path = (ROOT / "data" / "processed" / "mta_station_daily.parquet").as_posix()
    a = con.execute(f"SELECT * FROM read_parquet('{airport_path}')").df()
    m = con.execute(f"SELECT * FROM read_parquet('{station_path}')").df()
    con.close()
    a["series_id"] = a.airport.str.lower() + "_" + a.direction
    a["source"] = "TLC"
    a["area"] = a.airport
    a["station_complex_id"] = pd.NA
    a["direction_feature"] = a.direction
    a["target_unit"] = "recorded_yellow_taxi_trips"
    a["target_value"] = a.recorded_yellow_taxi_trips.astype(float)
    m["series_id"] = "mta_" + m.station_complex_id.astype(str)
    m["source"] = "MTA"
    m["area"] = "Manhattan station complex"
    m["airport_zone_id"] = pd.NA
    m["direction_feature"] = "entry"
    m["target_unit"] = "estimated_subway_entries"
    m["target_value"] = m.estimated_entries.astype(float)
    m["coverage_status"] = "complete_daily_aggregate"
    m["quality_flag"] = "station_id_stable; hourly_method_unverified"
    m["required_source_partitions"] = pd.NA
    cols = ["service_date", "series_id", "source", "area", "airport_zone_id", "station_complex_id", "direction_feature", "target_unit", "target_value", "coverage_status", "quality_flag", "required_source_partitions"]
    targets = pd.concat([a[cols], m[cols]], ignore_index=True)
    targets["service_date"] = pd.to_datetime(targets.service_date)
    if len(targets) != 11688 or targets.duplicated(["service_date", "series_id"]).any():
        raise ValueError("Unexpected Phase 2 target keys")
    return targets


@lru_cache(maxsize=1)
def calendar_features(end="2025-12-31") -> pd.DataFrame:
    c = build_calendar(end=end)
    t = c.service_date
    result = pd.DataFrame({"target_date": t})
    result["year"] = c.year.astype("int16")
    result["month"] = c.month.astype("int8")
    result["quarter"] = t.dt.quarter.astype("int8")
    result["day_of_month"] = t.dt.day.astype("int8")
    result["day_of_week"] = c.weekday.astype("int8")
    result["is_weekend"] = c.weekend
    result["day_of_year"] = t.dt.dayofyear.astype("int16")
    result["iso_week"] = t.dt.isocalendar().week.astype("int8")
    # 365.2425 is a fixed calendar period, not estimated from target outcomes.
    phase = 2 * np.pi * (result.day_of_year - 1) / 365.2425
    result["annual_sin"] = np.sin(phase)
    result["annual_cos"] = np.cos(phase)
    result["holiday_season"] = c.holiday_season
    for name in ("thanksgiving", "christmas_eve", "christmas", "new_year_eve", "new_year"):
        dist = c[f"days_from_{name}"].astype("int16")
        result[f"days_from_{name}"] = dist
        result[f"is_{name}"] = dist.eq(0)
    for name in ("thanksgiving", "christmas", "new_year"):
        dist = result[f"days_from_{name}"]
        result[f"within_7d_{name}"] = dist.abs().le(7)
        result[f"day_before_{name}"] = dist.eq(-1)
        result[f"day_after_{name}"] = dist.eq(1)
    return result


def available_on(row: pd.Series, protocol: str, policy: dict) -> pd.Timestamp:
    day = pd.Timestamp(row.service_date)
    if row.coverage_status == "partial":
        return pd.NaT
    if protocol == "recent_data":
        return day + pd.Timedelta(days=1)
    if row.source == "TLC":
        parts = str(row.required_source_partitions).split(",")
        return pd.Timestamp(max(assumed_available_on(part) for part in parts))
    return day + pd.Timedelta(days=policy["publication_aware"]["mta_daily_lag_days"])


def origin_history(series: pd.DataFrame, issue_dates: pd.DatetimeIndex, protocol: str, policy: dict) -> pd.DataFrame:
    """One immutable history snapshot per series/issue; no target-date actual enters."""
    s = series.sort_values("service_date").reset_index(drop=True).copy()
    s["available_on"] = s.apply(available_on, axis=1, args=(protocol, policy))
    valid = s.loc[s.available_on.notna()].copy()
    if not valid.available_on.is_monotonic_increasing:
        raise ValueError("Availability dates are not monotonic for " + str(s.series_id.iloc[0]))
    dates = valid.service_date.to_numpy(dtype="datetime64[ns]")
    values = valid.target_value.to_numpy(dtype=float)
    releases = valid.available_on.to_numpy(dtype="datetime64[ns]")
    rows = []
    for issue in issue_dates:
        count = int(np.searchsorted(releases, issue.to_datetime64(), side="right"))
        hist_dates, hist_values = dates[:count], values[:count]
        last = pd.Timestamp(hist_dates[-1]) if count else pd.NaT
        # A complete trailing window needs consecutive civil dates and no partial key.
        def trailing(n):
            if count < n or (pd.Timestamp(hist_dates[-n]) != last - pd.Timedelta(days=n-1)):
                return np.array([], dtype=float)
            return hist_values[-n:]
        w7, w28 = trailing(7), trailing(28)
        lag = lambda n: float(hist_values[-1-n]) if count > n and pd.Timestamp(hist_dates[-1-n]) == last-pd.Timedelta(days=n) else np.nan
        rows.append({
            "protocol": protocol, "series_id": s.series_id.iloc[0], "forecast_origin": issue,
            "last_observation_available_date": last,
            "available_observation_count": count,
            "history_status": "available" if count else "insufficient_history",
            "last_available_value": float(hist_values[-1]) if count else np.nan,
            "lag7_before_last": lag(7), "lag14_before_last": lag(14), "lag28_before_last": lag(28),
            "recent_7_mean": float(w7.mean()) if len(w7) else np.nan,
            "recent_7_median": float(np.median(w7)) if len(w7) else np.nan,
            "recent_7_std": float(w7.std(ddof=1)) if len(w7) else np.nan,
            "recent_28_mean": float(w28.mean()) if len(w28) else np.nan,
            "recent_28_median": float(np.median(w28)) if len(w28) else np.nan,
            "recent_28_std": float(w28.std(ddof=1)) if len(w28) else np.nan,
            "previous_complete_week_total": float(w7.sum()) if len(w7) else np.nan,
        })
    return pd.DataFrame(rows)


def weekday_history(series: pd.DataFrame, origins: pd.DataFrame, policy: dict, calendar: pd.DataFrame | None = None) -> pd.DataFrame:
    """Target-weekday summaries computed from each origin's available prefix."""
    s = series.sort_values("service_date").reset_index(drop=True).copy()
    protocol = origins.protocol.iloc[0]
    s["available_on"] = s.apply(available_on, axis=1, args=(protocol, policy))
    valid = s.loc[s.available_on.notna()]
    dates = valid.service_date.to_numpy(dtype="datetime64[ns]")
    values = valid.target_value.to_numpy(dtype=float)
    releases = valid.available_on.to_numpy(dtype="datetime64[ns]")
    weekdays = valid.service_date.dt.dayofweek.to_numpy()
    holiday_calendar = (calendar if calendar is not None else calendar_features()).set_index("target_date")
    event_names = []
    event_relatives = []
    for day in valid.service_date:
        row = holiday_calendar.loc[day]
        candidates = [(abs(int(row[f"days_from_{name}"])),name,int(row[f"days_from_{name}"])) for name in ("thanksgiving","christmas","new_year")]
        distance,name,relative = min(candidates)
        event_names.append(name if distance <= 7 else "none")
        event_relatives.append(relative if distance <= 7 else 999)
    event_names = np.asarray(event_names)
    event_relatives = np.asarray(event_relatives)
    years = valid.service_date.dt.year.to_numpy()
    rows = []
    for issue in origins.forecast_origin:
        count = int(np.searchsorted(releases, issue.to_datetime64(), side="right"))
        for horizon in range(1,8):
            target = issue + pd.Timedelta(days=horizon-1)
            match = np.flatnonzero(weekdays[:count] == target.dayofweek)
            target_calendar = holiday_calendar.loc[target]
            candidates = [(abs(int(target_calendar[f"days_from_{name}"])),name,int(target_calendar[f"days_from_{name}"])) for name in ("thanksgiving","christmas","new_year")]
            distance,event,relative = min(candidates)
            holiday_match = np.flatnonzero((event_names[:count] == event) & (event_relatives[:count] == relative) & (years[:count] < target.year)) if distance <= 7 else np.array([],dtype=int)
            rows.append({"protocol":protocol,"series_id":s.series_id.iloc[0],"forecast_origin":issue,"horizon":horizon,
                         "last_available_same_weekday_value":float(values[match[-1]]) if len(match) else np.nan,
                         "historical_same_weekday_median":float(np.median(values[match])) if len(match)>=4 else np.nan,
                         "historical_same_weekday_count":len(match),
                         "historical_comparable_holiday_median":float(np.median(values[holiday_match])) if len(holiday_match) else np.nan,
                         "historical_comparable_holiday_count":len(holiday_match)})
    return pd.DataFrame(rows)


def model_fit_cutoff(row: pd.Series) -> pd.Timestamp:
    split_cap = {"train": pd.Timestamp("2023-12-31"), "validation": pd.Timestamp("2023-12-31"), "test": pd.Timestamp("2024-12-31")}[row.target_split]
    if pd.isna(row.last_observation_available_date):
        return pd.NaT
    return min(split_cap, row.last_observation_available_date)


def write_parquet(frame: pd.DataFrame, path: Path) -> None:
    con = duckdb.connect()
    con.register("out_frame", frame)
    con.execute(f"COPY out_frame TO '{path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()


def write_feature_registry(columns: list[str]) -> None:
    history = {"last_available_value","lag7_before_last","lag14_before_last","lag28_before_last","recent_7_mean","recent_7_median","recent_7_std","recent_28_mean","recent_28_median","recent_28_std","previous_complete_week_total","last_available_same_weekday_value","historical_same_weekday_median","historical_same_weekday_count","historical_comparable_holiday_median","historical_comparable_holiday_count","history_age_days"}
    identity = {"series_id","source","area","airport_zone_id","station_complex_id","direction_feature","source_category","borough_area","target_unit"}
    calendar = set(calendar_features().columns)-{"target_date"}
    rows=[]
    for col in columns:
        group = "history" if col in history else "identity" if col in identity else "calendar" if col in calendar else "horizon" if col=="horizon" else "metadata_or_label"
        rows.append({"column":col,"group":group,"candidate_predictor":group!="metadata_or_label","known_at_issue":group in {"calendar","identity","horizon"} or col in history,"availability_rule":"deterministic" if group in {"calendar","identity","horizon"} else "origin-policy-filtered source history" if group=="history" else "not supplied as a predictor"})
    pd.DataFrame(rows).to_csv(OUT/"feature_registry.csv",index=False)


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    policy = policy_config()
    targets = load_targets()
    calendar = calendar_features()
    write_parquet(calendar, OUT / "calendar_features.parquet")
    issues = pd.date_range(FIRST, LAST-pd.Timedelta(days=6), freq="D")
    origin_frames = []
    weekday_frames = []
    series_parts = {name:g for name,g in targets.groupby("series_id", sort=True)}
    for protocol in ("recent_data", "publication_aware"):
        for name, series in series_parts.items():
            origin = origin_history(series, issues, protocol, policy)
            origin_frames.append(origin)
            weekday_frames.append(weekday_history(series, origin, policy))
    origins = pd.concat(origin_frames, ignore_index=True)
    weekdays = pd.concat(weekday_frames, ignore_index=True)
    origins["issue_timestamp_ny"] = origins.forecast_origin.dt.tz_localize("America/New_York").astype(str)
    origins["issue_date"] = origins.forecast_origin
    origins["source_policy"] = np.where(origins.protocol.eq("recent_data"), "prior_day_hypothetical", origins.series_id.str.startswith("mta_").map({True:"mta_28_day_assumed",False:"tlc_month_end_plus_150_days_assumed"}))
    tlc_public = origins.protocol.eq("publication_aware") & origins.series_id.str.startswith(("jfk_","lga_"))
    origins["latest_source_month_available"] = origins.last_observation_available_date.dt.strftime("%Y-%m").where(tlc_public)
    origins["assumed_source_release_date"] = origins.latest_source_month_available.map(lambda month: pd.Timestamp(assumed_available_on(month)) if isinstance(month,str) else pd.NaT)
    write_parquet(origins, OUT / "forecast_origins.parquet")
    grid = pd.DataFrame({"horizon":np.arange(1,8,dtype=np.int8)})
    grid = origins.merge(grid, how="cross")
    grid["target_date"] = grid.forecast_origin + pd.to_timedelta(grid.horizon-1, unit="D")
    grid = grid.merge(weekdays,on=["protocol","series_id","forecast_origin","horizon"],validate="one_to_one")
    grid = grid.merge(calendar,on="target_date",validate="many_to_one")
    labels = targets.rename(columns={"service_date":"target_date"}).drop(columns="required_source_partitions")
    grid = grid.merge(labels,on=["series_id","target_date"],validate="many_to_one")
    grid["target_split"] = np.select([grid.target_date.dt.year.le(2023),grid.target_date.dt.year.eq(2024)],["train","validation"],default="test")
    grid["model_fitting_cutoff_date"] = grid.apply(model_fit_cutoff,axis=1)
    grid["label_coverage_status"] = grid.coverage_status
    grid["label_eligible"] = grid.coverage_status.ne("partial")
    grid["feature_availability_status"] = np.where(grid.available_observation_count.gt(0),"history_available","calendar_only_insufficient_history")
    grid["history_age_days"] = (grid.forecast_origin-grid.last_observation_available_date).dt.days
    grid["source_category"] = grid.source.map({"TLC":"airport_yellow_taxi","MTA":"subway_station"})
    grid["borough_area"] = np.where(grid.source.eq("MTA"),"Manhattan",np.where(grid.area.eq("JFK"),"Queens (JFK zone)","Queens (LGA zone)"))
    # No global normalization or cross-series actuals. Label is retained solely for later offline evaluation.
    assert len(grid)==2*8*len(issues)*7
    assert not grid.duplicated(["protocol","series_id","forecast_origin","horizon","target_date"]).any()
    for protocol, filename in [("recent_data","features_recent_data.parquet"),("publication_aware","features_publication_aware.parquet")]:
        write_parquet(grid.loc[grid.protocol.eq(protocol)], OUT/filename)
    write_feature_registry(list(grid.columns))
    split = grid.groupby(["protocol","target_split"],as_index=False).agg(rows=("target_value","size"),origins=("forecast_origin","nunique"),first_target=("target_date","min"),last_target=("target_date","max"),label_ineligible=("label_eligible",lambda x:(~x).sum()),no_history=("available_observation_count",lambda x:x.eq(0).sum()))
    split[["first_target","last_target"]] = split[["first_target","last_target"]].astype(str)
    manifest={"issue_convention":"00:00 America/New_York; horizon 1 is issue date", "full_horizon_origins":len(issues),"origin_series_protocol_rows":len(origins),"feature_rows_per_protocol":len(grid)//2,"series":sorted(series_parts),"splits":split.to_dict("records"),"policy":policy}
    (OUT/"split_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(),indent=2))
