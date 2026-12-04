* Estimates for companies with complete ownership records, exits, kinds of
* business and cases (Russia). Writes russia_analysis/tables: sample_resolved,
* completeness_balance, results_resolved, routes_resolved, types_resolved,
* types_counts, revenue_index_paths_resolved, case_revenue, prewar_resolved,
* checks_resolved, routes_checks, stayers_recent_record (.csv)
do "$ROOT/master_script/helpers/_programs.do"
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
capture log close resolved
log using "$ROOT/russia_analysis/logs/03c_resolved_and_types.log", replace ///
    text name(resolved)

* ---------------------------------------------------------------- data
use "`P'/core_panel.dta", clear
keep if population == "corporate" & comparison_ok == 1
merge m:1 bvd using "`P'/business_types.dta", keepusing(btype russian_uo ///
    unfriendly) keep(master match) nogenerate
setids
gen byte resolved = cohort != -1
gen ownpost = owned*post
foreach y in 2022 2023 2024 {
    gen own`y' = owned*(year == `y')
}
tempfile core firmfile routes checks
save `core'
keep if year == 2021
keep bvd resolved cohort btype owned
save `firmfile'

use "`P'/routes.dta", clear
merge m:1 bvd using `firmfile', keepusing(resolved cohort btype) keep(master ///
    match) nogenerate
setids
save `routes'

use "`P'/checks_panel.dta", clear
keep if comparison_ok == 1
merge m:1 bvd using `firmfile', keepusing(resolved) keep(match) nogenerate
setids
save `checks'

use `firmfile', clear
tab owned

* ---------------------------------------------------------------- sample counts
use `firmfile', clear
gen one = 1
gen unresolved = 1 - resolved
gen stayers = cohort == 0
foreach y in 2022 2023 2024 {
    gen exit`y' = cohort == `y'
}
collapse (sum) companies = one resolved unresolved stayers exit2022 exit2023 ///
    exit2024, by(owned)
gen exit_share_resolved = 100*(exit2022 + exit2023 + exit2024)/resolved
xcsv using "`T'/sample_resolved.csv"
list, noobs

* --------------------------------------------------------- completeness balance
use `core', clear
tempname h
tempfile res
postfile `h' str24 test double(b se p lo hi N local_firms clusters share_co ///
    share_wf n_co n_wf) using `res'
lpm resolved if year == 2021
post `h' ("resolved_history") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) ///
    (r(local_firms)) (r(clusters)) (r(share_co)) (r(share_wf)) (r(n_co)) ///
    (r(n_wf))
gen respost = resolved*post
gen own_res_post = owned*resolved*post
quietly reghdfe log_rub ownpost respost own_res_post, absorb(firm_id ///
    nace2_id#year pc_id#year) vce(cluster parent_id) dofadjustments(clusters)
foreach t in ownpost respost own_res_post {
    tstat `t'
    post `h' ("revenue_`t'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) ///
        (.) (.) (.) (.) (.) (.)
}
local N = e(N)
lcstat "ownpost"
post `h' ("revenue_gap_incomplete") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
    (`N') (.) (.) (.) (.) (.) (.)
lcstat "ownpost + own_res_post"
post `h' ("revenue_gap_complete") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
    (`N') (.) (.) (.) (.) (.) (.)
postclose `h'
use `res', clear
xcsv using "`T'/completeness_balance.csv"
list test b lo hi p N, noobs

