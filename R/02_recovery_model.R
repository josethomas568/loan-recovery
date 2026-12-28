# Rscript R/02_recovery_model.R DATA_DIR RESULTS_DIR valid|final
# "final" uses the reserved 2017 accounts. It runs one time, then a lock file stops it.
a <- commandArgs(TRUE); data_dir <- a[1]; out <- a[2]; stage <- a[3]
stopifnot(stage %in% c("valid", "final"))
source("R/functions.R"); dir.create(out, FALSE, TRUE)
lock <- file.path(out, "FINAL_TEST_USED.txt")
if (stage == "final" && file.exists(lock)) stop("The final test was already used: ", readLines(lock)[1])

d <- fread(file.path(data_dir, "charged_off.csv"))
if (stage == "valid") d <- d[part %in% c("dev", "valid")]   # 2017 is not even loaded into the model step
m <- fit_recovery(d[part == "dev"])
test <- predict_recovery(m, d[part == stage])
e <- evaluate(test)
cf <- function(g, part) { s <- summary(g)$coefficients; data.table(part, term = rownames(s), estimate = s[, 1], se = s[, 2]) }
fwrite(rbind(cf(m$p, "any"), cf(m$r, "rate")), file.path(out, "coefficients.csv"))
fwrite(data.table(measure = names(e), value = unlist(e)), file.path(out, paste0("recovery_", stage, ".csv")))
pm <- pass_marks(e)
fwrite(data.table(mark = names(pm), pass = pm), file.path(out, paste0("marks_", stage, ".csv")))
test[, band := cut(frank(pred, ties.method = "first"), 10, labels = FALSE)]
fwrite(test[, .(accounts = .N, predicted = sum(pred), actual = sum(actual), balance = sum(balance)), keyby = band],
       file.path(out, paste0("calibration_", stage, ".csv")))
if (stage == "valid") fwrite(d[, .(accounts = .N, recovery_rate = sum(rr * balance) / sum(balance), share_any = mean(rr > 0)),
       keyby = .(months_since_co = 6 * (months_since_co %/% 6))], file.path(out, "recovery_by_time.csv"))
if (stage == "final") writeLines(format(Sys.time(), "Used %Y-%m-%d %H:%M UTC", tz = "UTC"), lock)
print(unlist(e)); print(pm)
