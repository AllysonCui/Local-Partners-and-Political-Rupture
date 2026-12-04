"""Four-digit NACE Rev. 2 core codes of Russian companies from the December 2021 SQL release (Industry_classifications).

Companies: the 30,292 Russian companies of the study and the candidate Russian-owned companies in
raw_data/russia/domestic_financials_2013_2024.tsv.gz (00i_extract_history.py).
Writes raw_data/russia/russia_nace2021.tsv (bvd, nace) and its manifest."""
import sys
import gzip
import json
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import pandas as pd
from sql_io import Container, query, copy_ids, ids_table, DATABASE

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'russia'
out = RAW / 'russia_nace2021.tsv'
ids = set(pd.read_pickle(RAW / 'baseline_all_investor_audited.pkl').bvd)
with gzip.open(RAW / 'domestic_financials_2013_2024.tsv.gz', 'rt') as f:
    next(f)
    ids |= {line.split('\t', 1)[0] for line in f}
print('companies requested:', len(ids), flush=True)
t = time.time()
with Container():
    inside = copy_ids(ids)
    sql = (ids_table(inside) +
           "SELECT c.BvD_ID_number, LTRIM(RTRIM(CONVERT(nvarchar(20), c.NACE_Rev_2_Core_code_4_digits)))\n"
           "FROM dbo.Industry_classifications c JOIN #ids i ON c.BvD_ID_number = i.bvd\n"
           "WHERE c.NACE_Rev_2_Core_code_4_digits IS NOT NULL;")
    with open(out, 'w', encoding='utf-8') as f:
        f.write('bvd\tnace\n')
        f.flush()
        query(sql, out=f, width=200)
d = pd.read_csv(out, sep='\t', dtype=str)
assert not d.bvd.duplicated().any()
info = dict(database=DATABASE, table='Industry_classifications', requested=len(ids), rows=len(d), seconds=round(time.time() - t))
(RAW / 'russia_nace2021_manifest.json').write_text(json.dumps(info, indent=2))
print(info, flush=True)
