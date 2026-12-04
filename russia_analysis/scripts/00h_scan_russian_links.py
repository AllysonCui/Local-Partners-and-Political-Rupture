"""Russian companies with a foreign owner in the December 2021 ownership links (Links_2021, December 2025 release).

Full scan of Links_2021 for every row whose subsidiary is Russian. A Russian company counts as foreign-linked when any
of its rows dated up to 31 December 2021 (or undated) names a direct shareholder or a global ultimate owner (GUO 25 or
GUO 50) whose identifier does not begin with RU. The remaining Russian companies are the candidates for the comparison with
Russian-owned companies (00i_extract_history.py).
Writes raw_data/russia/links2021_RU.tsv (every Russian row, with manifest) and raw_data/russia/foreign_linked2021.txt."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import pandas as pd
from orbis_io import source, run_filter, manifest

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'russia'
RAW.mkdir(parents=True, exist_ok=True)
(RAW / 'ru_prefix.txt').write_text('RU\n')
src = source('links2021')
dest = RAW / 'links2021_RU.tsv'
last = run_filter(src, dest, 'prefixes', RAW / 'ru_prefix.txt', R / 'logs/scan_links2021_RU.log')
manifest(RAW / 'links2021_RU_manifest.json', src, dest, last)
cols = ['Subsidiary BvD ID', 'Shareholder BvD ID', 'Information date', 'GUO 25', 'GUO 50']
foreign, companies = set(), set()
for ch in pd.read_csv(dest, sep='\t', dtype=str, keep_default_na=False, quoting=3, usecols=cols, chunksize=2_000_000):
    companies.update(ch['Subsidiary BvD ID'])
    d = ch['Information date']
    ok = d.eq('') | d.str.len().ne(8) | d.le('20211231')
    for c in ['Shareholder BvD ID', 'GUO 25', 'GUO 50']:
        h = ch[c].str.strip()
        bvd = h.str.match(r'^[A-Z]{2}.')  # an identifier, not empty or 'n.a.'
        foreign.update(ch.loc[ok & bvd & ~h.str[:2].eq('RU'), 'Subsidiary BvD ID'])
(RAW / 'foreign_linked2021.txt').write_text('\n'.join(sorted(foreign)) + '\n')
print(f'Russian companies in Links_2021: {len(companies)} | foreign-linked: {len(foreign)}', flush=True)
