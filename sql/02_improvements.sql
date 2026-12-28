-- approval test: charge-off within 24 months of issue, which every loan here was old enough to show
CREATE OR REPLACE TABLE approval24 AS
SELECT id, issue_d, CASE WHEN issue_d <= DATE '2013-08-01' THEN 'fit' WHEN issue_d <= DATE '2015-08-01' THEN 'valid' ELSE 'fresh' END AS part,
  funded, fico, dti, annual_inc, home_ownership, purpose, revol_util, inq, delinq, sub_grade, state, emp_length, verification,
  open_acc, mort_acc, pub_rec, tot_cur_bal,
  coalesce(is_co AND co_mob <= 24, false) AS bad24,
  CASE WHEN is_co AND co_mob <= 24 THEN balance ELSE 0 END AS co_dollars
FROM loans WHERE in_pop AND term = 36 AND issue_d <= DATE '2017-02-01' ORDER BY id;

-- settlement timing. Used only as "was a settlement signed by month X", never as a model input
CREATE OR REPLACE TABLE settle AS
SELECT c.id, c.co_date, c.rr > 0.25 AS high,
  date_diff('month', c.co_date, CAST(try_strptime('01-'||r.settlement_date, '%d-%b-%Y') AS DATE)) AS settle_lag
FROM charged_off c JOIN raw r ON r.id = CAST(c.id AS VARCHAR) WHERE c.part <> 'unused' ORDER BY 1;

-- dashboard cubes: counts and dollars only, no loan-level rows. Exact decimals, so that each run gives the same file
CREATE OR REPLACE TABLE dash_month AS
SELECT strftime(issue_d, '%Y-%m') AS m, term, grade AS g, count(*) AS n, round(sum(funded::DECIMAL(18,2))) AS f, round(sum((funded * int_rate)::DECIMAL(18,2))) AS fr,
  CASE WHEN min(date_diff('month', issue_d, getvariable('snapshot'))) >= 12 THEN round(sum(CASE WHEN is_co AND co_mob <= 12 THEN balance::DECIMAL(18,2) ELSE 0 END)) END AS l12
FROM loans WHERE in_pop GROUP BY ALL ORDER BY ALL;
CREATE OR REPLACE TABLE dash_age AS
WITH c AS (SELECT year(issue_d) AS y, term, grade AS g, co_mob, is_co, balance, funded FROM loans WHERE in_pop),
b AS (SELECT y, term, g, sum(funded::DECIMAL(18,2)) AS f FROM c GROUP BY ALL),
a AS (SELECT unnest(range(0, 61, 3)) AS mob)
SELECT b.y, b.term, b.g, a.mob, round(b.f) AS f, round(coalesce(sum(c.balance::DECIMAL(18,2)) FILTER (c.is_co AND c.co_mob <= a.mob), 0)) AS l
FROM b JOIN a ON a.mob <= least(b.term + 6, date_diff('month', make_date(b.y::BIGINT, 12, 1), getvariable('snapshot')))
JOIN c ON c.y = b.y AND c.term = b.term AND c.g = b.g GROUP BY b.y, b.term, b.g, a.mob, b.f ORDER BY ALL;
