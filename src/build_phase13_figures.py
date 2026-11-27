"""README figures from frozen Phase 13 evaluation rows."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/forecasts/evaluation_2026/v1"
OUT = ROOT / "reports/portfolio_figures"


def style(ax):
    ax.set_facecolor("#f8fafc")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis="y", color="#d8e1e9", linewidth=.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", length=0, labelcolor="#243449")


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "figure.facecolor": "white"})
    d = pd.read_parquet(DATA / "historical_simulation_predictions.parquet")
    h = d.loc[d.is_selected & d.horizon.eq(7) & d.eval_status.eq("scored")].copy()
    h["abs_error"] = (h.actual - h.prediction).abs()
    g = h.groupby(["source_category", "protocol"])[["abs_error", "actual"]].sum()
    cats = ["airport_yellow_taxi", "subway_station"]
    labels = ["Airport taxi trips", "Station entries"]
    protocols = [("recent_data", "Protocol A"), ("publication_aware", "Protocol B")]
    fig, ax = plt.subplots(figsize=(8.4, 4.8), dpi=180)
    style(ax)
    x = np.arange(2)
    for i, (p, label) in enumerate(protocols):
        values = [100 * g.loc[(c, p), "abs_error"] / g.loc[(c, p), "actual"] for c in cats]
        bars = ax.bar(x + (i - .5) * .34, values, .3, color=["#147d8c", "#d58a38"][i], label=label)
        ax.bar_label(bars, labels=[f"{v:.2f}%" for v in values], padding=4, fontsize=10)
    ax.set_xticks(x, labels)
    ax.set_ylabel("WAPE (%)")
    ax.set_ylim(0, 23)
    ax.legend(frameon=False, loc="upper right")
    fig.suptitle("Frozen policy on verified 2026 targets", x=.1, y=.99, ha="left", fontsize=15, color="#172b42", weight="bold")
    ax.set_title("Historical simulation · horizon 7 · separate demand units", loc="left", fontsize=10, color="#617187", pad=22)
    fig.text(.1, .02, "Current source vintages and assumed historical availability; not prospective forecasts.", color="#617187", fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, .93))
    fig.savefig(OUT / "phase13_protocol_wape.png", bbox_inches="tight")
    plt.close(fig)

    c = pd.read_csv(DATA / "matched_benchmark_comparison.csv")
    c = c.loc[c.selected_model.ne(c.benchmark_model)].copy()
    c["label"] = c.series_id.str.replace("mta_", "Station ") + " · " + c.protocol.map({"recent_data": "A", "publication_aware": "B"})
    c = c.sort_values(["protocol", "series_id"])
    fig, ax = plt.subplots(figsize=(9, 5.3), dpi=180)
    style(ax)
    y = np.arange(len(c))
    ax.barh(y + .17, c.selected_wape_pct, .32, color="#147d8c", label="Frozen selected")
    ax.barh(y - .17, c.benchmark_wape_pct, .32, color="#d58a38", label="Frozen seasonal benchmark")
    ax.set_yticks(y, c.label)
    ax.invert_yaxis()
    ax.set_xlabel("Matched-key WAPE (%)")
    ax.set_xlim(0, 19)
    ax.legend(frameon=False, loc="lower right")
    fig.suptitle("2026 station policy versus frozen benchmarks", x=.1, y=.99, ha="left", fontsize=15, color="#172b42", weight="bold")
    ax.set_title("Historical simulation · all horizons · same issue and target keys", loc="left", fontsize=10, color="#617187", pad=22)
    fig.text(.1, .02, "B4 at station 225/B is monthly refit; it has a later training schedule than the saved model.", color="#617187", fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, .93))
    fig.savefig(OUT / "phase13_matched_benchmarks.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    build()
