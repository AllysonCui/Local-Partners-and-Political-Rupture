"""Comparisons within four-digit industries (Table 4, rows 9-14; Table 5, rows 10-11) and the registered-location data.

Builds the cohort panel (companies with revenue above zero in 2021) with four-digit industries and prewar size
quintiles and deciles, and the matched sample: each co-owned company with a four-digit industry and prewar revenue is
paired with up to three wholly foreign-owned companies of the same four-digit industry whose mean log revenue in
2018-2020 is within 0.25 log points, nearest first; each match has weight 1/(number of matches of its co-owned company).
Writes processed/narrow_panel.dta (cohort panel with the match weight mw), processed/matched_firms.dta (prewar size and
growth of the companies that can be matched) and processed/matched_event_panel.dta (2018-2024 panel of the matched
companies)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import numpy as np
import pandas as pd
from dta import save_dta

R = Path(__file__).resolve().parents[1]
P = R / 'processed'
log = open(R / 'logs/01h_matched_sample.log', 'w')


def say(*a):
    print(*a, flush=True)
    print(*a, file=log, flush=True)


core = pd.read_stata(P / 'core_panel.dta')
core = core[core.population.eq('corporate') & core.comparison_ok.eq(1)].copy()
bt = pd.read_csv(P / 'business_types.csv')
ros = pd.read_csv(P / 'company_roster_private.csv', low_memory=False)
ros = ros[ros.population.eq('corporate')][['bvd', 'nace']]
core = core.merge(bt[['bvd', 'btype']], on='bvd', how='left').merge(ros, on='bvd', how='left')
core['ownpost'] = core.owned * core.post
core['nace4'] = core.nace.astype(str).str.replace(r'\D', '', regex=True).str[:4].where(core.nace.notna())
checks = pd.read_stata(P / 'checks_panel.dta')
checks = checks[checks.comparison_ok.eq(1)]
w = checks.pivot(index='bvd', columns='year', values='revenue_rubm')
firms = core[core.year.eq(2021)].set_index('bvd')
cohort_ids = sorted(set(firms.index[w[2021].reindex(firms.index) > 0]))
lw = np.log(w.where(w > 0))
pre_size = lw[[2018, 2019, 2020]].mean(axis=1)
pre_growth = (lw[2020] - lw[2018]).clip(-3, 3)
sdec = pd.qcut(pre_size.reindex(cohort_ids), 10, labels=False).fillna(-1)
squint = pd.qcut(pre_size.reindex(cohort_ids), 5, labels=False).fillna(-1)
coh = core[core.bvd.isin(cohort_ids)].copy()
coh['sdec'] = coh.bvd.map(sdec)
coh['squint'] = coh.bvd.map(squint)
coh['rev21'] = coh.bvd.map(w[2021])
say('cohort companies', len(cohort_ids))

c4 = coh.dropna(subset=['nace4'])
f = pd.DataFrame({'presize': pre_size.reindex(cohort_ids), 'pregrowth': pre_growth.reindex(cohort_ids)})
f = f.join(firms[['owned', 'parent', 'parent_country']]).join(c4.groupby('bvd').nace4.first())
f = f.dropna(subset=['presize', 'nace4'])
K, CAL = 3, 0.25
wt = pd.Series(0.0, index=f.index)
n_pairs = 0
for n4, g in f.groupby('nace4'):
    co = g[g.owned.eq(1)]
    wf = g[g.owned.eq(0)]
    if co.empty or wf.empty:
        continue
    for i, r in co.iterrows():
        dist = (wf.presize - r.presize).abs()
        dist = dist[dist.le(CAL)].sort_values(kind='stable')[:K]
        if dist.empty:
            continue
        wt[i] += 1.0
        wt[dist.index] += 1.0 / len(dist)
        n_pairs += 1
matched = wt[wt.gt(0)]
say('matched co-owned', n_pairs, 'of', int(f.owned.sum()), 'with prewar size and four-digit industry; wholly foreign-owned used',
    int((f.loc[matched.index].owned.eq(0)).sum()))
coh['mw'] = coh.bvd.map(matched)
save_dta(coh, P / 'narrow_panel.dta', ['bvd', 'year', 'log_rub', 'owned', 'post', 'ownpost', 'parent', 'parent_country',
                                        'nace2', 'nace4', 'btype', 'sdec', 'squint', 'rev21', 'mw'])
f['mw'] = matched.reindex(f.index)
save_dta(f.reset_index().rename(columns={'index': 'bvd'}), P / 'matched_firms.dta', ['bvd', 'owned', 'presize', 'pregrowth', 'mw'])
ck = checks[checks.bvd.isin(matched.index)].copy()
ck['sdec'] = ck.bvd.map(sdec)
ck['mw'] = ck.bvd.map(matched)
save_dta(ck, P / 'matched_event_panel.dta', ['bvd', 'year', 'log_rub', 'owned', 'parent', 'parent_country', 'nace2', 'sdec', 'mw'])
log.close()
