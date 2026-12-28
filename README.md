# Personal-loan recoveries and approval strategy

Which charged-off loans pay money back, and which approval rule balances volume and loss? Lending Club loans, 2.26 million rows. December 28, 2026, version 3.

**[Open the live dashboard](https://josethomas568.github.io/loan-recovery/dashboard/)** (one file, `dashboard/index.html`). Monthly volume, 12-month charge-offs, loss by age, recovery and cut-off cost, with filters for term and grade.

## Main result: who pays clearly more than the common rate?

A small group pays more than 25% of the balance. In 2017 it was 9.8% of the charged-off accounts, and it brought 35% of the recovered dollars. An R model, frozen before the test, scored 72,710 accounts charged off in 2017, one time:

| Pass mark, set before the test | Result | |
|---|---|---|
| H1. AUC at least 0.58 | 0.598 | Passed |
| H2. Top 20% of scores hold at least 27% of the high payers | 28.5% (95% interval 27.5% to 29.5%) | Passed |
| H3. AUC 0.02 better than "smallest balance first" | 0.048 better (0.039 to 0.056) | Passed |
| H4. Predicted number within 20% of the actual number | 37% too low | **Failed** |
| H5. Python gives the same coefficients | difference below 0.00001 | Passed |

**The order is useful but weak. The level is wrong.** The share of high payers went up from 6.4% in 2016 to 9.8% in 2017, and the model could not know this. Do not use its probabilities.

![High payers](figures/high_payer_final.png)

After the test (not planned): the top fifth recovered 11.7 cents for each dollar of balance, against 10.1 cents for all accounts. New York had almost twice the average share in development, but was only a little above the others in 2017.

## Two improvements that did not work (added after the test)

**Level correction.** We forecast the 2017 share with only what a lender knew then. High payers appear late, so every realistic method was too low:

| Method | Predicted / actual, 2017 |
|---|---|
| Average of complete quarters | 0.48 |
| Last complete quarter | 0.57 |
| Early settlements | 0.68 |
| Previous quarter, with hindsight (not possible in practice) | 0.89 |

**Application data plus sub-grade.** Fit on loans issued to August 2013, checked on 379,305 loans issued September 2013 to August 2015. AUC 0.689 against 0.686 for the sub-grade alone. At a 10% cut it removed slightly less loss: 14.6 against 15.0 cents for each rejected dollar (95% interval of the difference: 0.1 to 0.7 cents less). LightGBM gives the same answer. So the sub-grade already holds the useful application data. The 468,657 loans reserved for a new test are not used.

## How we got here: the first version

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

## First-version pass marks (set before the file was opened)

The first recovery model did not get a final test. The 2017 accounts were used for the second version only.

| Mark | Validation, 2016 | Result |
|---|---|---|
| 1. AUC at least 0.60 | 0.599 | Not met |
| 2. Dollar error 2% lower than grade average | 0.1% higher | Not met |
| 3. Total dollars within 15% | 12% too high | Met |
| 4. Top 20% holds 5 points more than balance alone | 0.1 points more | Not met |
| 5. Python fit equals R fit | largest difference below 0.00001 | Met |
| 6. Model beats sub-grade at 10% | 14.6 against 16.8 cents of loss per rejected dollar | **Failed** (this is the planned test) |


## Limits
- State is a location input. Collection use needs a legal review for fair treatment.
- One snapshot (March 2019): no charge-off date and no recovery dates. The estimated date agrees with the last payment date within one month for 96% of accounts with no recovery.
- Approved loans only. Hindsight: the development outcomes were complete only in 2019.
- Association, not cause. "Debt sale" is an inference.

## Run
`python3 -m pytest tests` (simulated loans, 20 tests). `./run.sh accepted_2007_to_2018Q4.csv.gz data/real results`. The final test is a separate command and stops if it was already used. Read `PLAN.md` for the method. The raw file (Kaggle, `wordsforthewise/lending-club`) is not in this repository.

Needs R (data.table, ggplot2) and Python (duckdb, pandas, statsmodels, scikit-learn, lightgbm, pytest).
