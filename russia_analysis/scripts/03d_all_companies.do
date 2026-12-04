* Revenue estimates for all comparison companies, prewar characteristics,
* control arrangements and account coverage (Russia). Writes
* russia_analysis/tables: prewar_characteristics,
* prewar_characteristics_adjusted, types_all, types_equality_all,
* prewar_types_all, checks_all, cohort_status_all, zero_2024_by_sample,
* missing_2024_model, trimming_bounds, revenue_index_paths_types_all (.csv)
do "$ROOT/master_script/helpers/_programs.do"
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
capture log close allco
log using "$ROOT/russia_analysis/logs/03d_all_companies.log", replace text ///
    name(allco)
local EUR 87.09
local tlist producing brand_sales other_trade services

* ---------------------------------------------------------------- data
use "`P'/core_panel.dta", clear
keep if population == "corporate" & comparison_ok == 1
merge m:1 bvd using "`P'/business_types.dta", keepusing(btype legal_form ///
    russian_uo unfriendly) keep(master match) nogenerate
preserve
use "`P'/companies.dta", clear
keep if population == "corporate"
keep bvd parent_type21 s_P_numeric s_D
tempfile ros
save `ros'
restore
merge m:1 bvd using `ros', keep(master match) nogenerate
setids
gen byte resolved = cohort != -1
gen ownpost = owned*post
tempfile core firmfile checks wide
save `core'
keep if year == 2021
save `firmfile'

use "`P'/checks_panel.dta", clear
keep if comparison_ok == 1
merge m:1 bvd using `firmfile', keepusing(btype resolved parent_type21) ///
    keep(match) nogenerate
setids
save `checks'
keep bvd year revenue_rubm
reshape wide revenue_rubm, i(bvd) j(year)
save `wide'

* --------------------------------- prewar characteristics (one row per company)
use `firmfile', clear
merge 1:1 bvd using `wide', keep(master match) nogenerate
gen rev21 = revenue_rubm2021
gen rev19 = revenue_rubm2019
gen growth1921 = ln(rev21) - ln(rev19) if rev21 > 0 & rev19 > 0 & ///
    !missing(rev21, rev19)
tempfile f
save `f'
use "`P'/checks_panel.dta", clear
keep if year == 2021
keep bvd conduit_narrow
rename conduit_narrow conduit
merge 1:1 bvd using `f', keep(using match) nogenerate
gen acc21 = !missing(rev21)
gen zero21 = rev21 == 0 if !missing(rev21)
gen corporate_parent = parent_type21 == "C"
gen parent_majority = s_P_numeric > 50 & !missing(s_P_numeric)
gen llc = legal_form == "LLC"
foreach t of local tlist {
    gen `t' = btype == "`t'"
}
gen logrev21 = ln(rev21) if rev21 > 0 & !missing(rev21)
save `f', replace

tempname h
tempfile res
postfile `h' double(owned companies parent_stake_median parent_majority ///
    partner_stake_median corporate_parent unfriendly conduit ///
    russian_uo llc account21 zero21 rev21_median_eurm rev21_p75_eurm ///
    growth1921_median producing brand_sales other_trade services ///
    complete_record) using `res'
foreach o in 0 1 {
    quietly count if owned == `o'
    local n = r(N)
    local vals
    quant s_P_numeric if owned == `o', p(.5)
    local vals (`r(q)')
    quietly summarize parent_majority if owned == `o'
    local vals `vals' (100*`r(mean)')
    if `o' == 1 {
        quant s_D if owned == 1, p(.5)
        local vals `vals' (`r(q)')
    }
    else local vals `vals' (.)
    foreach v in corporate_parent unfriendly conduit russian_uo llc acc21 ///
        zero21 {
        quietly summarize `v' if owned == `o'
        local vals `vals' (100*`r(mean)')
    }
    quant rev21 if owned == `o' & rev21 > 0 & !missing(rev21), p(.5)
    local vals `vals' (`r(q)'/`EUR')
    quant rev21 if owned == `o' & rev21 > 0 & !missing(rev21), p(.75)
    local vals `vals' (`r(q)'/`EUR')
    quant growth1921 if owned == `o', p(.5)
    local vals `vals' (100*(exp(`r(q)') - 1))
    foreach v in `tlist' resolved {
        quietly summarize `v' if owned == `o'
        local vals `vals' (100*`r(mean)')
    }
    post `h' (`o') (`n') `vals'
}
postclose `h'
use `res', clear
xcsv using "`T'/prewar_characteristics.csv"
list, noobs

