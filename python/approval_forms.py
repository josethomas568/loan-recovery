"""Can ANY model on application data beat the sub-grade? Fit 2012 to August 2013, check September 2013 to August 2015.
Exploration on validation loans only; the fresh loans are not read.   python python/approval_forms.py DATA RESULTS"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
from sklearn.metrics import roc_auc_score
d = pd.read_csv(Path(sys.argv[1]) / "approval24.csv"); d = d[d.part != "fresh"].reset_index(drop=True); d["sub"] = d.sub_grade.map(lambda s: (ord(s[0]) - 65) * 5 + int(s[1]))
N = "funded fico dti annual_inc revol_util inq delinq open_acc mort_acc pub_rec tot_cur_bal".split(); C = "home_ownership purpose state emp_length verification".split()
X = pd.concat([d[N + ["sub"]], d[C].astype("category")], axis=1); f, v = d.part == "fit", d.part == "valid"; y = d.bad24.astype(int)
tie = np.random.default_rng(1).random(len(d)); F, L = d.funded[v].to_numpy(), d.co_dollars[v].to_numpy()
def rej(s, share):
    o = np.lexsort((tie[v], -np.asarray(s))); k = np.cumsum(F[o]) <= share * F.sum(); return L[o][k].sum() / F[o][k].sum()
out = []
def add(n, s): out.append([n, roc_auc_score(y[v], s)] + [rej(s, q) for q in (.05, .1, .2, .3)])
kw = dict(learning_rate=.03, num_leaves=15, min_child_samples=300, n_estimators=250, subsample=.8, subsample_freq=1, reg_lambda=5, random_state=0, verbose=-1)
add("sub-grade", X["sub"][v])
for n, c in {"trees: application + state": N + C, "trees: application + state + sub-grade": N + C + ["sub"]}.items():
    add(n, lgb.LGBMClassifier(**kw).fit(X.loc[f, c], y[f]).predict_proba(X.loc[v, c])[:, 1])
c = N + C + ["sub"]; r = d.co_dollars / d.funded
add("trees: loss rate, dollar weighted", lgb.LGBMRegressor(**kw).fit(X.loc[f, c], r[f], sample_weight=d.funded[f]).predict(X.loc[v, c]))
o = pd.DataFrame(out, columns=["form", "auc", "loss_per_rejected_5", "at_10", "at_20", "at_30"]); o.to_csv(Path(sys.argv[2]) / "approval_forms_trees_valid.csv", index=False); print(o.round(4).to_string(index=False))
