"""Is the estimated charge-off month reasonable? Compare it with last payment month + 5
(first missed payment one month later, charge-off about 4 to 5 months after that),
for accounts with NO recovery, where last_pymnt_d cannot be a recovery payment.
Uses charge-offs before 2017 only.   python python/check_dates.py RAW RESULTS"""
import sys
sys.path.insert(0, "python")
from prepare import build
con, _ = build(sys.argv[1])
con.execute("""CREATE TABLE x AS SELECT l.id, l.is_co, l.recoveries>0 AS rec, l.months_paid,
 date_diff('month', l.issue_d, CAST(try_strptime('01-'||r.last_pymnt_d,'%d-%b-%Y') AS DATE)) AS last_mob
 FROM loans l JOIN raw r ON r.id = CAST(l.id AS VARCHAR) WHERE l.in_pop AND l.is_co AND l.co_date < DATE '2017-01-01'""")
r = con.execute("""SELECT rec AS has_recovery, count(*) n, median(last_mob-months_paid) median_gap, avg(last_mob-months_paid) mean_gap,
 avg(CAST(abs(last_mob-months_paid)<=1 AS INT)) within_1, avg(CAST(abs(last_mob-months_paid)<=3 AS INT)) within_3,
 quantile_cont(last_mob-months_paid,[.05,.95]) q05_q95, avg(CAST(last_mob IS NULL AS INT)) no_date FROM x GROUP BY 1 ORDER BY 1""").df()
print(r.to_string()); r.to_csv(sys.argv[2] + "/date_check.csv", index=False)
