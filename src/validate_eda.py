"""Assertions over Phase 3 inputs and generated analytical tables."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from build_holiday_calendar import build_calendar, thanksgiving
from phase3_eda import ROOT, OUT, load_inputs


def validate():
    a,p,m=load_inputs();c=build_calendar()
    assert len(c)==1461 and c.service_date.is_unique
    assert c.service_date.min()==pd.Timestamp("2022-01-01") and c.service_date.max()==pd.Timestamp("2025-12-31")
    assert [thanksgiving(y).day for y in range(2022,2026)]==[24,23,28,27]
    assert c.loc[c.service_date.eq("2024-12-25"),"days_from_christmas"].iloc[0]==0
    assert len(a)==len(m)==5844 and len(p)==5926
    assert not a.duplicated(["service_date","airport_zone_id","direction"]).any()
    assert not m.duplicated(["service_date","station_complex_id"]).any()
    assert set(a.airport_zone_id)=={132,138} and set(m.station_complex_id)=={"225","607","610","611"}
    assert set(a.direction)=={"pickup","dropoff"}
    assert a.groupby("series").service_date.nunique().eq(1461).all()
    assert m.groupby("series").service_date.nunique().eq(1461).all()
    assert len(a.loc[a.coverage_status.ne("complete")])==2
    assert set(a.loc[a.coverage_status.ne("complete"),"series"])=={"JFK dropoff","LGA dropoff"}
    assert a.loc[a.coverage_status.ne("complete"),"service_date"].eq("2022-01-01").all()
    part=p.groupby(["service_date","airport_zone_id","direction"]).recorded_yellow_taxi_trips.sum()
    target=a.set_index(["service_date","airport_zone_id","direction"]).recorded_yellow_taxi_trips
    assert part.index.equals(target.sort_index().index) and part.equals(target.sort_index())
    assert a.groupby("series").recorded_yellow_taxi_trips.sum().to_dict()=={"JFK dropoff":1954695,"JFK pickup":7959662,"LGA dropoff":1967221,"LGA pickup":4980368}
    annual=pd.read_csv(OUT/"annual_demand.csv");monthly=pd.read_csv(OUT/"monthly_seasonality.csv")
    ev=pd.read_csv(OUT/"holiday_relative_day.csv");wide=pd.read_csv(OUT/"common_daily.csv")
    corr=pd.read_csv(OUT/"cross_source_correlations.csv");season=pd.read_csv(OUT/"complete_seasons.csv")
    assert len(wide)==1460 and wide.service_date.is_unique
    assert "2022-01-01" not in set(wide.service_date)
    assert annual.groupby(["source","series"]).total.sum().to_dict()=={("TLC",k):float(v) for k,v in a.loc[a.coverage_status.eq("complete")].groupby("series").recorded_yellow_taxi_trips.sum().items()}|{("MTA",k):float(v) for k,v in m.groupby("series").estimated_entries.sum().items()}
    assert np.allclose(annual.set_index(["source","series","year"]).total.sort_index(),monthly.groupby(["source","series","year"]).total.sum().sort_index())
    assert not ev.duplicated(["source","series","event","season_start_year","relative_day"]).any()
    assert ev.baseline_n.ge(3).all() and ev.baseline_median.gt(0).all() and ev["index"].notna().all()
    assert ev.loc[ev.event.eq("new_year"),"season_start_year"].max()==2024
    assert ev.loc[ev.event.eq("christmas"),"season_start_year"].max()==2024
    core=pd.read_csv(OUT/"holiday_2025_complete_core.csv")
    assert core.groupby(["source","series","event"]).size().isin([3,4]).all()
    assert set(season.season_start_year)=={2022,2023,2024} and season.days.eq(54).all()
    assert corr.n.between(1440,1460).all() and corr.pearson_r.between(-1,1).all()
    manifest=json.loads((OUT/"run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["common_days"]==len(wide)
    return {"input_checks":"passed","calendar_checks":"passed","aggregation_checks":"passed","event_checks":"passed","correlation_checks":"passed","common_days":len(wide)}


if __name__=="__main__":print(json.dumps(validate(),indent=2))
