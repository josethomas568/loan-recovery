# Rscript R/07_final_figure.R RESULTS_DIR
a <- commandArgs(TRUE); suppressMessages({library(data.table); library(ggplot2)})
f <- fread(file.path(a[1], "high_payer_fifths.csv")); f[, name := factor(fifth, 1:5, c("Top fifth", "2", "3", "4", "Bottom fifth"))]
l <- melt(f, id.vars = "name", measure.vars = c("actual", "predicted")); l[, variable := factor(variable, c("actual", "predicted"), c("Actual, 2017", "Predicted"))]
p <- ggplot(l, aes(name, value, fill = variable)) + geom_col(position = position_dodge(.72), width = .66) +
  geom_text(aes(label = scales::percent(value, .1)), position = position_dodge(.72), vjust = -.5, size = 3.6, colour = "#191919") +
  scale_fill_manual(values = c("#257de0", "#f47230"), name = NULL) + scale_y_continuous(labels = scales::percent, expand = expansion(c(0, .1))) +
  theme_minimal(base_size = 12) + theme(panel.grid.minor = element_blank(), panel.grid.major.x = element_blank(), panel.grid.major.y = element_line(colour = "#e8e7e3", linewidth = .3),
    legend.position = "top", legend.justification = "left", plot.title.position = "plot", plot.subtitle = element_text(colour = "#666666"), plot.background = element_rect(fill = "white", colour = NA)) +
  labs(title = "The model puts accounts in the right order, but predicts too few high payers",
       subtitle = "Share of accounts that paid more than 25% of the balance. 72,710 accounts charged off in 2017.", x = "Accounts in order of model score", y = NULL)
ggsave("figures/high_payer_final.png", p, width = 8, height = 4.8, dpi = 160)
