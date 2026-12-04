"""For each country group: the companies with a foreign shareholder of at least 10 percent in December 2021, their
baseline links, the identities needed from the entity files, and the ultimate owner of each needed identity."""
import sys
import json
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import duckdb
import pandas as pd
from country_utils import GROUPS

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'other_countries'
changes = pd.read_csv(RAW / 'identifier_changes.csv', dtype=str, keep_default_na=False)
for group, spec in GROUPS.items():
    G = RAW / group
    assert json.loads((G / 'links2021_complete_manifest.json').read_text())['full_file_scanned']
    db = duckdb.connect(str(Path(tempfile.mkdtemp()) / 'engineering.duckdb'))
    db.execute("SET memory_limit='3GB'; SET threads=2")
    q = """SELECT * FROM read_csv(?,delim='\t',header=true,all_varchar=true,quote='',escape='',nullstr='')"""
    db.execute('CREATE OR REPLACE TABLE base_raw AS ' + q, [[str(G / 'links2021_complete.tsv')]])
    db.execute("""CREATE OR REPLACE TABLE potential AS SELECT DISTINCT "Subsidiary BvD ID" bvd FROM base_raw WHERE "Type of relation"='SHH' AND substr("Shareholder BvD ID",1,2)<>substr("Subsidiary BvD ID",1,2) AND coalesce(CASE WHEN try_cast("Direct % (only figures)" AS DOUBLE) BETWEEN 0 AND 100 THEN try_cast("Direct % (only figures)" AS DOUBLE) END,CASE WHEN try_cast("Total % (only figures)" AS DOUBLE) BETWEEN 0 AND 100 THEN try_cast("Total % (only figures)" AS DOUBLE) END) BETWEEN 10 AND 100""")
    db.execute("""CREATE OR REPLACE TABLE base_country_links AS SELECT * FROM base_raw WHERE "Subsidiary BvD ID" IN (SELECT bvd FROM potential)""")
    db.execute("""CREATE OR REPLACE TABLE needed_initial AS SELECT bvd id FROM potential UNION SELECT "Shareholder BvD ID" FROM base_country_links UNION SELECT "GUO 50" FROM base_country_links""")
    db.execute("COPY (SELECT id FROM needed_initial WHERE id IS NOT NULL AND id<>'' ORDER BY id) TO ? (HEADER false)", [str(G / 'needed_initial.txt')])
    db.execute("COPY (SELECT bvd FROM potential ORDER BY bvd) TO ? (HEADER false)", [str(G / 'potential_company_ids.txt')])
    db.execute("COPY base_country_links TO ? (HEADER true,DELIMITER '\t',QUOTE '',ESCAPE '')", [str(G / 'baseline_potential_links.tsv')])
    db.execute("CREATE OR REPLACE TABLE guo_relevant AS SELECT bvd,count(DISTINCT guo) n_guo,min(guo) guo21 FROM read_csv(?,delim='\t',header=true,all_varchar=true,quote='',escape='') WHERE bvd IN (SELECT id FROM needed_initial) GROUP BY bvd", [str(RAW / 'global_guo2021.tsv')])
    db.execute('COPY guo_relevant TO ? (HEADER true)', [str(G / 'guo_lookup2021.csv')])
    ids = set((G / 'needed_initial.txt').read_text().splitlines()) | set(x[0] for x in db.execute('SELECT guo21 FROM guo_relevant WHERE n_guo=1').fetchall())
    aliases = set(changes.loc[changes.old_id.isin(ids), 'new_id']) | set(changes.loc[changes.new_id.isin(ids), 'old_id'])
    ids |= aliases
    ids.discard('')
    (G / 'prefixes.txt').write_text('\n'.join(spec['hosts']) + '\n' + '\n'.join(sorted(ids)) + '\n')
    (G / 'entity_selection_manifest.json').write_text(json.dumps(dict(needed_identifiers=len(ids), selection='Full host prefixes plus all required foreign identities and official historical aliases.', global_guo_scan_complete=True), indent=2))
    print(group, 'potential', db.execute('SELECT substr(bvd,1,2),count(*) FROM potential GROUP BY 1').fetchall(), 'entity selector', len(ids), flush=True)
