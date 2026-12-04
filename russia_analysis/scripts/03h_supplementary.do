* Revenue in 2021 of the comparison companies in EUR million (Table 1). Writes
* russia_analysis/tables/revenue_size_added.csv
do "$ROOT/master_script/helpers/_programs.do"
capture log close l03h
log using "$ROOT/russia_analysis/logs/03h_supplementary.log", replace text ///
    name(l03h)
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"

* ------------------------------------------------- 2021 revenue in EUR millions
use "`P'/core_panel.dta", clear
keep if population == "corporate" & comparison_ok == 1 & year == 2021 & ///
    revenue_rubm > 0 & !missing(revenue_rubm)
isid bvd
gen revenue_eurm = revenue_rubm/87.09
tempname h
tempfile res
postfile `h' double(owned count mean median sum max) using `res'
foreach o in 0 1 {
    quietly summarize revenue_eurm if owned == `o'
    local n = r(N)
    local m = r(mean)
    local s = r(sum)
    local x = r(max)
    quant revenue_eurm if owned == `o', p(.5)
    post `h' (`o') (`n') (`m') (r(q)) (`s') (`x')
}
postclose `h'
use `res', clear
xcsv using "`T'/revenue_size_added.csv"
list, noobs

log close l03h
