"""Shared, conservative ownership bounds and byte-safe entity identities (Belarus, Hungary, Poland, Czechia, Romania).

GROUPS defines the two country groups, which are built separately."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def bounds(frame,prefix,text,numeric):
    n=pd.to_numeric(frame[numeric],errors='coerce');t=frame[text].fillna('').str.strip().str.upper()
    lo=n.copy();hi=n.copy();approx=t.str.startswith('+/-')|t.str.startswith('±')
    lo.loc[t.eq('NG')|t.str.startswith('<')|approx]=0
    hi.loc[t.eq('NG')]=.01
    hi.loc[t.isin(['WO','MO','CQP1','CQ+1'])|t.str.startswith('>')|approx]=100
    lo.loc[~lo.between(0,100)]=np.nan;hi.loc[~hi.between(0,100)]=np.nan
    frame[prefix+'lo']=lo;frame[prefix+'hi']=hi

def entities(path,ids,hosts,audit_path=None):
    # The 2021 export contains legacy-encoded names. Identity and country/type
    # are strictly ASCII, as in the Russian baseline normalizer. Names never
    # decide an entity match and are decoded separately for display only.
    records=[];bad=0;scanned=0;mismatches=[];legacy_names=0
    with Path(path).open('rb') as f:
        next(f)
        for line in f:
            scanned+=1;p=line.rstrip(b'\r\n').split(b'\t')
            if len(p)!=4:
                bad+=1
                if p[0].decode('ascii',errors='ignore') in ids:raise ValueError('Malformed required entity row')
                continue
            try:key,country,typ=(p[i].decode('ascii') for i in [0,2,3])
            except UnicodeDecodeError:
                bad+=1;continue
            if key[:2] in hosts and country and country!=key[:2]:mismatches.append((key,country))
            if key not in ids:continue
            try:name=p[1].decode('utf-8')
            except UnicodeDecodeError:name=p[1].decode('cp1252',errors='replace');legacy_names+=1
            records.append((key,name,country,typ))
    x=pd.DataFrame(records,columns=['id','name','country','entity_type']).drop_duplicates()
    g=x.groupby('id').agg(name=('name','first'),country=('country','first'),entity_type=('entity_type','first'),n_countries=('country','nunique'),n_types=('entity_type','nunique'))
    g.loc[g.n_countries.gt(1),'country']='';g.loc[g.n_types.gt(1),'entity_type']=''
    audit=dict(source=str(path),rows=scanned,malformed_rows=bad,required_identifiers=len(ids),matched_identifiers=len(g),legacy_name_rows=legacy_names,country_prefix_mismatches=mismatches)
    if audit_path:Path(audit_path).write_text(json.dumps(audit,indent=2))
    return g,audit


GROUPS = {
    'belarus_hungary': dict(hosts=['BY', 'HU'], currency={'BY': 'BYN', 'HU': 'HUF'}, names2025=True),
    'poland_czechia_romania': dict(hosts=['PL', 'CZ', 'RO'], currency={'PL': 'PLN', 'CZ': 'CZK', 'RO': 'RON'}, names2025=False),
}
