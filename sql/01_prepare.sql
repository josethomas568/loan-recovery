-- DuckDB. Input view: raw (all text). Output tables: loans, charged_off, strategy, vintage.
CREATE OR REPLACE TABLE loans AS
WITH t AS (
  SELECT CAST(id AS BIGINT) AS id,
    CAST(strptime('01-'||trim(issue_d), '%d-%b-%Y') AS DATE) AS issue_d,
    CAST(regexp_extract(term, '(\d+)', 1) AS INT) AS term,
    trim(loan_status) AS loan_status, trim(application_type) AS application_type,
    CAST(policy_code AS DOUBLE) AS policy_code,
    CAST(funded_amnt AS DOUBLE) AS funded, CAST(installment AS DOUBLE) AS installment,
    CAST(replace(trim(int_rate), '%', '') AS DOUBLE) AS int_rate,
    trim(grade) AS grade, trim(sub_grade) AS sub_grade, trim(purpose) AS purpose,
    trim(home_ownership) AS home_ownership,
    CAST(annual_inc AS DOUBLE) AS annual_inc, CAST(dti AS DOUBLE) AS dti,
    CAST(fico_range_low AS DOUBLE) AS fico, CAST(inq_last_6mths AS DOUBLE) AS inq,
    CAST(delinq_2yrs AS DOUBLE) AS delinq,
    CAST(replace(trim(revol_util), '%', '') AS DOUBLE) AS revol_util,
    CAST(total_pymnt AS DOUBLE) AS total_pymnt, CAST(total_rec_prncp AS DOUBLE) AS rec_prncp,
    CAST(total_rec_int AS DOUBLE) AS rec_int, CAST(total_rec_late_fee AS DOUBLE) AS late_fee,
    CAST(recoveries AS DOUBLE) AS recoveries,
    CAST(collection_recovery_fee AS DOUBLE) AS fee,
    trim(addr_state) AS state, trim(emp_length) AS emp_length, trim(verification_status) AS verification,
    CAST(open_acc AS DOUBLE) AS open_acc, CAST(mort_acc AS DOUBLE) AS mort_acc,
    CAST(pub_rec AS DOUBLE) AS pub_rec, CAST(tot_cur_bal AS DOUBLE) AS tot_cur_bal
  FROM raw WHERE regexp_matches(id, '^\d+$') AND loan_amnt IS NOT NULL
), d AS (
  SELECT *, loan_status LIKE '%Charged Off' AS is_co,
    funded - rec_prncp AS balance, recoveries - fee AS net_recovery,
    CAST(greatest(0, round((total_pymnt - recoveries - late_fee) / nullif(installment, 0))) AS INT) AS months_paid
  FROM t
)
SELECT *, months_paid + 6 AS co_mob,
  CASE WHEN is_co THEN least(CAST(issue_d + to_months(months_paid + 6) AS DATE), getvariable('snapshot')) END AS co_date,
  application_type = 'Individual' AND policy_code = 1 AND issue_d >= DATE '2012-01-01' AS in_pop
FROM d;

CREATE OR REPLACE TABLE charged_off AS
SELECT id, issue_d, co_date, date_diff('month', co_date, getvariable('snapshot')) AS months_since_co,
  CASE WHEN co_date BETWEEN DATE '2013-01-01' AND DATE '2015-12-31' THEN 'dev'
       WHEN year(co_date) = 2016 THEN 'valid'
       WHEN year(co_date) = 2017 THEN 'final' ELSE 'unused' END AS part,
  balance, funded, balance / funded AS owed_share, months_paid, term, int_rate, fico, dti, annual_inc,
  home_ownership, purpose, revol_util, inq, grade, net_recovery,
  least(1, greatest(0, net_recovery / balance)) AS rr,
  net_recovery > balance AS over_balance,
  state, emp_length, verification, open_acc, mort_acc, pub_rec, tot_cur_bal
FROM loans WHERE in_pop AND is_co AND balance > 0 ORDER BY id;

-- net_loss is principal not repaid, less net recovery
CREATE OR REPLACE TABLE strategy AS
SELECT id, issue_d, CASE WHEN issue_d < DATE '2014-01-01' THEN 'fit' ELSE 'test' END AS part,
  funded, fico, dti, annual_inc, home_ownership, purpose, revol_util, inq, delinq, sub_grade,
  is_co AS bad, is_co AND co_mob <= 12 AS bad12,
  CASE WHEN is_co THEN balance - net_recovery ELSE 0 END AS net_loss,
  total_pymnt - fee - funded AS cash_gain
FROM loans WHERE in_pop AND term = 36 AND issue_d <= DATE '2015-08-31'
  AND (is_co OR loan_status LIKE '%Fully Paid') ORDER BY id;

-- Cumulative charge-off dollars / funded dollars by age. A cohort stops at the
-- age that its YOUNGEST loan had reached, so all loans in it had the same time.
CREATE OR REPLACE TABLE vintage AS
WITH seg AS (
  SELECT 'issue year' AS cut, CAST(year(issue_d) AS VARCHAR) AS level, * FROM loans WHERE in_pop AND term = 36
  UNION ALL SELECT 'grade', grade, * FROM loans WHERE in_pop AND term = 36 AND issue_d <= DATE '2015-08-31'
  UNION ALL SELECT 'purpose', purpose, * FROM loans WHERE in_pop AND term = 36 AND issue_d <= DATE '2015-08-31'
), base AS (
  SELECT cut, level, count(*) AS loans, sum(funded) AS funded,
    min(date_diff('month', issue_d, getvariable('snapshot'))) AS max_age FROM seg GROUP BY ALL
), ages AS (SELECT unnest(range(0, 43)) AS mob)
SELECT b.cut, b.level, a.mob, b.loans,
  coalesce((SELECT sum(s.balance) FROM seg s WHERE s.cut = b.cut AND s.level = b.level AND s.is_co AND s.co_mob <= a.mob), 0) / b.funded AS cum_loss_rate
FROM base b JOIN ages a ON a.mob <= b.max_age ORDER BY ALL;
