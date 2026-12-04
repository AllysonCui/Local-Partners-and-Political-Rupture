"""Official BvD identifier changes (old ID, new ID) from the three crosswalk files in the June 2022 documentation.
Writes raw_data/other_countries/identifier_changes.csv, used to match renamed identifiers exactly (never by company name)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import pandas as pd
from orbis_io import source

R = Path(__file__).resolve().parents[1]
parts = [pd.read_csv(p, sep='\t', dtype=str, keep_default_na=False, quoting=3, usecols=['Old ID', 'New ID'])
         for p in source('identifier_crosswalk')]
x = pd.concat(parts, ignore_index=True).drop_duplicates().rename(columns={'Old ID': 'old_id', 'New ID': 'new_id'})
(R.parent / 'raw_data' / 'other_countries').mkdir(exist_ok=True)
x.to_csv(R.parent / 'raw_data/other_countries/identifier_changes.csv', index=False)
print('identifier changes:', len(x), flush=True)
