"""Annual exit classifications 2022-2024, ownership paths, successor evidence and the core revenue panel."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from pathlib import Path
import sys,json
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parents[1]/'processed'; ROOT=R.parent; OLD=ROOT.parent/'raw_data'/'russia'
from ownership_utils import bounds
from dta import save_dta

def annual(year):
 z=pd.read_csv(OLD/f'links_{year}.tsv',sep='\t',dtype=str,keep_default_na=False,quoting=3).rename(columns={
 'Subsidiary BvD ID':'bvd','Shareholder BvD ID':'holder','Information date':'date','Type of relation':'relation'})
 z['date_valid']=pd.to_datetime(z.date.where(z.date.str.fullmatch(r'\d{8}')),format='%Y%m%d',errors='coerce')
 z=z[z.date_valid.isna()|z.date_valid.le(f'{year}-12-31')].copy()
 for pre,label in [('d','Direct'),('t','Total')]:bounds(z,pre,label+' %',label+' % (only figures)')
 z['recent']=z.date_valid.ge('2022-01-01')
 g=z[z.relation.eq('SHH')].groupby(['bvd','holder']).agg(dlo=('dlo','max'),dhi=('dhi','min'),tlo=('tlo','max'),thi=('thi','min')).reset_index()
 for pre in ['d','t']:
  g[pre+'conflict']=g[pre+'lo'].gt(g[pre+'hi'])
  g.loc[g[pre+'conflict'],[pre+'lo',pre+'hi']]=np.nan
 g['direct_sum']=g.bvd.map(g[g.bvd.ne(g.holder)].groupby('bvd').dlo.sum(min_count=1))
 g['coherent']=g.direct_sum.le(100.01)
 return z,g

assert json.loads((OLD/'entities_extraction.json').read_text())['checksum_verified']
e=pd.read_csv(OLD/'entities.tsv',sep='\t',dtype=str,keep_default_na=False,quoting=3);e.columns=['id','name','country','type']
assert e.id.is_unique
country=e.set_index('id').country.to_dict();names=e.set_index('id').name.to_dict();types=e.set_index('id').type.to_dict()
invalid={'','XX','ZZ','WW','II','YY'}
c=pd.read_pickle(R/'rosters_private.pkl');l=pd.read_pickle(R/'local_holders_private.pkl')
c['company_name']=c.bvd.map(names).fillna(c.company_name);c['parent_name']=c.parent.map(names).fillna('')
be=pd.read_csv(OLD/'entity_lookup_private.csv',dtype=str,keep_default_na=False).set_index('id').country.to_dict()
_,base=annual(2021);base['country']=base.holder.map(be)
base['valid']=base.country.notna()&~base.country.isin(invalid)
original=base[base.valid&base.country.ne('RU')&(base.dlo.gt(0)|base.tlo.gt(0))].groupby('bvd').holder.agg(set).to_dict()
reviewed=pd.read_csv(OLD/'reviewed_focal_roster_private.csv').set_index('bvd').parent.to_dict()
verified={'RU36900802','RU69072579','RU86546168'}
allrows=[];successors=[]
for year in [2022,2023,2024]:
 z,g=annual(year)
 g['country']=g.holder.map(country);g['valid']=g.country.notna()&~g.country.isin(invalid)
 g['aggregate']=g.holder.map(types).eq('Z')|g.holder.str.startswith('RU*Z')|g.holder.map(names).fillna('').str.upper().str.startswith(('OTHER ','UNNAMED ','UNKNOWN ','PUBLIC ('))
 d=z[z.relation.eq('SHH')&z.recent&z.dlo.gt(0)];p=z[z.relation.eq('SHH')&z.recent&(z.dlo.gt(0)|z.tlo.gt(0))]
 direct_pairs=set(zip(d.bvd,d.holder));positive_pairs=set(zip(p.bvd,p.holder))
 present=z.groupby('bvd').holder.agg(set).to_dict()
 guo=z[z.relation.eq('GUO 50')];guos=guo.groupby('bvd').holder.agg(set).to_dict()
 recent_guo=set(guo.loc[guo.recent&guo.holder.map(country).eq('RU'),'bvd'])
 stats={};current={}
 for b,a in g.groupby('bvd',sort=False):
  pos=a[a.dlo.gt(0)&a.holder.ne(b)];local=pos[pos.country.eq('RU')];f=a[a.valid&a.country.ne('RU')]
  sid=set(local.holder);pdids=set(pos.holder)
  exact=bool(len(local)>0 and abs(local.dlo.sum()-100)<.011 and pos.coherent.all() and local.dlo.eq(local.dhi).all())
  recent=bool(sid and all((b,h) in direct_pairs for h in sid))
  domguo=bool(guos.get(b)) and {country.get(h,'') for h in guos[b]}=={'RU'}
  foreignpos=int((f.dlo.gt(0)|f.tlo.gt(0)).sum());unsized=int((f.dlo.isna()&f.tlo.isna()).sum());unknown=int((~a.valid).sum())
  oldpresent=len(present.get(b,set())&original.get(b,set()))
  candidate=exact and recent and domguo and b in recent_guo and oldpresent==0 and foreignpos==0 and unsized==0 and unknown==0 and not local['aggregate'].any()
  complete=bool(len(pos)>0 and abs(pos.dlo.sum()-100)<.011 and pos.dlo.eq(pos.dhi).all() and pos.coherent.all() and not a.dconflict.any() and not pos['aggregate'].any() and all((b,h) in direct_pairs for h in pdids) and not (a.dlo.isna()&a.tlo.isna()).any())
  stats[b]=dict(candidate=candidate,company_covered=True,domestic_direct_total=local.dlo.sum(),foreign_positive_links=foreignpos,
   foreign_unsized_links=unsized,unknown_country_links=unknown,original_foreign_holders_still_present=oldpresent,
   successor_ids='|'.join(sorted(sid)),successor_names='|'.join(names.get(h,'') for h in sorted(sid)),complete_successor_coverage=complete)
  current[b]={row.holder:(row.dlo,row.dhi) for row in pos.itertuples() if (b,row.holder) in direct_pairs and row.coherent}
 rows=[]
 for rec in c[['population','bvd','parent','comparison','independent10','whole_v2','nace2','parent_country']].to_dict('records'):
  b=rec['bvd'];parent=rec['parent'];st=stats.get(b,{})
  positive=(b,parent) in positive_pairs;parent_present=parent in present.get(b,set())
  strict=bool(st.get('candidate',False) and not parent_present)
  same=reviewed.get(b)==parent
  if b=='RU97927459':exit=np.nan;state='Conflicting historical ownership'
  elif same and b=='RU97274709':exit=np.nan;state='Group separation'
  elif same and b=='RU71216169' and not positive:exit=np.nan;state='Known indirect interest; unresolved'
  elif same and b in verified:exit=1.;state='Corporate-corroborated disposal'
  elif positive:exit=0.;state='Positive original foreign holding'
  elif strict:exit=1.;state='Strict domestic replacement'
  else:exit=np.nan;state='Unresolved annual status'
  assert not (positive and strict)
  rows.append(dict(**rec,year=year,exit=exit,exit_state=state,positive_foreign_evidence=positive,parent_present=parent_present,strict_domestic_replacement=strict,**{k:v for k,v in st.items() if k!='candidate'}))
 a=pd.DataFrame(rows);allrows.append(a)
 if year==2024:
  locgroups={(pop,b):grp for (pop,b),grp in l[l.independent_domestic].groupby(['population','bvd'])}
  for rec in a[a.exit.eq(1)].to_dict('records'):
   b=rec['bvd'];pop=rec['population'];grp=locgroups.get((pop,b));cur=current.get(b,{})
   for threshold in ['10','any']:
    old=grp[grp.independent10] if grp is not None and threshold=='10' else grp
    oldids=set() if old is None else set(old.holder)
    retained=oldids&set(cur)
    increased=set() if old is None else {row.holder for row in old.itertuples() if row.holder in retained and pd.notna(row.hi) and cur[row.holder][0]>row.hi+.01}
    complete=rec.get('complete_successor_coverage',False)==True
    retained_flag=1. if retained else 0. if complete or not oldids else np.nan
    inc_flag=1. if increased else 0. if complete and all(pd.notna(v) for v in ([] if old is None else old.hi)) or not oldids else np.nan
    successors.append(dict(population=pop,bvd=b,parent=rec['parent'],comparison=rec['comparison'],threshold=threshold,
     baseline_holders=len(oldids),retained=retained_flag,increased=inc_flag,retained_ids='|'.join(sorted(retained)),increased_ids='|'.join(sorted(increased)),complete_coverage=complete))
 print('CLASSIFIED',year,a.groupby(['population','comparison','exit'],dropna=False).size().to_string(),flush=True)

a=pd.concat(allrows,ignore_index=True);a.to_csv(R/'annual_exit_classifications_private.csv',index=False)
w=a.pivot(index=['population','bvd'],columns='year',values='exit')
w['resolved_all']=w[[2022,2023,2024]].notna().all(axis=1)
w['reversal']=(w[2022].eq(1)&(w[2023].eq(0)|w[2024].eq(0)))|(w[2023].eq(1)&w[2024].eq(0))
w['cohort']=-1
eligible=w.resolved_all&~w.reversal
w.loc[eligible,'cohort']=0
for year in [2024,2023,2022]:w.loc[eligible&w[year].eq(1),'cohort']=year
w['any_exit']=w[[2022,2023,2024]].eq(1).any(axis=1)
w['path_label']=w.cohort.map({0:'Stayed through 2024',2022:'Exit recorded 2022',2023:'Exit recorded 2023',2024:'Exit recorded 2024',-1:'Unresolved'})
w['contribution_group']=np.where(w.cohort.eq(-1),np.where(w.any_exit,'Unresolved with some exit evidence','Unresolved without exit evidence'),w.path_label)
w=w.reset_index();w.to_csv(R/'ownership_paths_private.csv',index=False)
c=c.merge(w,on=['population','bvd'],validate='one_to_one');c.to_pickle(R/'companies_private.pkl')
prior=pd.read_pickle(OLD/'baseline_all_investor_audited.pkl')[['bvd','stayer']]
check=c[c.population.eq('all')].merge(prior,on='bvd')
assert check.cohort.eq(0).eq(check.stayer).all()
su=pd.DataFrame(successors);su.to_csv(R/'successors_private.csv',index=False)
fin=pd.read_pickle(R/'financial_panel_private.pkl')
fin=fin[['bvd','year','revenue_rubm','revenue_usdm','log_rub','ihs_rub','zero_rev','sign2021']]
p=pd.concat([g.merge(fin,on='bvd',validate='one_to_many') for _,g in c.groupby('population')],ignore_index=True)
p=p.merge(a[['population','bvd','year','exit']],on=['population','bvd','year'],how='left',validate='one_to_one')
p['owned']=p.independent10.astype(int);p['post']=p.year.gt(2021).astype(int)
p['comparison_ok']=(p.independent10.eq(1)|p.whole_v2.eq(1)).astype(int)
p['classified']=p.exit.notna().astype(int)
p['known_2022_influence']=p.bvd.isin(['RU74654314','RU06254380','RU14042634']).astype(int)
cols=['population','bvd','parent','parent_country','nace2','year','owned','whole_v2','comparison_ok','post','log_rub','ihs_rub','revenue_rubm','revenue_usdm','zero_rev','sign2021','cohort','any_exit','contribution_group','exit','classified','known_2022_influence']
out=p[cols].copy()
for col in ['nace2','parent_country']:out[col]=out[col].fillna('Unknown').astype(str).replace('','Unknown')
out.to_stata(R/'core_panel.dta',write_index=False,version=118)
val=dict(annual_rows=len(a),company_rows=len(c),all_stayer_flags_reproduced=len(check),corporate_reassigned=58,unresolved_all=int(c[c.population.eq('all')].cohort.eq(-1).sum()),unresolved_corporate=int(c[c.population.eq('corporate')].cohort.eq(-1).sum()))
(R/'path_validation.json').write_text(json.dumps(val,indent=2));print(json.dumps(val,indent=2))

c.drop(columns=['in_website'],errors='ignore').to_csv(R/'company_roster_private.csv',index=False)
keep=['population','bvd','parent','comparison','independent10','independent_any','affiliate_control','whole_v2','foreign_share_v2',
 'path_label','contribution_group','cohort','parent_type21','s_P','s_P_numeric','s_D','conduit',
 'parent_guo21','parent_guo_country21','incorporation_date','nace','nace2','parent_country','unfriendly']
save_dta(c,R/'companies.dta',list(dict.fromkeys(keep)))
