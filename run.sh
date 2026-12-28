#!/bin/bash
# ./run.sh RAW_FILE DATA_DIR RESULTS_DIR [--sim]   (the final test is NOT part of this script)
set -e; cd "$(dirname "$0")"
python3 python/prepare.py "$1" "$2" $4
Rscript R/02_recovery_model.R "$2" "$3" valid
python3 python/check_recovery.py "$2" "$3"
Rscript R/06_high_payer.R "$2" "$3" valid
python3 python/check_high_payer.py "$2" "$3"
Rscript R/03_strategy.R "$2" "$3"
Rscript R/04_ab_design.R "$3"
[ "$4" = "--sim" ] || { python3 python/check_dates.py "$1" "$3"; python3 python/flat_price.py "$2" "$3"; python3 python/recompute.py "$1" "$3"; Rscript R/05_figures.R "$2" "$3"; Rscript R/08_approval_combined.R "$2" "$3"; python3 python/approval_forms.py "$2" "$3"; python3 python/level_forecast.py "$2" "$3"; python3 python/build_dashboard.py "$2" "$3" dashboard/index.html; }
