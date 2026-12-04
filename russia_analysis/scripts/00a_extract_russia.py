"""Extract the Russian source files in raw_data/russia/ from the Orbis historical release of December 2025.

Run by master_script/extract_raw_data.py. Reads the unpacked files listed in source_paths.txt. The company universe is the 30,292 Russian companies in
raw_data/russia/baseline_all_investor_audited.pkl.

Writes to raw_data/russia/:
  links_2021.tsv ... links_2024.tsv  every row of Links_YYYY whose subsidiary is in the universe
  financials_2018_2024.tsv           Key financials rows for the universe with a closing date in 2018-2024
  entities.tsv                       name, country and type of every subsidiary or shareholder in the links extracts
  entities_extraction.json           provenance of entities.tsv
"""
import sys
import json
import time
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import pandas as pd
from orbis_io import source, run_filter

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'russia'
LOGS = R / 'logs'
FIN_COLS = ['BvD ID number', 'Consolidation code', 'Closing date', 'Number of months', 'Original units', 'Original currency',
            'Exchange rate from original currency', 'Operating revenue (Turnover)', 'Estimated operating revenue']

ids = sorted(set(pd.read_pickle(RAW / 'baseline_all_investor_audited.pkl').bvd))
work = Path(tempfile.mkdtemp())
(work / 'ids.txt').write_text('\n'.join(ids) + '\n')
print('companies in the universe:', len(ids), flush=True)

linked = set()
for year in [2021, 2022, 2023, 2024]:
    start = time.time()
    dest = RAW / f'links_{year}.tsv'
    run_filter(source(f'links{year}'), dest, 'ids', work / 'ids.txt', LOGS / f'extract_links{year}.log')
    z = pd.read_csv(dest, sep='\t', dtype=str, keep_default_na=False, quoting=3, usecols=['Subsidiary BvD ID', 'Shareholder BvD ID'])
    linked |= set(z['Subsidiary BvD ID']) | set(z['Shareholder BvD ID'])
    print(f'links {year}: {len(z)} rows ({time.time() - start:.0f}s)', flush=True)
linked.discard('')

start = time.time()
tmp = work / 'key_financials.tsv'
run_filter(source('key_financials'), tmp, 'ids', work / 'ids.txt', LOGS / 'extract_financials.log')
f = pd.read_csv(tmp, sep='\t', dtype=str, keep_default_na=False, quoting=3, usecols=FIN_COLS)[FIN_COLS]
f = f[f['Closing date'].str[:4].isin([str(y) for y in range(2018, 2025)])]
f.to_csv(RAW / 'financials_2018_2024.tsv', sep='\t', index=False)
print(f'financials: {len(f)} rows ({time.time() - start:.0f}s)', flush=True)

start = time.time()
(work / 'linked.txt').write_text('\n'.join(sorted(linked)) + '\n')
src = source('entities2025')
last = run_filter(src, RAW / 'entities.tsv', 'ids', work / 'linked.txt', LOGS / 'extract_entities.log')
kept = sum(1 for _ in open(RAW / 'entities.tsv', 'rb')) - 1
meta = dict(source=src, size=Path(src).stat().st_size, checksum_verified=True, verification=last, kept=kept,
            selected_ids=len(linked), seconds=time.time() - start)
(RAW / 'entities_extraction.json').write_text(json.dumps(meta, indent=2))
print('entities:', meta, flush=True)
