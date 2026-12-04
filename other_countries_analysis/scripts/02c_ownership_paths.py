"""Belarus and Hungary: apply the Russian strict domestic-replacement rule to the 2022-2024 links.
No missing link or filing is treated as an exit. No Russian case overrides apply.
Writes processed/belarus_hungary/annual_exit_classifications.csv, ownership_paths.csv, successors.csv, and audit tables
to logs/belarus_hungary/.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'master_script'/'helpers'))
import json
import numpy as np
import pandas as pd
from country_utils import bounds
OC=Path(__file__).resolve().parents[1];RAW=OC.parent/'raw_data'/'other_countries'/'belarus_hungary';P=OC/'processed'/'belarus_hungary';T=OC/'logs'/'belarus_hungary'
T.mkdir(parents=True,exist_ok=True)
assert json.loads((RAW/'later_inputs_ready.json').read_text())['all_three_snapshots_complete']
c=pd.read_csv(P/'country_roster.csv');local=pd.read_csv(P/'local_control_audit.csv')
ent=pd.read_csv(RAW/'entity_lookup2025_paths.csv',dtype=str,keep_default_na=False).set_index('id')
country=ent.country.to_dict();names=ent.name.to_dict();types=ent.entity_type.to_dict();hosts=c.set_index('bvd').host.to_dict()
invalid={'','XX','ZZ','WW','II','YY'}
base=pd.read_csv(P/'baseline_direct_links.csv');base=base[base.valid&base.country.ne(base.host)&(base.dlo.gt(0)|base.tlo.gt(0))]
original=base.groupby('bvd').holder.agg(set).to_dict()
rows=[];successors=[]
for year in [2022,2023,2024]:
    z=pd.read_csv(RAW/f'links_{year}.tsv',sep='\t',dtype=str,keep_default_na=False,quoting=3).rename(columns={'Subsidiary BvD ID':'bvd','Shareholder BvD ID':'holder','Information date':'date','Type of relation':'relation'})
    z['date_valid']=pd.to_datetime(z.date.where(z.date.str.fullmatch(r'\d{8}')),format='%Y%m%d',errors='coerce')
    z=z[z.date_valid.isna()|z.date_valid.le(f'{year}-12-31')].copy();z['recent']=z.date_valid.ge('2022-01-01');z['host']=z.bvd.map(hosts)
    for prefix,label in [('d','Direct'),('t','Total')]:bounds(z,prefix,label+' %',label+' % (only figures)')
    g=z[z.relation.eq('SHH')].groupby(['bvd','holder']).agg(dlo=('dlo','max'),dhi=('dhi','min'),tlo=('tlo','max'),thi=('thi','min')).reset_index()
    for prefix in ['d','t']:
        g[prefix+'conflict']=g[prefix+'lo'].gt(g[prefix+'hi']);g.loc[g[prefix+'conflict'],[prefix+'lo',prefix+'hi']]=np.nan
    g['direct_sum']=g.bvd.map(g[g.bvd.ne(g.holder)].groupby('bvd').dlo.sum(min_count=1));g['coherent']=g.direct_sum.le(100.01)
    g['host']=g.bvd.map(hosts);g['country']=g.holder.map(country);g['valid']=g.country.notna()&~g.country.isin(invalid)
    g['aggregate']=g.holder.map(types).eq('Z')|g.holder.str.match(r'^(BY|HU)\*Z')|g.holder.map(names).fillna('').str.upper().str.startswith(('OTHER ','UNNAMED ','UNKNOWN ','PUBLIC ('))
    d=z[z.relation.eq('SHH')&z.recent&z.dlo.gt(0)];p=z[z.relation.eq('SHH')&z.recent&(z.dlo.gt(0)|z.tlo.gt(0))]
    direct_pairs=set(zip(d.bvd,d.holder));positive_pairs=set(zip(p.bvd,p.holder))
    focal_dates=p.groupby(['bvd','holder']).date_valid.max().to_dict()
    present=z.groupby('bvd').holder.agg(set).to_dict();guo=z[z.relation.eq('GUO 50')];guos=guo.groupby('bvd').holder.agg(set).to_dict()
    recent_guo=set(guo.loc[guo.recent&guo.holder.map(country).eq(guo.host),'bvd'])
    status={};current={}
    for b,a in g.groupby('bvd',sort=False):
        host=hosts[b];pos=a[a.dlo.gt(0)&a.holder.ne(b)];dom=pos[pos.country.eq(host)];foreign=a[a.valid&a.country.ne(host)]
        sid=set(dom.holder);pdids=set(pos.holder)
        exact=bool(len(dom)>0 and abs(dom.dlo.sum()-100)<.011 and pos.coherent.all() and dom.dlo.eq(dom.dhi).all())
        recent=bool(sid and all((b,h)in direct_pairs for h in sid));domguo=bool(guos.get(b))and{country.get(h,'')for h in guos[b]}=={host}
        foreignpos=int((foreign.dlo.gt(0)|foreign.tlo.gt(0)).sum());unsized=int((foreign.dlo.isna()&foreign.tlo.isna()).sum());unknown=int((~a.valid).sum())
        oldpresent=len(present.get(b,set())&original.get(b,set()))
        candidate=exact and recent and domguo and b in recent_guo and oldpresent==0 and foreignpos==0 and unsized==0 and unknown==0 and not dom['aggregate'].any()
        complete=bool(len(pos)>0 and abs(pos.dlo.sum()-100)<.011 and pos.dlo.eq(pos.dhi).all() and pos.coherent.all() and not a.dconflict.any() and not pos['aggregate'].any() and all((b,h)in direct_pairs for h in pdids) and not(a.dlo.isna()&a.tlo.isna()).any())
        status[b]=dict(candidate=candidate,company_covered=True,domestic_direct_total=dom.dlo.sum(),foreign_positive_links=foreignpos,foreign_unsized_links=unsized,unknown_country_links=unknown,original_foreign_holders_still_present=oldpresent,successor_ids='|'.join(sorted(sid)),successor_names='|'.join(names.get(h,'')for h in sorted(sid)),complete_successor_coverage=complete)
        current[b]={r.holder:(r.dlo,r.dhi)for r in pos.itertuples()if(b,r.holder)in direct_pairs and r.coherent}
    annual=[]
    for rec in c[['bvd','parent','host','comparison_ok','owned','whole_v2','classification','nace2','parent_country']].to_dict('records'):
        b=rec['bvd'];parent=rec['parent'];st=status.get(b,{})
        positive=(b,parent)in positive_pairs;parent_present=parent in present.get(b,set());strict=bool(st.get('candidate',False)and not parent_present)
        assert not(positive and strict)
        outcome=0. if positive else 1. if strict else np.nan
        state='Positive original foreign holding'if positive else'Strict domestic replacement'if strict else'Unresolved annual status'
        annual.append(dict(**rec,year=year,exit=outcome,exit_state=state,positive_foreign_evidence=positive,focal_latest_positive_date=focal_dates.get((b,parent),pd.NaT),parent_present=parent_present,strict_domestic_replacement=strict,**{k:v for k,v in st.items()if k!='candidate'}))
    aa=pd.DataFrame(annual);rows.append(aa)
    if year==2024:
        lg={b:a for b,a in local[local.independent_domestic].groupby('bvd')}
        for rec in aa[aa.exit.eq(1)].to_dict('records'):
            b=rec['bvd'];grp=lg.get(b);cur=current.get(b,{})
            for threshold in ['10','any']:
                old=grp[grp.independent10]if grp is not None and threshold=='10'else grp
                oldids=set()if old is None else set(old.holder);retained=oldids&set(cur)
                increased=set()if old is None else{r.holder for r in old.itertuples()if r.holder in retained and pd.notna(r.dhi)and cur[r.holder][0]>r.dhi+.01}
                complete=rec.get('complete_successor_coverage',False)==True
                retained_flag=1. if retained else 0. if complete or not oldids else np.nan
                inc_flag=1. if increased else 0. if(complete and all(pd.notna(v)for v in([]if old is None else old.dhi)))or not oldids else np.nan
                successors.append(dict(bvd=b,host=rec['host'],owned=rec['owned'],comparison_ok=rec['comparison_ok'],threshold=threshold,baseline_holders=len(oldids),retained=retained_flag,increased=inc_flag,retained_ids='|'.join(sorted(retained)),increased_ids='|'.join(sorted(increased)),complete_coverage=complete))
    print('CLASSIFIED',year,aa.groupby(['host','classification','exit'],dropna=False).size().to_string(),flush=True)
a=pd.concat(rows,ignore_index=True);a.to_csv(P/'annual_exit_classifications.csv',index=False)
a['focal_evidence_year']=pd.to_datetime(a.focal_latest_positive_date).dt.year
a[a.comparison_ok.eq(1)&a.positive_foreign_evidence].groupby(['host','owned','year','focal_evidence_year']).size().rename('firms').reset_index().to_csv(T/'focal_record_dates.csv',index=False)
w=a.pivot(index='bvd',columns='year',values='exit');w['resolved_all']=w[[2022,2023,2024]].notna().all(axis=1)
w['reversal']=(w[2022].eq(1)&(w[2023].eq(0)|w[2024].eq(0)))|(w[2023].eq(1)&w[2024].eq(0));w['cohort']=-1
eligible=w.resolved_all&~w.reversal;w.loc[eligible,'cohort']=0
for y in [2024,2023,2022]:w.loc[eligible&w[y].eq(1),'cohort']=y
w['any_exit']=w[[2022,2023,2024]].eq(1).any(axis=1);w['path_label']=w.cohort.map({0:'Stayed through 2024',2022:'Exit recorded 2022',2023:'Exit recorded 2023',2024:'Exit recorded 2024',-1:'Unresolved'})
w.reset_index().to_csv(P/'ownership_paths.csv',index=False)
joined=c.merge(w.reset_index(),on='bvd',validate='one_to_one');joined.groupby(['host','classification','path_label']).size().rename('firms').reset_index().to_csv(T/'ownership_path_counts.csv',index=False)
a.groupby(['host','classification','year']).agg(firms=('bvd','size'),classified=('exit','count'),exits=('exit','sum'),positive_holding=('positive_foreign_evidence','sum')).reset_index().to_csv(T/'annual_exit_counts.csv',index=False)
su=pd.DataFrame(successors,columns=['bvd','host','owned','comparison_ok','threshold','baseline_holders','retained','increased','retained_ids','increased_ids','complete_coverage']);su.to_csv(P/'successors.csv',index=False)
if len(su):su.groupby(['host','comparison_ok','owned','threshold']).agg(exits=('bvd','size'),retention_classified=('retained','count'),retained=('retained','sum'),increase_classified=('increased','count'),increased=('increased','sum')).reset_index().to_csv(T/'successor_counts.csv',index=False)
(T/'path_validation.json').write_text(json.dumps(dict(annual_rows=len(a),firms=len(c),absence_imputed_as_exit=0,russian_public_case_overrides_applied=0,reversals=int(w.reversal.sum()),fully_resolved=int(w.resolved_all.sum())),indent=2))
