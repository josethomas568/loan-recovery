library(data.table)

ALLOWED <- c("log_balance", "owed_share", "months_paid", "term60", "int_rate", "fico", "dti",
             "log_income", "home", "purpose_g", "revol_util", "inq")

# Medians and grade averages come from the fitting data only and are carried in `prep`.
make_prep <- function(d) list(
  med = sapply(c("dti", "revol_util", "inq", "annual_inc", "fico"), function(v) median(d[[v]], na.rm = TRUE)),
  purposes = names(which(table(d$purpose) / nrow(d) >= 0.02)))

add_features <- function(d, prep) {
  d <- copy(as.data.table(d))
  for (v in names(prep$med)) set(d, which(is.na(d[[v]])), v, prep$med[[v]])
  if ("balance" %in% names(d)) d[, `:=`(log_balance = log(balance), term60 = as.integer(term == 60))]
  d[, log_income := log(pmax(annual_inc, 1000))]
  d[, dti := pmin(pmax(dti, 0), 60)]
  d[, home := factor(fifelse(home_ownership %in% c("MORTGAGE", "OWN"), home_ownership, "RENT_OTHER"),
                     levels = c("RENT_OTHER", "MORTGAGE", "OWN"))]
  d[, purpose_g := factor(fifelse(purpose %in% prep$purposes, purpose, "rest"),
                          levels = c("debt_consolidation", sort(setdiff(prep$purposes, "debt_consolidation")), "rest"))]
  d[]
}

GLM_CTRL <- glm.control(epsilon = 1e-12, maxit = 100)

# drop inputs that do not vary in the fitting data
varying <- function(d, v) v[sapply(v, function(x) uniqueN(d[[x]]) > 1)]

fit_recovery <- function(dev) {
  prep <- make_prep(dev)
  d <- droplevels(add_features(dev, prep))
  f <- paste(varying(d, ALLOWED), collapse = " + ")
  d[, any := as.integer(rr > 0)]
  list(prep = prep,
       levels = levels(d$purpose_g),
       p = glm(as.formula(paste("any ~", f)), binomial, d, control = GLM_CTRL),
       r = glm(as.formula(paste("rr ~", f)), quasibinomial, d[rr > 0], control = GLM_CTRL),
       by_grade = d[, .(grade_rr = mean(rr)), by = grade],
       overall = mean(d$rr))
}

predict_recovery <- function(m, new) {
  d <- add_features(new, m$prep)
  d[!as.character(purpose_g) %in% m$levels, purpose_g := "debt_consolidation"]
  d[, p_any := predict(m$p, d, type = "response")]
  d[, pred := p_any * predict(m$r, d, type = "response") * balance]
  d[, base := fcoalesce(m$by_grade$grade_rr[match(grade, m$by_grade$grade)], m$overall) * balance]
  d[, actual := rr * balance]
  d[]
}

auc <- function(y, s) {
  r <- rank(s); n1 <- as.numeric(sum(y)); n0 <- length(y) - n1  # as.numeric: large counts overflow integers
  (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
}
rmse <- function(a, b) sqrt(mean((a - b)^2))
top_share <- function(score, actual, q = 0.2) {
  k <- ceiling(length(score) * q); sum(actual[order(-score)][1:k]) / sum(actual)
}

evaluate <- function(d, B = 500, seed = 11) {
  set.seed(seed)
  e_m <- (d$pred - d$actual)^2; e_b <- (d$base - d$actual)^2; n <- nrow(d)
  boot <- replicate(B, { i <- sample.int(n, replace = TRUE); 1 - sqrt(mean(e_m[i])) / sqrt(mean(e_b[i])) })
  ci <- unname(quantile(boot, c(.025, .975)))
  list(n = n, actual_rr = sum(d$actual) / sum(d$balance), share_any = mean(d$rr > 0),
       auc = auc(as.integer(d$rr > 0), d$p_any),
       rmse_model = rmse(d$pred, d$actual), rmse_grade = rmse(d$base, d$actual),
       rmse_gain = 1 - rmse(d$pred, d$actual) / rmse(d$base, d$actual),
       gain_low = ci[1], gain_high = ci[2],
       dollars_ratio = sum(d$pred) / sum(d$actual), dollars_ratio_grade = sum(d$base) / sum(d$actual),
       top20_model = top_share(d$pred, d$actual), top20_balance = top_share(d$balance, d$actual))
}

pass_marks <- function(e) c(
  m1_auc = e$auc >= 0.60,
  m2_error = e$rmse_gain >= 0.02 && e$gain_low > 0,
  m3_total = abs(e$dollars_ratio - 1) <= 0.15,
  m4_top20 = e$top20_model - e$top20_balance >= 0.05)
