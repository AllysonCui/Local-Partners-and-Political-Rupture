* Replication of "Local Partners and Political Rupture: Lessons from Russia".
*
* How to run
*   1. Read README.txt and install the software it lists.
*   2. Edit the settings below for your computer. They are the only places
*      where the package refers to locations outside this folder.
*   3. In Stata, change to the replication folder (the folder that contains
*      master_script/) and type:   do master_script/master.do
*
* Stages: 00 extracts raw_data/ from the Orbis files (Python), 01-02 build the
* datasets (Python), 03-04 run the estimates and write the tables (Stata),
* 05 runs the bootstraps (R), 06 draws the figures (Python). The number of a
* script gives its stage and the letter its order within the stage.

version 18
clear all
set more off
global ROOT "`c(pwd)'"

* ============================================================================
* SETTINGS: edit these for your computer
* ============================================================================
* Python 3 and Rscript: full paths, or just the command names if they are on
* the system path (for example "python3" and "Rscript").
global PYTHON "/Library/Frameworks/Python.framework/Versions/3.10/bin/python3"
global RSCRIPT "/usr/local/bin/Rscript"

* Orbis Historical files (needed only when EXTRACT = 1). ORBIS_ARCHIVES is
* the folder with the archives as delivered by the data provider; it is
* never modified. ORBIS_UNPACKED is a folder with room for the unpacked
* files (about two terabytes); it mirrors the folder structure of
* ORBIS_ARCHIVES. source_paths.txt lists every file, relative to these two
* folders.
global ORBIS_ARCHIVES "/Volumes/Elements/adhoc_orbis_historical"
global ORBIS_UNPACKED "/Volumes/easystore/adhoc_orbis_historical"

* SQL Server, with the December 2021 descriptive database restored from
* DescriptiveData.bak (see README.txt). Needed only when EXTRACT = 1.
global SQL_CONTAINER "orbis_draft4"
global SQL_DATABASE "Draft4Desc2021"

* 1 = stage 00: rebuild raw_data/ from the unpacked Orbis files (needs the
*     two Orbis folders, a C++ compiler and the SQL Server container; reads
*     about two terabytes and takes several hours).
* 0 = use raw_data/ as it is.
global EXTRACT 0
* 1 = unpack any archive that is missing from ORBIS_UNPACKED before
*     extracting (needs unar or 7-Zip; hours for each large file).
* 0 = only check that the unpacked files are in place.
global UNPACK 0
* 1 = run the bootstraps (about half of the running time of stages 01-06).
global BOOTSTRAP 1
* First stage to run: 0 runs everything; 3, for example, starts at the
* Russian estimates and uses the datasets already built.
global FROM 4
* ============================================================================

capture confirm file "$ROOT/master_script/master.do"
if _rc {
    display as error "Change to the replication folder first."
    exit 601
}
foreach f in russia_analysis other_countries_analysis {
    foreach s in processed tables logs {
        capture mkdir "$ROOT/`f'/`s'"
    }
}
foreach g in belarus_hungary poland_czechia_romania {
    foreach s in processed tables {
        capture mkdir "$ROOT/other_countries_analysis/`s'/`g'"
    }
}
capture log close master
log using "$ROOT/master_script/master.log", replace text name(master)