use `f', clear
tempname h
tempfile res
postfile `h' str20 variable double(b se p lo hi N share_co share_wf n_co ///
    n_wf) using `res'
foreach v in logrev21 growth1921 acc21 corporate_parent {
    lpm `v'
    post `h' ("`v'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) ///
        (r(share_co)) (r(share_wf)) (r(n_co)) (r(n_wf))
}
postclose `h'
use `res', clear
xcsv using "`T'/prewar_characteristics_adjusted.csv"
list variable b lo hi N, noobs

* ---------------------------------- kinds of business, all comparison companies
tempname h
tempfile res
postfile `h' str12 btype double(n_co n_wf rev_b rev_se rev_p rev_lo rev_hi ///
    rev_N rev_firms rev_local_firms rev_clusters) using `res'
foreach t of local tlist {
    use `core', clear
    keep if btype == "`t'"
    quietly count if year == 2021 & owned == 1
    local n_co = r(N)
    quietly count if year == 2021 & owned == 0
    local n_wf = r(N)
    quietly reghdfe log_rub ownpost, absorb(firm_id nace2_id#year ///
        pc_id#year) vce(cluster parent_id) dofadjustments(clusters)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    tstat ownpost
    post `h' ("`t'") (`n_co') (`n_wf') (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
        (r(N)) (`firms') (`lf') (r(clusters))
}
postclose `h'
use `res', clear
xcsv using "`T'/types_all.csv"
tempfile ty
save `ty'
list btype n_co n_wf rev_b rev_lo rev_hi rev_firms rev_local_firms, noobs
foreach t of local tlist {
    quietly summarize rev_b if btype == "`t'"
    local ref_`t' = r(mean)
}

use `core', clear
keep if inlist(btype, "producing", "brand_sales", "other_trade", "services") ///
    & !missing(log_rub)
foreach t of local tlist {
    gen op_`t' = ownpost*(btype == "`t'")
}
egen long nace_year_t = group(btype nace2 year)
egen long pc_year_t = group(btype parent_country year)
quietly reghdfe log_rub op_producing op_brand_sales op_other_trade ///
    op_services, absorb(firm_id nace_year_t pc_year_t) vce(cluster ///
    parent_id) dofadjustments(clusters)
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
    "brand_sales producing" {
    tokenize `pair'
    lcstat "op_`1' - op_`2'"
    post `h' ("`1' minus `2'") (r(b)) (.) (r(df)) (r(p)) (r(se))
}
postclose `h'
use `res', clear
xcsv using "`T'/types_equality_all.csv"
list, noobs

* ----------------------------------------- full event study by kind of business
use `checks', clear
foreach y in 2018 2019 2020 2022 2023 2024 {
    gen o`y' = owned*(year == `y')
}
local pv
foreach y in 2018 2019 2020 2022 2023 2024 {
    local pv `pv' b`y' lo`y' hi`y'
}
local tv
foreach tag in post_avg half_trend_removed post_avg_trend_removed {
    local tv `tv' `tag' `tag'_lo `tag'_hi
}
tempname h
tempfile res
postfile `h' str20 sample double(prewar_F prewar_p firms `tv' `pv') using `res'
foreach t of local tlist {
    quietly reghdfe log_rub o2018 o2019 o2020 o2022 o2023 o2024 if btype == ///
        "`t'", absorb(firm_id nace2_id#year pc_id#year) vce(cluster ///
        parent_id) dofadjustments(clusters)
    scount
    local firms = r(firms)
    local vals
    foreach k in 0 .5 1 {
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
    post `h' ("all_`t'") (r(F)) (r(p)) (`firms') `vals'
}
postclose `h'
use `res', clear
xcsv using "`T'/prewar_types_all.csv"
list sample prewar_p post_avg post_avg_trend_removed ///
    post_avg_trend_removed_lo post_avg_trend_removed_hi firms, noobs

