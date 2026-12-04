"""Registered location of the Russian companies of the study from the December 2021 SQL release (Contact_info).

Exports every Contact_info column whose name refers to a region, city or postcode for the 30,292 Russian companies.
Writes raw_data/russia/russia_location2021.tsv and its manifest."""
import sys
import json
import re
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import pandas as pd
from sql_io import Container, query, copy_ids, ids_table, columns, DATABASE

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'russia'
out = RAW / 'russia_location2021.tsv'
ids = set(pd.read_pickle(RAW / 'baseline_all_investor_audited.pkl').bvd)
t = time.time()
with Container():
    cols = columns('Contact_info')
    idcol = next(c for c in cols if re.search(r'bvd', c, re.I))
    keep = [c for c in cols if re.search(r'region|city|postcode|postal|nuts', c, re.I)
            and not re.search(r'phone|fax|mail|web', c, re.I)]
    print('Contact_info columns exported:', keep, flush=True)
    sel = ', '.join(f"REPLACE(REPLACE(CONVERT(nvarchar(400), c.[{k}]), CHAR(9), ' '), CHAR(10), ' ')" for k in keep)
    sql = ids_table(copy_ids(ids)) + f'SELECT c.[{idcol}], {sel} FROM dbo.Contact_info c JOIN #ids i ON c.[{idcol}] = i.bvd;'
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\t'.join(['bvd'] + keep) + '\n')
        f.flush()
        query(sql, out=f)
n = sum(1 for _ in open(out, encoding='utf-8')) - 1
info = dict(database=DATABASE, table='Contact_info', columns=keep, requested=len(ids), rows=n, seconds=round(time.time() - t))
(RAW / 'russia_location2021_manifest.json').write_text(json.dumps(info, indent=2))
print(info, flush=True)
