# Rscript R/04_ab_design.R RESULTS_DIR
a <- commandArgs(TRUE); suppressMessages(library(data.table)); x <- fread(file.path(a[1], "ab_inputs.csv"))
n <- ceiling(power.prop.test(p1 = x$rate_now, p2 = x$rate_tight, power = .9)$n)
z <- function(b1, b0, m) { p <- (b1 + b0) / (2 * m); (b1 - b0) / m / sqrt(2 * p * (1 - p) / m) }
run <- function(p1, p0, S = 20000) {           # early look at n/2: stop only if the NEW rule is worse, p < 0.001
  h <- n %/% 2; r <- n - h
  t1 <- rbinom(S, h, p1); c1 <- rbinom(S, h, p0); t2 <- t1 + rbinom(S, r, p1); c2 <- c1 + rbinom(S, r, p0)
  harm <- z(t1, c1, h) > qnorm(1 - .0005); win <- !harm & abs(z(t2, c2, n)) > qnorm(.975)
  c(any_claim = mean(harm | win), stop_harm = mean(harm))
}
set.seed(3); null <- run(x$rate_now, x$rate_now); alt <- run(x$rate_tight, x$rate_now)
o <- data.table(measure = c("rate_now", "rate_tight", "booked_loans_per_group", "false_alarm_rate", "power"),
                value = c(x$rate_now, x$rate_tight, n, null[["any_claim"]], alt[["any_claim"]]))
fwrite(o, file.path(a[1], "ab_design.csv")); print(o)
