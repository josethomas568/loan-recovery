# Personal-loan recoveries and approval strategy

**Status: first draft. The code is tested on simulated loans. There are no Lending Club results yet.**

Which charged-off loans pay money back, and which approval rule balances volume and loss? Read `PLAN.md` first.

- `sql/01_prepare.sql`, `python/prepare.py`: data checks, loss curves, model tables (DuckDB)
- `R/02_recovery_model.R`: two-part recovery model. `R/03_strategy.R`: approval cut-offs. `R/04_ab_design.R`: A/B test design
- `python/check_recovery.py`: separate Python fit
- `python/simulate.py`: simulated loans for the tests only

Test: `python3 -m pytest tests`. Run: `./run.sh RAW_FILE data/real results`. The one-time final test is a separate command.

Needs R (data.table) and Python (duckdb, pandas, statsmodels, pytest).