* ---------------------------------- robustness checks, all comparison companies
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
bysort bvd: egen npos = total(!missing(log_rub) & inrange(year, 2021, 2024))
gen byte every_year = npos == 4
drop npos
save `core', replace
use `firmfile', clear
keep if cohort == 0
keep bvd
tempfile stayids
save `stayids'

tempname h
tempfile res
postfile `h' str6 sample str22 specification str10 outcome double(b se p lo ///
    hi N firms local_firms clusters) using `res'
foreach spec in baseline complete_record stayers corporate_parent ///
    co_parent_majority co_parent_minority no_conduit_narrow no_conduit_broad ///
    no_russian_uo unfriendly_only observed_direct_ge10 unchanged_focal ///
    reported_every_year all_investors {
    if inlist("`spec'", "no_conduit_narrow", "no_conduit_broad", ///
        "unchanged_focal") use `ck21', clear
    else if "`spec'" == "all_investors" use `allinv', clear
    else use `core', clear
    merge m:1 bvd using `stayids', keep(master match) generate(_stay)
    local c 1
    if "`spec'" == "complete_record" local c resolved == 1
    if "`spec'" == "stayers" local c cohort == 0
    if "`spec'" == "corporate_parent" local c parent_type21 == "C"
    if "`spec'" == "co_parent_majority" local c owned == 0 | (s_P_numeric > ///
        50 & !missing(s_P_numeric))
    if "`spec'" == "co_parent_minority" local c owned == 0 | s_P_numeric <= 50
    if "`spec'" == "no_conduit_narrow" local c conduit_narrow == 0
    if "`spec'" == "no_conduit_broad" local c conduit_broad == 0
    if "`spec'" == "no_russian_uo" local c russian_uo == 0
    if "`spec'" == "unfriendly_only" local c unfriendly == 1
    if "`spec'" == "observed_direct_ge10" local c strict_direct == 1
    if "`spec'" == "unchanged_focal" local c changed_focal == 0
    if "`spec'" == "reported_every_year" local c every_year == 1
    foreach outcome in log_rub ihs_rub {
        local samples all
        if !inlist("`spec'", "complete_record", "stayers", "all_investors") ///
            local samples all stay
        foreach sample of local samples {
            local cc (`c')
            if "`sample'" == "stay" local cc (`c') & _stay == 3
            quietly reghdfe `outcome' ownpost if `cc', absorb(firm_id ///
                nace2_id#year pc_id#year) vce(cluster parent_id) ///
                dofadjustments(clusters)
            scount
            local firms = r(firms)
            local lf = r(local_firms)
            tstat ownpost
            post `h' ("`sample'") ("`spec'") ("`outcome'") (r(b)) (r(se)) ///
                (r(p)) (r(lo)) (r(hi)) (r(N)) (`firms') (`lf') (r(clusters))
        }
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/checks_all.csv"
list sample specification b lo hi firms local_firms if outcome == "log_rub", ///
    noobs

* ------------------------------ 2021 cohort: status of the account in 2022-2024
use `f', clear
keep if rev21 > 0 & !missing(rev21)
foreach y in 2022 2023 2024 {
    gen pos`y' = revenue_rubm`y' > 0 & !missing(revenue_rubm`y')
    gen zero`y' = revenue_rubm`y' <= 0
    gen missing`y' = missing(revenue_rubm`y')
}
tempfile coh
save `coh'
tempname h
tempfile res
postfile `h' double(year) str8 status double(b se p lo hi N share_co ///
    share_wf n_co n_wf) using `res'
foreach y in 2022 2023 2024 {
    foreach s in pos zero missing {
        lpm `s'`y'
        post `h' (`y') ("`s'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) ///
            (r(share_co)) (r(share_wf)) (r(n_co)) (r(n_wf))
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/cohort_status_all.csv"
list year status share_co share_wf b lo hi n_co n_wf, noobs

use `coh', clear
tempname h
tempfile res
postfile `h' str16 sample double(b se p lo hi N share_co share_wf n_co n_wf) ///
    using `res'
foreach s in all complete_record stayers {
    local c missing2024 == 0
    if "`s'" == "complete_record" local c `c' & resolved == 1
    if "`s'" == "stayers" local c `c' & cohort == 0
    lpm zero2024 if `c'
    post `h' ("`s'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) ///
        (r(share_co)) (r(share_wf)) (r(n_co)) (r(n_wf))
}
postclose `h'
use `res', clear
xcsv using "`T'/zero_2024_by_sample.csv"
list, noobs

