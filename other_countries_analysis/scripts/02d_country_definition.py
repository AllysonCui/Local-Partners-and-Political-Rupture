"""Apply the ownership definition of russia_analysis/scripts/01a_rosters.py (wholly foreign-owned: foreign group share above
90 percent) to the five other countries. Rewrites the rosters and panels in processed/<group>/ in place; running it again
changes nothing."""
from pathlib import Path
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1]
nz = lambda s: pd.to_numeric(s, errors='coerce').fillna(0)

def country(group):
    proc = R / 'processed' / group
    c = pd.read_csv(proc / 'country_roster.csv', low_memory=False, keep_default_na=False, na_values=[''])
    cl = c.classification
    g = pd.concat([nz(c.s_P_direct_numeric), nz(c.s_P_total_numeric), nz(c.foreign_lo), nz(c.foreign_share_v2)], axis=1).max(axis=1)
    aff = cl.eq('Same-parent domestic affiliates')
    g = g.where(~aff, pd.concat([g, nz(c.foreign_lo) + nz(c.domestic_lo)], axis=1).max(axis=1)).clip(upper=100)
    wf = cl.eq('Wholly foreign') | (cl.isin(['Independent local below 10%', 'Same-parent domestic affiliates']) & g.gt(90))
    c['foreign_group_share'] = g
    c['whole_v2'] = wf.astype(int)
    c['comparison_ok'] = (c.owned.eq(1) | wf).astype(int)
    c['classification'] = np.where(wf, 'Wholly foreign', cl)
    c.to_csv(proc / 'country_roster.csv', index=False)
    k = c.set_index('bvd')
    for name in ['country_panel.csv', 'annual_exit_classifications.csv', 'ownership_paths.csv']:
        f = proc / name
        if not f.exists():
            continue
        p = pd.read_csv(f, low_memory=False, keep_default_na=False, na_values=[''], dtype={'nace2': str, 'nace4': str})
        for v in ['whole_v2', 'comparison_ok', 'classification']:
            if v in p:
                p[v] = p.bvd.map(k[v]).values
        if 'owned' in p and 'comparison_ok' in p:
            p.loc[p.comparison_ok.eq(1) & p.owned.ne(1), 'owned'] = 0
        if 'ownpost' in p and 'post' in p:
            p['ownpost'] = p.owned * p.post
        p.to_csv(f, index=False)

country('belarus_hungary')
country('poland_czechia_romania')
