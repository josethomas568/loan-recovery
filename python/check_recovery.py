"""Mark 5: fit the two-part model again in Python, written separately from the R code.

  python python/check_recovery.py DATA_DIR RESULTS_DIR
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm


def design(d):
    x = pd.DataFrame({"(Intercept)": 1.0}, index=d.index)
    fill = lambda c: d[c].fillna(d[c].median())
    x["log_balance"] = np.log(d.balance)
    x["owed_share"], x["months_paid"] = d.owed_share, d.months_paid
    x["term60"] = (d.term == 60).astype(float)
    x["int_rate"], x["fico"] = d.int_rate, fill("fico")
    x["dti"] = fill("dti").clip(0, 60)
    x["log_income"] = np.log(fill("annual_inc").clip(lower=1000))
    for h in ("MORTGAGE", "OWN"):
        x["home" + h] = (d.home_ownership == h).astype(float)
    big = d.purpose.value_counts(normalize=True)
    big = [p for p in big[big >= .02].index if p != "debt_consolidation"]
    for p in big:
        x["purpose_g" + p] = (d.purpose == p).astype(float)
    x["purpose_grest"] = (~d.purpose.isin(big + ["debt_consolidation"])).astype(float)
    x["revol_util"], x["inq"] = fill("revol_util"), fill("inq")
    return x.loc[:, (x.nunique() > 1) | (x.columns == "(Intercept)")]


def fit(d):
    x = design(d)
    # standardize for a stable fit, then change the coefficients back to the original units
    mu, sd = x.mean(), x.std().replace(0, 1); mu["(Intercept)"] = 0; sd["(Intercept)"] = 1
    out = []
    for part, y, keep in (("any", (d.rr > 0).astype(float), slice(None)), ("rate", d.rr, d.rr > 0)):
        b = sm.GLM(y[keep], ((x - mu) / sd)[keep], sm.families.Binomial()).fit(tol=1e-13, maxiter=200).params
        b = b / sd; b["(Intercept)"] -= (b * mu).sum()
        out.append(pd.DataFrame({"part": part, "term": b.index, "python": b.values}))
    return pd.concat(out)


def compare(data_dir, res):
    d = pd.read_csv(Path(data_dir) / "charged_off.csv")
    m = pd.read_csv(Path(res) / "coefficients.csv").merge(fit(d[d.part == "dev"]), how="outer", on=["part", "term"])
    m["diff"] = (m.estimate - m.python).abs()
    return m


if __name__ == "__main__":
    m = compare(*sys.argv[1:3])
    ok = m["diff"].notna().all() and m["diff"].max() < 1e-5
    print(f"terms {len(m)}, largest difference {m['diff'].max():.2e}, mark 5 {'PASS' if ok else 'FAIL'}")
    pd.DataFrame({"terms": [len(m)], "largest_difference": [m["diff"].max()], "pass": [ok]}).to_csv(Path(sys.argv[2]) / "python_check.csv", index=False)
    sys.exit(not ok)
