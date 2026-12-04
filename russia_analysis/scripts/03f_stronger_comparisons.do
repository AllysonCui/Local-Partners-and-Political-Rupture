* Stronger comparisons for Russia: size adjustment, finer fixed effects,
* within-parent and within-group comparisons, reweighting on prewar
* characteristics, the specification build-up, event studies with size effects,
* control arrangements, the 2024 revenue states of the 2021 cohort and the
* kinds of business with and without size effects. Writes
* russia_analysis/tables: stronger_comparisons, within_counts, balance,
* h1_buildup, size_event, cohort_states, types_size
* (.csv), and processed/selection_bootstrap_input.csv for
* scripts/05a_selection_trimming.R
do "$ROOT/master_script/helpers/_programs.do"
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
capture log close stronger
log using "$ROOT/russia_analysis/logs/03f_stronger_comparisons.log", replace ///
    text name(stronger)
local BASE firm_id nace2_id#year pc_id#year

* ---------------------------------------------------------------- data
use "`P'/core_panel.dta", clear
keep if population == "corporate" & comparison_ok == 1
merge m:1 bvd using "`P'/business_types.dta", keepusing(btype nace4) ///
    keep(master match) nogenerate
preserve
use "`P'/companies.dta", clear
keep if population == "corporate"
keep bvd parent_guo21 s_P_numeric
tempfile ros
save `ros'
restore
merge m:1 bvd using `ros', keep(master match) nogenerate
merge m:1 bvd using "`P'/firm_measures.dta", keepusing(rev21 cohort21 sdec ///
    sdec21) keep(master match) nogenerate
