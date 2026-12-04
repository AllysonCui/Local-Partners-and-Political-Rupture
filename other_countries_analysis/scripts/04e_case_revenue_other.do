* Revenue of Toyota Motor Manufacturing Poland, the case company outside
* Russia (Table 8). It is outside the comparison sample, so it is read from
* the full Polish, Czech and Romanian panel. Writes
* other_countries_analysis/tables/poland_czechia_romania/case_revenue_other.csv
do "$ROOT/master_script/helpers/_programs.do"
capture log close l04e
log using "$ROOT/other_countries_analysis/logs/04e_case_revenue_other.log", ///
    replace text name(l04e)
local OC "$ROOT/other_countries_analysis"
local PR "`OC'/processed/poland_czechia_romania"
local T "`OC'/tables/poland_czechia_romania"

import delimited using "$ROOT/raw_data/other_countries/cpi_annual.csv", ///
    clear varnames(1)
keep host year cpi_2021
keep if year == 2024
rename cpi_2021 cpi_2024
drop year
tempfile cpi
save `cpi'

import delimited using "`PR'/country_panel.csv", clear varnames(1) ///
    bindquote(strict)
keep if bvd == "PL891053182"
assert _N == 7
gen company = "Toyota Motor Manufacturing Poland"
keep bvd company host year revenue_local_m owned s_p parent_name
reshape wide revenue_local_m, i(bvd company host owned s_p parent_name) ///
    j(year)
rename revenue_local_m* y*
rename s_p parent_share
gen currency = "PLN"
* National Bank of Poland, mean of the 2021 daily rates
gen local_per_eur_2021 = 4.5652
merge m:1 host using `cpi', keep(master match) nogenerate
foreach y in 2022 2023 2024 {
    gen nominal_`y'_pct_of_2021 = 100*y`y'/y2021
}
gen real_2024_pct_of_2021 = nominal_2024_pct_of_2021/cpi_2024
egen nmiss = rowmiss(y2018-y2024)
assert nmiss == 0
drop nmiss
order bvd company host currency local_per_eur_2021 owned parent_share ///
    parent_name y2018 y2019 y2020 y2021 y2022 y2023 y2024 cpi_2024
xcsv using "`T'/case_revenue_other.csv", yearnames
list company currency y2021 y2022 y2023 y2024 nominal_2022_pct_of_2021 ///
    nominal_2024_pct_of_2021 real_2024_pct_of_2021, noobs
log close l04e
