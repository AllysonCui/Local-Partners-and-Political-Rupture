Replication package for
"Local Partners and Political Rupture: Lessons from Russia"
===========================================================

This folder reproduces every table, figure and reported number in the paper,
starting from the Orbis Historical files. Python builds the datasets, Stata
runs the estimates and writes the tables (as .csv files), R runs the
bootstraps, and Python draws the figures. One file, master_script/master.do,
runs everything.

Quick start (with the datasets already in raw_data/)
----------------------------------------------------
1. Install the software listed under "Software".
2. Open master_script/master.do and edit the SETTINGS block at the top: the
   paths to Python and Rscript. Leave EXTRACT = 0.
3. Start Stata, change to this folder (the folder that contains
   master_script/), and type
       do master_script/master.do
   The log is written to master_script/master.log.

Settings
--------
All computer-specific information is in the SETTINGS block of
master_script/master.do; no other file refers to locations outside this
folder. master.do passes the settings to the Python scripts by writing
master_script/local_settings.txt on every run (do not edit that file).
    PYTHON, RSCRIPT    Python 3 and Rscript (full paths or command names)
    ORBIS_ARCHIVES     folder with the Orbis Historical archives as delivered
    ORBIS_UNPACKED     folder for the unpacked files (about 2 TB free)
    SQL_CONTAINER      Docker container that runs SQL Server
    SQL_DATABASE       name of the restored December 2021 descriptive database
    EXTRACT            1 = rebuild raw_data/ from the Orbis files (stage 00)
    UNPACK             1 = unpack missing archives during stage 00
    BOOTSTRAP          0 = skip the bootstraps (about half the running time)
    FROM               first stage to run (0 to 6)
The last four only control what is run. ORBIS_ARCHIVES, ORBIS_UNPACKED and
the two SQL settings are needed only when EXTRACT = 1.

Software
--------
- Stata 18 with reghdfe, ftools and require:
      ssc install require
      ssc install ftools
      ssc install reghdfe
- Python 3.10 or later with pandas, numpy, pyarrow, duckdb, matplotlib and
  openpyxl:
      python3 -m pip install pandas numpy pyarrow duckdb matplotlib openpyxl
- R 4 with fixest:   install.packages("fixest")
Only for rebuilding raw_data/ from the Orbis files (EXTRACT = 1):
- a C++17 compiler (master_script/helpers/archive_filter.cpp is compiled on
  first use; on macOS, the Xcode command line tools)
- Docker, to run SQL Server
- unar or 7-Zip (7zz), only if archives have to be unpacked

Rebuilding raw_data/ from the Orbis files (optional)
----------------------------------------------------
The files in raw_data/ were extracted from Orbis Historical (Bureau van
Dijk) with the stage 00 scripts. Orbis is licensed data and is not included
(see "Data availability"). To rebuild raw_data/:
1. Obtain the Orbis Historical files listed in source_paths.txt and place
   them in one folder with the folder structure shown there. Set
   ORBIS_ARCHIVES to that folder and ORBIS_UNPACKED to an empty folder with
   about 2 TB of free space.
2. Restore the December 2021 descriptive database once. Unpack
   DescriptiveData.bak first (set EXTRACT = 1 and UNPACK = 1 and run
   master.do; it stops at the database check), then, replacing the
   <...> parts:
       docker run -d --name <SQL_CONTAINER> -e ACCEPT_EULA=Y \
         -e MSSQL_SA_PASSWORD='<password>' \
         -v "<folder for the database files>":/var/opt/mssql/data \
         -v "<folder that contains DescriptiveData.bak>":/backup \
         mcr.microsoft.com/mssql/server:2022-latest
       docker exec -it <SQL_CONTAINER> /opt/mssql-tools18/bin/sqlcmd \
         -C -S localhost -U sa -P '<password>' \
         -Q "RESTORE FILELISTONLY FROM DISK = '/backup/DescriptiveData.bak'"
       docker exec -it <SQL_CONTAINER> /opt/mssql-tools18/bin/sqlcmd \
         -C -S localhost -U sa -P '<password>' \
         -Q "RESTORE DATABASE [<SQL_DATABASE>]
             FROM DISK = '/backup/DescriptiveData.bak'
             WITH MOVE '<data file name>' TO '/var/opt/mssql/data/orbis.mdf',
                  MOVE '<log file name>' TO '/var/opt/mssql/data/orbis.ldf'"
   The two file names come from the FILELISTONLY output. The scripts start
   and stop the container themselves and read the password from
   MSSQL_SA_PASSWORD inside it.
3. Set SQL_CONTAINER and SQL_DATABASE, set EXTRACT = 1 and FROM = 0, and run
   master.do. Stage 00 checks every unpacked file against the archive's
   own CRC-32 (master_script/unpack_archives.py) and then runs the
   extraction scripts (master_script/extract_raw_data.py). Each extract has
   a manifest with the source file, its size and the row counts. Stage 00
   reads about 2 TB and takes several hours.

