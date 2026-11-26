"""Reproducible Phase 3 descriptive analysis of validated daily targets."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import skew
from build_holiday_calendar import build_calendar

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "analysis"
FIG = ROOT / "reports" / "figures"
START, END = pd.Timestamp("2022-01-01"), pd.Timestamp("2025-12-31")
EVENTS = ("thanksgiving", "christmas", "new_year")


def load_inputs():
    p = ROOT / "data" / "processed"
    a = pd.read_parquet(p / "tlc_airport_daily.parquet")
    part = pd.read_parquet(p / "tlc_airport_daily_by_partition.parquet")
    m = pd.read_parquet(p / "mta_station_daily.parquet")
    for df in (a, part, m):
        df["service_date"] = pd.to_datetime(df.service_date)
    a["series"] = a.airport + " " + a.direction
    a["value"] = a.recorded_yellow_taxi_trips.astype(float)
    m["series"] = m.station_complex_id.map({"225":"Rockefeller Center","607":"Herald Square","610":"Grand Central","611":"Times Square"})
    m["value"] = m.estimated_entries
    return a, part, m


def event_rows(df, calendar, source):
    d = df.merge(calendar, on="service_date", validate="many_to_one")
    if source == "TLC":
        d = d.loc[d.coverage_status.eq("complete")].copy()
    rows = []
    for event in EVENTS:
        anchors = []
        for year in range(2022, 2026):
            anchor = pd.Timestamp(year, 12, 25) if event == "christmas" else (pd.Timestamp(year+1, 1, 1) if event == "new_year" else pd.Timestamp(year, 11, 1) + pd.offsets.WeekOfMonth(week=3, weekday=3))
            if (event == "new_year" and year == 2025) or (event == "christmas" and year == 2025):
                continue
            anchors.append((year, anchor))
        for year, anchor in anchors:
            window = d.loc[d.service_date.between(anchor-pd.Timedelta(days=7), anchor+pd.Timedelta(days=7))].copy()
            window["relative_day"] = (window.service_date-anchor).dt.days
            for _, r in window.iterrows():
                candidates = d.loc[(d.series.eq(r.series)) & (d.weekday.eq(r.weekday)) & (d.service_date.between(r.service_date-pd.Timedelta(days=56), r.service_date+pd.Timedelta(days=56))) & (~d.major_event_exclusion) & (d.service_date.ne(r.service_date))]
                base = candidates.value.median() if len(candidates) >= 3 else np.nan
                rows.append({"source": source, "series": r.series, "event": event, "season_start_year": year, "service_date": r.service_date, "relative_day": r.relative_day, "value": r.value, "baseline_median": base, "baseline_n": len(candidates), "index": r.value/base*100 if pd.notna(base) and base > 0 else np.nan, "pct_deviation": (r.value/base-1)*100 if pd.notna(base) and base > 0 else np.nan})
    return pd.DataFrame(rows)


def summaries(df, calendar, source):
    d = df.merge(calendar, on="service_date", validate="many_to_one")
    if source == "TLC":
        d = d.loc[d.coverage_status.eq("complete")].copy()
    d["source"] = source
    annual = d.groupby(["source","series","year"], as_index=False).agg(total=("value","sum"),mean=("value","mean"),median=("value","median"),days=("value","size"))
    annual["yoy_pct"] = annual.groupby("series").total.pct_change(fill_method=None)*100
    monthly = d.groupby(["source","series","year","month"], as_index=False).agg(total=("value","sum"),mean=("value","mean"),days=("value","size"))
    weekdays = d.groupby(["source","series","weekday","weekday_name"], as_index=False).agg(mean=("value","mean"),median=("value","median"),days=("value","size"))
    diag = d.groupby(["source","series"]).apply(lambda g: pd.Series({"days":len(g),"mean":g.value.mean(),"median":g.value.median(),"std":g.value.std(),"cv":g.value.std()/g.value.mean(),"skew":skew(g.value),"min":g.value.min(),"min_date":str(g.loc[g.value.idxmin(),"service_date"].date()),"max":g.value.max(),"max_date":str(g.loc[g.value.idxmax(),"service_date"].date()),"acf1":g.value.autocorr(1),"acf7":g.value.autocorr(7),"acf14":g.value.autocorr(14),"acf28":g.value.autocorr(28),"weekday_weekend_ratio":g.loc[g.weekday.lt(5),"value"].mean()/g.loc[g.weekday.ge(5),"value"].mean()}),include_groups=False).reset_index()
    return d, annual, monthly, weekdays, diag


def correlations(a, m):
    both = pd.concat([a,m], ignore_index=True)
    wide = both.pivot(index="service_date", columns="series", values="value").sort_index()
    wide = wide.dropna()
    cal = build_calendar().set_index("service_date")
    deseason = wide.copy()
    for col in wide:
        group = pd.MultiIndex.from_arrays([cal.loc[wide.index,"year"],cal.loc[wide.index,"weekday"]])
        deseason[col] = wide[col] - wide[col].groupby(group).transform("mean")
    pct = wide.pct_change(fill_method=None).replace([np.inf,-np.inf],np.nan)
    rows=[]
    for airport in [x for x in wide if "pickup" in x or "dropoff" in x]:
        for station in [x for x in wide if x not in [y for y in wide if "pickup" in y or "dropoff" in y]]:
            for lag in [-7,-3,-1,0,1,3,7]:
                # Positive lag: airport observation precedes station observation.
                for method, frame in [("raw",wide),("year_weekday_demeaned",deseason),("daily_pct_change",pct)]:
                    pair = pd.concat([frame[airport].shift(lag),frame[station]],axis=1).dropna()
                    rows.append({"airport_series":airport,"station_series":station,"airport_lead_days":lag,"method":method,"n":len(pair),"pearson_r":pair.iloc[:,0].corr(pair.iloc[:,1])})
    indices = wide.div(wide.groupby(wide.index.year).transform("median"))*100
    indices.index.name="service_date"
    return wide, indices, pd.DataFrame(rows)


def charts(a, m, annual, weekday, events, indices, corr):
    FIG.mkdir(parents=True,exist_ok=True)
    def save(name, foot):
        plt.figtext(.01,.01,foot,fontsize=8)
        plt.tight_layout(rect=[0,.035,1,1]);plt.savefig(FIG/name,dpi=150);plt.close()
    all_data=pd.concat([a,m])
    fig,axes=plt.subplots(4,2,figsize=(16,13),sharex=True)
    for ax,(name,g) in zip(axes.flat,all_data.groupby("series",sort=True)):
        g=g.sort_values("service_date");ax.plot(g.service_date,g.value,lw=.4,alpha=.45);ax.plot(g.service_date,g.value.rolling(7,min_periods=7).mean(),lw=1.2);ax.set_title(name);ax.tick_params(axis="x",rotation=30)
    fig.suptitle("Daily observed demand and trailing 7-day average, 2022–2025")
    save("daily_trends.png","Sources: NYC TLC yellow taxi daily airport trip counts; MTA estimated subway station entries. Units differ by panel. Partial TLC dates excluded.")
    fig,axes=plt.subplots(2,1,figsize=(12,9))
    for ax,src in zip(axes,["TLC","MTA"]):
        for name,g in weekday.loc[weekday.source.eq(src)].groupby("series"):
            ax.plot(g.weekday,g["mean"],marker="o",label=name)
        ax.set_title(src+" mean demand by weekday, 2022–2025");ax.set_xticks(range(7),["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]);ax.legend(fontsize=8)
    save("weekday_profiles.png","Sources: TLC yellow taxi airport trips per day; MTA estimated subway entries per day. Means use complete TLC days.")
    fig,axes=plt.subplots(2,4,figsize=(16,8))
    for ax,(name,g) in zip(axes.flat,all_data.groupby("series",sort=True)):
        tab=g.groupby([g.service_date.dt.year,g.service_date.dt.month]).value.mean().unstack()
        im=ax.imshow(tab,aspect="auto",cmap="viridis");ax.set_title(name);ax.set_yticks(range(4),range(2022,2026));ax.set_xticks(range(12),range(1,13));fig.colorbar(im,ax=ax,shrink=.6)
    fig.suptitle("Mean daily demand by year and month, 2022–2025")
    save("monthly_heatmaps.png","Sources: TLC yellow taxi airport trip counts/day; MTA estimated station entries/day. Colors scaled independently by panel.")
    fig,axes=plt.subplots(2,3,figsize=(15,8),sharex=True)
    for row,src in enumerate(["TLC","MTA"]):
        for col,event in enumerate(EVENTS):
            ax=axes[row,col]
            subset=events.loc[(events.source.eq(src))&(events.event.eq(event))]
            for name,g in subset.groupby("series"):
                p=g.groupby("relative_day").index.mean();ax.plot(p.index,p.values,label=name)
            ax.axhline(100,color="gray",ls="--");ax.axvline(0,color="gray",lw=.7);ax.set_title(src+" "+event);ax.legend(fontsize=6)
    fig.suptitle("Holiday demand index by relative day; comparable weekday median = 100")
    save("holiday_relative.png","Sources: TLC daily yellow taxi airport trips and MTA estimated subway entries. Thanksgiving 2022–2025; Christmas 2022–2024; New Year 2023–2025. Index: comparable weekday median = 100; TLC partial days excluded.")
    fig,axes=plt.subplots(2,4,figsize=(16,7))
    for ax,(name,g) in zip(axes.flat,all_data.groupby("series",sort=True)):
        x=g.sort_values("service_date").value
        ax.bar(range(1,29),[x.autocorr(lag) for lag in range(1,29)]);ax.set_title(name);ax.set_ylim(-.2,1)
    fig.suptitle("Daily autocorrelation, lags 1–28 days, 2022–2025")
    save("autocorrelation.png","Sources: TLC yellow taxi airport daily trip counts and MTA estimated daily entries; unadjusted Pearson autocorrelation.")
    fig,axes=plt.subplots(2,1,figsize=(14,9))
    for ax,src in zip(axes,["TLC","MTA"]):
        gs=[g.value.values for _,g in all_data.loc[all_data.source.eq(src)].groupby("series")]
        labels=[n for n,_ in all_data.loc[all_data.source.eq(src)].groupby("series")]
        ax.boxplot(gs,tick_labels=labels,showfliers=False);ax.set_title(src+" daily demand distribution, 2022–2025");ax.tick_params(axis="x",rotation=15)
    save("distributions.png","Sources: TLC yellow taxi airport trips/day; MTA estimated subway entries/day. Boxes show median/IQR; whiskers 1.5 IQR; fliers hidden for legibility.")
    fig,ax=plt.subplots(figsize=(12,6))
    for name in indices:
        ax.plot(indices.index,indices[name].rolling(7,min_periods=7).mean(),label=name,lw=.8)
    ax.axhline(100,color="black",lw=.6);ax.legend(ncol=2,fontsize=7);ax.set_title("7-day mean of daily index; each year's median = 100")
    save("cross_source_indices.png","Sources: TLC yellow taxi airport trips/day and MTA estimated station entries/day. Common complete dates only, 2022–2025.")


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    cal=build_calendar();cal.to_csv(OUT/"holiday_calendar.csv",index=False)
    a,p,m=load_inputs()
    tables=[];datasets=[]
    for source,df in [("TLC",a),("MTA",m)]:
        data,annual,monthly,weekday,diag=summaries(df,cal,source)
        datasets.append(data)
        tables.append((annual,monthly,weekday,diag))
    a2,m2=datasets
    names=["annual_demand","monthly_seasonality","weekday_profiles","time_series_diagnostics"]
    for i,name in enumerate(names):pd.concat([tables[0][i],tables[1][i]],ignore_index=True).to_csv(OUT/(name+".csv"),index=False)
    ev=pd.concat([event_rows(a,cal,"TLC"),event_rows(m,cal,"MTA")],ignore_index=True)
    ev.to_csv(OUT/"holiday_relative_day.csv",index=False)
    core=pd.concat([a2,m2]).loc[lambda x:(x.service_date.between("2025-12-23","2025-12-26")) | (x.service_date.between("2025-11-26","2025-11-28"))].copy()
    core["event"]=np.where(core.service_date.dt.month.eq(11),"thanksgiving","christmas")
    core[["source","series","service_date","event","value"]].to_csv(OUT/"holiday_2025_complete_core.csv",index=False)
    ev.groupby(["source","series","event","season_start_year"],as_index=False).agg(observed_days=("value","size"),observed_total=("value","sum"),baseline_total=("baseline_median","sum"),mean_index=("index","mean"),anchor_index=("index",lambda x:x.iloc[7] if len(x)==15 else np.nan)).to_csv(OUT/"holiday_comparisons.csv",index=False)
    phases=ev.assign(phase=np.select([ev.relative_day.lt(0),ev.relative_day.eq(0)],["before_7","anchor"],default="after_7"))
    phases.groupby(["source","series","event","season_start_year","phase"],as_index=False).agg(days=("value","size"),observed_total=("value","sum"),baseline_total=("baseline_median","sum"),mean_index=("index","mean")).to_csv(OUT/"holiday_before_after.csv",index=False)
    season=pd.concat([a2,m2]).loc[lambda x:x.complete_season].groupby(["source","series","season_start_year"],as_index=False).agg(total=("value","sum"),mean=("value","mean"),days=("value","size"))
    season.to_csv(OUT/"complete_seasons.csv",index=False)
    holiday_yoy=ev.loc[ev.relative_day.eq(0)].sort_values("season_start_year").copy()
    holiday_yoy["anchor_yoy_pct"]=holiday_yoy.groupby(["source","series","event"]).value.pct_change(fill_method=None)*100
    holiday_yoy["index_yoy_pct"]=holiday_yoy.groupby(["source","series","event"])["index"].pct_change(fill_method=None)*100
    holiday_yoy.to_csv(OUT/"holiday_anchor_yoy.csv",index=False)
    wide,indices,corr=correlations(a2,m2);wide.to_csv(OUT/"common_daily.csv");indices.to_csv(OUT/"standardized_indices.csv");corr.to_csv(OUT/"cross_source_correlations.csv",index=False)
    charts(a2,m2,pd.concat([tables[0][0],tables[1][0]]),pd.concat([tables[0][2],tables[1][2]]),ev,indices,corr)
    metadata={"tlc_rows":len(a),"mta_rows":len(m),"partition_rows":len(p),"common_days":len(wide),"partial_tlc_keys":a.loc[a.coverage_status.ne("complete"),["service_date","series","coverage_status"]].astype(str).to_dict("records"),"accepted_tlc_totals":a.groupby("series").recorded_yellow_taxi_trips.sum().to_dict(),"station_totals":m.groupby("series").estimated_entries.sum().to_dict()}
    (OUT/"run_manifest.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
    return metadata


if __name__=="__main__":print(json.dumps(run(),indent=2))
