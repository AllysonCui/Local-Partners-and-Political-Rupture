* Comparisons within four-digit industries, the matched sample, the 2013-2024
* annual model and the earlier disruptions. Data: processed/narrow_panel.dta,
* matched_firms.dta, matched_event_panel.dta (01h), long_panel.dta and
* long_panel_stayers.dta (01g). Writes russia_analysis/tables: narrow_matching,
* matched_balance, matched_event, long_event, earlier_shocks (.csv)
do "$ROOT/master_script/helpers/_programs.do"
local P "$ROOT/russia_analysis/processed"
local T "$ROOT/russia_analysis/tables"
capture log close l03i
log using "$ROOT/russia_analysis/logs/03i_identification_checks.log", ///
    replace text name(l03i)
local BASE firm_id nace2_id#year pc_id#year

* ------------------------------------- comparisons within four-digit industries
use "`P'/narrow_panel.dta", clear
drop if missing(log_rub)
setids
egen long nace4_id = group(nace4) if nace4 != ""
gen sdec_id = sdec + 1
gen squint_id = squint + 1
gen n2 = real(nace2)
tempfile narrow
save `narrow'

capture program drop nm
program define nm
    * nm spec [if] [aw], label() absorb()  -> posts one row to the postfile in
    * global $NM
    syntax anything(name=spec) [if] [aweight], label(string) absorb(string)
    local w
    if "`weight'" != "" local w [`weight' `exp']
    quietly reghdfe log_rub ownpost `if' `w', absorb(`absorb') vce(cluster ///
        parent_id) dofadjustments(clusters) tolerance(1e-12)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    tstat ownpost
    post $NM ("`spec'") ("`label'") (r(b)) (r(se)) (r(p)) (r(lo)) (r(hi)) ///
        (100*(exp(r(b)) - 1)) (100*(exp(r(lo)) - 1)) ///
        (100*(exp(r(hi)) - 1)) (`firms') (`lf') (r(clusters)) (r(N))
    display %-22s "`spec'" %8.1f 100*(exp(r(b)) - 1) "  [" %6.1f ///
        100*(exp(r(lo)) - 1) ", " %6.1f 100*(exp(r(hi)) - 1) "]  firms " ///
        `firms' "  co " `lf'
end

tempname nmh
tempfile nmres
global NM `nmh'
postfile `nmh' str24 spec str100 label double(b se p lo hi pct pct_lo pct_hi ///
    firms local_firms clusters N) using `nmres'
local txt "Model 4: two-digit industry, parent country and prewar size "
local txt "`txt'decile x year"
nm reference, label("`txt'") absorb(`BASE' sdec_id#year)
use `narrow', clear
keep if !missing(nace4_id)
quietly reghdfe log_rub ownpost, absorb(firm_id nace4_id#squint_id#year ///
    pc_id#year) vce(cluster parent_id) dofadjustments(clusters) tolerance(1e-12)
gen byte s1 = e(sample)
bysort bvd: egen k1 = max(s1)
nm cell_size_sample if k1 == 1, ///
    label("Model 4, same companies as the next row") absorb(`BASE' sdec_id#year)
local txt "Four-digit industry x prewar size quintile x year, parent "
local txt "`txt'country x year"
nm cell_size, label("`txt'") absorb(firm_id nace4_id#squint_id#year pc_id#year)
quietly reghdfe log_rub ownpost, absorb(firm_id nace4_id#pc_id#year ///
    sdec_id#year) vce(cluster parent_id) dofadjustments(clusters) ///
    tolerance(1e-12)
gen byte s2 = e(sample)
bysort bvd: egen k2 = max(s2)
nm cell_country_sample if k2 == 1, ///
    label("Model 4, same companies as the next row") absorb(`BASE' sdec_id#year)
local txt "Four-digit industry x parent country x year, prewar size "
local txt "`txt'decile x year"
nm cell_country, label("`txt'") absorb(firm_id nace4_id#pc_id#year sdec_id#year)
use `narrow', clear
keep if !missing(mw)
nm matched_unweighted, label("Matched companies, Model 4, unweighted") ///
    absorb(`BASE' sdec_id#year)
local txt "Matched companies, Model 4, weighted by matches"
nm matched [aw = mw], label("`txt'") absorb(`BASE' sdec_id#year)
local txt "Matched companies, four-digit industry x year, weighted"
nm matched_nace4 [aw = mw], label("`txt'") absorb(firm_id nace4_id#year ///
    pc_id#year sdec_id#year)
use `narrow', clear
nm excl_energy if n2 != 35, ///
    label("Model 4 without energy companies (NACE 35)") absorb(`BASE' ///
    sdec_id#year)
local txt "Model 4 without energy, mining and oil refining (NACE 05-09, "
local txt "`txt'19, 35)"
nm excl_energy_mining if !inlist(n2, 5, 6, 7, 8, 9, 19, 35), label("`txt'") ///
    absorb(`BASE' sdec_id#year)
postclose `nmh'
use `nmres', clear
xcsv using "`T'/narrow_matching.csv"

* ------------------------------------------------ balance of the matched sample
use "`P'/matched_firms.dta", clear
tempname bh
tempfile bres
postfile `bh' str12 variable double(mean_co mean_wf smd_before ///
    mean_co_matched mean_wf_matched smd_after) using `bres'
foreach v in presize pregrowth {
    quietly summarize `v' if owned == 1
    local mco = r(mean)
    local vco = r(Var)
    quietly summarize `v' if owned == 0
    local mwf = r(mean)
    local vwf = r(Var)
    local sd = sqrt((`vco' + `vwf')/2)
    quietly summarize `v' if owned == 1 & !missing(mw)
    local mcom = r(mean)
    quietly summarize `v' [aw = mw] if owned == 0 & !missing(mw)
    local mwfm = r(mean)
    post `bh' ("`v'") (`mco') (`mwf') ((`mco' - `mwf')/`sd') (`mcom') ///
        (`mwfm') ((`mcom' - `mwfm')/`sd')
}
quietly count if owned == 1
local a = r(N)
quietly count if owned == 0
local b = r(N)
quietly count if owned == 1 & !missing(mw)
local c = r(N)
quietly count if owned == 0 & !missing(mw)
post `bh' ("companies") (`a') (`b') (.) (`c') (r(N)) (.)
postclose `bh'
use `bres', clear
xcsv using "`T'/matched_balance.csv"
list, noobs

* -------------------------------- annual model on the matched sample, 2018-2024
use "`P'/matched_event_panel.dta", clear
drop if missing(log_rub)
setids
gen sdec_id = sdec + 1
local yrs 2018 2019 2020 2022 2023 2024
foreach y of local yrs {
    gen o`y' = owned*(year == `y')
}
quietly reghdfe log_rub o2018 o2019 o2020 o2022 o2023 o2024 [aw = mw], ///
    absorb(`BASE' sdec_id#year) vce(cluster parent_id) ///
    dofadjustments(clusters) tolerance(1e-12)
tempname eh
tempfile eres
postfile `eh' year double(b lo hi) using `eres'
foreach y of local yrs {
    tstat o`y'
    post `eh' (`y') (r(b)) (r(lo)) (r(hi))
}
postclose `eh'
use `eres', clear
xcsv using "`T'/matched_event.csv"
list, noobs

* --------------------------- 2013-2024 annual model and the earlier disruptions
local ey 2013 2014 2015 2016 2017 2018 2019 2020 2022 2023 2024
local terms
foreach y of local ey {
    local terms `terms' o`y'
}
tempname lh sh
tempfile lres sres
postfile `lh' str12 sample year double(b se lo hi) using `lres'
postfile `sh' str12 sample double(firms local_firms firms_2013 prewar_F ///
    prewar_p shock2014 shock2014_se shock2014_lo ///
    shock2014_hi shock2014_p shock2020 shock2020_se shock2020_lo ///
    shock2020_hi shock2020_p rupture2022 rupture2022_se ///
    rupture2022_lo rupture2022_hi rupture2022_p) using `sres'
capture program drop longev
program define longev
    * longev label fe  (data in memory)
    args label fe
    quietly reghdfe log_rub $LTERMS, absorb(`fe') vce(cluster parent_id) ///
        dofadjustments(clusters) tolerance(1e-12)
    scount
    local firms = r(firms)
    local lf = r(local_firms)
    ndistinct bvd if e(sample) & year == 2013
    local f13 = r(n)
    foreach y in $LYEARS {
        tstat o`y'
        post $LH ("`label'") (`y') (r(b)) (r(se)) (r(lo)) (r(hi))
    }
    quietly test o2013 o2014 o2015 o2016 o2017 o2018 o2019 o2020
    local F = r(F)
    local pF = r(p)
    local vals
    foreach e in "(o2015 + o2016)/2 - o2013" "o2020 - o2019" ///
        "(o2022 + o2023 + o2024)/3 - (o2019 + o2020)/3" {
        lcstat "`e'"
        foreach x in b se lo hi p {
            local v = r(`x')
            local vals `vals' (`v')
        }
    }
    post $SHK ("`label'") (`firms') (`lf') (`f13') (`F') (`pF') `vals'
    display "`label': firms `firms' co `lf' | prewar p " %5.3f `pF'
end
global LTERMS `terms'
global LYEARS `ey'
global LH `lh'
global SHK `sh'
use "`P'/long_panel.dta", clear
drop if missing(log_rub)
setids
gen sdec_id = sdec + 1
foreach y of local ey {
    gen o`y' = owned*(year == `y')
}
tempfile lp
save `lp'
foreach s in all since_2013 brand_sales producing other_trade services {
    use `lp', clear
    if "`s'" == "since_2013" keep if since_2013 == 1
    if !inlist("`s'", "all", "since_2013") keep if btype == "`s'"
    longev `s' "`BASE' sdec_id#year"
}
use "`P'/long_panel_stayers.dta", clear
drop if missing(log_rub)
setids
foreach y of local ey {
    gen o`y' = owned*(year == `y')
}
longev stayers "`BASE'"
postclose `lh'
postclose `sh'
use `lres', clear
xcsv using "`T'/long_event.csv"
use `sres', clear
xcsv using "`T'/earlier_shocks.csv"
list sample firms prewar_p shock2014 shock2020 rupture2022, noobs
log close l03i
