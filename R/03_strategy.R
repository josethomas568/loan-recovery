# Rscript R/03_strategy.R DATA_DIR RESULTS_DIR
a <- commandArgs(TRUE); source("R/functions.R"); dir.create(a[2], FALSE, TRUE)
d <- fread(file.path(a[1], "strategy.csv")); d[, bad := as.integer(bad)]
fit <- d[part == "fit"]; prep <- make_prep(fit); fit <- droplevels(add_features(fit, prep))
vars <- varying(fit, c("fico", "dti", "log_income", "home", "purpose_g", "revol_util", "inq", "delinq"))
fit[is.na(delinq), delinq := 0]
g <- glm(as.formula(paste("bad ~", paste(vars, collapse = "+"), "+ log(funded)")), binomial, fit, control = GLM_CTRL)
test <- add_features(d[part == "test"], prep); test[is.na(delinq), delinq := 0]
test[!as.character(purpose_g) %in% levels(fit$purpose_g), purpose_g := "debt_consolidation"]
fit[, pd := predict(g, fit, type = "response")]; test[, pd := predict(g, test, type = "response")]
sg <- function(x) (utf8ToInt(paste(substr(x, 1, 1), collapse = "")) - 65) * 5 + as.integer(substr(x, 2, 2))
test[, sub := sg(sub_grade)]

# model limit is set on the fitting years; the sub-grade rule then rejects the same loan DOLLARS as the model
one <- function(share) {
  cut <- quantile(fit$pd, 1 - share, names = FALSE)
  rej_m <- if (share == 0) rep(FALSE, nrow(test)) else test$pd > cut
  target <- sum(test$funded[rej_m])
  set.seed(5); o <- order(-test$sub, runif(nrow(test)))
  rej_g <- rep(FALSE, nrow(test)); rej_g[o[cumsum(test$funded[o]) <= target]] <- TRUE
  row <- function(rule, rej) test[, .(rule = rule, plan_reject = share, loans_rejected = mean(rej),
    dollars_kept = sum(funded[!rej]) / sum(funded), chargeoff_rate = mean(bad[!rej]),
    net_loss_rate = sum(net_loss[!rej]) / sum(funded[!rej]), cash_return = sum(cash_gain[!rej]) / sum(funded[!rej]),
    cash_gain_musd = sum(cash_gain[!rej]) / 1e6,
    loss_per_rejected_dollar = if (any(rej)) sum(net_loss[rej]) / sum(funded[rej]) else NA_real_,
    gain_per_rejected_dollar = if (any(rej)) sum(cash_gain[rej]) / sum(funded[rej]) else NA_real_)]
  rbind(row("model", rej_m), row("sub_grade", rej_g))
}
s <- rbindlist(lapply(c(0, .05, .1, .2, .3), one))
fwrite(s, file.path(a[2], "strategy.csv"))
ten <- s[plan_reject == .1]
fwrite(data.table(measure = c("auc_model", "auc_sub_grade", "m6_pass"),
  value = c(auc(test$bad, test$pd), auc(test$bad, test$sub),
            ten[rule == "model", loss_per_rejected_dollar] > ten[rule == "sub_grade", loss_per_rejected_dollar])),
  file.path(a[2], "strategy_marks.csv"))
# A/B design inputs, from the fitting years only
cut10 <- quantile(fit$pd, .9, names = FALSE)
fwrite(data.table(rate_now = mean(fit$bad12), rate_tight = mean(fit[pd <= cut10, bad12])), file.path(a[2], "ab_inputs.csv"))
print(s); print(fread(file.path(a[2], "strategy_marks.csv")))