setids
gen ownpost = owned*post
gen guo = cond(parent_guo21 == "", "none", parent_guo21)
egen long guo_id = group(guo)
egen long nace4_id = group(nace4) if nace4 != ""
gen sdec_id = sdec + 1
gen sdec21_id = sdec21 + 1
tempfile core
save `core'

* ------------------------------ revenue differential under stronger comparisons
capture program drop strong
program define strong
    * strong spec [if], label() absorb() [cluster() wvar()]  -> posts one row to
    * the postfile in global $SH
    syntax anything(name=spec) [if], label(string) absorb(string) ///
        [cluster(name) wvar(name) keepvar(name)]
    if "`cluster'" == "" local cluster parent_id
    local w
    if "`wvar'" != "" local w [aw = `wvar']
    quietly reghdfe log_rub ownpost `if' `w', absorb(`absorb') vce(cluster ///
        `cluster') dofadjustments(clusters) tolerance(1e-12)
    if "`keepvar'" != "" {
        capture drop `keepvar'
        gen byte `keepvar' = e(sample)
    }
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    tstat ownpost
    post $SH ("`spec'") ("`label'") ("") (r(b)) (r(se)) (r(lo)) (r(hi)) ///
        (100*(exp(r(b)) - 1)) (100*(exp(r(lo)) - 1)) (100*(exp(r(hi)) - 1)) ///
        (`firms') (`lf') (r(clusters)) (r(N))
    display %-32s "`spec'" %8.1f 100*(exp(r(b)) - 1) "  [" %6.1f ///
        100*(exp(r(lo)) - 1) ", " %6.1f 100*(exp(r(hi)) - 1) "]  firms " ///
        `firms' "  co " `lf' "  clusters " r(clusters)
end

use `core', clear
quietly count if year == 2021
local n_all = r(N)
quietly count if year == 2021 & cohort21 == 1
display ///
    "comparison companies `n_all' | cohort with revenue above zero in 2021 " ///
    r(N)

tempname sh
tempfile strong
global SH `sh'
postfile `sh' str24 spec str100 label str4 note double(b se lo hi pct pct_lo ///
    pct_hi firms local_firms clusters N) using `strong'
strong all_main, label("Main specification, all comparison companies") ///
    absorb(`BASE')
keep if cohort21 == 1
local txt "Main specification, cohort with revenue above zero in 2021"
strong cohort, label("`txt'") absorb(`BASE')
strong cohort_size, label("Plus prewar revenue decile x year effects") ///
    absorb(`BASE' sdec_id#year)
quietly reghdfe log_rub ownpost, absorb(firm_id nace2_id#pc_id#year) ///
    vce(cluster parent_id) dofadjustments(clusters)
gen byte s3 = e(sample)
bysort bvd: egen kept3 = max(s3)
local txt "Main specification, same firms as the next row"
strong cohort_triple_sample if kept3 == 1, label("`txt'") absorb(`BASE')
strong triple, label("Industry x parent country x year effects") ///
    absorb(firm_id nace2_id#pc_id#year)
local txt "Same, plus prewar revenue decile x year effects"
strong triple_size, label("`txt'") absorb(firm_id nace2_id#pc_id#year ///
    sdec_id#year)
quietly reghdfe log_rub ownpost if !missing(nace4_id), absorb(firm_id ///
    nace4_id#year pc_id#year) vce(cluster parent_id) dofadjustments(clusters)
gen byte s4 = e(sample)
bysort bvd: egen kept4 = max(s4)
local txt "Main specification, same firms as the next row"
strong nace4_sample if !missing(nace4_id) & kept4 == 1, label("`txt'") ///
    absorb(`BASE')
local txt "Four-digit industry x year and parent country x year effects"
strong nace4 if !missing(nace4_id), label("`txt'") absorb(firm_id ///
    nace4_id#year pc_id#year)

* parents and ultimate-owner groups that own both kinds of company
bysort parent: egen pmin = min(owned)
bysort parent: egen pmax = max(owned)
gen byte both_p = pmin == 0 & pmax == 1
bysort guo: egen gmin = min(owned)
bysort guo: egen gmax = max(owned)
gen byte both_g = gmin == 0 & gmax == 1 & guo != "none"
preserve
keep if year == 2021
tempname wc
tempfile within
postfile `wc' str6 sample double(groups companies co_owned) using `within'
foreach k in p g {
    local v = cond("`k'" == "p", "parent", "guo")
    ndistinct `v' if both_`k' == 1
    local groups = r(n)
    quietly count if both_`k' == 1
    local companies = r(N)
    quietly count if both_`k' == 1 & owned == 1
    post `wc' (cond("`k'" == "p", "parent", "guo")) (`groups') (`companies') ///
        (r(N))
    display "`v' groups owning both kinds `groups'" ///
        " companies `companies' co-owned " r(N)
}
postclose `wc'
use `within', clear
xcsv using "`T'/within_counts.csv"
restore
local txt "Main specification, companies whose direct parent owns both "
local txt "`txt'kinds"
strong parent_sample if both_p == 1, label("`txt'") absorb(`BASE')
strong within_parent if both_p == 1, ///
    label("Same companies, foreign parent x year effects") absorb(firm_id ///
    parent_id#year)
strong within_parent_ind if both_p == 1, ///
    label("Same, plus industry x year effects") absorb(firm_id ///
    parent_id#year nace2_id#year)
local txt "Foreign parent x year and prewar revenue decile x year effects"
strong within_parent_size if both_p == 1, label("`txt'") absorb(firm_id ///
    parent_id#year sdec_id#year)
local txt "Main specification, companies whose ultimate owner group owns "
local txt "`txt'both kinds"
strong guo_sample if both_g == 1, label("`txt'") absorb(`BASE')
strong within_guo if both_g == 1, ///
    label("Same companies, ultimate owner x year effects") absorb(firm_id ///
    guo_id#year)

* ---------------------------------------- reweighting on prewar characteristics
use "`P'/firm_measures.dta", clear
keep if cohort21 == 1
merge 1:1 bvd using "`P'/business_types.dta", keepusing(btype) keep(master ///
    match) nogenerate
preserve
use `core', clear
keep if year == 2021
keep bvd owned
tempfile own
save `own'
restore
merge 1:1 bvd using `own', keep(master match) nogenerate
gen producing = kind21 == "producing"
gen trade = kind21 == "trade"
gen brand_sales = btype == "brand_sales"
gen other_trade = btype == "other_trade"
replace btype = "unknown" if btype == ""
encode kind21, gen(k_kind21)
encode btype, gen(k_btype)
encode ind_g, gen(k_ind)
encode ctry_g, gen(k_ctry)
rename (conduit13 unfriendly13) (conduit unfriendly)
tempfile fc
save `fc'

capture program drop smd
program define smd, rclass
    * standardized mean difference, co-owned minus wholly foreign-owned;
    * weighted means, unweighted pooled sd
    syntax varname [if] [, w(varname)]
    marksample touse
    local ww
    if "`w'" != "" local ww [aw = `w']
    quietly summarize `varlist' if `touse' & owned == 1 `ww'
    local ma = r(mean)
    quietly summarize `varlist' if `touse' & owned == 0 `ww'
    local mb = r(mean)
    quietly summarize `varlist' if `touse' & owned == 1
    local va = r(Var)
    quietly summarize `varlist' if `touse' & owned == 0
    local vb = r(Var)
    local sd = sqrt((`va' + `vb')/2)
    return scalar ma = `ma'
    return scalar mb = `mb'
    return scalar smd = cond(`sd' > 0, (`ma' - `mb')/`sd', 0)
end

local cont presizef s_miss pregrowthf g_miss logage a_miss corporate_parent ///
    conduit unfriendly
local balvars presizef pregrowthf logage corporate_parent conduit unfriendly ///
    producing trade brand_sales
foreach kind in kind21 {
    local tag balanced
    local fname balance
    use `fc', clear
    capture noisily logit owned `cont' i.k_`kind' i.k_ind i.k_ctry, asis ///
        iterate(200) tolerance(1e-10) ltolerance(1e-12) nrtolerance(1e-12)
    predict double ps, pr
    quietly summarize ps if owned == 1
    local min1 = r(min)
    local max1 = r(max)
    quietly summarize ps if owned == 0
    local lo_s = max(`min1', r(min))
    local hi_s = min(`max1', r(max))
    gen byte sup = inrange(ps, `lo_s', `hi_s')
    gen double ipw = cond(owned == 1, 1, ps/(1 - ps)) if sup
    quietly count if sup
    local kept = r(N)
    quietly count if sup & owned == 1
    display "`tag' support " %6.4f `lo_s' " " %6.4f `hi_s' ///
        " kept `kept' of " _N " | co-owned kept " r(N)
    tempname bh
    tempfile bal
    postfile `bh' str16 variable str80 label double(mean_co mean_wf ///
        smd_before mean_wf_weighted smd_after) using `bal'
    foreach v of local balvars {
        local i : list posof "`v'" in balvars
        local lab : word `i' of "Mean log revenue 2018-2020" ///
            "Revenue growth 2018-2020 (log, capped)" ///
            "Log age in 2021" "Non-financial foreign parent" ///
            "Parent in Cyprus, BVI, Seychelles or Belize" ///
            "Parent in an unfriendly-list state" ///
            "Production (2021 industry)" ///
            "Wholesale and retail (2021 industry)" ///
            "Parent-named wholesale and retail (not used in the weights)"
        smd `v'
        local m1 = r(ma)
        local m0 = r(mb)
        local s0 = r(smd)
        smd `v' if sup, w(ipw)
        post `bh' ("`v'") ("`lab'") (`m1') (`m0') (`s0') (r(mb)) (r(smd))
    }
    foreach pre in industry country {
        local col = cond("`pre'" == "industry", "k_ind", "k_ctry")
        local worst0 0
        local worst1 0
        quietly levelsof `col', local(levels)
        foreach g of local levels {
            capture drop _d
            gen byte _d = `col' == `g'
            smd _d
            local worst0 = max(`worst0', abs(r(smd)))
            smd _d if sup, w(ipw)
            local worst1 = max(`worst1', abs(r(smd)))
        }
        post `bh' ("max_`pre'") ("Largest |SMD| across `pre' groups") (.) ///
            (.) (`worst0') (.) (`worst1')
    }
    postclose `bh'
    quietly summarize ipw if sup & owned == 0
    local ess = r(sum)^2
    tempvar w2
    gen double `w2' = ipw^2
    quietly summarize `w2' if sup & owned == 0
    local ess = `ess'/r(sum)
    quietly count if sup & owned == 1
    local nco = r(N)
    quietly count if sup & owned == 0
    local nwf = r(N)
    keep if sup
    keep bvd ipw
    tempfile weights
    save `weights'
    use `bal', clear
    gen ess_wf = `ess'
    gen n_co = `nco'
    gen n_wf = `nwf'
    xcsv using "`T'/`fname'.csv"
    list variable smd_before smd_after, noobs
    use `core', clear
    keep if cohort21 == 1
    merge m:1 bvd using `weights', keep(match) nogenerate
    local txt "Main specification, companies on common support"
    strong `tag'_sample, label("`txt'") absorb(`BASE')
    local txt "Same companies, reweighted to balance prewar "
    local txt "`txt'characteristics"
    strong `tag', label("`txt'") absorb(`BASE') wvar(ipw)
}
postclose `sh'
use `strong', clear
xcsv using "`T'/stronger_comparisons.csv"

* ------------------------------------------------------- specification build-up
use `core', clear
keep if cohort21 == 1 & !missing(log_rub)
foreach y in 2022 2023 2024 {
    gen o`y' = owned*(year == `y')
}
tempname h
tempfile res
postfile `h' str4 model str10 term double(b se p N firms local_firms ///
    clusters r2 r2_within adj_r2) using `res'
local m1 "ownpost|firm_id year"
local m2 "ownpost|firm_id nace2_id#year"
local m3 "ownpost|`BASE'"
local m4 "ownpost|`BASE' sdec_id#year"
local m5 "o2022 o2023 o2024|`BASE' sdec_id#year"
foreach m in m1 m2 m3 m4 m5 {
    gettoken rhs fe : `m', parse("|")
    local fe = substr("`fe'", 2, .)
    quietly reghdfe log_rub `rhs', absorb(`fe') vce(cluster parent_id) ///
        dofadjustments(clusters)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    local r2 = e(r2)
    local r2w = e(r2_within)
    local r2a = e(r2_a)
    foreach t of local rhs {
        tstat `t'
        post `h' ("`m'") ("`t'") (r(b)) (r(se)) (r(p)) (r(N)) (`firms') ///
            (`lf') (r(clusters)) (`r2') (`r2w') (`r2a')
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/h1_buildup.csv"
list, noobs

* ---------------------------------- event study with size effects (2021 cohort)
use "`P'/checks_panel.dta", clear
keep if comparison_ok == 1
merge m:1 bvd using "`P'/firm_measures.dta", keepusing(cohort21 sdec sdec21) ///
    keep(master match) nogenerate
keep if cohort21 == 1
setids
gen sdec_id = sdec + 1
gen sdec21_id = sdec21 + 1
foreach y in 2018 2019 2020 2022 2023 2024 {
    gen o`y' = owned*(year == `y')
}
local pv
foreach y in 2018 2019 2020 2022 2023 2024 {
    local pv `pv' b`y' lo`y' hi`y'
}
tempname h
tempfile res
postfile `h' str8 spec double(prewar_F prewar_p firms local_firms post_avg ///
    post_avg_lo post_avg_hi trend_removed trend_removed_lo trend_removed_hi ///
    `pv') using `res'
foreach spec in base size size21 {
    local fe `BASE'
    if "`spec'" == "size" local fe `BASE' sdec_id#year
    if "`spec'" == "size21" local fe `BASE' sdec21_id#year
    quietly reghdfe log_rub o2018 o2019 o2020 o2022 o2023 o2024, ///
        absorb(`fe') vce(cluster parent_id) dofadjustments(clusters) ///
        tolerance(1e-12)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    local vals
    foreach k in 0 1 {
        local _post (o2022 + o2023 + o2024)/3
        local _pre (6*o2018 + 4*o2019 + 2*o2020)/14
        lcstat "`_post' + `k'*`_pre'"
        foreach x in b lo hi {
            local v = r(`x')
            local vals `vals' (`v')
        }
    }
    foreach y in 2018 2019 2020 2022 2023 2024 {
        tstat o`y'
        foreach x in b lo hi {
            local v = r(`x')
            local vals `vals' (`v')
        }
    }
    quietly test o2018 o2019 o2020
    post `h' ("`spec'") (r(F)) (r(p)) (`firms') (`lf') `vals'
}
postclose `h'
use `res', clear
xcsv using "`T'/size_event.csv"
list spec prewar_p post_avg trend_removed trend_removed_lo trend_removed_hi ///
    firms, noobs

* ----------------------------------- 2024 revenue relative to 2021, 2021 cohort
use "`P'/checks_panel.dta", clear
keep if comparison_ok == 1
keep bvd year revenue_rubm
reshape wide revenue_rubm, i(bvd) j(year)
tempfile wide
save `wide'
use `core', clear
keep if year == 2021 & cohort21 == 1
merge 1:1 bvd using `wide', keep(master match) nogenerate
tempname h
tempfile res
postfile `h' double(year) str12 state double(share_co share_wf b lo hi n_co ///
    n_wf) using `res'
foreach y in 2022 2023 2024 {
    gen ratio = revenue_rubm`y'/rev21
    gen state = "missing"
    replace state = "zero" if !missing(revenue_rubm`y') & revenue_rubm`y' <= 0
    replace state = "lt10" if revenue_rubm`y' > 0 & ///
        !missing(revenue_rubm`y') & ratio < .1
    replace state = "p10_50" if revenue_rubm`y' > 0 & ///
        !missing(revenue_rubm`y') & ratio >= .1 & ratio < .5
    replace state = "p50_100" if revenue_rubm`y' > 0 & ///
        !missing(revenue_rubm`y') & ratio >= .5 & ratio < 1
    replace state = "ge100" if revenue_rubm`y' > 0 & ///
        !missing(revenue_rubm`y') & ratio >= 1
    foreach s in missing zero lt10 p10_50 p50_100 ge100 {
        gen byte yv = state == "`s'"
        lpm yv
        post `h' (`y') ("`s'") (r(share_co)) (r(share_wf)) (r(b)) (r(lo)) ///
            (r(hi)) (r(n_co)) (r(n_wf))
        drop yv
    }
    foreach lab in acc_below10 acc_below50 {
        gen byte yv = inlist(state, "zero", "lt10")
        if "`lab'" == "acc_below50" replace yv = inlist(state, "zero", ///
            "lt10", "p10_50")
        lpm yv if state != "missing"
        post `h' (`y') ("`lab'") (r(share_co)) (r(share_wf)) (r(b)) (r(lo)) ///
            (r(hi)) (r(n_co)) (r(n_wf))
        drop yv
    }
    drop ratio state
}
postclose `h'
* firm-level data for the parent-cluster bootstrap of the trimming bounds
* (05a_selection_trimming.R)
gen pos24 = revenue_rubm2024 > 0 & !missing(revenue_rubm2024)
gen dlog = ln(revenue_rubm2024) - ln(rev21) if pos24
keep bvd parent owned nace2 parent_country pos24 dlog
export delimited using "`P'/selection_bootstrap_input.csv", replace
use `res', clear
xcsv using "`T'/cohort_states.csv"
list, noobs

* ------------------------- kinds of business with and without size effects
tempname h
tempfile res
postfile `h' str4 rule str12 btype str6 spec double(b se lo hi pct pct_lo ///
    pct_hi firms local_firms clusters N) using `res'
global SH `h'
capture program drop strongv2
program define strongv2
    syntax [if], rule(string) btype(string) spec(string) absorb(string)
    quietly reghdfe log_rub ownpost `if', absorb(`absorb') vce(cluster ///
        parent_id) dofadjustments(clusters)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    tstat ownpost
    post $SH ("`rule'") ("`btype'") ("`spec'") (r(b)) (r(se)) (r(lo)) ///
        (r(hi)) (100*(exp(r(b)) - 1)) (100*(exp(r(lo)) - 1)) ///
        (100*(exp(r(hi)) - 1)) ///
        (`firms') (`lf') (r(clusters)) (r(N))
end
use `core', clear
foreach rule in v1 {
    local col btype
    foreach b in producing brand_sales other_trade services {
        strongv2 if `col' == "`b'", rule(`rule') btype(`b') spec(base) ///
            absorb(`BASE')
        strongv2 if `col' == "`b'" & cohort21 == 1, rule(`rule') btype(`b') ///
            spec(size) absorb(`BASE' sdec_id#year)
    }
    strongv2 if `col' == "brand_sales" & !missing(nace4_id), rule(`rule') ///
        btype(brand_sales) spec(nace4) absorb(firm_id nace4_id#year pc_id#year)
}
postclose `h'
use `res', clear
xcsv using "`T'/types_size.csv"
list rule btype spec pct pct_lo pct_hi firms local_firms, noobs
log close stronger
display "07_stronger_comparisons done"
