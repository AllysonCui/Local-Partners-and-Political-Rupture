* Host contrasts and common-support sensitivity (Russia, Poland, Czechia,
* Romania). Writes tables/poland_czechia_romania/: conditional_host_contrasts,
* common_support_counts (.csv), conditional_comparison_failures.json
do "$ROOT/master_script/helpers/_programs.do"
capture log close l04d
log using ///
    "$ROOT/other_countries_analysis/logs/04d_conditional_comparisons.log", ///
    replace text name(l04d)
local OC "$ROOT/other_countries_analysis"
local PR "`OC'/processed/poland_czechia_romania"
local T "`OC'/tables/poland_czechia_romania"
global FAIL ""

use "`PR'/six_country_panel.dta", clear
keep if inlist(host, "RU", "PL", "CZ", "RO") & positive2021 == 1 & year >= ///
    2021 & !missing(log_revenue)
setids
egen long host_id = group(host)
gen sdec_id = sdec + 1
foreach h in RU PL CZ RO {
    gen op_`h' = ownpost*(host == "`h'")
}
tempfile d
save `d'

tempname rh
tempfile rows
postfile `rh' str40 sample str36 contrast double(b se lo hi p pct pct_lo ///
    pct_hi firms foreign_parents observations) using `rows'
global RH `rh'

capture program drop hostest
program define hostest
    * hostest "label" hosts  -> estimates on the data in memory; c_local hrc is
    * nonzero on failure
    args label hosts
    local terms
    foreach h of local hosts {
        local terms `terms' op_`h'
    }
    capture reghdfe log_revenue `terms', absorb(firm_id ///
        host_id#nace2_id#year host_id#pc_id#year host_id#sdec_id#year) ///
        vce(cluster parent_id) dofadjustments(clusters)
    if _rc {
        c_local hrc `=_rc'
        c_local hreason "Stata error r(`=_rc')"
        exit
    }
    if substr("`label'", 1, 22) == "Common industry-origin" {
        tempvar s
        quietly gen byte `s' = e(sample)
        foreach h of local hosts {
            ndistinct bvd if `s' & host == "`h'" & owned == 1
            local n1 = r(n)
            ndistinct bvd if `s' & host == "`h'" & owned == 0
            local n0 = r(n)
            ndistinct parent if `s' & host == "`h'" & owned == 1
            if `n1' < 5 | `n0' < 5 | r(n) < 5 {
                c_local hrc 1
                local txt "Insufficient within-host ownership support "
                local txt "`txt'after absorption: at least five firms per "
                local txt "`txt'ownership group and five co-owned parent "
                local txt "`txt'clusters required"
                c_local hreason "`txt'"
                exit
            }
        }
    }
    local G = e(N_clust)
    local N = e(N)
    ndistinct bvd if e(sample)
    local nf = r(n)
    foreach h of local hosts {
        hcontrast "`label'" "op_`h'" "`h'" `nf' `G' `N'
    }
    local eu PL CZ RO
    local hasall : list eu in hosts
    local nh : word count `hosts'
    if `hasall' {
        hcontrast "`label'" "(op_PL + op_CZ + op_RO)/3" ///
            "Equal-weight EU mean" `nf' `G' `N'
        hcontrast "`label'" "op_RU - (op_PL + op_CZ + op_RO)/3" ///
            "Russia minus equal-weight EU mean" `nf' `G' `N'
    }
    else if `nh' == 2 {
        local a : word 1 of `hosts'
        local z : word 2 of `hosts'
        hcontrast "`label'" "op_`a' - op_`z'" "`a' minus `z'" `nf' `G' `N'
    }
    c_local hrc 0
end

capture program drop hcontrast
program define hcontrast
    args label expr name nf G N
    lcstat "`expr'"
    post $RH ("`label'") ("`name'") (r(b)) (r(se)) (r(lo)) (r(hi)) (r(p)) ///
        (100*(exp(r(b)) - 1)) (100*(exp(r(lo)) - 1)) (100*(exp(r(hi)) - 1)) ///
        (`nf') (`G') (`N')
end

use `d', clear
hostest "Full fixed cohort" "RU PL CZ RO"
use `d', clear
keep if western_parent == 1
hostest "Western parents" "RU PL CZ RO"

tempname sh
tempfile support
postfile `sh' str4 comparison str4 host double(owned companies shared_cells) ///
    using `support'
foreach other in PL CZ RO {
    use `d', clear
    keep if inlist(host, "RU", "`other'")
    * industry-origin cells with at least three companies of each ownership type
    * in both hosts
    preserve
    keep if year == 2021
    gen cell = cond(host == "RU", "RU", "OT") + string(owned)
    gen one = 1
    collapse (sum) n = one, by(nace2 parent_country cell)
    reshape wide n, i(nace2 parent_country) j(cell) string
    foreach v in nRU0 nRU1 nOT0 nOT1 {
        capture confirm variable `v'
        if _rc gen `v' = 0
        replace `v' = 0 if missing(`v')
    }
    keep if min(nRU0, nRU1, nOT0, nOT1) >= 3
    local cells = _N
    keep nace2 parent_country
    tempfile c
    save `c'
    restore
    merge m:1 nace2 parent_country using `c', keep(match) nogenerate
    preserve
    bysort bvd: keep if _n == 1
    gen one = 1
    collapse (sum) companies = one, by(host owned)
    forvalues i = 1/`=_N' {
        post `sh' ("`other'") (host[`i']) (owned[`i']) (companies[`i']) ///
            (`cells')
    }
    restore
    quietly count
    local nobs = r(N)
    quietly levelsof host, local(hs)
    quietly levelsof owned, local(os)
    local nhs : word count `hs'
    local nos : word count `os'
    if `nhs' < 2 | `nos' < 2 | `nobs' == 0 {
        local txt `"{"comparison": "`other'", "reason": "No common "'
        local txt `"`txt'industry-origin cells with three firms per ownership "'
        local txt `"`txt'and host"}"'
        global FAIL `"$FAIL `txt'"'
    }
    else {
        hostest "Common industry-origin cells: `other'" "RU `other'"
        local txt `"{"comparison": "`other'", "reason": "`hreason'"}"'
        if `hrc' global FAIL `"$FAIL `txt'"'
    }
    display "COMMON SUPPORT `other' `cells'"
}
postclose `rh'
postclose `sh'
use `rows', clear
xcsv using "`T'/conditional_host_contrasts.csv"
use `support', clear
xcsv using "`T'/common_support_counts.csv"
tempname fh
file open `fh' using "`T'/conditional_comparison_failures.json", write text ///
    replace
local items `"$FAIL"'
if `"`items'"' == "" file write `fh' "[]" _n
else {
    local items = ustrregexra(`"`items'"', "\} \{", "}, {")
    file write `fh' "[" `"`items'"' "]" _n
}
file close `fh'
display "c3_conditional_comparisons done"
log close l04d
