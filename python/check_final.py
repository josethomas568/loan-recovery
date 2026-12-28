"""After the final test (NOT PLANNED parts are marked). Scores 2017 from the frozen CSV with pandas only.
python python/check_final.py DATA_DIR RESULTS_DIR"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
from check_recovery import design
D, R = map(Path, sys.argv[1:3])
d = pd.read_csv(D / "charged_off.csv"); tr = d[d.part.isin(["dev", "valid"])]; f = d[d.part == "final"].reset_index(drop=True)
for c in ("fico", "dti", "annual_inc", "revol_util", "inq", "open_acc", "mort_acc", "pub_rec", "tot_cur_bal"): f[c] = f[c].fillna(tr[c].median())
big = tr.purpose.value_counts(normalize=True); f.loc[~f.purpose.isin(big[big >= .02].index), "purpose"] = "zz_rest"
x = design(f); x["purpose_grest"] = (f.purpose == "zz_rest") * 1.0
for p in f.purpose.unique(): x["purpose_g" + p] = (f.purpose == p) * 1.0
x["(Intercept)"] = 1.0; x["emp10"] = (f.emp_length == "10+ years") * 1.0; x["emp_none"] = f.emp_length.isna() * 1.0
x["verified"] = (f.verification == "Verified") * 1.0; x["log_tot_bal"] = np.log1p(f.tot_cur_bal)
for c in ("open_acc", "mort_acc", "pub_rec"): x[c] = f[c]
s = pd.read_csv(R / "high_payer_states.csv", keep_default_na=False).set_index("state").effect.astype(float); x["state_effect"] = f.state.map(s).fillna(0)
b = pd.read_csv(R / "high_payer_coefficients.csv").set_index("term").estimate
p = 1 / (1 + np.exp(-(x[b.index] @ b))); y = (f.rr > .25).astype(int); usd = f.rr * f.balance
v = pd.read_csv(R / "high_payer_final.csv").set_index("measure").value
k = p.rank(method="first", ascending=False) <= np.ceil(len(p) * .2)
print("AUC", roc_auc_score(y, p), v.auc, "| top20", y[k].sum() / y.sum(), v.top20, "| count", p.sum() / y.sum(), v.count_ratio)
print("NOT PLANNED: recovery cents per balance dollar, top fifth / all:", usd[k].sum() / f.balance[k].sum(), usd.sum() / f.balance.sum())
print("NOT PLANNED: high payers' share of dollars", usd[y == 1].sum() / usd.sum())
q = pd.to_datetime(f.co_date).dt.quarter
print(pd.DataFrame({"actual": y.groupby(q).mean(), "pred": p.groupby(q).mean(), "auc": [roc_auc_score(y[q == i], p[q == i]) for i in range(1, 5)]}).round(4))
z = p - 0; ns = 1 / (1 + np.exp(-((x[b.index] @ b) - x.state_effect * b.state_effect)))
print("NOT PLANNED: AUC without state", round(roc_auc_score(y, ns), 4), "| NY rate", y[f.state == "NY"].mean(), "others", y[f.state != "NY"].mean(), "| AUC outside NY", round(roc_auc_score(y[f.state != "NY"], p[f.state != "NY"]), 4))
