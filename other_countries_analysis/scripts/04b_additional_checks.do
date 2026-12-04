* Kinds of business, parent concentration and leave-one-parent-out checks for
* Russia, Poland, Czechia and Romania. Writes tables/poland_czechia_romania/:
* heterogeneity_tests, parent_influence, parent_cluster_composition (.csv),
* additional_failures.json, and the input of the parent bootstrap
* (05c_parent_bootstrap.R):
* processed/poland_czechia_romania/parent_bootstrap_input.csv
local group poland_czechia_romania
do "$ROOT/master_script/helpers/_programs.do"
local OC "$ROOT/other_countries_analysis"
local T "`OC'/tables/`group'"
local PR "`OC'/processed/`group'"
capture mkdir "`T'"
capture log close l04b
log using "`OC'/logs/04b_additional_checks_`group'.log", replace text name(l04b)
local panel six_country_panel
local HOSTS RU PL CZ RO
local OTHER PL CZ RO
global FAIL ""
local SIZE firm_id nace2_id#year pc_id#year sdec_id#year

use "`PR'/`panel'.dta", clear
setids
gen sdec_id = sdec + 1
tempfile d
save `d'

capture program drop hsum
program define hsum
    * hsum term -> locals in the caller: sb slo shi sse sp spct spctlo spcthi
    * sfirms sco spar sobs
    args term
    tstat `term'
    local _v = r(b)
    c_local sb `_v'
    local _v = r(lo)
    c_local slo `_v'
    local _v = r(hi)
    c_local shi `_v'
    local _v = r(se)
    c_local sse `_v'
    local _v = r(p)
    c_local sp `_v'
    local _v = 100*(exp(r(b)) - 1)
    c_local spct `_v'
    local _v = 100*(exp(r(lo)) - 1)
    c_local spctlo `_v'
    local _v = 100*(exp(r(hi)) - 1)
    c_local spcthi `_v'
    local _v = r(N)
    c_local sobs `_v'
    tempvar s
    quietly gen byte `s' = e(sample)
    ndistinct bvd if `s'
    local _v = r(n)
    c_local sfirms `_v'
    ndistinct bvd if `s' & owned == 1
    local _v = r(n)
    c_local sco `_v'
    ndistinct parent if `s'
    local _v = r(n)
    c_local spar `_v'
end
local SV (\`sb') (\`slo') (\`shi') (\`sse') (\`sp') (\`spct') (\`spctlo') ///
    (\`spcthi') (\`sfirms') (\`sco') (\`spar') (\`sobs')
local SN b lo hi se p pct pct_lo pct_hi firms co_owned foreign_parents ///
    observations
* heterogeneity_tests.csv has a single p column, shared by the joint test and
* the group coefficients
local SVH (\`sb') (\`slo') (\`shi') (\`sse') (\`spct') (\`spctlo') ///
    (\`spcthi') (\`sfirms') (\`sco') (\`spar') (\`sobs')
local SNH b lo hi se pct pct_lo pct_hi firms co_owned foreign_parents ///
    observations

* ---------------------- heterogeneity, parent clusters and leave-one-parent-out
tempname hh ih pc
tempfile het infl pcs
postfile `hh' str4 host str10 split str32 test double(F df p `SNH') using `het'
postfile `ih' str4 host str24 excluded_parent double(excluded_firms ///
    excluded_co_owned `SN') using `infl'
postfile `pc' str4 host double(parents parents_with_co_owned ///
    largest_parent_companies largest_parent_co_owned co_owned_total) using `pcs'
