"""Build the one-page dashboard from summary tables (no loan-level rows).
python python/build_dashboard.py DATA_DIR RESULTS_DIR OUT_HTML"""
import json
import sys
from pathlib import Path
import pandas as pd
from level_forecast import quarters

data, res, out = map(Path, sys.argv[1:4])
rec = lambda f: json.loads(f.to_json(orient="records", double_precision=6))
m = pd.read_csv(data / "dash_month.csv"); g = quarters(pd.read_csv(data / "settle.csv", parse_dates=["co_date"])).reset_index()
high = pd.DataFrame({"q": g.q.astype(str), "n": g.n, "high": g.high / g.n, "early": g.early / g.n})
D = dict(months=sorted(m.m.unique()), month=rec(m), age=rec(pd.read_csv(data / "dash_age.csv")), high=rec(high),
         fifths=rec(pd.read_csv(res / "high_payer_fifths.csv")[["fifth", "predicted", "actual"]]),
         cut=rec(pd.read_csv(res / "strategy.csv")[["rule", "dollars_kept", "net_loss_rate", "cash_return", "cash_gain_musd"]]))
t = (Path(__file__).resolve().parents[1] / "dashboard/template.html").read_text()
out.write_text(t.replace("/*DATA*/", json.dumps(D, separators=(",", ":")))); print(out, round(out.stat().st_size / 1024), "KB")
