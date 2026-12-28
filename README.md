# Personal-loan recoveries and approval strategy

Which charged-off loans pay money back, and which approval rule balances volume and loss? Lending Club loans, 2.26 million rows. December 28, 2026, **first draft**. The 2017 final test is reserved and **not used yet**, so the recovery results are validation results.

## Results

**1. The borrower tells us very little about the recovery.** On 45,905 accounts charged off in 2016, the planned two-part model did not beat a simple average by grade (dollar error 0.1% worse). Its AUC for "any recovery" is 0.599. A boosted-tree model gives 0.598.

**2. The period tells us more.** In a typical quarter, about 65% of paying accounts have a net recovery within one percentage point of one common rate: about 6% in 2013, 14% in 2014, 8% in late 2016. This fits a bulk debt sale at one price. That is our reading; the file does not say it.

![Recovery rate by quarter](figures/recovery_rate_by_quarter.png)

**3. Our approval model did not beat Lending Club's sub-grade.** On 338,162 loans ($4.3 billion) issued January 2014 to August 2015:

| Rule | Loan dollars kept | Charge-off rate | Net loss rate | Cash return, not discounted |
|---|---|---|---|---|
| Approve all | 100% | 14.3% | 7.1% | 7.7% |
| Our model | 91.0% | 12.8% | 6.4% | 7.9% |
| Sub-grade | 91.0% | 12.9% | 6.2% | 7.9% |

The rejected loans still returned 5 to 6 cents for each dollar. So a tighter rule cuts the loss rate, but also cuts total cash.

![Strategy](figures/strategy_tradeoff.png)

**4. A/B test design:** 46,860 booked loans per group, to find a fall in 12-month charge-offs from 1.84% to 1.57% with 90% power.

## Pass marks (set before the file was opened)

| Mark | Validation, 2016 | Result |
|---|---|---|
| 1. AUC at least 0.60 | 0.599 | Not met |
| 2. Dollar error 2% lower than grade average | 0.1% higher | Not met |
| 3. Total dollars within 15% | 12% too high | Met |
| 4. Top 20% holds 5 points more than balance alone | 0.1 points more | Not met |
| 5. Python fit equals R fit | largest difference below 0.00001 | Met |
| 6. Model beats sub-grade at 10% | 14.6 against 16.8 cents of loss per rejected dollar | **Failed** (this is the planned test) |

Marks 1 to 4 are official only on the 2017 accounts.

## Limits
- One snapshot (March 2019): no charge-off date and no recovery dates. The estimated date agrees with the last payment date within one month for 96% of accounts with no recovery.
- Approved loans only. Hindsight: the development outcomes were complete only in 2019.
- Association, not cause. "Debt sale" is an inference.

## Run
`python3 -m pytest tests` (simulated loans, 15 tests). `./run.sh accepted_2007_to_2018Q4.csv.gz data/real results`. The final test is a separate command. Read `PLAN.md` for the method. The raw file (Kaggle, `wordsforthewise/lending-club`) is not in this repository.

Needs R (data.table, ggplot2) and Python (duckdb, pandas, statsmodels, scikit-learn, lightgbm, pytest).
