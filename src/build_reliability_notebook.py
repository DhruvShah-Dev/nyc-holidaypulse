"""Build and execute Phase 7 reliability charts from saved historical outputs."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "06_forecast_uncertainty.ipynb"


def run() -> Path:
    nb = nbf.v4.new_notebook()
    nb.cells = [
        nbf.v4.new_markdown_cell("# NYC HolidayPulse: forecast uncertainty and reliability\n\nHistorical locked-policy diagnostics. 2024 calibration reuses the model-selection year, and 2025 baseline results were already inspected. These are empirical intervals, not guaranteed coverage."),
        nbf.v4.new_code_cell("from pathlib import Path\nimport pandas as pd, numpy as np, matplotlib.pyplot as plt\nROOT=Path.cwd().parent if Path.cwd().name=='notebooks' else Path.cwd()\nD=ROOT/'data/forecasts/reliability'\nintervals=pd.read_parquet(D/'forecast_intervals.parquet')\nmetrics=pd.read_csv(D/'interval_metrics.csv')\nseries=pd.read_csv(D/'interval_metrics_by_series.csv')\nhorizon=pd.read_csv(D/'horizon_reliability.csv')\nholiday=pd.read_csv(D/'holiday_interval_metrics.csv')\nalerts=pd.read_csv(D/'demand_alert_metrics.csv')\nalert_rows=pd.read_parquet(D/'demand_alerts.parquet')\nprint('Historical interval rows:',len(intervals)); display(metrics[metrics.interval_phase.eq('locked_2025')])"),
        nbf.v4.new_markdown_cell("## Actuals, point forecasts, and 80%/90% intervals"),
        nbf.v4.new_code_cell("d=intervals[(intervals.interval_phase=='locked_2025')&(intervals.protocol=='publication_aware')&(intervals.series_id=='mta_611')&(intervals.target_date.between('2025-12-01','2025-12-31'))].sort_values('horizon').drop_duplicates('target_date').sort_values('target_date')\nfig,ax=plt.subplots(figsize=(13,4)); ax.fill_between(d.target_date,d.lower_90,d.upper_90,color='#b7d8f0',label='90%'); ax.fill_between(d.target_date,d.lower_80,d.upper_80,color='#77add4',label='80%'); ax.plot(d.target_date,d.prediction,color='#1f5f91',label='forecast'); ax.plot(d.target_date,d.actual,color='#222222',label='actual'); ax.set(title='Times Square, December 2025',ylabel='Estimated entries'); ax.legend(); plt.tight_layout(); plt.show()"),
        nbf.v4.new_markdown_cell("## Horizon errors and empirical coverage"),
        nbf.v4.new_code_cell("fig,axs=plt.subplots(1,2,figsize=(12,4));\nfor (p,f),g in horizon.groupby(['protocol','family']):\n axs[0].plot(g.horizon,g.wape,label=p+' '+f); axs[1].plot(g.horizon,g.empirical_coverage,label=p+' '+f)\naxs[0].set(title='Point WAPE by horizon',xlabel='Horizon',ylabel='WAPE');axs[1].axhline(.9,color='k',linestyle='--');axs[1].set(title='90% interval coverage',xlabel='Horizon',ylabel='Empirical coverage');axs[1].legend(fontsize=8);plt.tight_layout();plt.show()"),
        nbf.v4.new_markdown_cell("## Nominal versus empirical coverage and interval width"),
        nbf.v4.new_code_cell("g=metrics[metrics.interval_phase=='locked_2025'];fig,axs=plt.subplots(1,2,figsize=(13,4));\nfor (p,f),q in g.groupby(['protocol','family']):axs[0].plot(q.nominal_coverage,q.empirical_coverage,marker='o',label=p+' '+f)\naxs[0].plot([.75,.95],[.75,.95],'k--');axs[0].set(xlabel='Nominal',ylabel='Empirical',title='Coverage');axs[0].legend(fontsize=8)\ns=series[(series.interval_phase=='locked_2025')&(series.nominal_coverage==.9)].copy();s['label']=s.protocol.str.replace('publication_aware','B').str.replace('recent_data','A')+' '+s.series_id;axs[1].barh(s.label,s.average_width);axs[1].set(title='Average 90% width',xlabel='Target units');plt.tight_layout();plt.show()"),
        nbf.v4.new_markdown_cell("## Holiday misses and representative case study"),
        nbf.v4.new_code_cell("h=holiday[(holiday.interval_phase=='locked_2025')&(holiday.nominal_coverage==.9)&holiday.period.isin(['thanksgiving_15','christmas_day','new_year_day'])];display(h[['period','protocol','series_id','interval_forecasts','empirical_coverage','complete_15_day_window']].head(30))\nd=intervals[(intervals.interval_phase=='locked_2025')&(intervals.protocol=='recent_data')&(intervals.series_id=='jfk_pickup')&(intervals.target_date.between('2025-11-20','2025-12-05'))].sort_values('horizon').drop_duplicates('target_date').sort_values('target_date');fig,ax=plt.subplots(figsize=(11,3));ax.fill_between(d.target_date,d.lower_90,d.upper_90,alpha=.3);ax.plot(d.target_date,d.actual,label='actual');ax.plot(d.target_date,d.prediction,label='forecast');ax.set_title('JFK pickups around Thanksgiving');ax.legend();plt.tight_layout();plt.show()"),
        nbf.v4.new_markdown_cell("## Protocol comparison and high-demand alerts"),
        nbf.v4.new_code_cell("display(metrics[(metrics.interval_phase=='locked_2025')&(metrics.nominal_coverage==.9)][['protocol','family','empirical_coverage','average_width','interval_availability']])\na=alerts[(alerts.interval_phase=='locked_2025')&(alerts.evaluation_grain=='one_forecast_per_target_date')&alerts.source_category.notna()&alerts.series_id.isna()&alerts.horizon.isna()&alerts.alert_method.isin(['point_exceeds_threshold','upper90_exceeds_threshold'])];fig,ax=plt.subplots(figsize=(7,5));\nfor method,g in a.groupby('alert_method'):ax.scatter(g.recall,g.precision,label=method,s=50)\nfor r in a.itertuples():ax.annotate(('A' if r.protocol=='recent_data' else 'B')+' '+('airport' if r.source_category=='airport_yellow_taxi' else 'station'),(r.recall,r.precision),fontsize=7,xytext=(4,2),textcoords='offset points')\nax.set(xlabel='Recall',ylabel='Precision',title='High-demand detection, one forecast per target date');ax.legend();plt.tight_layout();plt.show()"),
    ]
    nb.metadata.kernelspec = {"display_name": "Python 3", "language": "python", "name": "python3"}
    executed = NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}).execute()
    OUT.write_text(nbf.writes(executed), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(run())
