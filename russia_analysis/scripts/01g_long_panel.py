"""Revenue panel for 2013-2024 (Figure 3, the earlier-disruption tests).

Revenue for 2018-2024 is the paper's (checks panel); revenue for 2013-2017 comes from
raw_data/russia/financials_history_2005_2024.tsv.gz under the same rule: twelve-month accounts in roubles with one
revenue value per company-year. The script checks that the rule reproduces the 2018-2024 revenue.
Writes processed/long_panel.dta (companies with revenue above zero in 2021, with prewar size deciles) and
processed/long_panel_stayers.dta (comparison companies whose foreign parent is recorded in every snapshot 2022-2024)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import numpy as np
import pandas as pd
from dta import save_dta

R = Path(__file__).resolve().parents[1]
P = R / 'processed'
RAW = R.parent / 'raw_data' / 'russia'
log = open(R / 'logs/01g_long_panel.log', 'w')


def say(*a):
    print(*a, flush=True)
    print(*a, file=log, flush=True)


core = pd.read_stata(P / 'core_panel.dta')
core = core[core.population.eq('corporate') & core.comparison_ok.eq(1)].copy()
bt = pd.read_csv(P / 'business_types.csv')
core = core.merge(bt[['bvd', 'btype']], on='bvd', how='left')
checks = pd.read_stata(P / 'checks_panel.dta')
checks = checks[checks.comparison_ok.eq(1)]
w = checks.pivot(index='bvd', columns='year', values='revenue_rubm')
firms = core[core.year.eq(2021)].set_index('bvd')
cohort_ids = sorted(set(firms.index[w[2021].reindex(firms.index) > 0]))
lw = np.log(w.where(w > 0))
pre_size = lw[[2018, 2019, 2020]].mean(axis=1)
sdec = pd.qcut(pre_size.reindex(cohort_ids), 10, labels=False).fillna(-1)

h = pd.read_csv(RAW / 'financials_history_2005_2024.tsv.gz', sep='\t', dtype=str)
for c in ('months', 'usd_per_original', 'revenue_usd'):
    h[c] = pd.to_numeric(h[c], errors='coerce')
h['year'] = h.closing_date.str[:4].astype(int)
h = h[h.revenue_usd.notna()]
h['validrub'] = h.currency.eq('RUB') & h.usd_per_original.gt(0)
h['rubm'] = (h.revenue_usd / h.usd_per_original / 1e6).where(h.validrub)
h['m12'] = h.months.eq(12)
g = h.groupby(['bvd', 'year']).agg(n_usd=('revenue_usd', 'nunique'), n_rub=('rubm', 'nunique'), all_rub=('validrub', 'all'),
                                   m12=('m12', 'all'), rubm=('rubm', 'first')).reset_index()
g.loc[~(g.n_usd.eq(1) & g.n_rub.eq(1) & g.all_rub & g.m12), 'rubm'] = np.nan
lh = g.pivot(index='bvd', columns='year', values='rubm')
chk = w.stack().rename('paper').reset_index().merge(g[['bvd', 'year', 'rubm']], on=['bvd', 'year'], how='inner').dropna()
say('2018-2024 company-years in both sources', len(chk), '| identical revenue share', round(np.isclose(chk.paper, chk.rubm, rtol=1e-6).mean(), 4))

YRS = list(range(2013, 2025))


def panel(ids, info):
    parts = []
    for y in YRS:
        rv = w[y].reindex(ids) if y >= 2018 else lh[y].reindex(ids) if y in lh.columns else pd.Series(np.nan, index=ids)
        parts.append(info.assign(year=y, revenue_rubm=rv.values))
    out = pd.concat(parts).reset_index().rename(columns={'index': 'bvd'})
    out['log_rub'] = np.log(out.revenue_rubm.where(out.revenue_rubm > 0))
    return out


lp = panel(cohort_ids, firms.loc[cohort_ids, ['parent', 'parent_country', 'nace2', 'owned', 'btype']])
lp['sdec'] = lp.bvd.map(sdec)
first_year = lp.dropna(subset=['log_rub']).groupby('bvd').year.min()
lp['since_2013'] = lp.bvd.map(first_year).le(2013).astype(int)
say('cohort companies with revenue by year:', lp.dropna(subset=['log_rub']).groupby('year').bvd.nunique().to_dict())
save_dta(lp, P / 'long_panel.dta', ['bvd', 'year', 'revenue_rubm', 'log_rub', 'owned', 'parent', 'parent_country', 'nace2',
                                     'btype', 'sdec', 'since_2013'])
st = checks[checks.cohort.eq(0) & checks.log_rub.notna()].drop_duplicates('bvd').set_index('bvd')[['parent', 'parent_country', 'nace2', 'owned']]
sp = panel(list(st.index), st)
save_dta(sp, P / 'long_panel_stayers.dta', ['bvd', 'year', 'revenue_rubm', 'log_rub', 'owned', 'parent', 'parent_country', 'nace2'])
say('long panel', lp.bvd.nunique(), 'companies | stayers panel', sp.bvd.nunique(), 'companies')
log.close()
