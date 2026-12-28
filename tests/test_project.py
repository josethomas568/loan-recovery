"""Known answers, simulated truth, no future data, and stops on bad data."""
import subprocess, sys, shutil
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import check_recovery, prepare, simulate  # noqa: E402


def run(*a, ok=True):
    r = subprocess.run([str(x) for x in a], cwd=ROOT, capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r.stdout + r.stderr


def tables(df, tmp):
    p = tmp / "raw.csv"; df.to_csv(p, index=False)
    return prepare.build(p, sim=True)


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    t = tmp_path_factory.mktemp("big")
    raw = simulate.simulate(500_000, 7); raw.to_csv(t / "raw.csv", index=False)
    run("python3", "python/prepare.py", t / "raw.csv", t / "d", "--sim")
    run("Rscript", "R/02_recovery_model.R", t / "d", t / "r", "valid")
    return t, raw


def loan(**k):
    b = dict(id="1", issue_d="Jan-2014", term=" 36 months", loan_status="Charged Off", application_type="Individual",
             policy_code="1.0", loan_amnt=10000, funded_amnt=10000, installment=350, int_rate="13.5%", grade="C",
             sub_grade="C2", purpose="other", home_ownership="RENT", annual_inc=60000, dti=15, fico_range_low=690,
             inq_last_6mths=0, delinq_2yrs=0, revol_util="50%", total_pymnt=4500, total_rec_prncp=2500,
             total_rec_int=1000, total_rec_late_fee=0, recoveries=1000, collection_recovery_fee=180)
    return {**b, **k}


def test_hand_example(tmp_path):
    con, rep = tables(pd.DataFrame([loan()]), tmp_path)
    r = con.execute("SELECT balance, net_recovery, rr, months_paid, CAST(co_date AS VARCHAR), part FROM charged_off").fetchone()
    # paid 3,500 of 350 = 10 months; January 2014 + 10 + 6 = May 2015; 820 / 7,500
    assert r[:2] == (7500, 820) and r[2] == pytest.approx(820 / 7500) and r[3:] == (10, "2015-05-01", "dev")
    s = con.execute("SELECT net_loss, cash_gain, bad12 FROM strategy").fetchone()
    assert s == (6680, 4500 - 180 - 10000, False)
    v = dict(con.execute("SELECT mob, cum_loss_rate FROM vintage WHERE cut='grade'").fetchall())
    assert v[15] == 0 and v[16] == 0.75


def test_vintage_stops_at_age_of_youngest_loan(tmp_path):
    con, _ = tables(pd.DataFrame([loan(issue_d="Jan-2018"), loan(id="2", issue_d="Dec-2018")]), tmp_path)
    assert con.execute("SELECT max(mob) FROM vintage WHERE cut='issue year'").fetchone()[0] == 3


@pytest.mark.parametrize("change,check", [
    (dict(total_pymnt=5000), "payment_identity"),
    (dict(loan_status="Fully Paid"), "recoveries_only_on_bad_loans"),
    (dict(collection_recovery_fee=1200), "fee_not_above_recovery"),
    (dict(total_rec_late_fee=-15, recoveries=-1, total_pymnt=3484, collection_recovery_fee=-1), "no_negative_amounts"),
    (dict(installment=None), "no_null_key_fields")])
def test_bad_data_is_caught(tmp_path, change, check):
    _, rep = tables(pd.DataFrame([loan(**change)]), tmp_path)
    assert not rep["pass"][check]


def test_missing_column_and_wrong_row_count_stop(tmp_path):
    p = tmp_path / "raw.csv"
    pd.DataFrame([loan()]).drop(columns="recoveries").to_csv(p, index=False)
    run("python3", "python/prepare.py", p, tmp_path / "o", ok=False)
    pd.DataFrame([loan()]).to_csv(p, index=False)
    assert "a check failed" in run("python3", "python/prepare.py", p, tmp_path / "o", ok=False)


def test_model_finds_the_true_process(big):
    t, _ = big
    c = pd.read_csv(t / "r/coefficients.csv").set_index(["part", "term"])
    truth = {("any", k): v for k, v in simulate.TRUE_P.items() if k != "const"}
    truth |= {("rate", "owed_share"): simulate.TRUE_R["owed_share"], ("rate", "homeMORTGAGE"): simulate.TRUE_R["home_mortgage"]}
    for k, v in truth.items():
        assert abs(c.loc[k, "estimate"] - v) < 4 * c.loc[k, "se"], k


def test_python_agrees_with_r(big):
    t, _ = big
    m = check_recovery.compare(t / "d", t / "r")
    assert m["diff"].notna().all() and m["diff"].max() < 1e-5


def test_no_future_data(big, tmp_path):
    """Change every later account and add later-known columns: the fit must not move."""
    t, _ = big
    d = pd.read_csv(t / "d/charged_off.csv"); g = np.random.default_rng(0); late = d.part != "dev"
    d.loc[late, "rr"] = g.random(late.sum()); d.loc[late, "fico"] = 600; d.loc[late, "grade"] = "A"
    d.loc[d.part == "dev", "net_recovery"] = 1; d["last_fico_range_high"] = 1
    (tmp_path / "d").mkdir(); d.to_csv(tmp_path / "d/charged_off.csv", index=False)
    run("Rscript", "R/02_recovery_model.R", tmp_path / "d", tmp_path / "r", "valid")
    a, b = (pd.read_csv(x / "r/coefficients.csv").estimate for x in (t, tmp_path))
    assert np.allclose(a, b, atol=1e-10)


def test_final_test_runs_one_time(big, tmp_path):
    t, _ = big
    cmd = ("Rscript", "R/02_recovery_model.R", t / "d", tmp_path / "r", "final")
    run(*cmd)
    assert "already used" in run(*cmd, ok=False)


def test_strategy_rules_reject_the_same_dollars(big, tmp_path):
    t, _ = big
    run("Rscript", "R/03_strategy.R", t / "d", tmp_path)
    s = pd.read_csv(tmp_path / "strategy.csv").pivot(index="plan_reject", columns="rule", values="dollars_kept")
    assert (s.model - s.sub_grade).abs().max() < 0.001
    run("Rscript", "R/04_ab_design.R", tmp_path)
    a = pd.read_csv(tmp_path / "ab_design.csv").set_index("measure").value
    assert abs(a.false_alarm_rate - .05) < .006 and abs(a.power - .9) < .015


def test_shuffled_recovery_gives_no_ranking(big, tmp_path):
    """Negative control: with recoveries shuffled, the AUC must be about 0.5."""
    t, _ = big
    d = pd.read_csv(t / "d/charged_off.csv"); d["rr"] = np.random.default_rng(1).permutation(d.rr)
    (tmp_path / "d").mkdir(); d.to_csv(tmp_path / "d/charged_off.csv", index=False)
    run("Rscript", "R/02_recovery_model.R", tmp_path / "d", tmp_path / "r", "valid")
    e = pd.read_csv(tmp_path / "r/recovery_valid.csv").set_index("measure").value
    assert abs(e.auc - .5) < .02


def test_auc_with_large_counts():
    """The product of the two group sizes is above the R integer limit (found Dec 28 on the real data)."""
    o = run("Rscript", "-e", 'source("R/functions.R"); y <- rep(0:1, each=1e5); cat(auc(y, y), auc(y, rep(1:2, 1e5)))')
    assert o.split()[-2:] == ["1", "0.5"]
