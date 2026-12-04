* Comparison of co-owned and wholly foreign-owned companies with matched
* Russian-owned companies (appendix Table A8). Data:
* processed/domestic_stack.dta and domestic_counts.csv (01i). Writes
* russia_analysis/tables: domestic_benchmark, domestic_event, domestic_balance,
* domestic_counts (.csv)
do "$ROOT/master_script/helpers/_programs.do"
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
capture log close l03j
log using "$ROOT/russia_analysis/logs/03j_domestic_benchmark.log", replace ///
    text name(l03j)

import delimited using "`P'/domestic_counts.csv", clear varnames(1)
xcsv using "`T'/domestic_counts.csv"
list, noobs

use "`P'/domestic_stack.dta", clear
egen long unit_id = group(unit)
egen long cl_id = group(cl)
egen long nace4_id = group(nace4)
egen long stk_id = group(stk)
gen sdec_id = sdec + 1
tempfile stack
save `stack'

* --------------------------- after 2021, each foreign group against its matches
tempname h
tempfile res
postfile `h' str12 group str14 spec double(b se p lo hi pct pct_lo pct_hi ///
    foreign domestic N) using `res'
foreach s in co wf {
    use `stack', clear
    keep if stk == "`s'" & !missing(log_rub)
    ndistinct bvd if foreign == 1
    local nf = r(n)
    ndistinct bvd if foreign == 0
    local nd = r(n)
    foreach spec in industry industry_size {
        local fe unit_id nace4_id#year
        if "`spec'" == "industry_size" local fe `fe' sdec_id#year
        quietly reghdfe log_rub fpost [aw = w], absorb(`fe') vce(cluster ///
            cl_id) dofadjustments(clusters) tolerance(1e-12)
        tstat fpost
        post `h' ("`s'") ("`spec'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
            (100*(exp(r(b)) - 1)) (100*(exp(r(lo)) - 1)) ///
            (100*(exp(r(hi)) - 1)) (`nf') (`nd') (r(N))
    }
}
* difference between the two foreign groups, each measured against its own
* matches
use `stack', clear
keep if !missing(log_rub)
gen co_post = fpost*(stk == "co")
gen wf_post = fpost*(stk == "wf")
ndistinct cl
local G = r(n)
quietly reghdfe log_rub co_post wf_post [aw = w], absorb(unit_id ///
    nace4_id#stk_id#year sdec_id#stk_id#year) vce(cluster cl_id) ///
    dofadjustments(clusters) tolerance(1e-12)
quietly lincom co_post - wf_post
local e = r(estimate)
local se = r(se)
local df = `G' - 1
local lo = `e' - invttail(`df', .025)*`se'
local hi = `e' + invttail(`df', .025)*`se'
post `h' ("co_minus_wf") ("industry_size") (`e') (`se') (2*ttail(`df', ///
    abs(`e'/`se'))) (`lo') (`hi') (100*(exp(`e') - 1)) ///
    (100*(exp(`lo') - 1)) (100*(exp(`hi') - 1)) (.) (.) (.)
postclose `h'
use `res', clear
xcsv using "`T'/domestic_benchmark.csv"
list group spec pct pct_lo pct_hi p foreign domestic, noobs

* ------------------------------------------------------------- annual estimates
tempname eh
tempfile eres
postfile `eh' str4 group year double(b lo hi) using `eres'
local yrs 2018 2019 2020 2022 2023 2024
foreach s in co wf {
    use `stack', clear
    keep if stk == "`s'" & !missing(log_rub)
    foreach y of local yrs {
        gen o`y' = foreign*(year == `y')
    }
    quietly reghdfe log_rub o2018 o2019 o2020 o2022 o2023 o2024 [aw = w], ///
        absorb(unit_id nace4_id#year sdec_id#year) vce(cluster cl_id) ///
        dofadjustments(clusters) tolerance(1e-12)
    foreach y of local yrs {
        tstat o`y'
        post `eh' ("`s'") (`y') (r(b)) (r(lo)) (r(hi))
    }
}
postclose `eh'
use `eres', clear
xcsv using "`T'/domestic_event.csv"


* ----------------------------------------- prewar balance of the matched groups
use `stack', clear
bysort stk bvd: keep if _n == 1
tempname bh
tempfile bres
postfile `bh' str4 group double(foreign domestic presize_foreign ///
    presize_domestic pregrowth_foreign pregrowth_domestic) using `bres'
foreach s in co wf {
    quietly count if stk == "`s'" & foreign == 1
    local nf = r(N)
    quietly count if stk == "`s'" & foreign == 0
    local nd = r(N)
    local vals
    foreach v in presize pregrowth {
        quietly summarize `v' if stk == "`s'" & foreign == 1
        local a = r(mean)
        quietly summarize `v' [aw = w] if stk == "`s'" & foreign == 0
        local d = r(mean)
        local vals `vals' (`a') (`d')
    }
    post `bh' ("`s'") (`nf') (`nd') `vals'
}
postclose `bh'
use `bres', clear
xcsv using "`T'/domestic_balance.csv"
list, noobs
log close l03j
