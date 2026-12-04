* Core revenue models, exit routes, prewar tests, robustness checks and
* definition checks for Russia. Writes russia_analysis/tables:
* results_corporate.csv, results_all.csv, routes.csv, checks.csv,
* prewar_tests.csv, definition_sensitivity.csv
do "$ROOT/master_script/helpers/_programs.do"
capture log close l03a
log using "$ROOT/russia_analysis/logs/03a_core_models.log", replace text ///
    name(l03a)
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"

* ---------------------------------------------- revenue models, two populations
foreach population in corporate all {
    use "`P'/core_panel.dta", clear
    keep if population == "`population'" & comparison_ok == 1
    setids
    gen ownpost = owned*post
    foreach y in 2022 2023 2024 {
        gen own`y' = owned*(year == `y')
    }
    tempname h
    tempfile res
    postfile `h' str12 population str20 scope str12 outcome str10 model ///
        str10 term ///
        double(b se p lo hi N firms local_firms clusters df) str10 status ///
        using `res'
    foreach scope in all stay no_exit_evidence {
        local cond 1
        if "`scope'" == "stay" local cond cohort == 0
        if "`scope'" == "no_exit_evidence" local cond any_exit == 0
        foreach outcome in log_rub ihs_rub {
            foreach model in pooled annual {
                local terms ownpost
                if "`model'" == "annual" local terms own2022 own2023 own2024
                quietly reghdfe `outcome' `terms' if `cond', absorb(firm_id ///
                    nace2_id#year pc_id#year) vce(cluster parent_id) ///
                    dofadjustments(clusters)
                scount
                local firms = r(firms)
                local local_firms = r(local_firms)
                foreach t of local terms {
                    tstat `t'
                    post `h' ("`population'") ("`scope'") ("`outcome'") ///
                        ("`model'") ("`t'") (r(b)) (r(se)) (r(p)) (r(lo)) ///
                        (r(hi)) ///
                        (r(N)) (`firms') (`local_firms') (r(clusters)) ///
                        (r(df)) ("estimated")
                }
            }
        }
        if inlist("`scope'", "all", "stay") {
            lpm zero_rev if `cond' & year == 2024
            post `h' ("`population'") ("`scope'") ("zero_sales") ///
                ("adjusted") ("owned") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
                (r(N)) (r(N)) (r(local_firms)) (r(clusters)) (r(df)) ///
                ("estimated")
        }
    }
    postclose `h'
    use `res', clear
    xcsv using "`T'/results_`population'.csv"
    list scope b se firms local_firms if model == "pooled" & outcome == ///
        "log_rub", noobs
}

* ---------------------------------------------------------------- exit routes
use "`P'/routes.dta", clear
setids
tempname h
tempfile res
postfile `h' str16 sample str14 outcome double(year b se p lo hi N ///
    local_firms clusters df) using `res'
foreach sample in classified complete_route {
    foreach y in 2022 2023 2024 {
        local cond year == `y' & !missing(exit)
        if "`sample'" == "complete_route" local cond `cond' & ///
            route_uncertain != 1
        foreach o in exit exit_increase exit_other {
            lpm `o' if `cond'
            post `h' ("`sample'") ("`o'") (`y') (r(b)) (r(se)) (r(p)) ///
                (r(lo)) (r(hi)) (r(N)) (r(local_firms)) (r(clusters)) (r(df))
        }
    }
}
postclose `h'
use `res', clear
order sample outcome year
xcsv using "`T'/routes.csv"

* ---------------------------- prewar tests, trend adjustments and sample checks
use "`P'/checks_panel.dta", clear
keep if comparison_ok == 1
setids
gen ownpost = owned*(year >= 2022)
forvalues y = 2018/2024 {
    gen own`y' = owned*(year == `y')
}
tempname h t
tempfile res tests
postfile `h' str10 sample str20 specification str10 outcome str14 term ///
    double(b se p lo hi N firms local_firms clusters df) using `res'
postfile `t' str10 sample str12 specification str10 outcome double(F p df ///
    df_r N firms) using `tests'
foreach sample in all stayers {
    local s 1
    if "`sample'" == "stayers" local s cohort == 0
    foreach outcome in log_rub ihs_rub {
        foreach spec in prewar event2021 event2019 {
            local terms own2018 own2019 own2020 own2022 own2023 own2024
            local cond `s'
            if "`spec'" == "prewar" {
                local cond `s' & year <= 2021
                local terms own2018 own2019 own2020
            }
            if "`spec'" == "event2019" local terms own2018 own2020 own2021 ///
                own2022 own2023 own2024
            quietly reghdfe `outcome' `terms' if `cond', absorb(firm_id ///
                nace2_id#year pc_id#year) vce(cluster parent_id) ///
                dofadjustments(clusters)
            scount
            local firms = r(firms)
            local local_firms = r(local_firms)
            local N = e(N)
            local G = e(N_clust)
            local df = e(df_r)
            foreach term of local terms {
                tstat `term'
                post `h' ("`sample'") ("`spec'") ("`outcome'") ("`term'") ///
                    (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
                    (r(N)) (`firms') (`local_firms') (r(clusters)) (r(df))
            }
            if "`spec'" != "event2019" {
                quietly test own2018 own2019 own2020
                post `t' ("`sample'") ("`spec'") ("`outcome'") (r(F)) (r(p)) ///
                    (r(df)) (r(df_r)) (`N') (`firms')
            }
            if "`spec'" == "event2021" {
                foreach k in 0 .5 1 {
                    local label = cond("`k'" == ".5", "fraction.5", ///
                        "fraction`k'")
                    local _post (own2022 + own2023 + own2024)/3
                    local _pre (6*own2018 + 4*own2019 + 2*own2020)/14
                    lcstat "`_post' + `k'*`_pre'"
                    post `h' ("`sample'") ("trend_continuation") ///
                        ("`outcome'") ("`label'") (r(b)) (r(se)) (r(p)) ///
                        (r(lo)) (r(hi)) ///
                        (`N') (`firms') (`local_firms') (`G') (`df')
                }
                lcstat "-(3*own2018 + 2*own2019 + own2020)/14"
                post `h' ("`sample'") ("pretrend_slope") ("`outcome'") ///
                    ("annual_slope") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
                    (`N') (`firms') (`local_firms') (`G') (`df')
            }
        }
        foreach spec in baseline no_conduit_narrow no_conduit_broad ///
            unchanged_focal {
            local cond `s' & year >= 2021
            if "`spec'" == "no_conduit_narrow" local cond `cond' & ///
                conduit_narrow == 0
            if "`spec'" == "no_conduit_broad" local cond `cond' & ///
                conduit_broad == 0
            if "`spec'" == "unchanged_focal" local cond `cond' & ///
                changed_focal == 0
            quietly reghdfe `outcome' ownpost if `cond', absorb(firm_id ///
                nace2_id#year pc_id#year) vce(cluster parent_id) ///
                dofadjustments(clusters)
            scount
            local firms = r(firms)
            local local_firms = r(local_firms)
            tstat ownpost
            post `h' ("`sample'") ("`spec'") ("`outcome'") ("ownpost") ///
                (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
                (r(N)) (`firms') (`local_firms') (r(clusters)) (r(df))
        }
    }
}
postclose `h'
postclose `t'
use `res', clear
xcsv using "`T'/checks.csv"
use `tests', clear
xcsv using "`T'/prewar_tests.csv"
list, noobs

* -------------------------------------------------- ownership-definition checks
use "`P'/core_panel.dta", clear
keep if population == "corporate" & comparison_ok == 1
merge m:1 bvd using "`P'/baseline_flags.dta", keepusing(strict_direct) ///
    keep(match) nogenerate
setids
gen ownpost = owned*post
tempname h
tempfile res
postfile `h' str26 specification str18 sample str14 outcome double(year b se ///
    p lo hi N firms local_firms clusters df) using `res'
foreach spec in observed_direct_ge10 audited_no_exit_evidence ///
    exclude_depositary {
    foreach sample in all stayers {
        if "`spec'" == "audited_no_exit_evidence" & "`sample'" == "stayers" ///
            continue
        local cond 1
        if "`spec'" == "observed_direct_ge10" local cond strict_direct == 1
        if "`spec'" == "audited_no_exit_evidence" local cond any_exit == 0 & ///
            bvd != "RU11205449"
        if "`spec'" == "exclude_depositary" local cond bvd != "RU00136352"
        local label = cond("`spec'" == "audited_no_exit_evidence", ///
            "no_exit_evidence", "`sample'")
        if "`sample'" == "stayers" local cond `cond' & cohort == 0
        foreach outcome in log_rub ihs_rub {
            quietly reghdfe `outcome' ownpost if `cond', absorb(firm_id ///
                nace2_id#year pc_id#year) vce(cluster parent_id) ///
                dofadjustments(clusters)
            scount
            local firms = r(firms)
            local local_firms = r(local_firms)
            tstat ownpost
            post `h' ("`spec'") ("`label'") ("`outcome'") (0) (r(b)) (r(se)) ///
                (r(p)) (r(lo)) (r(hi)) ///
                (r(N)) (`firms') (`local_firms') (r(clusters)) (r(df))
        }
    }
}
use "`P'/routes.dta", clear
setids
foreach y in 2022 2023 2024 {
    foreach o in exit exit_increase exit_other {
        lpm `o' if year == `y' & !missing(exit) & !inlist(bvd, "RU36900802", ///
            "RU86546168")
        post `h' ("exclude_manual_overrides") ("classified") ("`o'") (`y') ///
            (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
            (r(N)) (r(N)) (r(local_firms)) (r(clusters)) (r(df))
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/definition_sensitivity.csv"
display "02_core_models done"
log close l03a
