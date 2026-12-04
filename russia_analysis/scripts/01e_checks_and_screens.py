"""Revenue panel 2018-2024 for robustness checks, prewar size measures and case screens."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from pathlib import Path
import pandas as pd,numpy as np,json
from dta import save_dta
R=Path(__file__).resolve().parents[1];ROOT=R;PR=R/'processed'
c=pd.read_pickle(PR/'companies_private.pkl');c=c[c.population.eq('corporate')].copy()
p=pd.read_pickle(PR/'all_financial_2018_2024_private.pkl');p=p[p.bvd.isin(c.bvd)].copy()
p=p.merge(c[['bvd','parent','parent_country','parent_guo_country21','nace2','independent10','whole_v2','cohort','any_exit','company_name','parent_name','comparison']],on='bvd',validate='many_to_one')
for col in ['nace2','parent_country']:p[col]=p[col].fillna('Unknown').astype(str).replace({'':'Unknown','II':'Unknown','XX':'Unknown','ZZ':'Unknown'})
p['log_rub']=np.log(p.revenue_rubm.where(p.revenue_rubm.gt(0)));p['ihs_rub']=np.arcsinh(p.revenue_rubm)
p['owned']=p.independent10.astype(int);p['comparison_ok']=(p.owned.eq(1)|p.whole_v2.eq(1)).astype(int)
oldfocal=pd.read_pickle(PR/'rosters_private.pkl');oldfocal=oldfocal[oldfocal.population.eq('all')].set_index('bvd').parent
p['changed_focal']=p.parent.ne(p.bvd.map(oldfocal)).astype(int)
assert p.loc[p.year.eq(2021),'changed_focal'].sum()==58
narrow=['CY','VG','SC','BZ'];broad=narrow+['BM','KY','BS','JE','GG','IM','MU','PA','LI']
p['conduit_narrow']=p.parent_country.isin(narrow).astype(int);p['conduit_broad']=p.parent_country.isin(broad).astype(int)
cols=['bvd','parent','parent_country','nace2','year','log_rub','ihs_rub','revenue_rubm','owned','comparison_ok','cohort','any_exit','changed_focal','conduit_narrow','conduit_broad']
p[cols].to_stata(R/'processed/checks_panel.dta',write_index=False,version=118)
w=p[p.year.ge(2021)].pivot(index='bvd',columns='year',values='revenue_rubm').reset_index()
w=w.merge(c.drop(columns=[2022,2023,2024]),on='bvd',validate='one_to_one');w['gain_rubm']=w[2024]-w[2021];w['change_pct']=100*(w[2024]/w[2021]-1)
complete=w[[2021,2022,2023,2024]].notna().all(axis=1)&w[2021].gt(0)
case=w[complete&~w.parent_country.isin(broad)&(w.independent10.eq(1)|w.whole_v2.eq(1))&w.cohort.ge(0)&w[2021].ge(500)].copy()
case['path']=np.where(case.cohort.eq(0),'stayed','exited')
case.sort_values(2021,ascending=False).to_csv(R/'processed/case_candidates_private.csv',index=False)
same=case[case.path.eq('stayed')].groupby('parent').independent10.nunique();both=set(same[same.eq(2)].index)
case[case.parent.isin(both)&case.path.eq('stayed')].sort_values(['parent',2021],ascending=[True,False]).to_csv(R/'processed/same_parent_stayer_candidates_private.csv',index=False)
# Prewar size measures for the comparison companies with revenue above zero in 2021 (used for size-decile x year effects).
cw=p[p.comparison_ok.eq(1)].pivot(index='bvd',columns='year',values='revenue_rubm')
lw=np.log(cw.where(cw>0));cids=sorted(cw.index[cw[2021]>0])
m=pd.DataFrame(index=cw.index);m['rev21']=cw[2021];m['rev19']=cw[2019];m['rev24']=cw[2024]
m['pre_size']=lw[[2018,2019,2020]].mean(axis=1);m['pre_growth']=(lw[2020]-lw[2018]).clip(-3,3)
m['cohort21']=m.index.isin(cids).astype(int)
m['sdec']=pd.qcut(m.pre_size.reindex(cids),10,labels=False).fillna(-1)
m['sdec21']=pd.qcut(np.log(m.rev21.reindex(cids)),10,labels=False)
# Prewar covariates for the reweighting in the stronger comparisons (cohort companies only).
f=c.set_index('bvd').reindex(cids)
fc=pd.DataFrame(index=f.index)
fc['s_miss']=m.pre_size.reindex(cids).isna().astype(int);fc['presizef']=m.pre_size.reindex(cids).fillna(m.pre_size.reindex(cids).mean())
fc['g_miss']=m.pre_growth.reindex(cids).isna().astype(int);fc['pregrowthf']=m.pre_growth.reindex(cids).fillna(0)
age=(2021-pd.to_numeric(f.incorporation_date.astype(str).str[:4],errors='coerce')).clip(lower=0)
fc['a_miss']=age.isna().astype(int);fc['logage']=np.log1p(age.fillna(0))
fc['corporate_parent']=f.parent_type21.eq('C').astype(int);fc['conduit13']=f.conduit.fillna(0).astype(int);fc['unfriendly13']=f.unfriendly.fillna(0).astype(int)
core=pd.read_stata(PR/'core_panel.dta');core=core[core.population.eq('corporate')&core.year.eq(2021)].set_index('bvd')
ind=core.nace2.reindex(cids).astype(str)
fc['ind_g']=ind.where(ind.isin(ind.value_counts().index[:30]),'other')
pc=core.parent_country.reindex(cids)
fc['ctry_g']=pc.where(pc.isin(pc.value_counts().index[:20]),'other')
n2=pd.to_numeric(ind,errors='coerce')
fc['kind21']=np.select([n2.between(1,33)|n2.eq(35),n2.between(45,47),n2.notna()],['producing','trade','services'],'unknown')
m=m.join(fc)
save_dta(m.reset_index(),R/'processed/firm_measures.dta')
print('FINANCIAL CHECKS READY',len(p),'case candidates',len(case),'matched stayer parents',len(both),flush=True)
