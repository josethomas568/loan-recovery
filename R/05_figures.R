# Rscript R/05_figures.R DATA_DIR RESULTS_DIR   (charge-offs before 2017 only)
a <- commandArgs(TRUE); suppressMessages({library(data.table); library(ggplot2)})
ink <- "#0b0b0b"; ink2 <- "#52514e"
th <- theme_minimal(base_size = 12) + theme(panel.grid.minor = element_blank(), panel.grid.major = element_line(colour = "#e8e7e3", linewidth = .3),
  text = element_text(colour = ink), axis.text = element_text(colour = ink2), plot.subtitle = element_text(colour = ink2),
  plot.caption = element_text(colour = ink2, hjust = 0), plot.title.position = "plot", plot.caption.position = "plot",
  plot.background = element_rect(fill = "#fcfcfb", colour = NA), legend.position = "top", legend.justification = "left")
d <- fread(file.path(a[1], "charged_off.csv"))[part %in% c("dev", "valid") & rr > 0.005]
d[, q := year(co_date) + (quarter(co_date) - 1) / 4]
h <- d[, .N, by = .(q, bin = floor(rr * 100) + .5)][, share := N / sum(N), by = q][bin < 30]
p <- ggplot(h, aes(q + .125, bin, fill = share)) + geom_tile(width = .235, height = .92) +
  scale_fill_gradient(low = "#e3eefb", high = "#0d366b", labels = scales::percent, name = "Share of paying accounts") +
  scale_x_continuous(breaks = 2013:2017) + scale_y_continuous(labels = function(x) paste0(x, "%")) + th +
  labs(title = "In most quarters, one recovery rate is shared by more than half of paying accounts",
       subtitle = "Net recovery as a share of the balance at charge-off, by estimated charge-off quarter", x = NULL, y = NULL,
       caption = "Accounts with recovery above 0.5%. Rates above 30% are not shown but are in the shares.\nLending Club loans issued from 2012, charge-offs 2013 to 2016.")
ggsave("figures/recovery_rate_by_quarter.png", p, width = 8, height = 5, dpi = 160)
s <- fread(file.path(a[2], "strategy.csv")); s[, rule := fifelse(rule == "model", "Our model", "Lending Club sub-grade")]
s[, rule := factor(rule, c("Our model", "Lending Club sub-grade"))]
p <- ggplot(s, aes(1 - dollars_kept, net_loss_rate, colour = rule)) + geom_line(linewidth = .9) + geom_point(size = 2.6) +
  scale_colour_manual(values = c("#257de0", "#f47230"), name = NULL) + scale_x_continuous(labels = scales::percent) +
  scale_y_continuous(labels = scales::label_percent(accuracy = .1)) + th +
  labs(title = "At the same loan volume, the sub-grade rule leaves less loss than our model",
       subtitle = "Net loss as a share of funded dollars, 36-month loans issued January 2014 to August 2015", x = "Loan dollars rejected", y = NULL)
ggsave("figures/strategy_tradeoff.png", p, width = 8, height = 4.8, dpi = 160)
