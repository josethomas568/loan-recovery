"""Load the raw file, run the checks in PLAN.md section 3, build the tables.

  python python/prepare.py RAW_FILE OUT_DIR [--sim]
"""
import json
import sys
from pathlib import Path
import duckdb

SQL = Path(__file__).resolve().parents[1] / "sql/01_prepare.sql"
SNAPSHOT = "2019-03-01"
EXPECTED_LOANS = 2_260_668
REQUIRED = """id issue_d term loan_status application_type policy_code loan_amnt funded_amnt installment
int_rate grade sub_grade purpose home_ownership annual_inc dti fico_range_low inq_last_6mths delinq_2yrs
revol_util total_pymnt total_rec_prncp total_rec_int total_rec_late_fee recoveries
collection_recovery_fee addr_state emp_length verification_status open_acc mort_acc pub_rec
tot_cur_bal settlement_date""".split()


def build(raw, sim=False):
    con = duckdb.connect()
    con.execute(f"SET VARIABLE snapshot = DATE '{SNAPSHOT}'")
    con.execute(f"CREATE VIEW raw AS SELECT * FROM read_csv('{raw}', all_varchar=true, header=true)")
    have = {r[0] for r in con.execute("DESCRIBE raw").fetchall()}
    missing = [c for c in REQUIRED if c not in have]
    if missing:
        raise SystemExit(f"STOP: missing columns {missing}")
    con.execute(SQL.read_text())
    con.execute(SQL.with_name("02_improvements.sql").read_text())
    q = lambda s: con.execute(s).fetchone()[0]
    n = q("SELECT count(*) FROM loans")
    c = {
        "loans": n,
        "duplicate_ids": n - q("SELECT count(DISTINCT id) FROM loans"),
        "payment_identity_share": q("SELECT avg(CAST(abs(total_pymnt-rec_prncp-rec_int-late_fee-recoveries)<=1 AS INT)) FROM loans"),
        "recoveries_on_open_or_paid": q("SELECT count(*) FROM loans WHERE recoveries>0 AND NOT is_co AND loan_status<>'Default'"),
        "fee_above_recovery": q("SELECT count(*) FROM loans WHERE fee > recoveries + 0.01"),
        "negative_amounts": q("SELECT count(*) FROM loans WHERE least(recoveries,fee,rec_prncp,rec_int,total_pymnt) < 0"),
        "null_key_fields": q("SELECT count(*) FROM loans WHERE issue_d IS NULL OR funded IS NULL OR recoveries IS NULL OR rec_prncp IS NULL OR installment IS NULL"),
        "charged_off_in_population": q("SELECT count(*) FROM charged_off"),
        "charged_off_zero_balance": q("SELECT count(*) FROM loans WHERE in_pop AND is_co AND balance<=0"),
        "recovery_above_balance": q("SELECT count(*) FROM charged_off WHERE over_balance"),
        "parts": dict(con.execute("SELECT part, count(*) FROM charged_off GROUP BY 1 ORDER BY 1").fetchall()),
    }
    ok = {
        "row_count": sim or n == EXPECTED_LOANS,
        "unique_ids": c["duplicate_ids"] == 0,
        "payment_identity": c["payment_identity_share"] >= 0.99,
        "recoveries_only_on_bad_loans": c["recoveries_on_open_or_paid"] == 0,
        "fee_not_above_recovery": c["fee_above_recovery"] == 0,
        "no_negative_amounts": c["negative_amounts"] == 0,
        "no_null_key_fields": c["null_key_fields"] == 0,
    }
    return con, {"simulated": sim, "counts": c, "pass": ok}


def main():
    raw, out = sys.argv[1], Path(sys.argv[2])
    con, rep = build(raw, "--sim" in sys.argv)
    out.mkdir(parents=True, exist_ok=True)
    print(json.dumps(rep, indent=1))
    (out / "field_check.json").write_text(json.dumps(rep, indent=1))
    if not all(rep["pass"].values()):
        raise SystemExit("STOP: a check failed. Find the cause; do not skip rows.")
    for t in ("charged_off", "strategy", "vintage", "approval24", "settle", "dash_month", "dash_age"):
        con.execute(f"COPY {t} TO '{out / (t + '.csv')}' (HEADER)")


if __name__ == "__main__":
    main()
