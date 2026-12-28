# Plan: recoveries and approval strategy for personal loans

Written December 28, 2026, **before the Lending Club file was opened for this project.** Status: **APPROVED by Jose on December 28, 2026, 2:50 PM Pacific, before the file was opened.** Each later change is recorded in section 9 with its date and reason.

## 1. Question
1. Which charged-off personal loans pay money back, and how much?
2. Which approval rule gives the best balance of loan volume and loss?

## 2. What was already known
- An earlier project (`lending-club-scorecard`) used the same file. We know the loan statuses, the 12-month bad rates (3.1% for 2012-2015, 3.9% for 2016 to March 2018), and that the snapshot is March 2019. It excluded the recovery fields.
- The file is widely used in public. We expect that most of a charged-off balance is not recovered. We have not seen recovery results by account type or by date.

## 3. Data and field check
Lending Club accepted loans, 2007 to 2018 Q4 (Kaggle, `wordsforthewise/lending-club`). The raw file is never published.

Stop and find the cause if one of these fails:
- all required columns exist; loan IDs are unique; 2,260,668 loans after the footer rows are removed
- `total_pymnt` = principal + interest + late fees + `recoveries`, within $1, for at least 99% of loans
- `recoveries` is zero for loans that are not charged off or in default
- `collection_recovery_fee` is not more than `recoveries`; no negative amounts

## 4. Definitions
- **Balance at charge-off** = funded amount - principal received.
- **Net recovery** = `recoveries` - `collection_recovery_fee`. **Recovery rate** = net recovery / balance, limited to 0 to 1. We report how many accounts the limit changes.
- **Months paid (estimate)** = (total paid - recoveries - late fees) / installment, rounded. **Charge-off month (estimate)** = issue month + months paid + 6. The file has no charge-off date. We do not use `last_pymnt_d`, because a recovery payment can change it.

## 5. Population and split (by estimated charge-off date, not at random)
Individual loans, policy code 1, issued from January 2012, status "Charged Off", balance more than zero.

| Part | Estimated charge-off date | Use |
|---|---|---|
| Development | January 2013 to December 2015 | Fit |
| Validation | 2016 | Choose between model forms; look freely |
| Final test | 2017 | One time only |
| Not used | 2018 and later | Less than about 15 months to recover |

**Known problem:** older accounts had more time to pay (39 months or more, against 15 to 26 months in the final test). The file has no recovery dates, so we cannot cut all accounts at the same age. A model fitted on older accounts can predict too much. We show recovery by time since charge-off, and we do not adjust the final test after we see it.

## 6. Recovery model (R)
- Part 1: logistic regression, any net recovery. Part 2: fractional logit (quasi-binomial), recovery rate when there is a recovery. Prediction = part 1 x part 2 x balance.
- Inputs, all known at charge-off: balance, share of loan still owed, months paid, term, interest rate, FICO, debt-to-income, income, home ownership, purpose, card utilization, recent inquiries.
- **Not allowed** (they are, or can be, known only later): recoveries, fees, last payment, last FICO, hardship and settlement fields.
- Simple comparison: average development recovery rate by grade x balance.

### Pass marks for the final test (2017)
1. Part 1 ranks accounts: AUC at least 0.60.
2. The two-part model has a lower dollar error (RMSE) than the grade average by at least 2%, and the 95% bootstrap interval of the difference excludes zero.
3. Total predicted dollars within 15% of actual dollars.
4. The top 20% of accounts by predicted dollars hold at least 5 percentage points more of the actual dollars than the top 20% by balance alone.
5. A separate Python fit gives the same coefficients (within 0.00001).

A failed mark is reported as failed.

## 7. Approval strategy (R)
36-month loans, because their full life can be seen. Fit on loans issued 2012-2013. Test on loans issued January 2014 to August 2015.
- Charge-off model with application fields only (no grade, no interest rate).
- Reject the worst 0, 5, 10, 20 and 30%. Limits are set on 2012-2013. Show loan dollars kept, charge-off rate, net loss rate and simple cash return (not discounted).
- Comparison: the same share rejected by Lending Club sub-grade.
- **Pass mark 6:** at 10% rejected, the model removes more net loss dollars per rejected loan dollar than the sub-grade does.

## 8. A/B test (design only)
Applicants are assigned at random to the current rule or the tighter rule. Main measure: charge-off within 12 months of issue, among booked loans. 90% power, 5% two-sided. One early look for harm at half the sample, with p < 0.001. Check the false-alarm rate by simulation.

