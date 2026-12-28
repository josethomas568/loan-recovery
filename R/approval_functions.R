APP_IN <- c("fico", "dti", "log_income", "home", "purpose_g", "revol_util", "inq", "delinq", "log_funded", "log_tot_bal", "open_acc", "mort_acc",
            "pub_rec", "emp10", "emp_none", "verified")
APP_FORMS <- list(sub_grade_only = c("sub", "sub2"), application_only = APP_IN, combined = c("sub", "sub2", APP_IN))
app_features <- function(d, m) {
  for (v in names(m$med2)) d[[v]] <- as.numeric(d[[v]])
  x <- add_features(d, m$prep); for (v in names(m$med2)) set(x, which(is.na(x[[v]])), v, m$med2[[v]])
  x[, `:=`(sub = (match(substr(sub_grade, 1, 1), LETTERS) - 1) * 5 + as.integer(substr(sub_grade, 2, 2)), log_funded = log(funded),
    log_tot_bal = log1p(tot_cur_bal), emp10 = as.integer(emp_length %in% "10+ years"), emp_none = as.integer(is.na(emp_length) | emp_length == "n/a"),
    verified = as.integer(verification %in% "Verified"), bad = as.integer(bad24))]
  x[, sub2 := sub^2 / 35]
  x[]
}
app_fit <- function(d, form) {
  m <- list(prep = make_prep(d), med2 = sapply(c("open_acc", "mort_acc", "pub_rec", "tot_cur_bal", "delinq"), function(v) median(as.numeric(d[[v]]), na.rm = TRUE)))
  x <- app_features(d, m); m$g <- glm(as.formula(paste("bad ~", paste(varying(x, APP_FORMS[[form]]), collapse = "+"))), binomial, x, control = GLM_CTRL); m
}
# charged-off dollars per rejected dollar, when each rule rejects the same share of loan dollars
per_rejected <- function(score, tie, funded, loss, share = .1) { o <- order(-score, tie); k <- cumsum(funded[o]) <= share * sum(funded); sum(loss[o][k]) / sum(funded[o][k]) }
app_eval <- function(x, B = 0, seed = 31) {
  set.seed(seed); n <- nrow(x); tie <- runif(n)
  e <- list(n = n, dollars_bn = sum(x$funded) / 1e9, bad_rate = mean(x$bad), auc_model = auc(x$bad, x$p), auc_sub = auc(x$bad, x$sub),
    loss_all = sum(x$co_dollars) / sum(x$funded), rej_model = per_rejected(x$p, tie, x$funded, x$co_dollars), rej_sub = per_rejected(x$sub, tie, x$funded, x$co_dollars),
    count_ratio = sum(x$p) / sum(x$bad))
  if (B > 0) { b <- replicate(B, { i <- sample.int(n, replace = TRUE); per_rejected(x$p[i], tie[i], x$funded[i], x$co_dollars[i]) - per_rejected(x$sub[i], tie[i], x$funded[i], x$co_dollars[i]) })
    q <- unname(quantile(b, c(.025, .975))); e$diff_low <- q[1]; e$diff_high <- q[2] }
  e
}