foreach h of local HOSTS {
    use `d', clear
    keep if host == "`h'" & positive2021 == 1 & year >= 2021 & ///
        !missing(log_revenue)
    tempfile x
    save `x'
    * companies per foreign parent
    preserve
    bysort bvd: keep if _n == 1
    gen one = 1
    collapse (sum) firms = one co_owned = owned, by(parent)
    quietly count
    local np = r(N)
    quietly count if co_owned > 0
    local npc = r(N)
    quietly summarize firms
    local lf = r(max)
    quietly summarize co_owned
    post `pc' ("`h'") (`np') (`npc') (`lf') (r(max)) (r(sum))
    gsort -co_owned -firms parent
    keep if co_owned > 0
    keep if _n <= 10
    tempfile chosen
    save `chosen'
    restore

    foreach split in industry origin {
        use `x', clear
        if "`split'" == "industry" {
            keep if inlist(kind21, "producing", "trade", "services")
            gen grp = kind21
            local groups producing trade services
        }
        else {
            gen grp = cond(western_parent == 1, "Western", "Other origins")
            local groups `""Western" "Other origins""'
        }
        local terms
        local j 0
        foreach g of local groups {
            gen op`j' = ownpost*(grp == "`g'")
            local terms `terms' op`j'
            local ++j
        }
        local ng = `j'
        capture reghdfe log_revenue `terms', absorb(`SIZE') vce(cluster ///
            parent_id) dofadjustments(clusters)
        local rc = _rc
        local reason "Stata error r(`rc')"
        if !`rc' {
            * at least ten companies of each ownership type in every group after
            * absorption
            preserve
            keep if e(sample)
            bysort bvd: keep if _n == 1
            gen one = 1
            collapse (sum) n = one, by(grp owned)
            quietly count
            local cells = r(N)
            quietly summarize n
            local minn = r(min)
            restore
            if `cells' < 2*`ng' | `minn' < 10 {
                local rc 1
                local reason ///
                    "Fewer than ten firms in a subgroup after absorption"
            }
        }
        if `rc' {
            local txt `"{"host": "`h'", "spec": "`split'", "'
            local txt `"`txt'"reason": "`reason'"}"'
            global FAIL `"$FAIL `txt'"'
            continue
        }
        local last = `ng' - 1
        local cons
        forvalues k = 0/`=`ng' - 2' {
            local cons `cons' (op`k' = op`last')
        }
        quietly test `cons'
        post `hh' ("`h'") ("`split'") ("All group coefficients equal") ///
            (r(F)) (r(df)) (r(p)) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.)
        local j 0
        foreach g of local groups {
            hsum op`j'
            post `hh' ("`h'") ("`split'") ("`g'") (.) (.) (`sp') `SVH'
            local ++j
        }
    }

    use `chosen', clear
    local n = _N
    forvalues i = 1/`n' {
        use `chosen', clear
        local par = parent[`i']
        local ef = firms[`i']
        local ec = co_owned[`i']
        use `x', clear
        capture reghdfe log_revenue ownpost if parent != "`par'", ///
            absorb(`SIZE') vce(cluster parent_id) dofadjustments(clusters)
        if _rc {
            local txt `"{"host": "`h'", "spec": "leave_parent_out", "'
            local txt `"`txt'"parent": "`par'", "'
            local txt `"`txt'"reason": "Stata error r(`=_rc')"}"'
            global FAIL `"$FAIL `txt'"'
            continue
        }
        hsum ownpost
        post `ih' ("`h'") ("`par'") (`ef') (`ec') `SV'
    }
    display "COMPOSITION CHECKS `h'"
}
postclose `hh'
postclose `ih'
postclose `pc'
use `het', clear
xcsv using "`T'/heterogeneity_tests.csv"
use `infl', clear
xcsv using "`T'/parent_influence.csv"
use `pcs', clear
xcsv using "`T'/parent_cluster_composition.csv"

* ----------------------------- panel input for the parent-cluster bootstrap (R)
use `d', clear
gen byte inother = 0
foreach h of local OTHER {
    replace inother = 1 if host == "`h'"
}
keep if inother & positive2021 == 1 & year >= 2021 & !missing(log_revenue)
keep host bvd parent year owned ownpost log_revenue nace2 parent_country sdec
export delimited using "`PR'/parent_bootstrap_input.csv", replace

tempname fh
file open `fh' using "`T'/additional_failures.json", write text replace
local items `"$FAIL"'
if `"`items'"' == "" file write `fh' "[]" _n
else {
    local items = ustrregexra(`"`items'"', "\} \{", "}, {")
    file write `fh' "[" `"`items'"' "]" _n
}
file close `fh'
display "c2_additional_checks done (`group')"
log close l04b
