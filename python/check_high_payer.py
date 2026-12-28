"""Mark H5: the high-payer model again in Python.   python python/check_high_payer.py DATA_DIR RESULTS_DIR"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm
from check_recovery import design


def compare(data, res):
    d = pd.read_csv(Path(data) / "charged_off.csv"); d = d[d.part.isin(["dev", "valid"])].reset_index(drop=True)
    y = (d.rr > .25).astype(float); x = design(d); p = y.mean()
    g = y.groupby(d.state).agg(["sum", "size"]); q = (g["sum"] + 200 * p) / (g["size"] + 200)
    x["state_effect"] = d.state.map(np.log(q / (1 - q)) - np.log(p / (1 - p))).fillna(0)
    x["emp10"] = (d.emp_length == "10+ years").astype(float); x["emp_none"] = d.emp_length.isna().astype(float)
    x["verified"] = (d.verification == "Verified").astype(float)
    x["log_tot_bal"] = np.log1p(d.tot_cur_bal.fillna(d.tot_cur_bal.median()))
    for c in ("open_acc", "mort_acc", "pub_rec"):
        x[c] = d[c].fillna(d[c].median())
    x = x.loc[:, (x.nunique() > 1) | (x.columns == "(Intercept)")]
    m, s = x.mean(), x.std(); m["(Intercept)"], s["(Intercept)"] = 0, 1
    b = sm.GLM(y, (x - m) / s, sm.families.Binomial()).fit(tol=1e-13, maxiter=200).params / s
    b["(Intercept)"] -= (b * m).sum()
    o = pd.read_csv(Path(res) / "high_payer_coefficients.csv").merge(b.rename("python").rename_axis("term").reset_index(), how="outer", on="term")
    o["diff"] = (o.estimate - o.python).abs().fillna(np.inf)
    return o


if __name__ == "__main__":
    o = compare(*sys.argv[1:3]); ok = o["diff"].max() < 1e-5
    print(f"terms {len(o)}, largest difference {o['diff'].max():.2e}, mark H5 {'PASS' if ok else 'FAIL'}")
    pd.DataFrame({"terms": [len(o)], "largest_difference": [o["diff"].max()], "pass": [ok]}).to_csv(Path(sys.argv[2]) / "high_payer_python_check.csv", index=False)
    sys.exit(not ok)
