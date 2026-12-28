"""NOT PLANNED (added after validation). Are recoveries one price per period, or do they differ by borrower?
Uses charge-offs from 2013 to 2016 only.   python python/flat_price.py DATA RESULTS"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
from sklearn.metrics import roc_auc_score

NUM = "balance owed_share months_paid term int_rate fico dti annual_inc revol_util inq".split()

def common_price(r, width=0.01):
    """Most crowded window of the given width: (center, share of accounts in it)."""
    r = np.sort(np.asarray(r)); hi = np.searchsorted(r, r + width, side="right"); k = (hi - np.arange(len(r))).argmax()
    return r[k:hi[k]].mean(), (hi[k] - k) / len(r)

def main(data, res):
    d = pd.read_csv(Path(data) / "charged_off.csv", parse_dates=["co_date"]); d = d[d.part.isin(["dev", "valid"])].copy()
    d["q"] = d.co_date.dt.to_period("Q").astype(str); pos = d[d.rr > 0.005]
    rng = np.random.default_rng(0); rows = []
    for q, g in pos.groupby("q"):
        price, share = common_price(g.rr)
        # comparison: the same number of accounts drawn from all quarters together
        ref = common_price(rng.choice(pos.rr, len(g), replace=False))[1]
        rows.append((q, len(g), price, share, ref))
    p = pd.DataFrame(rows, columns=["quarter", "accounts", "common_net_rate", "share_within_1_point", "same_if_quarters_mixed"])
    p.to_csv(Path(res) / "common_price.csv", index=False); print(p.round(4).to_string(index=False))
    # can a flexible model find borrower signal that the planned model missed?
    X = pd.concat([d[NUM], d[["home_ownership", "purpose", "grade"]].astype("category")], axis=1)
    dv, va = d.part == "dev", d.part == "valid"; kw = dict(learning_rate=.03, num_leaves=15, min_child_samples=200, n_estimators=300, subsample=.8, subsample_freq=1, random_state=0, verbose=-1)
    c = lgb.LGBMClassifier(**kw).fit(X[dv], d.rr[dv] > 0); r = lgb.LGBMRegressor(**kw).fit(X[dv], d.rr[dv])
    act = (d.rr * d.balance)[va]; bal = d.balance[va]; last = d[dv & (d.co_date >= "2015-07-01")]
    grade = d.grade[va].map(d[dv].groupby("grade").rr.mean())
    forms = {"flat: development average": d.rr[dv].mean(), "flat: last 6 months of development": last.rr.mean(), "grade average": grade, "boosted trees (LightGBM)": r.predict(X[va])}
    out = pd.DataFrame([(k, np.sqrt(np.mean((v * bal - act) ** 2)), (v * bal).sum() / act.sum()) for k, v in forms.items()], columns=["form", "rmse", "dollars_ratio"])
    v = pd.read_csv(Path(res) / "recovery_valid.csv").set_index("measure").value
    out.loc[len(out)] = ["planned two-part model (R)", v.rmse_model, v.dollars_ratio]
    out.to_csv(Path(res) / "forms_valid.csv", index=False); print(out.round(4).to_string(index=False))
    a = roc_auc_score(d.rr[va] > 0, c.predict_proba(X[va])[:, 1]); print("LightGBM AUC, any recovery, validation:", round(a, 4))
    # rate variation explained by period and by borrower inputs, inside development (in-sample R2, OLS)
    y = d.rr[dv]; Z = lambda f: np.column_stack([np.ones(dv.sum()), f])
    r2 = lambda M: 1 - ((y - M @ np.linalg.lstsq(M, y, rcond=None)[0]) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    per = pd.get_dummies(d.q[dv], drop_first=True).to_numpy(float); num = d.loc[dv, NUM].fillna(d.loc[dv, NUM].median()); num = ((num - num.mean()) / num.std()).to_numpy()
    s = pd.DataFrame({"measure": ["lgbm_auc_valid", "r2_quarter", "r2_borrower", "median_share_within_1_point"], "value": [a, r2(Z(per)), r2(Z(num)), p.share_within_1_point.median()]})
    s.to_csv(Path(res) / "flat_price_summary.csv", index=False); print(s)

if __name__ == "__main__": main(*sys.argv[1:3])