* Pass the settings to the Python scripts (master_script/local_settings.txt
* is rewritten on every run; edit the settings above, not this file).
tempname fh
file open `fh' using "$ROOT/master_script/local_settings.txt", ///
    write text replace
foreach k in ORBIS_ARCHIVES ORBIS_UNPACKED SQL_CONTAINER SQL_DATABASE {
    file write `fh' "`k'" _tab "${`k'}" _n
}
file close `fh'

* Run an external step and stop if its output is missing afterwards.
capture program drop ext
program define ext
    args cmd output
    if "`output'" != "" capture erase "`output'"
    display as text _n "---- `cmd'"
    shell cd "$ROOT" && `cmd'
    if "`output'" == "" exit
    capture confirm file "`output'"
    if _rc {
        display as error "Step failed (no `output'): `cmd'"
        exit 498
    }
end
local RU "russia_analysis/scripts"
local OC "other_countries_analysis/scripts"
local RP "$ROOT/russia_analysis/processed"
local RT "$ROOT/russia_analysis/tables"
local OP "$ROOT/other_countries_analysis/processed"
local OT "$ROOT/other_countries_analysis/tables/poland_czechia_romania"
local RO "$ROOT/raw_data/other_countries"
local GROUPS belarus_hungary poland_czechia_romania

* ---------------------------------------------- 00 raw_data from Orbis (Python)
if $EXTRACT & $FROM <= 0 {
    if $UNPACK ext "$PYTHON master_script/unpack_archives.py" ""
    ext "$PYTHON master_script/extract_raw_data.py" ///
        "$ROOT/raw_data/extraction_log.json"
}

* ---------------------------------------------------- 01 Russian data (Python)
if $FROM <= 1 {
    ext "$PYTHON `RU'/01a_rosters.py" "`RP'/rosters_private.pkl"
    ext "$PYTHON `RU'/01b_financials.py" "`RP'/financial_panel_private.pkl"
    ext "$PYTHON `RU'/01c_ownership_paths.py" "`RP'/core_panel.dta"
    ext "$PYTHON `RU'/01d_routes.py" "`RP'/routes.dta"
    ext "$PYTHON `RU'/01e_checks_and_screens.py" "`RP'/firm_measures.dta"
    ext "$PYTHON `RU'/01f_business_types.py" "`RP'/business_types.dta"
    ext "$PYTHON `RU'/01g_long_panel.py" "`RP'/long_panel.dta"
    ext "$PYTHON `RU'/01h_matched_sample.py" "`RP'/narrow_panel.dta"
    ext "$PYTHON `RU'/01i_domestic_panel.py" "`RP'/domestic_stack.dta"
    ext "$PYTHON `RU'/01j_location.py" "`RP'/location.dta"
}

* ------------------------------------------------- 02 other countries (Python)
if $FROM <= 2 {
    foreach g of local GROUPS {
        ext "$PYTHON `OC'/02a_build_country_panel.py `g'" ///
            "`OP'/`g'/country_panel.csv"
    }
    ext "$PYTHON `OC'/02b_later_links.py" ///
        "`RO'/belarus_hungary/entity_lookup2025_paths.csv"
    ext "$PYTHON `OC'/02c_ownership_paths.py" ///
        "`OP'/belarus_hungary/ownership_paths.csv"
    ext "$PYTHON `OC'/02d_country_definition.py" ""
    ext "$PYTHON `OC'/02e_country_panels.py" ///
        "`OP'/poland_czechia_romania/six_country_panel.dta"
    ext "$PYTHON `OC'/02f_ownership_counts.py" "`OT'/ownership_counts.csv"
}

* ---------------------------------------------- 03 Russian estimates (Stata)
if $FROM <= 3 {
    foreach s in 03a_core_models 03b_descriptives 03c_resolved_and_types ///
        03d_all_companies 03f_stronger_comparisons 03g_types_equality_size ///
        03h_supplementary 03i_identification_checks 03j_domestic_benchmark ///
        03k_location {
        do "$ROOT/`RU'/`s'.do"
    }
}

* -------------------------- 04 Russia, Poland, Czechia and Romania (Stata)
if $FROM <= 4 {
    do "$ROOT/`OC'/04a_estimate_countries.do"
    do "$ROOT/`OC'/04b_additional_checks.do"
    do "$ROOT/`OC'/04d_conditional_comparisons.do"
    do "$ROOT/`OC'/04e_case_revenue_other.do"
}

* -------------------------------------------------------- 05 bootstraps (R)
if $BOOTSTRAP & $FROM <= 5 {
    ext "$RSCRIPT `RU'/05a_selection_trimming.R ." ///
        "`RT'/selection_trimming.csv"
    ext "$RSCRIPT `OC'/05c_parent_bootstrap.R ." ///
        "`OT'/parent_bootstrap_intervals.csv"
}

* ------------------------------------------------ 06 figures (Python)
ext "$PYTHON master_script/06_paper_figures.py" ///
    "$ROOT/paper_figures/FigureA1.pdf"

display as result _n "Replication complete."
log close master
