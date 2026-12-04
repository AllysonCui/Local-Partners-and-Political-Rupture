# Trimming bounds for reporting selection in 2024 (Russia, 2021 cohort), with a pairs bootstrap over foreign parents.
# Input:  russia_analysis/processed/selection_bootstrap_input.csv (written by 03f_stronger_comparisons.do)
# Output: russia_analysis/tables/selection_trimming.csv
# Usage:  Rscript russia_analysis/scripts/05a_selection_trimming.R [replication root]
suppressPackageStartupMessages(library(fixest))
args <- commandArgs(trailingOnly = TRUE)
root <- if (length(args)) args[1] else "."
setFixest_nthreads(1)

base <- read.csv(file.path(root, "russia_analysis/processed/selection_bootstrap_input.csv"), stringsAsFactors = FALSE,
                 colClasses = c(bvd = "character", parent = "character", nace2 = "character", parent_country = "character"))

trim_once <- function(dd, adjusted) {
  p1 <- mean(dd$pos24[dd$owned == 1])
  p0 <- mean(dd$pos24[dd$owned == 0])
  q <- (p1 - p0) / p1
  rep <- dd[!is.na(dd$dlog), ]
  c1 <- rep$dlog[rep$owned == 1]
  lower <- rbind(rep[rep$owned == 0, ], rep[rep$owned == 1 & rep$dlog <= quantile(c1, 1 - q, type = 7), ])
  upper <- rbind(rep[rep$owned == 0, ], rep[rep$owned == 1 & rep$dlog >= quantile(c1, q, type = 7), ])
  gap <- function(s) {
    if (adjusted) unname(coef(feols(dlog ~ owned | nace2 + parent_country, data = s, vcov = "iid", notes = FALSE))["owned"])
    else mean(s$dlog[s$owned == 1]) - mean(s$dlog[s$owned == 0])
  }
  c(reporters = gap(rep), lower = gap(lower), upper = gap(upper), p_co = p1, p_wf = p0, q = q)
}

set.seed(20261020)
parents <- sort(unique(base$parent))
groups <- split(seq_len(nrow(base)), base$parent)[parents]
B <- 499
out <- list()
for (adjusted in c(FALSE, TRUE)) {
  pt <- trim_once(base, adjusted)
  reps <- list()
  for (b in seq_len(B)) {
    draw <- sample(parents, length(parents), replace = TRUE)
    bs <- base[unlist(groups[draw], use.names = FALSE), ]
    r <- tryCatch(trim_once(bs, adjusted), error = function(e) NULL)
    if (!is.null(r)) reps[[length(reps) + 1]] <- r
  }
  reps <- do.call(rbind, reps)
  for (k in c("reporters", "lower", "upper")) {
    ci <- quantile(reps[, k], c(.025, .975), type = 7, names = FALSE)
    out[[length(out) + 1]] <- data.frame(
      version = if (adjusted) "adjusted" else "unadjusted", quantity = k, b = pt[[k]], lo = ci[1], hi = ci[2],
      pct = 100 * expm1(pt[[k]]), pct_lo = 100 * expm1(ci[1]), pct_hi = 100 * expm1(ci[2]),
      p_co = pt[["p_co"]], p_wf = pt[["p_wf"]], q = pt[["q"]],
      q_lo = quantile(reps[, "q"], .025, type = 7, names = FALSE), q_hi = quantile(reps[, "q"], .975, type = 7, names = FALSE),
      reps = nrow(reps))
  }
}
out <- do.call(rbind, out)
write.csv(out, file.path(root, "russia_analysis/tables/selection_trimming.csv"), row.names = FALSE)
print(out, digits = 4)
