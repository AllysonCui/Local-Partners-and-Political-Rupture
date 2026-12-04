* Revenue models for Russia, Poland, Czechia and Romania. Writes
* tables/poland_czechia_romania/: revenue_models, event_coefficients,
* pretrend_sensitivity, within_parent_overlap, cross_country_tests,
* cohort_revenue_states, cohort_state_differences, real_revenue_indices,
* prewar_characteristics (.csv), model_failures.json
local group poland_czechia_romania
do "$ROOT/master_script/helpers/_programs.do"
local OC "$ROOT/other_countries_analysis"
local T "`OC'/tables/`group'"
local PR "`OC'/processed/`group'"
capture mkdir "`T'"
capture log close l04a
log using "`OC'/logs/04a_estimate_countries_`group'.log", replace text ///
    name(l04a)
local panel six_country_panel
local HOSTS RU PL CZ RO
global FAIL ""

* ---------------------------------------------------------------- data
use "`PR'/`panel'.dta", clear
setids
egen long nace4_id = group(nace4) if nace4 != ""
egen long host_id = group(host)
gen sdec_id = sdec + 1
tempfile df
save `df'
keep bvd year revenue_local_m
reshape wide revenue_local_m, i(bvd) j(year)
rename revenue_local_m* w*
tempfile wide
save `wide'
use `df', clear
keep if year == 2021
merge 1:1 bvd using `wide', nogenerate
gen rev21 = w2021
egen nm1824 = rowmiss(w2018-w2024)
egen nm2124 = rowmiss(w2021-w2024)
tempfile firmfile
save `firmfile'
use `df', clear
merge m:1 bvd using `firmfile', keepusing(nm2124) nogenerate
gen byte balanced2124 = nm2124 == 0 & positive2021 == 1
save `df', replace