* ------------------------------------- revenue and zero-sales results by sample
use `core', clear
tempname h
tempfile res
postfile `h' str10 scope str12 outcome str10 model str10 term double(b se p ///
    lo hi N firms local_firms clusters share_co share_wf n_co n_wf) using `res'
foreach scope in resolved stay all {
    local cond 1
    if "`scope'" == "resolved" local cond resolved == 1
    if "`scope'" == "stay" local cond cohort == 0
    foreach outcome in log_rub ihs_rub {
        foreach model in pooled annual {
            local terms ownpost
            if "`model'" == "annual" local terms own2022 own2023 own2024
            quietly reghdfe `outcome' `terms' if `cond', absorb(firm_id ///
                nace2_id#year pc_id#year) vce(cluster parent_id) ///
                dofadjustments(clusters)
            scount
            local firms = r(firms)
            local lf = r(local_firms)
            foreach t of local terms {
                tstat `t'
                post `h' ("`scope'") ("`outcome'") ("`model'") ("`t'") ///
                    (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) (`firms') ///
                    (`lf') (r(clusters)) ///
                    (.) (.) (.) (.)
            }
        }
    }
    lpm zero_rev if `cond' & year == 2024
    post `h' ("`scope'") ("zero_sales") ("adjusted") ("owned") (r(b)) ///
        (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) (.) (r(local_firms)) ///
        (r(clusters)) ///
        (r(share_co)) (r(share_wf)) (r(n_co)) (r(n_wf))
}
postclose `h'
use `res', clear
xcsv using "`T'/results_resolved.csv"
list scope outcome term b lo hi N firms local_firms if model != "annual", noobs

* ------------------------------------------------ exit routes, complete records
use `routes', clear
tempname h
tempfile res
postfile `h' str12 sample double(year) str32 outcome double(b se p lo hi N ///
    local_firms clusters share_co share_wf n_co n_wf) using `res'
foreach y in 2022 2023 2024 {
    foreach o in exit exit_increase exit_other {
        lpm `o' if resolved == 1 & year == `y' & !missing(exit)
        post `h' ("resolved") (`y') ("`o'") (r(b)) (r(se)) (r(p)) (r(lo)) ///
            (r(hi)) (r(N)) (r(local_firms)) (r(clusters)) ///
            (r(share_co)) (r(share_wf)) (r(n_co)) (r(n_wf))
    }
}
foreach y in 2022 2023 2024 {
    foreach s in resolved classified {
        local c = cond("`s'" == "resolved", "resolved == 1", "1")
        quietly count if `c' & year == `y' & exit == 1 & owned == 1
        local n = r(N)
        quietly summarize exit_increase if `c' & year == `y' & exit == 1 & ///
            owned == 1
        post `h' ("`s'") (`y') ("partner_share_of_coowned_exits") (r(mean)) ///
            (.) (.) (.) (.) (`n') (.) (.) (.) (.) (.) (.)
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/routes_resolved.csv"
list sample year outcome share_co share_wf b lo hi N, noobs

* ------------------------------------------------------------ kinds of business
tempname h
tempfile res
postfile `h' str24 btype double(n_co n_wf rev_b rev_lo rev_hi rev_N ///
    rev_firms rev_local_firms ///
    exit_share_co exit_share_wf exit_b exit_lo exit_hi ///
    exit_increase_share_co exit_increase_share_wf exit_increase_b ///
    exit_increase_lo exit_increase_hi ///
    exit_other_share_co exit_other_share_wf exit_other_b exit_other_lo ///
    exit_other_hi zero_share_co zero_share_wf zero_b zero_lo zero_hi) using ///
    `res'
foreach b in brand_sales other_trade producing services {
    use `core', clear
    keep if resolved == 1 & btype == "`b'"
    quietly count if year == 2021 & owned == 1
    local n_co = r(N)
    quietly count if year == 2021 & owned == 0
    local n_wf = r(N)
    quietly reghdfe log_rub ownpost, absorb(firm_id nace2_id#year ///
        pc_id#year) vce(cluster parent_id) dofadjustments(clusters)
    scount
    local rf = r(firms)
    local rl = r(local_firms)
    tstat ownpost
    local rb = r(b)
    local rlo = r(lo)
    local rhi = r(hi)
    local rN = r(N)
    lpm zero_rev if year == 2024
    foreach k in share_co share_wf b lo hi {
        local z_`k' = r(`k')
    }
    use `routes', clear
    keep if year == 2024 & !missing(exit) & resolved == 1 & btype == "`b'"
    foreach o in exit exit_increase exit_other {
        lpm `o'
        foreach k in share_co share_wf b lo hi {
            local `o'_`k' = r(`k')
        }
    }
    post `h' ("`b'") (`n_co') (`n_wf') (`rb') (`rlo') (`rhi') (`rN') (`rf') ///
        (`rl') ///
        (`exit_share_co') (`exit_share_wf') (`exit_b') (`exit_lo') ///
        (`exit_hi') ///
        (`exit_increase_share_co') (`exit_increase_share_wf') ///
        (`exit_increase_b') (`exit_increase_lo') (`exit_increase_hi') ///
        (`exit_other_share_co') (`exit_other_share_wf') (`exit_other_b') ///
        (`exit_other_lo') (`exit_other_hi') ///
        (`z_share_co') (`z_share_wf') (`z_b') (`z_lo') (`z_hi')
}
foreach b in brand_sales other_trade producing services {
    use `core', clear
    keep if cohort == 0 & btype == "`b'"
    quietly reghdfe log_rub ownpost, absorb(firm_id nace2_id#year ///
        pc_id#year) vce(cluster parent_id) dofadjustments(clusters)
    scount
    local rf = r(firms)
    local rl = r(local_firms)
    tstat ownpost
    post `h' ("`b'_stayers") (.) (.) (r(b)) (r(lo)) (r(hi)) (r(N)) (`rf') ///
        (`rl') (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) (.) ///
        (.) (.) (.) (.) (.)
}
postclose `h'
use `res', clear
xcsv using "`T'/types_resolved.csv"
list btype n_co n_wf rev_b rev_lo rev_hi, noobs

use `firmfile', clear
replace btype = "unknown" if btype == ""
gen one = 1
gen stayers = cohort == 0
collapse (sum) companies = one resolved stayers, by(btype owned)
xcsv using "`T'/types_counts.csv"

* ---------------------------------------- revenue index paths, complete records
use `checks', clear
keep bvd year revenue_rubm owned cohort resolved
reshape wide revenue_rubm, i(bvd) j(year)
merge 1:1 bvd using `firmfile', keepusing(btype) keep(master match) nogenerate
egen nmiss = rowmiss(revenue_rubm2018-revenue_rubm2024)
keep if nmiss == 0 & revenue_rubm2021 > 0
forvalues y = 2018/2024 {
    gen idx`y' = revenue_rubm`y'/revenue_rubm2021*100
    gen lg`y' = ln(revenue_rubm`y') - ln(revenue_rubm2021) if ///
        revenue_rubm`y' > 0
}
tempname h
tempfile res
postfile `h' str12 sample double(owned year firms median p25 p75 mean_log) ///
    using `res'
foreach s in resolved stayers all producing brand_sales {
    local c 1
    if "`s'" == "resolved" local c resolved == 1
    if "`s'" == "stayers" local c cohort == 0
    if inlist("`s'", "producing", "brand_sales") local c resolved == 1 & ///
        btype == "`s'"
    foreach o in 0 1 {
        quietly count if `c' & owned == `o'
        if r(N) == 0 continue
        local n = r(N)
        forvalues y = 2018/2024 {
            quant idx`y' if `c' & owned == `o', p(.5)
            local m = r(q)
            quant idx`y' if `c' & owned == `o', p(.25)
            local a = r(q)
            quant idx`y' if `c' & owned == `o', p(.75)
            local z = r(q)
            quietly summarize lg`y' if `c' & owned == `o'
            post `h' ("`s'") (`o') (`y') (`n') (`m') (`a') (`z') (r(mean))
        }
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/revenue_index_paths_resolved.csv"

* --------------------------------------------------------------- case companies
use "`P'/checks_panel.dta", clear
gen company = ""
local i 0
foreach pair in "RU76201586|TGK-1" "RU36900802|Iveco-AMT" ///
    "RU68618444|Tambov Turkey" "RU70635544|Ikon Tyres (Nokian Tyres)" ///
    "RU11560713|Toyota Motor" "RU00285008|Knauf Gips Kuban" ///
    "RU00285043|Knauf Gips Baikal" "RU01250242|Knauf Gips Novomoskovsk" ///
    "RU56798576|Knauf Gips Kungur" "RU27053378|Knauf Gips Baskunchak" ///
    "RU73090654|Knauf Insulation" "RU50934765|Knauf Penoplast" {
    gettoken id name : pair, parse("|")
    local name = substr("`name'", 2, .)
    replace company = "`name'" if bvd == "`id'"
    local ids `ids' `id'
}
keep if company != ""
keep bvd company year revenue_rubm
reshape wide revenue_rubm, i(bvd company) j(year)
rename revenue_rubm* y*
egen nmiss = rowmiss(y2018-y2024)
assert nmiss == 0
drop nmiss
xcsv using "`T'/case_revenue.csv", yearnames
use `firmfile', clear
foreach id of local ids {
    quietly count if bvd == "`id'" & resolved == 1
    assert r(N) == 1
}
display "EUR at 2021 average 87.09"

* --------------------------------------------------- full event study by sample
use `checks', clear
merge m:1 bvd using `firmfile', keepusing(btype) keep(master match) nogenerate
foreach y in 2018 2019 2020 2022 2023 2024 {
    gen o`y' = owned*(year == `y')
}
tempname h
tempfile res
local pv
foreach y in 2018 2019 2020 2022 2023 2024 {
    local pv `pv' b`y' lo`y' hi`y'
}
local tv
foreach tag in post_avg half_trend_removed post_avg_trend_removed {
    local tv `tv' `tag' `tag'_se `tag'_lo `tag'_hi
}
postfile `h' str12 sample double(prewar_F prewar_df2 prewar_p slope N firms ///
    clusters `tv' `pv') using `res'
foreach s in all resolved stayers producing brand_sales {
    local c 1
    if "`s'" == "resolved" local c resolved == 1
    if "`s'" == "stayers" local c cohort == 0
    if inlist("`s'", "producing", "brand_sales") local c resolved == 1 & ///
        btype == "`s'"
    quietly reghdfe log_rub o2018 o2019 o2020 o2022 o2023 o2024 if `c', ///
        absorb(firm_id nace2_id#year pc_id#year) vce(cluster parent_id) ///
        dofadjustments(clusters)
    scount
    local firms = r(firms)
    local N = e(N)
    local G = e(N_clust)
    local slope = -(3*_b[o2018] + 2*_b[o2019] + _b[o2020])/14
    local vals
    foreach k in 0 .5 1 {
        local _post (o2022 + o2023 + o2024)/3
        local _pre (6*o2018 + 4*o2019 + 2*o2020)/14
        lcstat "`_post' + `k'*`_pre'"
        foreach x in b se lo hi {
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
    post `h' ("`s'") (r(F)) (r(df_r)) (r(p)) (`slope') (`N') (`firms') (`G') ///
        `vals'
}
postclose `h'
use `res', clear
xcsv using "`T'/prewar_resolved.csv"
list sample prewar_F prewar_p slope post_avg post_avg_trend_removed ///
    post_avg_trend_removed_lo post_avg_trend_removed_hi firms, noobs

* ------------------------------ robustness checks, complete records and stayers
use "`P'/core_panel.dta", clear
keep if population == "all" & comparison_ok == 1
setids
gen ownpost = owned*post
tempfile allinv
save `allinv'
use `checks', clear
keep if year >= 2021
gen ownpost = owned*(year >= 2022)
tempfile ck21
save `ck21'
use `core', clear
merge m:1 bvd using "`P'/baseline_flags.dta", keepusing(strict_direct) ///
    keep(master match) nogenerate
save `core', replace

tempname h
tempfile res
postfile `h' str10 sample str24 specification str10 outcome double(b se p lo ///
    hi N) str10 term double(firms local_firms clusters) using `res'
foreach s in resolved stay {
    local keep = cond("`s'" == "resolved", "cohort != -1", "cohort == 0")
    foreach spec in baseline no_conduit_narrow no_conduit_broad ///
        unchanged_focal observed_direct_ge10 exclude_depositary ///
        all_investors no_russian_uo unfriendly_only {
        if inlist("`spec'", "no_conduit_narrow", "no_conduit_broad", ///
            "unchanged_focal") use `ck21', clear
        else if "`spec'" == "all_investors" use `allinv', clear
        else use `core', clear
        local c `keep'
        if "`spec'" == "no_conduit_narrow" local c `c' & conduit_narrow == 0
        if "`spec'" == "no_conduit_broad" local c `c' & conduit_broad == 0
        if "`spec'" == "unchanged_focal" local c `c' & changed_focal == 0
        if "`spec'" == "observed_direct_ge10" local c `c' & strict_direct == 1
        if "`spec'" == "exclude_depositary" local c `c' & bvd != "RU00136352"
        if "`spec'" == "no_russian_uo" local c `c' & russian_uo == 0
        if "`spec'" == "unfriendly_only" local c `c' & unfriendly == 1
        foreach outcome in log_rub ihs_rub {
            quietly reghdfe `outcome' ownpost if `c', absorb(firm_id ///
                nace2_id#year pc_id#year) vce(cluster parent_id) ///
                dofadjustments(clusters)
            scount
            local firms = r(firms)
            local lf = r(local_firms)
            tstat ownpost
            post `h' ("`s'") ("`spec'") ("`outcome'") (r(b)) (r(se)) (r(p)) ///
                (r(lo)) (r(hi)) (r(N)) ("ownpost") (`firms') (`lf') ///
                (r(clusters))
        }
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/checks_resolved.csv"
list sample specification b lo hi firms local_firms if outcome == "log_rub", ///
    noobs

* --------------------------------------------- exit routes, alternative samples
use `routes', clear
keep if year == 2024 & resolved == 1
merge m:1 bvd using "`P'/business_types.dta", keepusing(russian_uo ///
    unfriendly) keep(master match) nogenerate
tempname h
tempfile res
postfile `h' str26 sample str14 outcome double(b se p lo hi N local_firms ///
    clusters share_co share_wf n_co n_wf) using `res'
foreach s in resolved excluding_first_exit_2022 no_russian_uo unfriendly_only {
    local c 1
    if "`s'" == "excluding_first_exit_2022" local c cohort != 2022
    if "`s'" == "no_russian_uo" local c russian_uo == 0
    if "`s'" == "unfriendly_only" local c unfriendly == 1
    foreach o in exit exit_increase exit_other {
        lpm `o' if `c'
        post `h' ("`s'") ("`o'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
            (r(N)) (r(local_firms)) (r(clusters)) (r(share_co)) ///
            (r(share_wf)) (r(n_co)) (r(n_wf))
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/routes_checks.csv"
list sample outcome share_co share_wf b lo hi n_co n_wf, noobs

* ------------------------- stayers whose foreign parent has a 2024-dated record
use `firmfile', clear
keep if cohort == 0
merge 1:1 bvd using "`P'/parent_record_2024.dta", keep(master match) nogenerate
keep if year_2024_record == 2024
keep bvd
tempfile fresh
save `fresh'
use `core', clear
merge m:1 bvd using `fresh', keep(match) nogenerate
tempname h
tempfile res
postfile `h' str20 sample str10 outcome double(b se p lo hi N) str10 term ///
    double(firms local_firms clusters) using `res'
foreach outcome in log_rub ihs_rub {
    quietly reghdfe `outcome' ownpost, absorb(firm_id nace2_id#year ///
        pc_id#year) vce(cluster parent_id) dofadjustments(clusters)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    tstat ownpost
    post `h' ("stayers_2024_dated") ("`outcome'") (r(b)) (r(se)) (r(p)) ///
        (r(lo)) (r(hi)) (r(N)) ("ownpost") (`firms') (`lf') (r(clusters))
}
postclose `h'
use `res', clear
xcsv using "`T'/stayers_recent_record.csv"
list outcome b lo hi firms local_firms, noobs
log close resolved
display "04_resolved_and_types done"
