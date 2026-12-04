* Registered location: Model 4 with location-by-year effects and the
* co-ownership differential by location. Data: processed/narrow_panel.dta (01h)
* and location.dta (01j). Writes russia_analysis/tables: location_counts,
* location_models (.csv)
do "$ROOT/master_script/helpers/_programs.do"
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
capture log close l03k
log using "$ROOT/russia_analysis/logs/03k_location.log", replace text name(l03k)
local BASE firm_id nace2_id#year pc_id#year sdec_id#year

use "`P'/narrow_panel.dta", clear
merge m:1 bvd using "`P'/location.dta", keepusing(dist area3 loc10) ///
    keep(master match) nogenerate
replace dist = "" if missing(dist)
setids
gen sdec_id = sdec + 1
tempfile cohort
save `cohort'

* --------------------------------------- companies and 2021 revenue by location
keep if year == 2021
bysort bvd: keep if _n == 1
tempname ch
tempfile cres
postfile `ch' str16 location str40 label owned double(companies ///
    revenue2021_share) using `cres'
local locs moscow spb central northwestern southern north_caucasian volga ///
    ural siberian far_eastern crimea unknown
local labs `" "Moscow city and oblast" "'
local labs `"`labs'"St Petersburg and Leningrad oblast" "Central" "'
local labs `"`labs'"North-western" "Southern" "North Caucasian" "Volga" "'
local labs `"`labs'"Ural" "Siberian" "Far Eastern" "Crimea and Sevastopol" "'
local labs `"`labs'"Unknown" "'
forvalues i = 1/12 {
    local g : word `i' of `locs'
    local l : word `i' of `labs'
    foreach o in 1 0 {
        quietly summarize rev21 if owned == `o'
        local tot = r(sum)
        if "`g'" == "unknown" local sel dist == ""
        else local sel dist == "`g'"
        quietly count if `sel' & owned == `o'
        local n = r(N)
        quietly summarize rev21 if `sel' & owned == `o'
        local s = cond(r(N) == 0, 0, r(sum))
        post `ch' ("`g'") ("`l'") (`o') (`n') (`s'/`tot')
    }
}
postclose `ch'
use `cres', clear
xcsv using "`T'/location_counts.csv"
list, noobs

* ------------------------------------------------ Model 4 with location effects
tempname mh
tempfile mres
global MH `mh'
postfile `mh' str28 spec str100 label double(b se p lo hi pct pct_lo pct_hi ///
    firms local_firms clusters N p_equal) using `mres'
capture program drop lpost
program define lpost
    * lpost spec label term [group]  -> one row from the last regression (firms
    * counted within grp == group when given)
    args spec label term grp
    tempvar s t
    gen byte `s' = e(sample)
    if "`grp'" != "" quietly replace `s' = `s' & grp == "`grp'"
    bysort `s' bvd: gen byte `t' = _n == 1 & `s'
    quietly count if `t'
    local firms = r(N)
    quietly count if `t' & owned == 1
    local lf = r(N)
    tstat `term'
    post $MH ("`spec'") ("`label'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
        (100*(exp(r(b)) - 1)) (100*(exp(r(lo)) - 1)) ///
        (100*(exp(r(hi)) - 1)) (`firms') (`lf') (r(clusters)) (r(N)) (.)
    display %-28s "`spec'" %8.1f 100*(exp(r(b)) - 1) "  [" %6.1f ///
        100*(exp(r(lo)) - 1) ", " %6.1f 100*(exp(r(hi)) - 1) "]  firms " ///
        `firms' "  co " `lf'
end
use `cohort', clear
keep if dist != "" & !missing(log_rub)
egen long area3_id = group(area3)
egen long loc10_id = group(loc10)
tempfile known
save `known'
quietly reghdfe log_rub ownpost, absorb(`BASE') vce(cluster parent_id) ///
    dofadjustments(clusters) tolerance(1e-12)
local txt "Model 4, companies with a recorded location"
lpost known_location_sample "`txt'" ownpost
quietly reghdfe log_rub ownpost, absorb(`BASE' loc10_id#year) vce(cluster ///
    parent_id) dofadjustments(clusters) tolerance(1e-12)
local txt "Model 4 plus location x year (eight federal districts, Moscow "
local txt "`txt'and St Petersburg apart)"
lpost loc10_year "`txt'" ownpost

* ------------------------------------------------- the differential by location
* groups with at least 20 co-owned companies get their own term; smaller groups
* are pooled
foreach col in area3 loc10 {
    use `known', clear
    preserve
    keep if year == 2021 & owned == 1
    bysort bvd: keep if _n == 1
    contract `col'
    keep if _freq >= 20
    levelsof `col', local(groups)
    restore
    gen grp = "pooled_small"
    foreach g of local groups {
        replace grp = "`g'" if `col' == "`g'"
    }
    local rhs
    foreach g of local groups {
        gen op_`g' = ownpost*(grp == "`g'")
        local rhs `rhs' op_`g'
    }
    quietly count if grp == "pooled_small"
    local small = r(N) > 0
    if `small' {
        gen op_small = ownpost*(grp == "pooled_small")
        local rhs `rhs' op_small
    }
    egen long grp_id = group(grp)
    quietly reghdfe log_rub `rhs', absorb(`BASE' grp_id#year) vce(cluster ///
        parent_id) dofadjustments(clusters) tolerance(1e-12)
    local first : word 1 of `groups'
    local eq
    foreach g of local groups {
        if "`g'" != "`first'" local eq `eq' (op_`g' = op_`first')
    }
    quietly test `eq'
    local pe = r(p)
    display "`col': equality of the listed groups F " %6.3f r(F) "  p " ///
        %6.4f `pe'
    foreach g of local groups {
        lpost by_`col':`g' "`g'" op_`g' "`g'"
    }
    if `small' lpost by_`col':pooled_small "pooled_small" op_small ///
        "pooled_small"
    global PE_`col' = `pe'
}
postclose `mh'
use `mres', clear
replace p_equal = $PE_area3 if strpos(spec, "by_area3:") == 1
replace p_equal = $PE_loc10 if strpos(spec, "by_loc10:") == 1
local L1 moscow spb other central northwestern southern north_caucasian ///
    volga ural siberian far_eastern crimea pooled_small
local L2 `" "Moscow city and oblast" "St Petersburg and Leningrad oblast" "'
local L2 `"`L2'"Rest of Russia" "Central" "North-western" "Southern" "'
local L2 `"`L2'"North Caucasian" "Volga" "Ural" "Siberian" "Far Eastern" "'
local L2 `"`L2'"Crimea and Sevastopol" "Smaller districts, pooled" "'
forvalues i = 1/13 {
    local g : word `i' of `L1'
    local l : word `i' of `L2'
    replace label = "`l'" if label == "`g'" & strpos(spec, ":") > 0
}
xcsv using "`T'/location_models.csv"
list spec pct pct_lo pct_hi firms local_firms p_equal, noobs
log close l03k