* ---------------------------------------------------------------- one revenue
* model, with the identification checks of the original analysis
capture program drop cfit
program define cfit
    syntax anything(name=label) [if], host(string) absorb(string) ///
        [outcome(name) term(name) kind(string) minimum(integer 0)]
    if "`outcome'" == "" local outcome log_revenue
    if "`term'" == "" local term ownpost
    marksample touse, novarlist
    quietly replace `touse' = 0 if missing(`outcome')
    quietly count if `touse'
    local nobs = r(N)
    ndistinct bvd if `touse'
    local firms = r(n)
    ndistinct bvd if `touse' & owned == 1
    local co = r(n)
    local wf = `firms' - `co'
    ndistinct parent if `touse'
    local par = r(n)
    if `nobs' == 0 | `co' == 0 | `wf' == 0 | `par' < 5 | min(`co', `wf') < ///
        `minimum' {
        post $MH ("`host'") ("`label'") ("`outcome'") ("`kind'") ///
            ("insufficient sample") (`firms') (`co') (`par') (.) (.) (.) (.) ///
            (.) (.) (.) (.) (.) ("")
        exit
    }
    capture reghdfe `outcome' `term' if `touse', absorb(`absorb') ///
        vce(cluster parent_id) dofadjustments(clusters)
    local rc = _rc
    local omitted 0
    if !`rc' {
        capture local b = _b[`term']
        if _rc local omitted 1
        else if _b[`term'] == 0 & (_se[`term'] == 0 | missing(_se[`term'])) ///
            local omitted 1
    }
    if `rc' | `omitted' {
        local reason = cond(`rc', "Stata error r(`rc')", ///
            "Ownership interaction not identified after absorption")
        post $MH ("`host'") ("`label'") ("`outcome'") ("`kind'") ///
            ("not identified") (`firms') (`co') (`par') (.) (.) (.) (.) (.) ///
            (.) (.) (.) (.) ("`reason'")
        local txt `"{"host": "`host'", "spec": "`label'", "'
        local txt `"`txt'"kind": "`kind'", "status": "not identified", "'
        local txt `"`txt'"reason": "`reason'"}"'
        global FAIL `"$FAIL `txt'"'
        display "UNESTIMABLE `host' `label' `kind': `reason'"
        exit
    }
    tempvar s
    quietly gen byte `s' = e(sample)
    ndistinct bvd if `s'
    local firms = r(n)
    ndistinct bvd if `s' & owned == 1
    local co = r(n)
    local wf = `firms' - `co'
    ndistinct parent if `s'
    local par = r(n)
    if `co' == 0 | `wf' == 0 | min(`co', `wf') < `minimum' | `par' < 5 {
        post $MH ("`host'") ("`label'") ("`outcome'") ("`kind'") ///
            ("insufficient sample after absorption") (`firms') (`co') ///
            (`par') (.) (.) (.) (.) (.) (.) (.) (.) (.) ("")
        exit
    }
    tstat `term'
    local b = r(b)
    local se = r(se)
    local lo = r(lo)
    local hi = r(hi)
    local p = r(p)
    local N = r(N)
    if missing(`b', `se', `lo', `hi') {
        post $MH ("`host'") ("`label'") ("`outcome'") ("`kind'") ///
            ("uncertainty not identified") (`firms') (`co') (`par') (.) (.) ///
            (.) (.) (.) (.) (.) (.) (`N') ("")
        exit
    }
    local pct = cond("`outcome'" == "log_revenue", 100*(exp(`b') - 1), .)
    local pctlo = cond("`outcome'" == "log_revenue", 100*(exp(`lo') - 1), .)
    local pcthi = cond("`outcome'" == "log_revenue", 100*(exp(`hi') - 1), .)
    post $MH ("`host'") ("`label'") ("`outcome'") ("`kind'") ("estimated") ///
        (`firms') (`co') (`par') (`b') (`se') (`lo') (`hi') (`p') (`pct') ///
        (`pctlo') (`pcthi') (`N') ("")
    display "`host' `label' `kind' " %6.2f `pct' " [" %6.2f `pctlo' ", " ///
        %6.2f `pcthi' "] firms `firms' co `co' parents `par'"
end

* Full set of statistics for one coefficient of the last regression, as in the
* original record_model().
capture program drop crec
program define crec
    * crec term -> locals in caller via c_local: rb rse rlo rhi rp rpct rpctlo
    * rpcthi robs rfirms rco rpar
    args term
    tstat `term'
    local _v = r(b)
    c_local rb `_v'
    local _v = r(se)
    c_local rse `_v'
    local _v = r(lo)
    c_local rlo `_v'
    local _v = r(hi)
    c_local rhi `_v'
    local _v = r(p)
    c_local rp `_v'
    local _v = 100*(exp(r(b)) - 1)
    c_local rpct `_v'
    local _v = 100*(exp(r(lo)) - 1)
    c_local rpctlo `_v'
    local _v = 100*(exp(r(hi)) - 1)
    c_local rpcthi `_v'
    local _v = r(N)
    c_local robs `_v'
    tempvar s
    quietly gen byte `s' = e(sample)
    ndistinct bvd if `s'
    local _v = r(n)
    c_local rfirms `_v'
    ndistinct bvd if `s' & owned == 1
    local _v = r(n)
    c_local rco `_v'
    ndistinct parent if `s'
    local _v = r(n)
    c_local rpar `_v'
end

capture program drop identified
program define identified
    * identified term -> c_local ok 1 if the coefficient was estimated
    args term
    capture local b = _b[`term']
    if _rc c_local ok 0
    else if _b[`term'] == 0 & (_se[`term'] == 0 | missing(_se[`term'])) ///
        c_local ok 0
    else c_local ok 1
end

local BASE firm_id nace2_id#year pc_id#year
local SIZE `BASE' sdec_id#year
tempname mh eh th oh
tempfile models events trends overlap
global MH `mh'
postfile `mh' str4 host str24 spec str12 outcome str16 kind str40 status ///
    double(firms co_owned foreign_parents b se lo hi p pct pct_lo pct_hi ///
    observations) str80 reason using `models'
postfile `eh' str4 host str6 spec double(year b se lo hi p pct pct_lo pct_hi ///
    observations firms co_owned foreign_parents) str16 status using `events'
postfile `th' str4 host str6 spec double(trend_removed b se lo hi pct pct_lo ///
    pct_hi p prewar_F prewar_p firms co_owned foreign_parents observations) ///
    str16 status using `trends'
postfile `oh' str4 host double(parents firms co_owned) using `overlap'
local yrs 2018 2019 2020 2022 2023 2024
foreach h of local HOSTS {
    use `df', clear
    keep if host == "`h'"
    local co year >= 2021 & positive2021 == 1
    cfit all if year >= 2021, host(`h') absorb(`BASE')
    cfit cohort if `co', host(`h') absorb(`BASE')
    cfit cohort_size if `co', host(`h') absorb(`SIZE')
    cfit nonfinancial if `co' & parent_type21 == "C", host(`h') absorb(`SIZE')
    cfit foreign_majority if `co' & s_P > 50 & !missing(s_P), host(`h') ///
        absorb(`SIZE')
    cfit strict_direct if `co' & s_P_direct >= 10 & !missing(s_P_direct), ///
        host(`h') absorb(`SIZE')
    cfit no_domestic_ultimate if `co' & parent_guo_country21 != "`h'", ///
        host(`h') absorb(`SIZE')
    cfit known_industry if `co' & nace2 != "Unknown", host(`h') absorb(`SIZE')
    cfit four_digit if `co' & !missing(nace4_id), host(`h') absorb(firm_id ///
        nace4_id#year pc_id#year sdec_id#year)
    cfit balanced_2021_2024 if `co' & balanced2124 == 1, host(`h') ///
        absorb(`SIZE')
    * parents that own both kinds of company
    bysort parent: egen pmin = min(cond(`co', owned, .))
    bysort parent: egen pmax = max(cond(`co', owned, .))
    gen byte bothp = pmin == 0 & pmax == 1
    ndistinct parent if `co' & bothp
    local np = r(n)
    ndistinct bvd if `co' & bothp
    local nf = r(n)
    ndistinct bvd if `co' & bothp & owned == 1
    post `oh' ("`h'") (`np') (`nf') (r(n))
    cfit same_parent_sample if `co' & bothp, host(`h') absorb(`SIZE') minimum(5)
    cfit within_parent if `co' & bothp, host(`h') absorb(firm_id ///
        parent_id#year nace2_id#year sdec_id#year) minimum(5)
    quietly count if `co' & !missing(cohort)
    if r(N) > 0 {
        cfit stayers if `co' & cohort == 0, host(`h') absorb(`SIZE')
    }
    foreach k in producing trade services {
        cfit industry if `co' & kind21 == "`k'", host(`h') absorb(`SIZE') ///
            kind(`k') minimum(10)
    }
    cfit origin if `co' & western_parent == 1, host(`h') absorb(`SIZE') ///
        kind(Western) minimum(10)

    * full event study 2018-2024 (2021 = reference)
    foreach y of local yrs {
        gen o`y' = owned*(year == `y')
    }
    foreach spec in base size {
        local fe = cond("`spec'" == "base", "`BASE'", "`SIZE'")
        capture reghdfe log_revenue o2018 o2019 o2020 o2022 o2023 o2024 if ///
            positive2021 == 1, absorb(`fe') vce(cluster parent_id) ///
            dofadjustments(clusters)
        if _rc {
            local txt `"{"host": "`h'", "spec": "event_`spec'", "'
            local txt `"`txt'"reason": "Stata error r(`=_rc')"}"'
            global FAIL `"$FAIL `txt'"'
            display "EVENT FAILED `h' `spec'"
            continue
        }
        local G = e(N_clust)
        local have_pre 1
        local have_post 1
        foreach y of local yrs {
            identified o`y'
            if `ok' {
                crec o`y'
                post `eh' ("`h'") ("`spec'") (`y') (`rb') (`rse') (`rlo') ///
                    (`rhi') (`rp') (`rpct') (`rpctlo') (`rpcthi') (`robs') ///
                    (`rfirms') (`rco') (`rpar') ("estimated")
            }
            else {
                post `eh' ("`h'") ("`spec'") (`y') (.) (.) (.) (.) (.) (.) ///
                    (.) (.) (.) (.) (.) (.) ("not identified")
                if `y' < 2021 local have_pre 0
                else local have_post 0
            }
        }
        post `eh' ("`h'") ("`spec'") (2021) (0) (.) (0) (0) (.) (0) (0) (0) ///
            (.) (.) (.) (.) ("reference")
        local preF .
        local prep .
        if `have_pre' {
            quietly test o2018 o2019 o2020
            local preF = r(F)
            local prep = Ftail(3, `G' - 1, r(F))
        }
        foreach k in 0 1 {
            if !`have_post' | (`k' & !`have_pre') {
                post `th' ("`h'") ("`spec'") (`k') (.) (.) (.) (.) (.) (.) ///
                    (.) (.) (.) (`prep') (.) (.) (.) (.) ("not identified")
                continue
            }
            local _post (o2022 + o2023 + o2024)/3
            local _pre (6*o2018 + 4*o2019 + 2*o2020)/14
            lcstat "`_post' + `k'*`_pre'"
            local e = r(b)
            local se = r(se)
            local tc = invttail(`G' - 1, .025)
            ndistinct bvd if e(sample)
            local nf = r(n)
            ndistinct bvd if e(sample) & owned == 1
            local nc = r(n)
            post `th' ("`h'") ("`spec'") (`k') (`e') (`se') (`e' - ///
                `tc'*`se') (`e' + `tc'*`se') (100*(exp(`e') - 1)) ///
                (100*(exp(`e' - `tc'*`se') - 1)) ///
                (100*(exp(`e' + `tc'*`se') - 1)) (2*ttail(`G' - 1, ///
                abs(`e'/`se'))) (`preF') (`prep') (`nf') (`nc') (`G') (e(N)) ///
                ("estimated")
        }
        display "EVENT `h' `spec' prewar p `prep'"
    }
}
postclose `mh'
postclose `eh'
postclose `th'
postclose `oh'
foreach f in models events trends overlap {
    local name = cond("`f'" == "models", "revenue_models", cond("`f'" == ///
        "events", "event_coefficients", ///
        cond("`f'" == "trends", "pretrend_sensitivity", ///
        "within_parent_overlap")))
    use ``f'', clear
    xcsv using "`T'/`name'.csv"
}

* ---------------------------------------------------- differences between hosts
tempname ch
tempfile cross
postfile `ch' str8 spec str16 contrast double(b se lo hi p foreign_parents ///
    observations) using `cross'
foreach spec in base size {
    use `df', clear
    gen byte inhost = 0
    foreach h of local HOSTS {
        replace inhost = 1 if host == "`h'"
    }
    keep if inhost & positive2021 == 1 & year >= 2021 & !missing(log_revenue)
    local terms
    foreach h of local HOSTS {
        gen op_`h' = ownpost*(host == "`h'")
        local terms `terms' op_`h'
    }
    local fe firm_id host_id#nace2_id#year host_id#pc_id#year
    if "`spec'" == "size" local fe `fe' host_id#sdec_id#year
    quietly reghdfe log_revenue `terms', absorb(`fe') vce(cluster parent_id) ///
        dofadjustments(clusters)
    local G = e(N_clust)
    local N = e(N)
    local n : word count `HOSTS'
    forvalues i = 1/`n' {
        forvalues j = `=`i' + 1'/`n' {
            local a : word `i' of `HOSTS'
            local z : word `j' of `HOSTS'
            lcstat "op_`a' - op_`z'"
            post `ch' ("`spec'") ("`a' minus `z'") (r(b)) (r(se)) (r(lo)) ///
                (r(hi)) (r(p)) (`G') (`N')
        }
    }
}
postclose `ch'
use `cross', clear
if "`group'" == "poland_czechia_romania" {
    * Holm adjustment across the contrasts of Russia with each other host,
    * within each specification
    gen double p_holm_russia = .
    gen byte ru = substr(contrast, 1, 9) == "RU minus "
    gen long order = _n
    bysort spec ru (p order): gen double adj = p*(_N - _n + 1) if ru
    by spec ru: replace adj = max(adj, adj[_n - 1]) if _n > 1 & ru
    replace p_holm_russia = min(adj, 1) if ru
    sort order
    drop ru adj order
}
xcsv using "`T'/cross_country_tests.csv"

