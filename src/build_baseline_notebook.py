"""Create and execute the Phase 5 baseline evaluation notebook."""
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]
out=ROOT/"notebooks"/"04_baseline_forecasting.ipynb"
code=[
"""from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
root=Path.cwd().resolve()
if root.name=='notebooks': root=root.parent
base=root/'data'/'forecasts'/'baselines'
pred=pd.read_parquet(base/'baseline_predictions.parquet')
selected=json.loads((base/'selected_benchmarks.json').read_text(encoding='utf-8'))
choice={(x['protocol'],x['series_id']):x['chosen_model'] for x in selected['choices']}
benchmark=pred[[r.model==choice[(r.protocol,r.series_id)] for r in pred.itertuples()]].copy()
print(f'{len(pred):,} candidate rows; {len(benchmark):,} locked benchmark rows')""",
"""display(pd.read_csv(base/'selected_benchmark_metrics.csv')[['protocol','series_id','target_split','mae','rmse','wape','prediction_coverage']].round(3))""",
"""# Horizon 1 shows one forecast per target date.
g=benchmark.query("protocol=='recent_data' and series_id=='jfk_pickup' and target_split=='test' and horizon==1").set_index('target_date').loc['2025-11-15':'2025-12-25']
ax=g[['actual','prediction']].plot(figsize=(11,4),title='JFK yellow taxi pickups: selected Protocol A benchmark, horizon 1, 2025')
ax.set_ylabel('Recorded yellow taxi trips/day');plt.show()""",
"""rows=[]
for (protocol,split,horizon),g in benchmark.groupby(['protocol','target_split','horizon']):
    rows.append((protocol,split,horizon,abs(g.prediction-g.actual).sum()/g.actual.abs().sum()))
h=pd.DataFrame(rows,columns=['protocol','split','horizon','wape'])
fig,ax=plt.subplots(figsize=(9,4))
for (protocol,split),g in h.groupby(['protocol','split']): ax.plot(g.horizon,g.wape,marker='o',label=f'{protocol} {split}')
ax.set(xlabel='Horizon (calendar day)',ylabel='WAPE',title='Selected benchmark error by horizon')
ax.legend(fontsize=8);plt.show()""",
"""# Matched-model holiday comparison on 2025 target dates.
holiday=pd.read_csv(base/'matched_holiday_metrics.csv')
display(holiday.query("target_split=='test' and period in ['thanksgiving_15','christmas_15','new_year_15'] and protocol=='recent_data'")[['period','model','series_id','eligible_forecasts','wape']].round(3))
p=pred.query("protocol=='recent_data' and target_split=='test'")
for name,column in [('Thanksgiving','within_7d_thanksgiving'),('Christmas','within_7d_christmas'),('New Year','within_7d_new_year')]:
    g=p[p[column]]
    scores=g.groupby('model').apply(lambda x:abs(x.prediction-x.actual).sum()/x.actual.abs().sum(),include_groups=False)
    print(name, scores.sort_values().round(3).to_dict())""",
"""protocol=pd.read_csv(base/'matched_selected_protocols.csv')
display(protocol.query("target_split=='test'")[['series_id','matched_forecasts','a_wape','b_wape','a_mean_reference_age','b_mean_reference_age']].round(3))
fig,ax=plt.subplots(figsize=(10,4))
protocol.query("target_split=='test'").set_index('series_id')[['a_wape','b_wape']].plot.bar(ax=ax)
ax.set(title='Selected benchmark: Protocol A vs B on matched 2025 forecasts',ylabel='WAPE');plt.show()""",
"""series=pd.read_csv(base/'selected_benchmark_metrics.csv').query("target_split=='test'")
series.pivot(index='series_id',columns='protocol',values='wape').plot.bar(figsize=(10,4),title='Selected benchmark 2025 WAPE by series')
plt.ylabel('WAPE');plt.show()"""
]
nb=nbf.v4.new_notebook(cells=[nbf.v4.new_markdown_cell("# NYC HolidayPulse — Phase 5 baseline backtest\nAll plots use saved rolling-origin predictions. The selected benchmark was locked on 2024 validation before 2025 evaluation. WAPE pools absolute errors over actual demand.")]+[nbf.v4.new_code_cell(x) for x in code])
nb.metadata["kernelspec"]={"display_name":"Python 3","language":"python","name":"python3"}
NotebookClient(nb,timeout=180,kernel_name="python3",resources={"metadata":{"path":str(ROOT)}}).execute()
nbf.write(nb,out)
print(out.name,len(nb.cells),"cells executed")
