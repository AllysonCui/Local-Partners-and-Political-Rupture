"""Comparison with Russian-owned companies: matching and the stacked panel.

Russian-owned companies: Russian companies with positive twelve-month revenue in roubles in 2021 that are not
foreign-linked in the 2021 links (raw_data/russia/domestic_financials_2013_2024.tsv.gz), with revenue measured as for
the sample and four-digit industries from raw_data/russia/russia_nace2021.tsv. Each co-owned and wholly foreign-owned
company with revenue above zero in 2021 is matched with up to three of them in its four-digit industry whose mean log
revenue in 2018-2020 and log growth from 2018 to 2020 each differ from its own by no more than 0.25, nearest first by
the sum of the two differences. A Russian-owned company's weight in a stack is the sum of 1/(number of matches) over
the foreign companies it is matched to.
Writes processed/domestic_stack.dta (one stack per foreign group with its own matches, 2018-2024) and
processed/domestic_counts.csv."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import numpy as np
import pandas as pd
from dta import save_dta

R = Path(__file__).resolve().parents[1]
P = R / 'processed'
RAW = R.parent / 'raw_data' / 'russia'
log = open(R / 'logs/01i_domestic_panel.log', 'w')


def say(*a):
    print(*a, flush=True)
    print(*a, file=log, flush=True)


core = pd.read_stata(P / 'core_panel.dta')
core = core[core.population.eq('corporate') & core.comparison_ok.eq(1)].copy()
ros = pd.read_csv(P / 'company_roster_private.csv', low_memory=False)
ros = ros[ros.population.eq('corporate')][['bvd', 'nace']]
checks = pd.read_stata(P / 'checks_panel.dta')
checks = checks[checks.comparison_ok.eq(1)]
w = checks.pivot(index='bvd', columns='year', values='revenue_rubm')
firms = core[core.year.eq(2021)].set_index('bvd')[['parent', 'owned']].join(ros.set_index('bvd'))
firms = firms[w[2021].reindex(firms.index) > 0]
firms['nace4'] = firms.nace.astype(str).str.replace(r'\D', '', regex=True).str[:4].where(firms.nace.notna())
firms['group'] = np.where(firms.owned.eq(1), 'co', 'wf')

d = pd.read_csv(RAW / 'domestic_financials_2013_2024.tsv.gz', sep='\t', dtype=str,
                usecols=['bvd', 'closing_date', 'months', 'currency', 'usd_per_original', 'revenue_usd'])
for c in ('months', 'usd_per_original', 'revenue_usd'):
    d[c] = pd.to_numeric(d[c], errors='coerce')
d['year'] = d.closing_date.str[:4].astype(int)
d = d[d.year.between(2018, 2024) & d.revenue_usd.notna()]
d['validrub'] = d.currency.eq('RUB') & d.usd_per_original.gt(0)
d['rubm'] = (d.revenue_usd / d.usd_per_original / 1e6).where(d.validrub)
d['m12'] = d.months.eq(12)
g = d.groupby(['bvd', 'year']).agg(n_usd=('revenue_usd', 'nunique'), n_rub=('rubm', 'nunique'), all_rub=('validrub', 'all'),
                                   m12=('m12', 'all'), rubm=('rubm', 'first')).reset_index()
g.loc[~(g.n_usd.eq(1) & g.n_rub.eq(1) & g.all_rub & g.m12), 'rubm'] = np.nan
wd = g.pivot(index='bvd', columns='year', values='rubm')
wd = wd[wd[2021] > 0]
nace = pd.read_csv(RAW / 'russia_nace2021.tsv', sep='\t', dtype=str).drop_duplicates('bvd').set_index('bvd').nace
dom = pd.DataFrame(index=wd.index)
dom['nace4'] = nace.reindex(dom.index).str.replace(r'\D', '', regex=True).str[:4]
dom = dom[dom.nace4.isin(set(firms.nace4.dropna()))]
say('domestic companies with positive 2021 revenue', len(wd), '| in the industries of the sample', len(dom))
pd.DataFrame([dict(domestic_2021=len(wd), domestic_in_sample_industries=len(dom))]).to_csv(P / 'domestic_counts.csv', index=False)

lw = np.log(w.where(w > 0))
lwd = np.log(wd.where(wd > 0))
firms['presize'] = lw[[2018, 2019, 2020]].mean(axis=1).reindex(firms.index)
dom['presize'] = lwd[[2018, 2019, 2020]].mean(axis=1).reindex(dom.index)
firms['pregrowth'] = (lw[2020] - lw[2018]).clip(-3, 3).reindex(firms.index)
dom['pregrowth'] = (lwd[2020] - lwd[2018]).clip(-3, 3).reindex(dom.index)
dom = dom.dropna(subset=['presize', 'pregrowth'])

K, CAL = 3, 0.25
f = firms.dropna(subset=['nace4', 'presize', 'pregrowth'])
wt = {'co': pd.Series(0.0, index=dom.index), 'wf': pd.Series(0.0, index=dom.index)}
matched_foreign = []
dom_by = {k: v.sort_values('presize') for k, v in dom.groupby('nace4')}
for i, r in f.iterrows():
    cand = dom_by.get(r.nace4)
    if cand is None:
        continue
    ds, dg = (cand.presize - r.presize).abs(), (cand.pregrowth - r.pregrowth).abs()
    dist = (ds + dg)[ds.le(CAL) & dg.le(CAL)].sort_values(kind='stable')[:K]
    if dist.empty:
        continue
    wt[r.group][dist.index] += 1.0 / len(dist)
    matched_foreign.append(i)
say('matched: co-owned', int(f.loc[matched_foreign].owned.sum()), 'of', int(f.owned.sum()), '| wholly foreign-owned',
    int((1 - f.loc[matched_foreign].owned).sum()), 'of', int((1 - f.owned).sum()))

YRS = range(2018, 2025)


def long(ids, wide, weight, group, stack, parent=None):
    rows = []
    for y in YRS:
        rows.append(pd.DataFrame({'bvd': ids, 'year': y, 'revenue_rubm': wide[y].reindex(ids).values, 'w': weight,
                                  'group': group, 'stk': stack, 'cl': parent if parent is not None else ids}))
    return pd.concat(rows)


parts = []
for s in ('co', 'wf'):
    fi = [i for i in matched_foreign if f.loc[i, 'group'] == s]
    parts.append(long(fi, w, 1.0, s, s, f.loc[fi, 'parent'].values))
    di = wt[s][wt[s] > 0]
    parts.append(long(list(di.index), wd, di.values, 'domestic', s))
p = pd.concat(parts, ignore_index=True)
p['log_rub'] = np.log(p.revenue_rubm.where(p.revenue_rubm > 0))
p['foreign'] = p.group.ne('domestic').astype(int)
p['post'] = p.year.ge(2022).astype(int)
p['fpost'] = p.foreign * p.post
p['nace4'] = p.bvd.map(pd.concat([f.nace4, dom.nace4]))
p['presize'] = p.bvd.map(pd.concat([f.presize, dom.presize]))
p['pregrowth'] = p.bvd.map(pd.concat([f.pregrowth, dom.pregrowth]))
p['unit'] = p.stk + '_' + p.bvd
sz = pd.concat([f.presize, dom.presize])
p['sdec'] = p.bvd.map(pd.qcut(sz, 10, labels=False))
save_dta(p, P / 'domestic_stack.dta', ['stk', 'group', 'unit', 'bvd', 'cl', 'year', 'revenue_rubm', 'log_rub', 'w', 'foreign',
                                        'post', 'fpost', 'nace4', 'sdec', 'presize', 'pregrowth'])
say('stacked panel', len(p), 'rows')
log.close()