* ------------------------------ 2022-2024 revenue relative to 2021, 2021 cohort
use `firmfile', clear
gen byte inhost = 0
foreach h of local HOSTS {
    replace inhost = 1 if host == "`h'"
}
keep if inhost & rev21 > 0 & !missing(rev21)
tempname sh ah
tempfile states adjusted
postfile `sh' str4 host double(year owned) str10 state double(count total ///
    share) using `states'
postfile `ah' str4 host double(year) str16 state str24 status double(b se lo ///
    hi p observations firms co_owned foreign_parents b_pp lo_pp hi_pp) using ///
    `adjusted'
foreach h of local HOSTS {
    foreach y in 2022 2023 2024 {
        gen ratio = w`y'/rev21
        gen state = "missing"
        replace state = "zero" if w`y' == 0
        replace state = "negative" if w`y' < 0
        replace state = "lt10" if w`y' > 0 & !missing(w`y') & ratio < .1
        replace state = "10_50" if w`y' > 0 & !missing(w`y') & ratio >= .1 & ///
            ratio < .5
        replace state = "50_100" if w`y' > 0 & !missing(w`y') & ratio >= .5 ///
            & ratio < 1
        replace state = "ge100" if w`y' > 0 & !missing(w`y') & ratio >= 1
        foreach own in 0 1 {
            quietly count if host == "`h'" & owned == `own'
            local tot = r(N)
            foreach s in missing zero negative lt10 10_50 50_100 ge100 {
                quietly count if host == "`h'" & owned == `own' & state == "`s'"
                post `sh' ("`h'") (`y') (`own') ("`s'") (r(N)) (`tot') ///
                    (100*r(N)/`tot')
            }
        }
        foreach label in missing zero at_least_2021 {
            gen byte yv = missing(w`y')
            if "`label'" == "zero" replace yv = w`y' == 0
            if "`label'" == "at_least_2021" replace yv = w`y' >= rev21 & ///
                !missing(w`y')
            quietly summarize yv if host == "`h'"
            if r(min) == r(max) {
                post `ah' ("`h'") (`y') ("`label'") ("No outcome variation") ///
                    (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.)
                drop yv
                continue
            }
            capture reghdfe yv owned if host == "`h'", absorb(nace2_id ///
                pc_id) vce(cluster parent_id) dofadjustments(clusters)
            if _rc {
                local txt `"{"host": "`h'", "spec": "state_`label'", "'
                local txt `"`txt'"year": `y', "'
                local txt `"`txt'"reason": "Stata error r(`=_rc')"}"'
                global FAIL `"$FAIL `txt'"'
                drop yv
                continue
            }
            crec owned
            post `ah' ("`h'") (`y') ("`label'") ("estimated") (`rb') (`rse') ///
                (`rlo') (`rhi') (`rp') (`robs') (`rfirms') (`rco') (`rpar') ///
                (100*`rb') (100*`rlo') (100*`rhi')
            drop yv
        }
        drop ratio state
    }
}
postclose `sh'
postclose `ah'
use `states', clear
xcsv using "`T'/cohort_revenue_states.csv"
use `adjusted', clear
xcsv using "`T'/cohort_state_differences.csv"

* ----------------- revenue indices, account coverage and prewar characteristics
use `firmfile', clear
tempname pih dh
tempfile pidx desc
postfile `pih' str4 host double(owned year firms median q25 q75) using `pidx'
postfile `dh' double(balanced2021_2024) str4 host double(owned firms ///
    positive2021 balanced2018_2024 foreign_parents foreign_stake_median ///
    foreign_majority_pct nonfinancial_pct western_parent_pct ///
    industry_observed_pct age_median revenue_median_local revenue_mean_local ///
    production_pct trade_pct) using `desc'
forvalues y = 2018/2024 {
    gen i`y' = w`y'/w2021*100
}
gen byte pos = rev21 > 0 & !missing(rev21)
foreach h of local HOSTS {
    foreach own in 0 1 {
        local g host == "`h'" & owned == `own'
        quietly count if `g'
        local nf = r(N)
        quietly count if `g' & nm1824 == 0 & pos
        local nb = r(N)
        quietly count if `g' & nm2124 == 0 & pos
        local nbp = r(N)
        forvalues y = 2021/2024 {
            quant i`y' if `g' & nm2124 == 0 & pos, p(.5)
            local m = r(q)
            quant i`y' if `g' & nm2124 == 0 & pos, p(.25)
            local a = r(q)
            quant i`y' if `g' & nm2124 == 0 & pos, p(.75)
            post `pih' ("`h'") (`own') (`y') (`nbp') (`m') (`a') (r(q))
        }
        quietly count if `g' & pos
        local npos = r(N)
        ndistinct parent if `g'
        local npar = r(n)
        quant s_P if `g', p(.5)
        local stake = r(q)
        local vals
        foreach c in `"s_P > 50 & !missing(s_P)"' `"parent_type21 == "C""' ///
            `"western_parent == 1"' `"nace2 != "Unknown""' {
            quietly count if `g' & `c'
            local vals `vals' (100*`r(N)'/`nf')
        }
        quant age21 if `g', p(.5)
        local age = r(q)
        quant rev21 if `g' & pos, p(.5)
        local rmed = r(q)
        quietly summarize rev21 if `g' & pos
        local rmean = r(mean)
        quietly count if `g' & kind21 == "producing"
        local prod = 100*r(N)/`nf'
        quietly count if `g' & kind21 == "trade"
        post `dh' (`nbp') ("`h'") (`own') (`nf') (`npos') (`nb') (`npar') ///
            (`stake') `vals' (`age') (`rmed') (`rmean') (`prod') (100*r(N)/`nf')
    }
}
postclose `pih'
postclose `dh'
use `pidx', clear
preserve
import delimited using "$ROOT/raw_data/other_countries/cpi_annual.csv", ///
    clear varnames(1)
keep host year cpi_2021
tempfile cpi
save `cpi'
restore
gen long order = _n
merge m:1 host year using `cpi', keep(match) nogenerate
foreach s in median q25 q75 {
    gen `s'_real = `s'/cpi_2021
}
sort order
drop order
xcsv using "`T'/real_revenue_indices.csv"
use `desc', clear
xcsv using "`T'/prewar_characteristics.csv"

* ------------------------------------------- models that could not be estimated
tempname fh
file open `fh' using "`T'/model_failures.json", write text replace
local items `"$FAIL"'
if `"`items'"' == "" file write `fh' "[]" _n
else {
    local items = ustrregexra(`"`items'"', "\} \{", "}, {")
    file write `fh' "[" `"`items'"' "]" _n
}
file close `fh'

display "04a_estimate_countries done"
log close l04a
