"""Build the December 2021 ownership roster and the 2018-2024 original-currency revenue panel for one country group.
Usage: python3 02a_build_country_panel.py belarus_hungary | poland_czechia_romania
Writes processed/<group>/country_roster.csv, country_panel.csv, local_control_audit.csv, baseline_direct_links.csv,
account_quality.csv, and audit tables to logs/<group>/.
"""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'master_script'/'helpers'))
import csv,json
import pandas as pd
import numpy as np
import duckdb
from country_utils import bounds,entities,GROUPS

GROUP=sys.argv[1];SPEC=GROUPS[GROUP]
OC=Path(__file__).resolve().parents[1];RAW=OC.parent/'raw_data'/'other_countries'/GROUP;X=OC.parent/'raw_data'/'other_countries'/'extracts';P=OC/'processed'/GROUP;T=OC/'logs'/GROUP
P.mkdir(parents=True,exist_ok=True);T.mkdir(parents=True,exist_ok=True)
HOSTS=SPEC['hosts'];INVALID={'','ZZ','WW','YY','XX','II'}
EU=set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE'.split())
WEST=EU|set('GB US CA JP CH NO AU NZ IS LI'.split())

for m in [RAW/'links2021_complete_manifest.json',X/'entities2021_manifest.json',X/'financials_manifest.json']:
    assert json.loads(m.read_text())['full_file_scanned']
needed=set((RAW/'needed_initial.txt').read_text().splitlines())
gu=pd.read_csv(RAW/'guo_lookup2021.csv',dtype={'bvd':str,'guo21':str})
gm=gu[gu.n_guo.eq(1)].set_index('bvd').guo21
needed|=set(gm.dropna())
cross=pd.read_csv(OC.parent/'raw_data/other_countries/identifier_changes.csv',dtype=str,keep_default_na=False)
alias={}
for a,b in cross[['old_id','new_id']].itertuples(index=False,name=None):
    if a in needed and a!=b:alias.setdefault(a,set()).add(b)
    if b in needed and a!=b:alias.setdefault(b,set()).add(a)
allids=needed|set(v for a in alias.values()for v in a)
ent,identity_audit=entities(X/'entities2021.tsv',allids,HOSTS,RAW/'entities2021_identity_audit.json')
assert not identity_audit['country_prefix_mismatches'], 'Country-prefix seed needs a domicile-based expansion'
ent['matched_id']=ent.index;ent['match_basis']='exact'
add=[]
for key,values in alias.items():
    if key in ent.index:continue
    matches=values&set(ent.index)
    if len(matches)==1:
        match=next(iter(matches));row=ent.loc[match].copy();row.name=key;row['match_basis']='official_alias';add.append(row)
if add:ent=pd.concat([ent,pd.DataFrame(add)])
ent=ent[ent.index.isin(needed)];ent.index.name='id';assert ent.index.is_unique
ent.reset_index().to_csv(RAW/'entity_lookup2021_audited.csv',index=False)

z=pd.read_csv(RAW/'baseline_potential_links.tsv',sep='\t',dtype=str,keep_default_na=False,quoting=csv.QUOTE_NONE).rename(columns={'Subsidiary BvD ID':'bvd','Shareholder BvD ID':'holder','Information date':'date','Type of relation':'relation'})
z=z[z.relation.eq('SHH')&z.bvd.ne(z.holder)].copy()
z['date_valid']=pd.to_datetime(z.date.where(z.date.str.fullmatch(r'\d{8}')),format='%Y%m%d',errors='coerce')
future=z.date_valid.gt('2021-12-31').sum();z=z[z.date_valid.isna()|z.date_valid.le('2021-12-31')].copy()
for p,label in [('d','Direct'),('t','Total')]:bounds(z,p,label+' %',label+' % (only figures)')
z['dnum']=pd.to_numeric(z['Direct % (only figures)'],errors='coerce');z['tnum']=pd.to_numeric(z['Total % (only figures)'],errors='coerce')
g=z.groupby(['bvd','holder']).agg(dlo=('dlo','max'),dhi=('dhi','min'),tlo=('tlo','max'),thi=('thi','min'),direct=('dnum','max'),total=('tnum','max'),latest=('date_valid','max'),source_rows=('holder','size')).reset_index()
g['host']=g.bvd.map(ent.country);g['company_type21']=g.bvd.map(ent.entity_type)
g['country']=g.holder.map(ent.country);g['type']=g.holder.map(ent.entity_type)
g['dconflict']=g.dlo.gt(g.dhi);g['tconflict']=g.tlo.gt(g.thi)
g['valid']=~g.type.isin(['D','L','Z','H'])&~g.holder.str[:2].isin(['ZZ','WW'])&g.holder.ne('')&g.country.notna()&~g.country.isin(INVALID)
g['s_P']=g.dlo.where(~g.dconflict).combine_first(g.tlo.where(~g.tconflict))
# A conflicting direct or total record is not eligible to define the parent.
g.loc[g.dconflict|g.tconflict,'s_P']=np.nan
eligible=g[g.host.isin(HOSTS)&g.company_type21.eq('C')&g.valid&g.country.ne(g.host)&g.type.isin(['C','F','B','A'])&g.s_P.between(10,100)].copy()
eligible['s_P_direct']=eligible.dlo.where(~eligible.dconflict)
c=eligible.sort_values(['bvd','s_P_direct','holder'],ascending=[True,False,True],na_position='last').drop_duplicates('bvd').copy()
c=c[['bvd','holder','host','country','type','s_P','s_P_direct','direct','total']].rename(columns={'holder':'parent','country':'parent_country','type':'parent_type21','direct':'s_P_direct_numeric','total':'s_P_total_numeric'})
def endpoint(ids):
    e=ids.map(gm);natural=e.isna()&ids.map(ent.entity_type).isin(['I','S']);e.loc[natural]=ids[natural]
    typ=e.map(ent.entity_type);bad=e.str[:2].eq('ZZ')|(e.str[:2].eq('WW')&~typ.eq('I'));e.loc[bad]=np.nan
    return e
