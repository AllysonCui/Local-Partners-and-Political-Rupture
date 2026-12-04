"""Step 2 of 2: extract raw_data/ from the unpacked Orbis files (ORBIS_UNPACKED, set in master.do).

Runs the extraction scripts in order. Each reads the unpacked files listed in source_paths.txt (never the archives)
or queries the restored December 2021 SQL database, and writes its extracts with a manifest to raw_data/.
Run master_script/unpack_archives.py --check first (this script does so itself).
Usage:  python3 master_script/extract_raw_data.py [--from STEP] [--only STEP ...]
Steps (in order):
  00a  Russia: 2021-2024 links, 2018-2024 Key financials and entity names of the 30,292 companies
  00b  identifier changes (June 2022 crosswalks)
  00c  2021 links of Belarus, Hungary, Poland, Czechia and Romania, and worldwide ultimate owners
  00d  company selectors of the five countries
  00e  entities (2021 and 2025), Industry-Global accounts and 2022-2024 links of the five countries
  00f  industry and incorporation dates of the five countries (SQL)
  00h  Russian rows of the 2021 links and the foreign-linked Russian companies
  00i  2005-2024 revenue histories of the study companies and 2013-2024 accounts of Russian-owned companies
  00j  industry codes of the Russian companies (SQL)
  00k  registered locations of the Russian companies (SQL)
Reads about two terabytes; expect several hours."""
import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [('00a', 'russia_analysis/scripts/00a_extract_russia.py', []),
         ('00b', 'other_countries_analysis/scripts/00b_identifier_changes.py', []),
         ('00c', 'other_countries_analysis/scripts/00c_scan_baseline_links.py', []),
         ('00d', 'other_countries_analysis/scripts/00d_selectors.py', []),
         ('00e', 'other_countries_analysis/scripts/00e_scan_entities_financials.py', ['--force']),
         ('00f', 'other_countries_analysis/scripts/00f_export_metadata.py', []),
         ('00h', 'russia_analysis/scripts/00h_scan_russian_links.py', []),
         ('00i', 'russia_analysis/scripts/00i_extract_history.py', []),
         ('00j', 'russia_analysis/scripts/00j_export_industry_codes.py', []),
         ('00k', 'russia_analysis/scripts/00k_export_location.py', [])]
p = argparse.ArgumentParser()
p.add_argument('--from', dest='start', default='00a')
p.add_argument('--only', action='append', default=[])
a = p.parse_args()
names = [s[0] for s in STEPS]
assert a.start in names and all(o in names for o in a.only), names
for d in ['raw_data/russia', 'raw_data/other_countries/extracts', 'raw_data/other_countries/belarus_hungary',
          'raw_data/other_countries/poland_czechia_romania']:
    (ROOT / d).mkdir(parents=True, exist_ok=True)
for f in ['russia_analysis', 'other_countries_analysis']:
    (ROOT / f / 'logs').mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(ROOT / 'master_script/unpack_archives.py'), '--check'], check=True)
log_path = ROOT / 'raw_data/extraction_log.json'
log = json.loads(log_path.read_text()) if log_path.exists() else {}
for step, script, args in STEPS:
    if (a.only and step not in a.only) or (not a.only and names.index(step) < names.index(a.start)):
        continue
    t = time.time()
    print(f'\n==== {step} {script}', flush=True)
    subprocess.run([sys.executable, str(ROOT / script), *args], cwd=ROOT, check=True)
    log[step] = dict(script=script, finished_utc=dt.datetime.now(dt.timezone.utc).isoformat(), seconds=round(time.time() - t))
    log_path.write_text(json.dumps(log, indent=2))
sys.path.insert(0, str(ROOT / 'master_script' / 'helpers'))
from orbis_io import portable  # noqa: E402
portable(ROOT / 'raw_data')
print('\nraw_data/ is complete.', flush=True)
