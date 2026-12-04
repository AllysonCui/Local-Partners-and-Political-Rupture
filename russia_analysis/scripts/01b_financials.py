"""Select original RUB 12-month unconsolidated reported accounts, 2018–2024."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from pathlib import Path
import pandas as pd,numpy as np,json
R=Path(__file__).resolve().parents[1];D=R/'processed';RAW=R.parent/'raw_data'/'russia'
c=pd.read_pickle(D/'rosters_private.pkl');ids=set(c.bvd)
cols={'BvD ID number':'bvd','Closing date':'closing_date','Consolidation code':'consolidation','Number of months':'months','Original units':'original_units','Original currency':'currency','Exchange rate from original currency':'usd_per_original','Operating revenue (Turnover)':'revenue_usd','Estimated operating revenue':'estimated'}
raw=pd.read_csv(RAW/'financials_2018_2024.tsv',sep='\t',dtype=str).rename(columns=cols)
raw['year']=pd.to_numeric(raw.closing_date.str[:4],errors='coerce');raw=raw[raw.bvd.isin(ids)&raw.year.between(2018,2024)&raw.consolidation.isin(['U1','U2'])].copy()
for col in ['months','usd_per_original','revenue_usd']:raw[col]=pd.to_numeric(raw[col],errors='coerce')
raw=raw[raw.closing_date.eq(raw.groupby(['bvd','year']).closing_date.transform('max'))].copy()
mx=raw.groupby(['bvd','year']).months.transform('max');raw=raw[raw.months.eq(mx)|(raw.months.isna()&mx.isna())].copy();raw['months12']=raw.months.eq(12)
reported=raw[raw.estimated.eq('No')&raw.revenue_usd.notna()].copy();reported['validrub']=reported.currency.eq('RUB')&reported.usd_per_original.gt(0)
reported['rubm']=(reported.revenue_usd/reported.usd_per_original/1e6).where(reported.validrub)
g=reported.groupby(['bvd','year']).agg(n_usd=('revenue_usd','nunique'),n_rub=('rubm','nunique'),all_rub=('validrub','all'),revenue_rubm=('rubm','first')).reset_index()
g=g.merge(raw.groupby(['bvd','year']).months12.all().rename('months12').reset_index(),on=['bvd','year'])
g.loc[~(g.n_usd.eq(1)&g.n_rub.eq(1)&g.all_rub&g.months12),'revenue_rubm']=np.nan
fin=pd.read_stata(RAW/'account_eligibility_audited.dta',convert_categoricals=False);fin['revenue_usdm']=fin.revenue.astype(float).where(fin.months.eq(12))/1000
p=pd.MultiIndex.from_product([sorted(ids),range(2018,2025)],names=['bvd','year']).to_frame(index=False).merge(g[['bvd','year','revenue_rubm']],on=['bvd','year'],how='left',validate='one_to_one').merge(fin[['bvd','year','revenue_usdm']],on=['bvd','year'],how='left',validate='one_to_one')
p.loc[p.revenue_usdm.isna(),'revenue_rubm']=np.nan
p['log_rub']=np.log(p.revenue_rubm.where(p.revenue_rubm.gt(0)));p['ihs_rub']=np.arcsinh(p.revenue_rubm);p['zero_rev']=p.revenue_rubm.eq(0).astype(float).where(p.revenue_rubm.notna())
r21=p[p.year.eq(2021)].set_index('bvd').revenue_rubm;p['rub21']=p.bvd.map(r21);p['sign2021']=np.select([p.rub21.gt(0),p.rub21.eq(0),p.rub21.lt(0)],['positive','zero','negative'],default='missing')
p.to_pickle(D/'all_financial_2018_2024_private.pkl');p[p.year.ge(2021)].to_pickle(D/'financial_panel_private.pkl')
print('Financial outcomes rebuilt:',len(p),flush=True)