c['parent_guo21']=endpoint(c.parent);c['parent_guo_country21']=c.parent_guo21.map(ent.country)
c['company_guo21']=endpoint(c.bvd);c['company_guo_country21']=c.company_guo21.map(ent.country)
g=g[g.bvd.isin(c.bvd)&~g.type.eq('H')].copy()
g['foreign_lo']=g.dlo.where(g.valid&g.country.ne(g.host),0).fillna(0)
g['domestic_lo']=g.dlo.where(g.valid&g.country.eq(g.host),0).fillna(0)
q=g.groupby('bvd').agg(foreign_lo=('foreign_lo','sum'),domestic_lo=('domestic_lo','sum'),all_lo=('dlo','sum'),share_conflict=('dconflict','max')).reset_index()
q['closed_allocation']=~q.share_conflict&q.all_lo.le(100.0001)&q.foreign_lo.add(q.domestic_lo).sub(100).abs().lt(.0001)
q['foreign_share_v2']=q.foreign_lo.where(q.closed_allocation).round(4)
c=c.merge(q,on='bvd',validate='one_to_one')
g.loc[g.dconflict,['dlo','dhi']]=np.nan
loc=g[g.valid&g.country.eq(g.host)&g.dlo.gt(0)].copy();loc['endpoint']=endpoint(loc.holder)
loc['endpoint_country']=loc.endpoint.map(ent.country);loc['endpoint_type']=loc.endpoint.map(ent.entity_type)
loc=loc.merge(c[['bvd','parent','parent_guo21']],on='bvd',validate='many_to_one')
known=loc.endpoint.notna()&loc.parent_guo21.notna()&loc.parent_guo21.ne('')
loc['same_parent']=known&loc.endpoint.eq(loc.parent_guo21)
loc['independent_domestic']=known&loc.endpoint.ne(loc.parent_guo21)&loc.endpoint_country.eq(loc.host)
loc['independent10']=loc.independent_domestic&loc.dlo.ge(10)
loc['unknown_control']=~known|loc.endpoint_country.isna()|loc.endpoint_country.isin(INVALID)
f=loc.groupby('bvd').agg(independent10=('independent10','max'),independent_any=('independent_domestic','max'),same_all=('same_parent','all'),unknown_local_control=('unknown_control','max'),n_local=('holder','size')).reset_index()
c=c.merge(f,on='bvd',how='left',validate='one_to_one')
for v in f.columns[1:]:c[v]=c[v].fillna(0).astype(int)
c['whole_v2']=c.foreign_share_v2.eq(100).astype(int)
c['affiliate_control']=(c.foreign_share_v2.notna()&c.n_local.gt(0)&c.same_all.eq(1)).astype(int)
assert not (c.independent_any.eq(1)&(c.whole_v2.eq(1)|c.affiliate_control.eq(1))).any()
c['comparison_ok']=(c.independent10.eq(1)|c.whole_v2.eq(1)).astype(int);c['owned']=c.independent10
c['classification']=np.select([c.independent10.eq(1),c.whole_v2.eq(1),c.independent_any.eq(1),c.affiliate_control.eq(1)],['Co-owned','Wholly foreign','Independent local below 10%','Same-parent domestic affiliates'],default='Other or unresolved')
c['company_name21']=c.bvd.map(ent.name);c['parent_name21']=c.parent.map(ent.name)
c['company_name']=c.company_name21;c['parent_name']=c.parent_name21
if SPEC['names2025']:
    names,_=entities(X/'entities2025.tsv',set(c.bvd)|set(c.parent),HOSTS)
    c['company_name']=c.bvd.map(names.name).fillna(c.company_name21);c['parent_name']=c.parent.map(names.name).fillna(c.parent_name21)