## Limits
- Approved loans only: nothing is known about rejected applicants.
- One snapshot, no recovery dates, and no marketing-channel field.
- **Hindsight:** the development outcomes were complete only in 2019. A lender in January 2014 or January 2017 did not have them yet. So these are tests on later loans, not a replay of what a lender could do at that time.
- Rejecting loans also removes their interest. We always show the cash return next to the loss.
- Results show association, not cause.

## 10. Second version: high payers (written December 28, 2026, before the 2017 accounts were used)
**Why:** on validation, recovery followed the period and not the borrower. Jose agreed on December 28 to ask a new question and to keep the 2017 accounts for it. **The first model does not get a final test.** Its validation result (marks 1, 2 and 4 not met) is its last result.

**Question.** Which charged-off accounts pay clearly more than the common rate?
- **High payer:** net recovery above 25% of the balance. All common rates in 2013 to 2016 are below 15%. We chose 25% after we saw the 2013 to 2016 data. Limits of 20% and 30% give almost the same ranking (AUC 0.596 and 0.612).
- **Known from 2013 to 2016:** 3.5% to 6.4% of accounts are high payers each year. 79% of them have a debt settlement flag. That flag is set after charge-off, so it is **not** an input.
- **Model:** logistic regression in R. Inputs: section 6, plus state (pulled to the average for small states), employment length, income check, total debt, open accounts, mortgages and public records. This form was the best of three on 2016 (AUC 0.572, 0.601, 0.611). It is refitted on 2013 to 2016 and frozen in `results/high_payer_coefficients.csv`.
- **Final test:** 72,710 accounts charged off in 2017. One time only.

**Pass marks**
- H1. AUC at least 0.58.
- H2. The top 20% of accounts by score hold at least 27% of the high payers, and the 95% bootstrap interval is above 20%.
- H3. AUC at least 0.02 better than a simple rule (smallest balance first), and the 95% interval of the difference is above zero.
- H4. The predicted number of high payers is within 20% of the actual number. **We are not sure about this one:** the share rises each year, but 2017 accounts had less time to pay.
- H5. A separate Python fit gives the same coefficients (within 0.00001).

**Limits:** state is a location input. For collection work, a legal review for fair treatment is necessary before use. The hindsight limit in this plan also applies.

## 11. Third version: two improvements (written December 28, 2026, after the 2017 test; NOT planned at the start)
**A. Level correction.** Mark H4 failed and stays failed. The 2017 accounts are used again here, so this is not a new test.
- We forecast the share of high payers for each charge-off quarter, at the start of the quarter, and compare four methods:
  1. Fixed: the average of all quarters that ended at least 15 months earlier.
  2. Last complete quarter: the newest quarter that ended at least 15 months earlier.
  3. Early signs: settlements signed within 3 months after charge-off, in the quarter two quarters earlier. We multiply by the ratio of high payers to early settlements in the four newest complete quarters.
  4. Hindsight: the true share in the quarter before. A lender cannot have it. It shows the best possible case.
- Measure: average absolute error in percentage points, and predicted / actual. We choose nothing on 2017: all four methods are reported.

**B. Application data plus sub-grade.** Outcome: charge-off within 24 months. Fit on 36-month loans issued January 2012 to August 2013, whose outcomes were known in August 2015. Compare on loans issued September 2013 to August 2015. Loans issued September 2015 to February 2017 are reserved. We use them only if a form clearly beats the sub-grade at a 10% cut.
- **Result, December 28:** no form does. The reserved loans are **not used**.

**Result of part A, December 28:** no realistic method corrects the level. For 2017 the predicted / actual ratio is 0.48 (fixed), 0.57 (last complete quarter) and 0.68 (early signs). Even the hindsight method gives 0.89. The early-signs method was also far too high in 2015 and early 2016. The dashboard alarm rule was made after this and is not tested: it is on in 11 of 16 quarters.

## 9. Changes
- December 28, 2026, before the data was opened: added the hindsight limit and the interest limit. No pass mark changed.
- December 28, 2026: Jose approved the plan.
- December 28, 2026, after validation: the planned recovery model does not meet marks 1, 2 and 4 on the 2016 accounts. **Not planned:** we added `python/flat_price.py` to find the cause, and a boosted-tree model as a check. The 2017 final test is **not used**. No pass mark changed.
- December 28, 2026: corrected an integer overflow in `auc()`. It made the strategy AUC empty. No other number changed.
- December 28, 2026: added section 10 before the 2017 accounts were used. The 2017 test moves from the first model to the second.
- December 28, 2026, 23:15 UTC: final test used, one time. H1, H2, H3 and H5 passed. **H4 failed:** 9.8% high payers, 6.2% predicted. `python/check_final.py` was written after the test; its extra numbers are not planned.
- December 28, 2026: added section 11. Part A was written before its forecast was calculated, but the quarterly shares for 2017 were already seen.
