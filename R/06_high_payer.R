# Which charged-off accounts pay clearly more than the common rate? (PLAN.md section 10)
# Rscript R/06_high_payer.R DATA_DIR RESULTS_DIR valid|final
a <- commandArgs(TRUE); stage <- a[3]; stopifnot(stage %in% c("valid", "final"))
source("R/functions.R"); source("R/high_payer_functions.R"); dir.create(a[2], FALSE, TRUE)
lock <- file.path(a[2], "FINAL_TEST_USED.txt")
if (stage == "final" && file.exists(lock)) stop("The final test was already used: ", readLines(lock)[1])
d <- fread(file.path(a[1], "charged_off.csv"), na.strings = c("", "NA"))
if (stage == "valid") {
  dev <- d[part == "dev"]; va <- d[part == "valid"]
  r <- rbindlist(lapply(names(HP_FORMS), function(f) {
    m <- hp_fit(dev, f); data.table(form = f, inputs = length(coef(m$g)) - 1, t(unlist(hp_eval(hp_predict(m, va), B = 0)))) }))
  # does the answer depend on the 25% limit?
  s <- rbindlist(lapply(c(.2, .25, .3), function(l) { m <- hp_fit(dev, HP_CHOSEN, l); e <- hp_eval(hp_predict(m, va), B = 0)
    data.table(limit = l, share = e$share, auc = e$auc, top20 = e$top20) }))
  fwrite(r, file.path(a[2], "high_payer_forms_valid.csv")); fwrite(s, file.path(a[2], "high_payer_limits_valid.csv")); print(r); print(s)
  # freeze the final model (fitted on 2013-2016) before the test
  m <- hp_fit(d[part %in% c("dev", "valid")], HP_CHOSEN)
  sm <- summary(m$g)$coefficients
  fwrite(data.table(term = rownames(sm), estimate = sm[, 1], se = sm[, 2]), file.path(a[2], "high_payer_coefficients.csv"))
  fwrite(data.table(state = names(m$state), effect = m$state), file.path(a[2], "high_payer_states.csv"))
} else {
  # refit on 2013-2016 with the chosen form, then score 2017 one time
  m <- hp_fit(d[part %in% c("dev", "valid")], HP_CHOSEN)
  fz <- fread(file.path(a[2], "high_payer_coefficients.csv"))   # must be the frozen model
  stopifnot(identical(fz$term, names(coef(m$g))), max(abs(fz$estimate - coef(m$g))) < 1e-8)
  t <- hp_predict(m, d[part == "final"])
  writeLines(format(Sys.time(), "Used %Y-%m-%d %H:%M UTC", tz = "UTC"), lock)
  e <- hp_eval(t, B = 1000); pm <- hp_marks(e)
  fwrite(data.table(measure = names(e), value = unlist(e)), file.path(a[2], "high_payer_final.csv"))
  fwrite(data.table(mark = names(pm), pass = pm), file.path(a[2], "high_payer_marks.csv"))
  t[, fifth := 6L - cut(frank(ph, ties.method = "first"), 5, labels = FALSE)]
  fwrite(t[, .(accounts = .N, predicted = mean(ph), actual = mean(high), balance = sum(balance), recovered = sum(rr * balance)), keyby = fifth], file.path(a[2], "high_payer_fifths.csv"))
  print(unlist(e)); print(pm)
}