Data availability
-----------------
Orbis Historical is licensed by Bureau van Dijk (Moody's) and cannot be
shared. Researchers can obtain it from Bureau van Dijk or through an
institutional subscription. Files whose names end in _private contain
company names taken from Orbis and must not be posted.
Inputs that are not extracted by the stage 00 scripts:
    raw_data/russia/baseline_all_investor_audited.pkl,
    baseline_corporate_candidates_audited.pkl,
    account_eligibility_audited.dta,
    local_holder_control_audit_private.csv,
    reviewed_focal_roster_private.csv, entity_lookup_private.csv
        The Russian company universe and the reviewed ownership and account
        records, built from the same Orbis files and checked by hand (local
        holders, focal roster). Every later Russian dataset is rebuilt from
        Orbis starting from these identifiers.
    russia_analysis/processed/name_validation_fresh_400_private.csv
        Manual review of 400 company names (Table A2).
    russia_analysis/tables/eur_rates.csv
        Euro exchange rates used for reporting (Tables 1 and 7).
    raw_data/other_countries/cpi_annual.csv
        Consumer price indices (Figures 2 and 4), with their sources.

Stages
------
00  raw_data/ from the Orbis files (Python; only when EXTRACT = 1)
01  Russian datasets (Python)
02  datasets for Poland, Czechia and Romania, and for Belarus and Hungary
    (Python). The Belarus and Hungary datasets are built but not used in the
    paper; no estimates are run for these countries.
03  Russian estimates (Stata)
04  estimates for Russia, Poland, Czechia and Romania (Stata)
05  bootstraps (R)
06  figures (Python)
The number of a script gives its stage and the letter its order within the
stage. Every Stata do-file writes a log to */logs/.

Where each table and figure comes from
--------------------------------------
R = russia_analysis/tables
O = other_countries_analysis/tables/poland_czechia_romania
F = paper_figures
The script that writes each file is in brackets.
Table 1    R/prewar_characteristics.csv (03d), R/revenue_size_added.csv (03h)
Table 2    R/cohort_states.csv (03f)
Table 3    R/h1_buildup.csv (03f)
Table 4    R/stronger_comparisons.csv, R/size_event.csv (03f);
           R/narrow_matching.csv, R/matched_event.csv (03i);
           R/location_models.csv (03k)
Table 5    R/stronger_comparisons.csv (03f); R/checks_all.csv (03d);
           R/narrow_matching.csv (03i)
Table 6    R/types_size.csv (03f); R/types_all.csv,
           R/types_equality_all.csv (03d); R/types_equality_size.csv (03g)
Table 7    O/revenue_models.csv, O/cross_country_tests.csv (04a)
Table 8    R/case_revenue.csv (03c), O/case_revenue_other.csv (04e),
           R/eur_rates.csv
Figure 1   F/Figure1 (06_paper_figures.py; a diagram, no data)
Figure 2   F/Figure2, from R/revenue_index_paths_resolved.csv (03c) and
           raw_data/other_countries/cpi_annual.csv
Figure 3   F/Figure3, from R/long_event.csv (03i)
Figure 4   F/Figure4, from O/real_revenue_indices.csv (04a)
Table A1   O/ownership_counts.csv (02f), O/prewar_characteristics.csv (04a);
           counts in Appendix A.1 from R/definition_counts.csv (03b)
Table A2   R/name_validation.csv (01f); counts in Appendix A.2 from
           R/types_counts.csv (03c)
Table A3   R/completeness_balance.csv, R/sample_resolved.csv,
           R/results_resolved.csv (03c)
Table A4   R/routes_checks.csv, R/routes_resolved.csv (03c);
           R/routes.csv, R/definition_sensitivity.csv (03a)
Table A5   R/prewar_resolved.csv (03c), R/prewar_types_all.csv (03d),
           R/prewar_tests.csv (03a)
Table A6   R/balance.csv (03f)
Table A7   R/matched_balance.csv, R/matched_event.csv (03i)
Table A8   R/earlier_shocks.csv (03i)
Table A9   R/domestic_benchmark.csv, R/domestic_event.csv,
           R/domestic_balance.csv, R/domestic_counts.csv (03j)
Table A10  R/location_models.csv, R/location_counts.csv (03k)
Table A11  R/checks.csv, R/results_all.csv (03a); R/checks_all.csv (03d);
           R/checks_resolved.csv, R/stayers_recent_record.csv (03c)
Table A12  R/selection_trimming.csv (05a), R/trimming_bounds.csv (03d)
Figure A1  F/FigureA1, from O/event_coefficients.csv (04a); prewar tests
           in O/pretrend_sensitivity.csv (04a)
Table A13  O/cohort_revenue_states.csv, O/cohort_state_differences.csv (04a)
Table A14  O/revenue_models.csv (04a)
Table A15  O/conditional_host_contrasts.csv, O/common_support_counts.csv
           (04d)
Table A16  O/parent_influence.csv, O/parent_cluster_composition.csv (04b);
           O/parent_bootstrap_intervals.csv (05c)
Table A17  O/heterogeneity_tests.csv (04b)
Table A18  ownership records of the case companies; candidates screened in
           russia_analysis/processed/case_candidates_private.csv (01e)
O/model_failures.json and O/additional_failures.json list any model that
could not be estimated (empty when all were).

Folders
-------
source_paths.txt           Orbis files read by stage 00, relative to
                           ORBIS_UNPACKED and ORBIS_ARCHIVES
master_script/             master.do, the two stage 00 scripts,
                           06_paper_figures.py and helpers/ (shared Stata
                           programs, Orbis and SQL readers, name matching)
raw_data/                  extracts from Orbis
russia_analysis/           scripts/, processed/, tables/, logs/
other_countries_analysis/  scripts/, processed/, tables/ (by country
                           group), logs/
paper_figures/             Figures 1-4 and A1 (.pdf, .eps, .png)

Notes
-----
- Standard errors are clustered by foreign parent with G - 1 degrees of
  freedom; singletons are dropped.
- The bootstraps use fixed seeds, set in the R scripts.
