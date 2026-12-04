"""Revenue histories from the Orbis Industry-Global financial records (December 2025 release, USD format).

Writes to raw_data/russia/:
  financials_history_2005_2024.tsv.gz   every account from 2005 onward of the 30,292 Russian companies of the study
  domestic_financials_2013_2024.tsv.gz  accounts from 2013 onward of the other Russian companies that had positive
                                         twelve-month revenue in 2021 and are not foreign-linked in Links_2021
                                         (raw_data/russia/foreign_linked2021.txt, from 00h_scan_russian_links.py)
The financial file is sorted by BvD identifier, so only its Russian block is read."""
import sys
import gzip
import json
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import pandas as pd
from orbis_io import source

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'russia'
FIN = source('industry_financials_usd')
HEADER = b'bvd\tclosing_date\tmonths\tconsolidation\tcurrency\tusd_per_original\trevenue_usd\temployees\n'

foreign = {x.encode() for x in (RAW / 'foreign_linked2021.txt').read_text().split()}
universe = set(pd.read_pickle(RAW / 'baseline_all_investor_audited.pkl').bvd)
f15 = pd.read_csv(RAW / 'financials_2018_2024.tsv', sep='\t', dtype=str, usecols=[0])
sample = {x.encode() for x in universe | set(f15.iloc[:, 0])}
print('study companies', len(sample), '| foreign-linked Russian companies', len(foreign), flush=True)


def first_at(fh, size, key, lo=0):
    hi = size
    while hi - lo > 1 << 16:
        mid = (lo + hi) // 2
        fh.seek(mid)
        fh.readline()
        if fh.readline()[:len(key)] < key:
            lo = mid
        else:
            hi = mid
    fh.seek(lo)
    if lo:
        fh.readline()
    while True:
        pos = fh.tell()
        line = fh.readline()
        if not line or line[:len(key)] >= key:
            return pos


size = os.path.getsize(FIN)
n_s = n_d = 0
with open(FIN, 'rb') as fh:
    header = fh.readline().rstrip(b'\r\n').split(b'\t')
    need = {0: b'BvD ID number', 1: b'Consolidation code', 3: b'Closing date', 4: b'Number of months',
            9: b'Original currency', 10: b'Exchange rate from original currency', 36: b'Number of employees',
            37: b'Operating revenue (Turnover)'}
    for i, name in need.items():
        assert header[i].lstrip(b'\xef\xbb\xbf').strip() == name, (i, header[i], name)
    start, end = first_at(fh, size, b'RU'), first_at(fh, size, b'RV')
    out_s = gzip.open(RAW / 'financials_history_2005_2024.tsv.gz', 'wb', compresslevel=1)
    out_d = gzip.open(RAW / 'domestic_financials_2013_2024.tsv.gz', 'wb', compresslevel=1)
    out_s.write(HEADER)
    out_d.write(HEADER)
    cur, rows = None, []

    def flush():
        global n_s, n_d
        if cur is None:
            return
        if cur in sample:
            out_s.writelines(rows)
            n_s += 1
        elif cur not in foreign:
            pos21 = False
            for r in rows:
                q = r.split(b'\t')
                if q[1][:4] == b'2021' and q[2] == b'12' and q[6]:
                    try:
                        pos21 = pos21 or float(q[6]) > 0
                    except ValueError:
                        pass
            if pos21:
                out_d.writelines(rows)
                n_d += 1

    fh.seek(start)
    while fh.tell() < end:
        line = fh.readline()
        q = line.split(b'\t', 38)
        if q[0] != cur:
            flush()
            cur, rows = q[0], []
        year = q[3][:4]
        if year < b'2005' or not q[37] or (q[0] not in sample and year < b'2013'):
            continue
        rows.append(b'\t'.join((q[0], q[3], q[4], q[1], q[9], q[10], q[37], q[36])) + b'\n')
    flush()
    out_s.close()
    out_d.close()
info = dict(source=FIN, source_bytes=size, russian_block=[start, end], study_companies_with_accounts=n_s,
            domestic_companies=n_d)
(RAW / 'history_manifest.json').write_text(json.dumps(info, indent=2))
print(info, flush=True)
