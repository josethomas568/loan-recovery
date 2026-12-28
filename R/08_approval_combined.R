# Does application data add to the sub-grade? Validation loans only (PLAN.md section 11).
# The loans issued September 2015 to February 2017 are reserved. This script never scores them.
# Rscript R/08_approval_combined.R DATA_DIR RESULTS_DIR
a <- commandArgs(TRUE); source("R/functions.R"); source("R/approval_functions.R"); dir.create(a[2], FALSE, TRUE)
d <- fread(file.path(a[1], "approval24.csv"), na.strings = c("", "NA"))[part != "fresh"]
sc <- function(m, new) { x <- app_features(new, m); x[, p := predict(m$g, x, type = "response")]; x[] }
r <- rbindlist(lapply(names(APP_FORMS), function(k) data.table(form = k, t(unlist(app_eval(sc(app_fit(d[part == "fit"], k), d[part == "valid"]), B = if (k == "combined") 300 else 0))))), fill = TRUE)
fwrite(r, file.path(a[2], "approval_forms_valid.csv")); print(r)
