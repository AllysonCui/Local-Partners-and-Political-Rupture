"""Ownership rosters and the co-owned / wholly foreign-owned definition (December 2021)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from pathlib import Path
import pandas as pd,numpy as np,json,shutil
R=Path(__file__).resolve().parents[1]/'processed'; ROOT=R.parent; OLD=ROOT.parent/'raw_data'/'russia'
base=pd.read_pickle(OLD/'baseline_all_investor_audited.pkl')
x=pd.read_pickle(OLD/'baseline_corporate_candidates_audited.pkl')
x=x[x.host.eq('RU')&x.s_P.ge(10)&x.parent_type21.isin(['C','F','B','A'])]
x=x[~(x.bvd.eq('RU42737476')&x.parent.eq('FR307570747'))]
corp=x.sort_values(['bvd','s_P_direct','parent'],ascending=[True,False,True],na_position='last').drop_duplicates('bvd').copy()
corp=corp.rename(columns={'W10':'local21'})
loc=pd.read_csv(OLD/'local_holder_control_audit_private.csv',keep_default_na=False)
loc=loc.drop(columns=['parent','parent_guo21','same_parent','separate','independent_domestic','independent10','unknown_control'])
parts=[];localparts=[]
for population,c in [('all',base),('corporate',corp)]:
 c=c.copy()
 if population=='corporate':c=c.merge(base[['bvd','foreign_share_v2','company_name']],on='bvd',validate='one_to_one')
 else:c=c.drop(columns=['independent10','independent_any','affiliate_control','whole_v2','classification','stayer'],errors='ignore')
 l=loc.merge(c[['bvd','parent','parent_guo21']],on='bvd',validate='many_to_one')
 known=l.endpoint.ne('')&l.parent_guo21.notna()&l.parent_guo21.ne('')
 l['same_parent']=known&l.endpoint.eq(l.parent_guo21)
 l['independent_domestic']=known&l.endpoint.ne(l.parent_guo21)&l.endpoint_country.eq('RU')
 l['independent10']=l.independent_domestic&l.lo.ge(10)
 flags=l.groupby('bvd').agg(independent10=('independent10','max'),independent_any=('independent_domestic','max'),same_all=('same_parent','all'),n_local=('holder','size')).reset_index()
 c=c.drop(columns=[v for v in flags if v!='bvd' and v in c],errors='ignore').merge(flags,on='bvd',how='left',validate='one_to_one')
 for v in flags.columns[1:]:c[v]=c[v].fillna(0).astype(int)
 c['affiliate_control']=(c.foreign_share_v2.notna()&c.n_local.gt(0)&c.same_all.eq(1)).astype(int)
 nz=lambda v:pd.to_numeric(c[v],errors='coerce').fillna(0) if v in c else pd.Series(0.0,index=c.index)
 full=c.foreign_share_v2.eq(100);co=c.independent10.eq(1)
 below10=~co&~full&c.independent_any.eq(1);aff=~co&~full&~below10&c.affiliate_control.eq(1)
 fd=nz('s_P_direct')+nz('s_F');g=pd.concat([nz('s_P'),fd,nz('foreign_share_v2')],axis=1).max(axis=1)
 g=g.where(~aff,pd.concat([g,fd+nz('s_D')],axis=1).max(axis=1)).clip(upper=100)
 c['foreign_group_share']=g
 c['whole_v2']=(~co&(full|((below10|aff)&g.gt(90)))).astype(int)
 c['comparison']=np.select([c.independent10.eq(1),c.whole_v2.eq(1)],['Independent local >=10%','Wholly foreign'],default='Outside primary contrast')
 assert c.independent10.eq(c.any_domestic_partner).all()
 c['population']=population;l['population']=population
 parts.append(c);localparts.append(l)
c=pd.concat(parts,ignore_index=True);l=pd.concat(localparts,ignore_index=True)
assert not c.duplicated(['population','bvd']).any()
c.to_pickle(R/'rosters_private.pkl');l.to_pickle(R/'local_holders_private.pkl')
flags=c[c.population.eq('corporate')][['bvd','s_P','s_P_direct','parent_type21']].copy();flags['strict_direct']=flags.s_P_direct.ge(10).astype(int);flags.to_stata(R/'baseline_flags.dta',write_index=False,version=118)
print('Rosters rebuilt:',len(c),flush=True)
