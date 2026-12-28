HP_LIMIT <- 0.25
base_in <- ALLOWED
extra <- c("emp10", "emp_none", "verified", "log_tot_bal", "open_acc", "mort_acc", "pub_rec")
HP_FORMS <- list(A_planned_inputs = base_in, B_plus_state = c(base_in, "state_effect"),
                 C_plus_state_and_bureau = c(base_in, "state_effect", extra))
HP_CHOSEN <- "C_plus_state_and_bureau"
logit <- function(p) log(p / (1 - p))
# state effect: log-odds against the average, pulled to zero for small states (200 accounts at the average rate)
state_effects <- function(state, high, k = 200) {
  p <- mean(high); s <- data.table(state, high)[!is.na(state), .(h = sum(high), n = .N), keyby = state]
  setNames(logit((s$h + k * p) / (s$n + k)) - logit(p), s$state)
}
hp_features <- function(d, m) {
  x <- add_features(d, m$prep)
  for (v in names(m$med2)) set(x, which(is.na(x[[v]])), v, m$med2[[v]])
  x[, `:=`(emp10 = as.integer(emp_length %in% "10+ years"), emp_none = as.integer(is.na(emp_length) | emp_length == "n/a"),
           verified = as.integer(verification %in% "Verified"), log_tot_bal = log1p(tot_cur_bal),
           state_effect = fcoalesce(unname(m$state[state]), 0))]
  x[!as.character(purpose_g) %in% c("debt_consolidation", m$prep$purposes, "rest"), purpose_g := "rest"]
  x[]
}
hp_fit <- function(d, form, limit = HP_LIMIT) {
  y <- as.integer(d$rr > limit)
  m <- list(limit = limit, prep = make_prep(d), state = state_effects(d$state, y),
            med2 = sapply(c("open_acc", "mort_acc", "pub_rec", "tot_cur_bal"), function(v) median(as.numeric(d[[v]]), na.rm = TRUE)))
  for (v in names(m$med2)) d[[v]] <- as.numeric(d[[v]])
  x <- hp_features(d, m); x[, high := y]
  m$g <- glm(as.formula(paste("high ~", paste(varying(x, HP_FORMS[[form]]), collapse = "+"))), binomial, x, control = GLM_CTRL)
  m
}
hp_predict <- function(m, d) {
  for (v in names(m$med2)) d[[v]] <- as.numeric(d[[v]])
  x <- hp_features(d, m); x[, high := as.integer(rr > m$limit)]
  x[, ph := predict(m$g, x, type = "response")]; x[]
}
hp_eval <- function(x, B = 1000, seed = 21) {
  y <- x$high; n <- nrow(x); cap <- function(s, y) { k <- ceiling(length(y) * .2); sum(y[order(-s)[1:k]]) / sum(y) }
  simple <- -x$balance                                     # simple rule: smallest balance first
  e <- list(n = n, share = mean(y), auc = auc(y, x$ph), auc_simple = auc(y, simple), top20 = cap(x$ph, y), top20_simple = cap(simple, y),
            count_ratio = sum(x$ph) / sum(y))
  if (B > 0) { set.seed(seed)
    b <- replicate(B, { i <- sample.int(n, replace = TRUE); c(cap(x$ph[i], y[i]), auc(y[i], x$ph[i]) - auc(y[i], simple[i])) })
    q <- apply(b, 1, quantile, c(.025, .975)); e$top20_low <- q[1, 1]; e$top20_high <- q[2, 1]; e$auc_gain_low <- q[1, 2]; e$auc_gain_high <- q[2, 2] }
  e
}
hp_marks <- function(e) c(
  h1_auc = e$auc >= 0.58,
  h2_top20 = e$top20 >= 0.27 && e$top20_low > 0.20,
  h3_beats_simple = e$auc - e$auc_simple >= 0.02 && e$auc_gain_low > 0,
  h4_count = abs(e$count_ratio - 1) <= 0.20)
