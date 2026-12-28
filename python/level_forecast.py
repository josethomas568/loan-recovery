"""Forecast the share of high payers for each quarter with only what was known then (PLAN.md section 11A).
python python/level_forecast.py DATA_DIR RESULTS_DIR"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

LAG = 5      # quarters: an account group is "complete" 15 months after its quarter ends (approximation)


def quarters(d):
    d = d.assign(q=pd.PeriodIndex(d.co_date, freq="Q"), early=(d.settle_lag <= 3))   # missing date = no settlement
    return d.groupby("q").agg(n=("high", "size"), high=("high", "sum"), early=("early", "sum"))


def forecast(g):
    rows = []
    for q in g.index:
        done = g[g.index <= q - 1 - LAG]
        if len(done) < 4 or q - 2 not in g.index:
            continue
        last4, e = done.iloc[-4:], g.loc[q - 2]
        rows.append(dict(quarter=str(q), actual=g.high[q] / g.n[q],
                         fixed=done.high.sum() / done.n.sum(), last_complete=done.high.iloc[-1] / done.n.iloc[-1],
                         early_signs=e.early / e.n * last4.high.sum() / last4.early.sum() if last4.early.sum() else np.nan,
                         hindsight=g.high[q - 1] / g.n[q - 1]))
    return pd.DataFrame(rows)


def main(data, res):
    d = pd.read_csv(Path(data) / "settle.csv", parse_dates=["co_date"]); g = quarters(d); f = forecast(g)
    f.to_csv(Path(res) / "level_forecast.csv", index=False); print(f.round(4).to_string(index=False))
    out = []
    for name, x in (("before 2017", f[f.quarter < "2017"]), ("2017", f[f.quarter >= "2017"])):
        w = g.n[pd.PeriodIndex(x.quarter, freq="Q")].to_numpy()
        for m in ("fixed", "last_complete", "early_signs", "hindsight"):
            out.append((name, m, (x[m] - x.actual).abs().mean() * 100, (x[m] * w).sum() / (x.actual * w).sum()))
    o = pd.DataFrame(out, columns=["period", "method", "mean_abs_error_points", "predicted_to_actual"])
    o.to_csv(Path(res) / "level_summary.csv", index=False); print(o.round(3).to_string(index=False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