m=pd.read_csv(RAW/'company_metadata2021.csv',dtype=str,keep_default_na=False)
assert m.bvd.is_unique
assert set(c.bvd)<=set(m.bvd), 'Additional final candidates require a dated SQL metadata lookup'
c=c.merge(m,on='bvd',how='left',validate='one_to_one')
c['nace4']=c.nace.where(c.nace.fillna('').str.fullmatch(r'\d{1,4}')).str.zfill(4)
c['nace2']=c.nace4.str[:2].fillna('Unknown');n=pd.to_numeric(c.nace2,errors='coerce')
c['kind21']=np.select([n.between(1,33)|n.eq(35),n.between(45,47),n.notna()],['producing','trade','services'],default='unknown')
c['incorporation_date']=pd.to_datetime(c.incorporation,errors='coerce');c['age21']=(2021-c.incorporation_date.dt.year).where(c.incorporation_date.le('2021-12-31'))
c['western_parent']=c.parent_country.isin(WEST).astype(int)
c['origin_group']=np.select([c.western_parent.eq(1),c.parent_country.eq('RU'),c.parent_country.eq('CN')],['Western','Russia','China'],default='Other')
assert c.bvd.is_unique
c.to_csv(P/'country_roster.csv',index=False);loc.to_csv(P/'local_control_audit.csv',index=False);g.to_csv(P/'baseline_direct_links.csv',index=False)
c.groupby(['host','classification']).size().rename('firms').reset_index().to_csv(T/'sample_classifications.csv',index=False)
quality=c.assign(parent_endpoint_known=c.parent_guo21.notna(),parent_endpoint_country_known=c.parent_guo_country21.notna()&~c.parent_guo_country21.isin(INVALID),domestic_parent_endpoint=c.parent_guo_country21.eq(c.host),industry_known=c.nace2.ne('Unknown'),age_known=c.age21.notna(),direct_stake_fallback=c.s_P_direct.isna())
quality.groupby(['host','classification']).agg(firms=('bvd','size'),parent_endpoint_known=('parent_endpoint_known','sum'),parent_endpoint_country_known=('parent_endpoint_country_known','sum'),domestic_parent_endpoint=('domestic_parent_endpoint','sum'),industry_known=('industry_known','sum'),age_known=('age_known','sum'),closed_allocation=('closed_allocation','sum'),direct_share_conflict=('share_conflict','sum'),unknown_local_control=('unknown_local_control','sum'),direct_stake_fallback=('direct_stake_fallback','sum')).reset_index().to_csv(T/'baseline_measurement_coverage.csv',index=False)
print('BASELINE',c.groupby(['host','classification']).size().to_string(),flush=True)

db=duckdb.connect(str(Path(tempfile.mkdtemp())/'engineering.duckdb'));db.execute("SET memory_limit='3GB';SET threads=2")
db.register('roster',c[['bvd','host']])
db.execute('''CREATE OR REPLACE TABLE financial_raw_selected AS SELECT r.host,
 "BvD ID number" AS bvd,"Closing date" AS closing_date,try_cast(substr("Closing date",1,4)AS INTEGER) AS "year",
 "Consolidation code" AS consolidation,try_cast("Number of months" AS INTEGER) AS "months","Original units" AS original_units,
 "Original currency" AS currency,try_cast("Exchange rate from original currency" AS DOUBLE) AS usd_per_original,
 try_cast("Operating revenue (Turnover)" AS DOUBLE) AS revenue_usd,"Estimated operating revenue" AS estimated
 FROM read_csv(?,delim='\t',header=true,all_varchar=true,quote='',escape='',nullstr='') f
 JOIN roster r ON r.bvd=f."BvD ID number"
 WHERE try_cast(substr("Closing date",1,4)AS INTEGER) BETWEEN 2018 AND 2024 AND "Consolidation code" IN ('U1','U2')''',[str(X/'financials.tsv')])
db.execute('''CREATE OR REPLACE TABLE financial_latest AS SELECT * FROM financial_raw_selected
 QUALIFY closing_date=max(closing_date)OVER(PARTITION BY bvd,"year")
 AND ("months"=max("months")OVER(PARTITION BY bvd,"year",closing_date) OR ("months" IS NULL AND max("months")OVER(PARTITION BY bvd,"year",closing_date)IS NULL))''')
