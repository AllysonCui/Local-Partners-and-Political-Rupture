* Equality tests across kinds of business in the size-adjusted specification
* (2021 cohort). Writes russia_analysis/tables/types_equality_size.csv
do "$ROOT/master_script/helpers/_programs.do"
capture log close l03g
log using "$ROOT/russia_analysis/logs/03g_types_equality_size.log", replace ///
    text name(l03g)
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
local tlist producing brand_sales other_trade services

import delimited using "`T'/types_size.csv", clear varnames(1)
foreach t of local tlist {
    quietly summarize b if rule == "v1" & btype == "`t'" & spec == "size"
    local ref_`t' = r(mean)
}

use "`P'/core_panel.dta", clear
keep if population == "corporate" & comparison_ok == 1
merge m:1 bvd using "`P'/business_types.dta", keepusing(btype) keep(master ///
    match) nogenerate
merge m:1 bvd using "`P'/firm_measures.dta", keepusing(cohort21 sdec) ///
    keep(master match) nogenerate
keep if cohort21 == 1 & inlist(btype, "producing", "brand_sales", ///
    "other_trade", "services") & !missing(log_rub)
setids
gen ownpost = owned*post
foreach t of local tlist {
    gen op_`t' = ownpost*(btype == "`t'")
}
egen long ny = group(btype nace2 year)
egen long py = group(btype parent_country year)
egen long sy = group(btype sdec year)
quietly reghdfe log_rub op_producing op_brand_sales op_other_trade ///
    op_services, absorb(firm_id ny py sy) vce(cluster parent_id) ///
    dofadjustments(clusters)
foreach t of local tlist {
    assert abs(_b[op_`t'] - `ref_`t'') < 1e-5
}
tempname h
tempfile res
postfile `h' str32 test double(stat df1 df2 p se) using `res'
quietly test (op_producing = op_brand_sales) (op_producing = op_other_trade) ///
    (op_producing = op_services)
post `h' ("all four types equal") (r(F)) (r(df)) (r(df_r)) (r(p)) (.)
foreach pair in "brand_sales services" "producing services" ///
    "brand_sales producing" "brand_sales other_trade" "producing other_trade" {
    tokenize `pair'
    lcstat "op_`1' - op_`2'"
    post `h' ("`1' minus `2'") (r(b)) (.) (r(df)) (r(p)) (r(se))
}
postclose `h'
use `res', clear
xcsv using "`T'/types_equality_size.csv"
list, noobs
log close l03g
