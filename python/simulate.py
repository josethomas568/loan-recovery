"""Simulated loans with a KNOWN recovery process. For code tests only.
Numbers from this file are not Lending Club results.

  python python/simulate.py OUT_FILE [n] [seed]
"""
import sys
import numpy as np
import pandas as pd

TRUE_P = dict(const=0.4, log_balance=0.35, months_paid=0.02, fico=0.006)
TRUE_R = dict(const=-2.0, owed_share=-0.8, home_mortgage=0.4)
TRUE_H = dict(const=-2.6, NY=0.9, log_balance=-0.3)   # high payers
SNAP = pd.Period("2019-03", "M")


def simulate(n=120_000, seed=1, high_payers=True):
    g = np.random.default_rng(seed)
    issue = pd.PeriodIndex(pd.Period("2012-01", "M") + g.integers(0, 84, n))
    term = np.where(g.random(n) < .25, 60, 36)
    funded = np.clip(np.round(g.gamma(2.2, 6800, n) / 25) * 25, 1000, 40000)
    fico = np.clip(np.round(g.normal(696, 30, n) / 5) * 5, 660, 845)
    dti = g.gamma(4, 4.5, n).clip(0, 60).round(2)
    inc = np.exp(g.normal(11.1, .5, n)).round(-2)
    home = g.choice(["MORTGAGE", "RENT", "OWN"], n, p=[.49, .4, .11])
    lp = -1.9 - .02 * (fico - 700) + .03 * (dti - 18) + .5 * (term == 60)
    sg = np.clip(((lp + g.normal(0, .5, n) + 3.6) / 3.2 * 35).astype(int), 0, 34)
    grade = np.array(list("ABCDEFG"))[sg // 5]
    rate = 5.5 + .7 * sg
    i = rate / 1200
    inst = funded * i / (1 - (1 + i) ** -term)
    age = np.array([(SNAP - p).n for p in issue])
    paid = np.minimum(g.integers(0, term), term - 1)
    co = (g.random(n) < 1 / (1 + np.exp(-lp))) & (paid + 6 <= age)
    k = np.where(co, paid, np.minimum(age, term))
    bal = np.maximum(funded * (1 + i) ** k - inst * ((1 + i) ** k - 1) / i, 0)
    prn, intr = funded - bal, inst * k - (funded - bal)
    owed = bal / funded
    x1 = TRUE_P["const"] + TRUE_P["log_balance"] * (np.log(np.maximum(bal, 1)) - 9) + TRUE_P["months_paid"] * (k - 12) + TRUE_P["fico"] * (fico - 700)
    x2 = TRUE_R["const"] + TRUE_R["owed_share"] * owed + TRUE_R["home_mortgage"] * (home == "MORTGAGE")
    mu = 1 / (1 + np.exp(-x2))
    rr = g.beta(mu * 6, (1 - mu) * 6)
    # some accounts settle for 30 to 60% of the balance; the chance depends on state and balance (known answer)
    g2 = np.random.default_rng(seed + 1000); state = g2.choice(["NY", "CA", "TX", "FL"], n, p=[.2, .3, .3, .2])
    settle = high_payers & (g2.random(n) < 1 / (1 + np.exp(-(TRUE_H["const"] + TRUE_H["NY"] * (state == "NY") + TRUE_H["log_balance"] * (np.log(np.maximum(bal, 1)) - 9)))))
    if high_payers:
        rr = np.minimum(rr, .24)
    rec = np.where(co & (g.random(n) < 1 / (1 + np.exp(-x1))), rr * bal, 0) / .82
    rec = np.where(co & settle, g2.uniform(.3, .6, n) * bal / .82, rec)
    status = np.where(co, "Charged Off", np.where(age >= term, "Fully Paid", "Current"))
    lag = g2.integers(0, 13, n); sd = pd.PeriodIndex([p + int(m) for p, m in zip(issue, k + 6 + lag)], freq="M").strftime("%b-%Y")
    f = lambda a: np.round(a, 6)
    d = pd.DataFrame(dict(
        id=np.arange(1, n + 1).astype(str), issue_d=issue.strftime("%b-%Y"), term=[f" {t} months" for t in term],
        loan_status=status, application_type="Individual", policy_code=1.0, loan_amnt=funded, funded_amnt=funded,
        installment=f(inst), int_rate=np.round(rate, 2), grade=grade,
        sub_grade=[a + str(s % 5 + 1) for a, s in zip(grade, sg)],
        purpose=g.choice(["debt_consolidation", "credit_card", "other", "small_business"], n, p=[.6, .25, .13, .02]),
        home_ownership=home, annual_inc=inc, dti=dti, fico_range_low=fico, inq_last_6mths=g.poisson(.6, n),
        delinq_2yrs=g.poisson(.2, n), revol_util=(g.beta(2.2, 2, n) * 100).round(1),
        total_pymnt=f(inst * k + rec), total_rec_prncp=f(prn), total_rec_int=f(intr), total_rec_late_fee=0.0,
        recoveries=f(rec), collection_recovery_fee=f(rec * .18),
        emp_length=g2.choice(["10+ years", "2 years", None], n), verification_status=g2.choice(["Verified", "Not Verified"], n),
        addr_state=state, open_acc=g2.poisson(11, n), mort_acc=g2.poisson(1.6, n), pub_rec=g2.poisson(.2, n),
        settlement_date=np.where(co & settle, sd, None), tot_cur_bal=g2.gamma(1.5, 9e4, n).round()))
    return pd.concat([d, pd.DataFrame({"id": ["Total amount funded in policy code 1: 0"]})], ignore_index=True)


if __name__ == "__main__":
    a = sys.argv
    simulate(int(a[2]) if len(a) > 2 else 120_000, int(a[3]) if len(a) > 3 else 1).to_csv(a[1], index=False)
