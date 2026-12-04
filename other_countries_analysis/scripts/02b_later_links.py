"""Belarus and Hungary: the 2022-2024 ownership links of the roster companies and every identity needed to classify exits.
Writes raw/belarus_hungary/links_2022.tsv ... links_2024.tsv and entity_lookup2025_paths.csv."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'master_script'/'helpers'))
import json,subprocess
import duckdb,pandas as pd
from country_utils import entities,GROUPS
from orbis_io import source,run_filter,portable
OC=Path(__file__).resolve().parents[1];RAW=OC.parent/'raw_data'/'other_countries'/'belarus_hungary';X=OC.parent/'raw_data'/'other_countries'/'extracts';P=OC/'processed'/'belarus_hungary'
HOSTS=GROUPS['belarus_hungary']['hosts']
c=pd.read_csv(P/'country_roster.csv',dtype=str)
db=duckdb.connect();db.execute("SET memory_limit='2GB';SET threads=2");db.register('companies',c[['bvd']])
ids=set(c.bvd)|set(c.parent)
for y in [2022,2023,2024]:
    m=json.loads((X/f'links{y}_BY_HU_manifest.json').read_text());assert m['full_file_scanned']
    db.execute('''CREATE OR REPLACE TABLE annual AS SELECT f.* FROM read_csv(?,delim='\t',header=true,all_varchar=true,quote='',escape='',nullstr='') f JOIN companies c ON c.bvd=f."Subsidiary BvD ID"''',[str(X/f'links{y}_BY_HU.tsv')])
    db.execute("COPY annual TO ? (HEADER true,DELIMITER '\t',QUOTE '')",[str(RAW/f'links_{y}.tsv')])
    ids|=set(v[0]for v in db.execute('SELECT DISTINCT "Shareholder BvD ID" FROM annual WHERE "Shareholder BvD ID" IS NOT NULL').fetchall())
    report=dict(year=y,companies=c.bvd.nunique(),records=db.execute('SELECT count(*)FROM annual').fetchone()[0],full_source_scanned=True)
    (RAW/f'annual_extract_{y}.json').write_text(json.dumps(report,indent=2));print(report,flush=True)
assert json.loads((X/'entities2025_manifest.json').read_text())['full_file_scanned']
e,_=entities(X/'entities2025.tsv',ids,HOSTS)
missing=sorted(ids-set(e.index));(RAW/'later_missing_ids.txt').write_text('\n'.join(missing)+'\n')
if missing:
    src=source('entities2025')
    dest=X/'entities2025_later_identities.tsv'
    run_filter(src,dest,'ids',RAW/'later_missing_ids.txt',OC/'logs/scan_later_identities.log')
    extra,_=entities(dest,set(missing),HOSTS);e=pd.concat([e,extra]);assert e.index.is_unique
    (RAW/'later_identities_complete_manifest.json').write_text(json.dumps(dict(source=src,source_bytes=Path(src).stat().st_size,requested_ids=len(missing),matched_ids=len(extra),full_file_scanned=True),indent=2))
e.index.name='id';e.reset_index().to_csv(RAW/'entity_lookup2025_paths.csv',index=False)
(RAW/'later_inputs_ready.json').write_text(json.dumps(dict(needed_ids=len(ids),matched_ids=len(e),missing_ids=len(ids-set(e.index)),all_three_snapshots_complete=True),indent=2))
portable(RAW)
print('LATER INPUTS READY',len(ids),len(e),flush=True)
