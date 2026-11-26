"""Build and execute the Phase 6 results notebook from saved, locked outputs."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "05_advanced_forecasting.ipynb"


def run() -> Path:
    nb = nbf.v4.new_notebook()
    nb.cells = [
        nbf.v4.new_markdown_cell("# NYC HolidayPulse: advanced forecasting\n\n2024 validation selection and frozen-policy 2025 comparison. The 2025 baseline holdout was previously inspected in Phase 5; this is a disciplined comparison, not a blind test."),
        nbf.v4.new_code_cell("from pathlib import Path\nimport json, numpy as np, pandas as pd, matplotlib.pyplot as plt\nROOT=Path.cwd().parent if Path.cwd().name=='notebooks' else Path.cwd()\nD=ROOT/'data/forecasts/advanced'\npolicy=json.loads((D/'champion_model_policy.json').read_text())\ncomparison=pd.read_csv(D/'model_comparison.csv')\nfamily=pd.read_csv(D/'advanced_model_metrics.csv')\nhorizon=pd.read_csv(D/'advanced_horizon_metrics.csv')\nholiday=pd.read_csv(D/'advanced_holiday_metrics.csv')\nablation=pd.read_csv(D/'feature_ablation_results.csv')\nimportance=pd.read_csv(D/'feature_importance.csv')\npred=pd.read_parquet(D/'selected_comparison_predictions.parquet')\nprint('Advanced selections:',sum(x['selected_advanced'] for x in policy['choices']),'of',len(policy['choices']))"),
        nbf.v4.new_markdown_cell("## Validation selection and baseline comparison"),
        nbf.v4.new_code_cell("display(pd.DataFrame(policy['choices'])[['protocol','series_id','chosen_model','validation_baseline_wape','validation_advanced_wape','selected_advanced']])\ndisplay(comparison[comparison.target_split.eq('test')][['protocol','series_id','comparison_type','selected_model','wape','coverage']])"),
        nbf.v4.new_markdown_cell("## 2025 error by target family and horizon"),
        nbf.v4.new_code_cell("display(family[family.target_split.eq('test')])\nfig,axs=plt.subplots(1,2,figsize=(12,4)); sub=horizon[horizon.target_split.eq('test')];\nfor ax,proto in zip(axs,['recent_data','publication_aware']):\n for kind in ['frozen_baseline','selected_champion']:\n  g=sub[(sub.protocol==proto)&(sub.comparison_type==kind)].groupby('horizon').apply(lambda q: np.average(q.wape,weights=q.n),include_groups=False)\n  ax.plot(g.index,g.values,label=kind)\n ax.set(title=proto,xlabel='Horizon',ylabel='Mean series WAPE'); ax.legend()\nplt.tight_layout(); plt.show()"),
        nbf.v4.new_markdown_cell("## Holiday periods and availability protocols"),
        nbf.v4.new_code_cell("display(holiday[(holiday.target_split=='test')&holiday.period.isin(['thanksgiving_15','christmas_15','new_year_15'])][['period','protocol','source_category','comparison_type','wape']])\ndisplay(family[family.target_split.eq('test')][['protocol','source_category','comparison_type','wape','coverage']])"),
        nbf.v4.new_markdown_cell("## Matched feature ablations and validation permutation importance"),
        nbf.v4.new_code_cell("display(ablation[['protocol','source_category','ablation','wape','mae','rmse','bias','coverage']])\ndisplay(importance.groupby(['protocol','family'],sort=True).head(8)[['protocol','family','feature','wape_increase']])"),
        nbf.v4.new_markdown_cell("## Representative actual versus issued forecasts\n\nShown at horizon 1 to avoid plotting seven overlapping forecasts for each target date."),
        nbf.v4.new_code_cell("fig,axs=plt.subplots(2,1,figsize=(13,7),sharex=True)\nfor ax,series in zip(axs,['mta_607','mta_610']):\n g=pred[(pred.target_split=='test')&(pred.protocol=='recent_data')&(pred.series_id==series)&(pred.horizon==1)&(pred.target_date.between('2025-11-15','2025-12-31'))]\n for kind,color in [('frozen_baseline','#d07030'),('selected_champion','#255f9b')]:\n  s=g[g.comparison_type==kind].sort_values('target_date'); ax.plot(s.target_date,s.prediction,label=kind,color=color)\n actual=g[g.comparison_type=='frozen_baseline'].sort_values('target_date'); ax.plot(actual.target_date,actual.actual,label='actual',color='#222222',linewidth=2); ax.set_title(series); ax.legend()\nplt.tight_layout(); plt.show()"),
    ]
    nb.metadata.kernelspec = {"display_name": "Python 3", "language": "python", "name": "python3"}
    executed = NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}).execute()
    OUT.write_text(nbf.writes(executed), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(run())
