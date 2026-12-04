# Pairs bootstrap over foreign parents for the size-adjusted revenue differential in the comparison economies.
# Inputs: other_countries_analysis/processed/poland_czechia_romania/parent_bootstrap_input.csv (04b_additional_checks.do) and
#         other_countries_analysis/tables/poland_czechia_romania/revenue_models.csv (04a_estimate_countries.do)
# Output: other_countries_analysis/tables/poland_czechia_romania/parent_bootstrap_intervals.csv
# Usage:  Rscript other_countries_analysis/scripts/05c_parent_bootstrap.R <replication root>
suppressPackageStartupMessages(library(fixest))
args <- commandArgs(trailingOnly = TRUE)
root <- if (length(args) >= 1) args[1] else "."
group <- "poland_czechia_romania"
oc <- file.path(root, "other_countries_analysis")
hosts <- c("PL", "CZ", "RO"); seed0 <- 20261025
setFixest_nthreads(1)

d <- read.csv(file.path(oc, "processed", group, "parent_bootstrap_input.csv"), stringsAsFactors = FALSE,
              colClasses = c(host = "character", bvd = "character", parent = "character", nace2 = "character", parent_country = "character"))
models <- read.csv(file.path(oc, "tables", group, "revenue_models.csv"), stringsAsFactors = FALSE)
B <- 499
summary <- list()
for (j in seq_along(hosts)) {
  h <- hosts[j]
  x <- d[d$host == h, ]
  parents <- sort(unique(x$parent))
  index <- match(x$parent, parents)
  seed <- seed0 + j - 1
  set.seed(seed)
  point <- models[models$host == h & models$spec == "cohort_size", ][1, ]
  start <- Sys.time()
  valid <- c()
  for (b in seq_len(B)) {
    counts <- tabulate(sample.int(length(parents), length(parents), replace = TRUE), nbins = length(parents))
    x$w <- counts[index]
    s <- x[x$w > 0, ]
    beta <- tryCatch({
      m <- feols(log_revenue ~ ownpost | bvd + nace2^year + parent_country^year + sdec^year, data = s, weights = ~w,
                 vcov = "iid", notes = FALSE, warn = FALSE)
      unname(coef(m)["ownpost"])
    }, error = function(e) NA_real_)
    if (is.finite(beta)) valid <- c(valid, beta)
    if (b %% 50 == 0) cat(h, b, "valid", length(valid), "seconds", round(as.numeric(Sys.time() - start, units = "secs"), 1), "\n")
  }
  if (length(valid) >= .9 * B) {
    ci <- quantile(valid, c(.025, .975), type = 7, names = FALSE); status <- "estimated"
  } else {
    ci <- c(NA, NA); status <- "Too many unidentified resamples"
  }
  summary[[j]] <- data.frame(host = h, b = point$b, lo = ci[1], hi = ci[2], pct = point$pct, pct_lo = 100 * expm1(ci[1]),
                             pct_hi = 100 * expm1(ci[2]), cluster_lo = point$lo, cluster_hi = point$hi, requested_replicates = B,
                             successful_replicates = length(valid), status = status, foreign_parents = length(parents),
                             co_owned_parents = length(unique(x$parent[x$owned == 1])), seed = seed,
                             seconds = as.numeric(Sys.time() - start, units = "secs"))
  cat("COMPLETE", h, "\n")
  print(summary[[j]])
}
write.csv(do.call(rbind, summary), file.path(oc, "tables", group, "parent_bootstrap_intervals.csv"), row.names = FALSE)