db.execute('''CREATE OR REPLACE TABLE finance_quality AS SELECT bvd,"year",host,count(*) selected_records,
 bool_and(coalesce("months"=12,false)) AS months12,count(DISTINCT revenue_usd) AS all_usd_values,
 count(DISTINCT revenue_usd)FILTER(WHERE estimated='No') reported_usd_values,
 count(DISTINCT revenue_usd/usd_per_original)FILTER(WHERE estimated='No' AND revenue_usd IS NOT NULL) local_values,
 bool_and(coalesce(currency=CASE host '''+' '.join(f"WHEN '{h}' THEN '{c}'" for h,c in SPEC['currency'].items())+''' END AND usd_per_original>0,false))FILTER(WHERE estimated='No' AND revenue_usd IS NOT NULL) valid_local,
 first(revenue_usd/usd_per_original/1000000)FILTER(WHERE estimated='No' AND revenue_usd IS NOT NULL) local_m,
 first(revenue_usd/1000000)FILTER(WHERE estimated='No' AND revenue_usd IS NOT NULL) usd_m,
 string_agg(DISTINCT currency,'|')FILTER(WHERE estimated='No' AND revenue_usd IS NOT NULL) reported_currencies,
 max(closing_date) closing_date FROM financial_latest GROUP BY bvd,"year",host''')
f=db.execute('SELECT * FROM finance_quality').fetchdf()
for flag in ['months12','valid_local']:f[flag]=f[flag].fillna(False).astype(bool)
valid=f.months12&f.all_usd_values.eq(1)&f.reported_usd_values.eq(1)&f.local_values.eq(1)&f.valid_local.fillna(False)
f['revenue_local_m']=f.local_m.where(valid);f['revenue_usd_m']=f.usd_m.where(valid)
valid_usd=f.months12&f.all_usd_values.eq(1)&f.reported_usd_values.eq(1)
f['revenue_reported_usd_m']=f.usd_m.where(valid_usd)
f['selection_status']=np.select([~f.months12,~f.all_usd_values.eq(1),~f.reported_usd_values.eq(1),~f.valid_local.fillna(False),~f.local_values.eq(1)],['Not twelve months','Missing or conflicting selected USD revenue','No unique reported revenue','Nonlocal currency or invalid exchange rate','Conflicting reconstructed local revenue'],default='Eligible local-currency revenue')
f.merge(c[['bvd','classification']],on='bvd',validate='many_to_one').groupby(['host','year','classification','selection_status']).size().rename('company_years').reset_index().to_csv(T/'account_selection_reasons.csv',index=False)
f.to_csv(P/'account_quality.csv',index=False)
p=pd.MultiIndex.from_product([sorted(c.bvd),range(2018,2025)],names=['bvd','year']).to_frame(index=False).merge(c,on='bvd',validate='many_to_one').merge(f.drop(columns=['host','local_m','usd_m']),on=['bvd','year'],how='left',validate='one_to_one')
p['log_revenue']=np.log(p.revenue_local_m.where(p.revenue_local_m.gt(0)));p['ihs_revenue']=np.arcsinh(p.revenue_local_m)
p['zero_revenue']=p.revenue_local_m.eq(0).astype(float).where(p.revenue_local_m.notna());p['negative_revenue']=p.revenue_local_m.lt(0).astype(float).where(p.revenue_local_m.notna())
r21=p[p.year.eq(2021)].set_index('bvd').revenue_local_m;p['rev21']=p.bvd.map(r21);p['positive2021']=p.rev21.gt(0).astype(int)
p['post']=p.year.gt(2021).astype(int);p['ownpost']=p.owned*p.post
assert not p.duplicated(['bvd','year']).any();p.to_csv(P/'country_panel.csv',index=False)
counts=p.groupby(['host','year','classification']).agg(firms=('bvd','size'),reported=('revenue_local_m','count'),positive=('revenue_local_m',lambda v:int(v.gt(0).sum())),zero=('revenue_local_m',lambda v:int(v.eq(0).sum())),negative=('revenue_local_m',lambda v:int(v.lt(0).sum())))
counts.reset_index().to_csv(T/'annual_account_coverage.csv',index=False)
q=f.groupby(['host','year']).agg(selected_company_years=('bvd','size'),twelve_month=('months12','sum'),valid_local_revenue=('revenue_local_m','count'))
q.reset_index().to_csv(T/'account_selection.csv',index=False)
report={'future_dated_baseline_links_excluded':int(future),'entity_lookup_rows':len(ent),'official_alias_rows':int(ent.match_basis.eq('official_alias').sum()),'eligible_companies':len(c),'annual_panel_rows':len(p),'comparison_companies':int(c.comparison_ok.sum()),'duplicate_company_years':0,'full_source_scans_required':True,'original_currency':SPEC['currency'],'financial_rules':'U1/U2; latest closing date; longest period; 12 months; reported nonestimated revenue; no conflicting selected USD or reconstructed local value; valid host-currency rate.'}
(T/'build_validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
