"""Main numbers again with pandas from the raw file, without the project's SQL or R.  python python/recompute.py RAW RESULTS"""
import sys
import numpy as np, pandas as pd
use = "id issue_d term loan_status application_type policy_code funded_amnt installment sub_grade total_pymnt total_rec_prncp total_rec_late_fee recoveries collection_recovery_fee".split()
r = pd.read_csv(sys.argv[1], usecols=use, dtype={"id": str}, low_memory=False); r = r[r.id.str.fullmatch(r"\d+", na=False)]
t = pd.to_datetime(r.issue_d, format="%b-%Y"); r["m"] = t.dt.year * 12 + t.dt.month
r = r[(r.application_type == "Individual") & (r.policy_code == 1) & (r.m >= 2012 * 12 + 1)]
co = r.loan_status.str.contains("Charged Off"); bal = r.funded_amnt - r.total_rec_prncp; net = r.recoveries - r.collection_recovery_fee
paid = (r.total_pymnt - r.recoveries - r.total_rec_late_fee) / r.installment
when = np.minimum(r.m + np.floor(paid + .5) + 6, 2019 * 12 + 3) - 1
R = pd.read_csv(sys.argv[2] + "/recovery_valid.csv").set_index("measure").value
S = pd.read_csv(sys.argv[2] + "/strategy.csv"); out = []
v = co & (bal > 0) & (when // 12 == 2016)
out += [("validation accounts", v.sum(), R.n), ("validation recovery rate", (np.minimum(net, bal)[v]).sum() / bal[v].sum(), R.actual_rr)]
s = r[(r.term.str.contains("36")) & (r.m <= 2015 * 12 + 8) & (r.m >= 2014 * 12 + 1) & (co | r.loan_status.str.contains("Fully Paid"))]
c = co[s.index]; loss = np.where(c, bal[s.index] - net[s.index], 0); gain = s.total_pymnt - s.collection_recovery_fee - s.funded_amnt
b = S[(S.rule == "model") & (S.plan_reject == 0)].iloc[0]
out += [("charge-off rate", c.mean(), b.chargeoff_rate), ("net loss rate", loss.sum() / s.funded_amnt.sum(), b.net_loss_rate), ("cash return", gain.sum() / s.funded_amnt.sum(), b.cash_return)]
# sub-grade rule, 10%: sort by sub-grade, reject the same dollars; ties random, so allow a small difference
g = S[(S.rule == "sub_grade") & (S.plan_reject == .1)].iloc[0]
o = s.assign(loss=loss).sample(frac=1, random_state=9).sort_values("sub_grade", ascending=False, kind="stable")
k = o.funded_amnt.cumsum() <= (1 - g.dollars_kept) * s.funded_amnt.sum()
out += [("sub-grade 10%: loss per rejected dollar", o.loss[k].sum() / o.funded_amnt[k].sum(), g.loss_per_rejected_dollar)]
x = pd.DataFrame(out, columns=["measure", "recomputed", "reported"]); x["diff"] = x.recomputed - x.reported
x.to_csv(sys.argv[2] + "/recompute.csv", index=False); print(x.to_string())
