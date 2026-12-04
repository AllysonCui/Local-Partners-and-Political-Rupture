"""Exit routes: whether a co-owner present in 2021 increased its stake when the foreign parent left."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from pathlib import Path
import pandas as pd,numpy as np,sys,json
R=Path(__file__).resolve().parents[1];ROOT=R;PR=R/'processed';OLD=R.parent/'raw_data'/'russia'
from ownership_utils import bounds
from dta import save_dta
a=pd.read_csv(PR/'annual_exit_classifications_private.csv');a=a[a.population.eq('corporate')].copy()
l=pd.read_pickle(PR/'local_holders_private.pkl');l=l[l.population.eq('corporate')&l.independent10].copy()
parts=[];proofs=[]
for year in [2022,2023,2024]:
 z=pd.read_csv(OLD/f'links_{year}.tsv',sep='\t',dtype=str,keep_default_na=False,quoting=3).rename(columns={'Subsidiary BvD ID':'bvd','Shareholder BvD ID':'holder','Information date':'date','Type of relation':'relation'})
 z['date_valid']=pd.to_datetime(z.date.where(z.date.str.fullmatch(r'\d{8}')),format='%Y%m%d',errors='coerce')
 z=z[(z.date_valid.isna()|z.date_valid.le(f'{year}-12-31'))&z.relation.eq('SHH')].copy()
 bounds(z,'d','Direct %','Direct % (only figures)')
 g=z.groupby(['bvd','holder']).agg(current_lo=('dlo','max'),current_hi=('dhi','min')).reset_index()
 conflict=g.current_lo.gt(g.current_hi);g.loc[conflict,['current_lo','current_hi']]=np.nan
 sums=g[g.bvd.ne(g.holder)].groupby('bvd').current_lo.sum(min_count=1);g['coherent']=g.bvd.map(sums).le(100.01)
 recent=z[z.date_valid.ge('2022-01-01')&z.dlo.gt(0)][['bvd','holder']].drop_duplicates();recent['recent']=True
 g=g.merge(recent,on=['bvd','holder'],how='left',validate='one_to_one')
 m=l[['bvd','holder','lo','hi']].merge(g,on=['bvd','holder'],how='left',validate='one_to_one')
 m['retained']=m.current_lo.gt(0)&m.coherent.eq(True)&m.recent.eq(True)
 m['increased']=m.retained&m.current_lo.gt(m.hi+.01)
 m['upper_known']=m.hi.notna();m['year']=year;proofs.append(m)
 f=m.groupby('bvd').agg(partner_retained=('retained','max'),partner_increased=('increased','max'),upper_known=('upper_known','all')).reset_index()
 q=a[a.year.eq(year)].merge(f,on='bvd',how='left',validate='one_to_one')
 q['has_qualifying_partner']=q.independent10.eq(1)
 q['increase_status']=np.where(q.partner_increased.eq(True),1.,np.where(q.complete_successor_coverage.eq(True)&q.upper_known.eq(True)|~q.has_qualifying_partner,0.,np.nan))
 q['route_uncertain']=q.exit.eq(1)&q.increase_status.isna()
 q['exit_increase']=np.where(q.exit.notna(),(q.exit.eq(1)&q.increase_status.eq(1)).astype(float),np.nan)
 q['exit_other']=q.exit-q.exit_increase
 assert np.allclose(q.exit,q.exit_increase+q.exit_other,equal_nan=True)
 q['owned']=q.independent10.astype(int);parts.append(q)
r=pd.concat(parts,ignore_index=True)
prior=pd.read_csv(PR/'successors_private.csv');prior=prior[prior.population.eq('corporate')&prior.threshold.eq('10')]
check=r[r.year.eq(2024)&r.exit.eq(1)].merge(prior[['bvd','increased']],on='bvd')
assert len(check)==len(prior)
assert np.allclose(check.increase_status,check.increased,equal_nan=True)
r.to_csv(R/'processed/annual_routes_private.csv',index=False);pd.concat(proofs).to_csv(R/'processed/partner_route_evidence_private.csv',index=False)
out=r[r.comparison.ne('Outside primary contrast')][['bvd','parent','parent_country','nace2','year','owned','exit','exit_increase','exit_other','route_uncertain']].copy()
for col in ['parent_country','nace2']:out[col]=out[col].fillna('Unknown').astype(str).replace({'':'Unknown','II':'Unknown','XX':'Unknown','ZZ':'Unknown'})
out.to_stata(R/'processed/routes.dta',write_index=False,version=118)
print('ROUTES READY',len(out),'2024 successor evidence reproduced',len(check),flush=True)

# Date of the latest 2024 record of the foreign parent's own holding, for each corporate company (used for stayers).
z=pd.read_csv(OLD/'links_2024.tsv',sep='\t',dtype=str,keep_default_na=False,quoting=3,usecols=['Subsidiary BvD ID','Shareholder BvD ID','Information date','Type of relation'])
z.columns=['bvd','holder','date','rel'];z=z[z.rel.eq('SHH')]
z['d']=pd.to_datetime(z.date.where(z.date.str.fullmatch(r'\d{8}')),format='%Y%m%d',errors='coerce')
cp=pd.read_pickle(PR/'companies_private.pkl');cp=cp[cp.population.eq('corporate')][['bvd','parent']]
last=cp.merge(z,left_on=['bvd','parent'],right_on=['bvd','holder'],how='left').groupby('bvd').d.max()
save_dta(pd.DataFrame({'bvd':last.index,'year_2024_record':last.dt.year.values}),PR/'parent_record_2024.dta')
