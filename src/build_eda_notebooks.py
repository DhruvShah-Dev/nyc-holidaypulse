"""Build and execute three lightweight, reproducible Phase 3 notebooks."""
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"notebooks"
OUT.mkdir(exist_ok=True)
COMMON="""from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
root = Path.cwd().resolve()
if root.name == 'notebooks': root = root.parent
data = root / 'data' / 'analysis'
"""
SPECS={
"01_airport_holiday_eda.ipynb": [
 ("# Airport yellow taxi holiday EDA\nObserved directional trip counts; complete TLC days only for comparable analysis.",None),
 (None,"annual = pd.read_csv(data/'annual_demand.csv').query(\"source == 'TLC'\")\ndisplay(annual[['series','year','total','mean','yoy_pct']])"),
 (None,"event = pd.read_csv(data/'holiday_relative_day.csv').query(\"source == 'TLC'\")\ndisplay(event[event.relative_day.eq(0)].groupby(['series','event']).agg(mean_index=('index','mean'),n=('index','size')).round(1))"),
 (None,"fig, ax = plt.subplots(figsize=(10,5))\nfor name,g in event.query(\"event == 'thanksgiving'\").groupby('series'):\n    ax.plot(g.groupby('relative_day')['index'].mean(),label=name)\nax.axhline(100,color='gray',ls='--'); ax.legend(); ax.set(title='Thanksgiving yellow taxi demand, 2022–2025',xlabel='Days from Thanksgiving',ylabel='Comparable weekday index (100 = median)'); plt.show()")],
"02_mta_holiday_eda.ipynb": [
 ("# Selected MTA station holiday EDA\nEstimated subway entries at four station complexes, 2022–2025.",None),
 (None,"annual = pd.read_csv(data/'annual_demand.csv').query(\"source == 'MTA'\")\ndisplay(annual[['series','year','total','mean','yoy_pct']])"),
 (None,"event = pd.read_csv(data/'holiday_relative_day.csv').query(\"source == 'MTA'\")\ndisplay(event[event.relative_day.eq(0)].groupby(['series','event']).agg(mean_index=('index','mean'),n=('index','size')).round(1))"),
 (None,"fig, ax = plt.subplots(figsize=(10,5))\nfor name,g in event.query(\"event == 'christmas'\").groupby('series'):\n    ax.plot(g.groupby('relative_day')['index'].mean(),label=name)\nax.axhline(100,color='gray',ls='--'); ax.legend(); ax.set(title='Christmas station entry index, 2022–2024',xlabel='Days from Christmas',ylabel='Comparable weekday index (100 = median)'); plt.show()")],
"03_cross_source_patterns.ipynb": [
 ("# Cross source descriptive patterns\nDaily common dates. Correlations are associations, with no flow or causal interpretation.",None),
 (None,"corr=pd.read_csv(data/'cross_source_correlations.csv')\ndisplay(corr.query(\"method == 'year_weekday_demeaned' and airport_lead_days == 0\")[['airport_series','station_series','n','pearson_r']].round(3))"),
 (None,"display(corr.query(\"airport_series == 'LGA dropoff' and station_series == 'Times Square'\").pivot(index='airport_lead_days',columns='method',values='pearson_r').round(3))"),
 (None,"idx=pd.read_csv(data/'standardized_indices.csv',parse_dates=['service_date']).set_index('service_date')\nfig,ax=plt.subplots(figsize=(11,5))\nfor name in ['JFK pickup','LGA pickup','Times Square','Rockefeller Center']:\n    ax.plot(idx[name].rolling(7).mean(),label=name,lw=.8)\nax.axhline(100,color='gray',ls='--');ax.legend();ax.set(title='Seven-day mean of annual-median index, 2022–2025',ylabel='Annual median = 100');plt.show()")]
}

for filename,cells in SPECS.items():
    notebook=nbf.v4.new_notebook()
    notebook.cells=[nbf.v4.new_code_cell(COMMON)]
    notebook.cells += [nbf.v4.new_markdown_cell(md) if md is not None else nbf.v4.new_code_cell(code) for md,code in cells]
    notebook.metadata["kernelspec"]={"display_name":"Python 3","language":"python","name":"python3"}
    NotebookClient(notebook,timeout=120,kernel_name="python3",resources={"metadata":{"path":str(ROOT)}}).execute()
    nbf.write(notebook,OUT/filename)
    print(filename,len(notebook.cells),"cells executed")