use `coh', clear
replace logrev21 = ln(rev21)
tempname h
tempfile res
postfile `h' str16 model double(b se p lo hi N share_co share_wf n_co n_wf ///
    logrev21_b logrev21_lo logrev21_hi growth1921_b growth1921_lo ///
    growth1921_hi) using `res'
lpm missing2024 if !missing(growth1921)
post `h' ("no controls") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) (r(N)) ///
    (r(share_co)) (r(share_wf)) (r(n_co)) (r(n_wf)) (.) (.) (.) (.) (.) (.)
lpm missing2024 if !missing(growth1921), extra(logrev21 growth1921)
foreach k in b se p lo hi N share_co share_wf n_co n_wf {
    local m_`k' = r(`k')
}
foreach v in logrev21 growth1921 {
    tstat `v'
    foreach x in b lo hi {
        local e_`v'_`x' = r(`x')
    }
}
post `h' ("size and growth") (`m_b') (`m_se') (`m_p') (`m_lo') (`m_hi') ///
    (`m_N') (`m_share_co') (`m_share_wf') (`m_n_co') (`m_n_wf') ///
    (`e_logrev21_b') (`e_logrev21_lo') (`e_logrev21_hi') (`e_growth1921_b') ///
    (`e_growth1921_lo') (`e_growth1921_hi')
postclose `h'
use `res', clear
xcsv using "`T'/missing_2024_model.csv"
list, noobs

* ------------------------- trimming bounds for reporting selection (Lee bounds)
use `coh', clear
gen dlog = ln(revenue_rubm2024) - ln(rev21) if revenue_rubm2024 > 0 & ///
    !missing(revenue_rubm2024)
quietly summarize pos2024 if owned == 1
local p1 = r(mean)
quietly summarize pos2024 if owned == 0
local p0 = r(mean)
local q = (`p1' - `p0')/`p1'
keep if !missing(dlog)
quant dlog if owned == 1, p(`=1 - `q'')
local cut_lo = r(q)
quant dlog if owned == 1, p(`q')
local cut_hi = r(q)
tempname h
tempfile res
postfile `h' str10 version double(trim b se p lo hi N n_co n_wf) using `res'
foreach version in reporters lower upper {
    local c 1
    local tr = `q'
    if "`version'" == "reporters" local tr 0
    if "`version'" == "lower" local c owned == 0 | dlog <= `cut_lo'
    if "`version'" == "upper" local c owned == 0 | dlog >= `cut_hi'
    lpm dlog if `c'
    post `h' ("`version'") (`tr') (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
        (r(N)) (r(n_co)) (r(n_wf))
}
postclose `h'
use `res', clear
gen p_co = `p1'
gen p_wf = `p0'
xcsv using "`T'/trimming_bounds.csv"
list, noobs

* -------------------------------------- revenue index paths by kind of business
use `f', clear
egen nmiss = rowmiss(revenue_rubm2018-revenue_rubm2024)
keep if nmiss == 0 & rev21 > 0
forvalues y = 2018/2024 {
    gen idx`y' = revenue_rubm`y'/revenue_rubm2021*100
}
tempname h
tempfile res
postfile `h' str16 sample double(owned year firms median p25 p75) using `res'
foreach t in producing brand_sales {
    foreach o in 0 1 {
        quietly count if btype == "`t'" & owned == `o'
        if r(N) == 0 continue
        local n = r(N)
        forvalues y = 2018/2024 {
            quant idx`y' if btype == "`t'" & owned == `o', p(.5)
            local m = r(q)
            quant idx`y' if btype == "`t'" & owned == `o', p(.25)
            local a = r(q)
            quant idx`y' if btype == "`t'" & owned == `o', p(.75)
            post `h' ("all_`t'") (`o') (`y') (`n') (`m') (`a') (r(q))
        }
    }
}
postclose `h'
use `res', clear
xcsv using "`T'/revenue_index_paths_types_all.csv"
log close allco
display "05_all_companies done"
