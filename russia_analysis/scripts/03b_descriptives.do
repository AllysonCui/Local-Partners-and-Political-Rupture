* Counts behind the ownership definition (Appendix A.1) and account coverage by
* year (Data section). Writes russia_analysis/tables: definition_counts,
* account_coverage (.csv)
do "$ROOT/master_script/helpers/_programs.do"
capture log close l03b
log using "$ROOT/russia_analysis/logs/03b_descriptives.log", replace text ///
    name(l03b)
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"

* --------------------------------------------------------- ownership definition
use "`P'/companies.dta", clear
keep if population == "corporate"
gen byte co = independent10 == 1
gen byte full = foreign_share_v2 == 100
gen byte below10 = !co & !full & independent_any == 1
gen byte aff = !co & !full & !below10 & affiliate_control == 1
gen byte added_below10 = below10 & whole_v2 == 1
gen byte added_affiliates = aff & whole_v2 == 1
collapse (sum) co_owned = co wholly = whole_v2 added_below10 added_affiliates
gen host = "RU"
order host
xcsv using "`T'/definition_counts.csv"

* ------------------------------------------------------------- account coverage
use "`P'/checks_panel.dta", clear
keep if comparison_ok == 1
gen one = 1
gen byte zero = revenue_rubm == 0
gen byte negative = revenue_rubm < 0
collapse (sum) roster = one (count) accounts = revenue_rubm positive = ///
    log_rub (sum) zero negative, by(year owned)
xcsv using "`T'/account_coverage.csv"

display "03b_descriptives done"
log close l03b
