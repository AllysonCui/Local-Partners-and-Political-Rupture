"""Country panels: Russia with Belarus and Hungary (three_country_panel), then with Poland, Czechia and Romania
(six_country_panel, which also carries Belarus and Hungary for the case revenue table)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import numpy as np
import pandas as pd
from dta import save_dta

ROOT = Path(__file__).resolve().parents[2]
OC = ROOT / 'other_countries_analysis'
WEST = set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE GB US CA JP CH NO AU NZ IS LI'.split())
READ = dict(dtype={'nace2': str, 'nace4': str}, low_memory=False, keep_default_na=False, na_values=[''])


def russia():
    ru = pd.read_stata(ROOT / 'russia_analysis/processed/checks_panel.dta', convert_categoricals=False).rename(
        columns={'revenue_rubm': 'revenue_local_m', 'log_rub': 'log_revenue', 'ihs_rub': 'ihs_revenue'})
    rc = pd.read_csv(ROOT / 'russia_analysis/processed/company_roster_private.csv', dtype={'nace': str, 'nace2': str}, low_memory=False,
                     keep_default_na=False, na_values=[''])
    rc = rc[rc.population.eq('corporate')].copy()
    assert rc.bvd.is_unique
    extra = ['bvd', 'host', 'parent_type21', 'parent_guo21', 'parent_guo_country21', 's_P', 's_P_direct', 'nace', 'incorporation_date',
             'whole_v2', 'company_name', 'parent_name', 'resolved_all', 'reversal']
    ru = ru.merge(rc[extra], on='bvd', validate='many_to_one')
    ru['nace4'] = ru.nace.where(ru.nace.fillna('').str.fullmatch(r'\d{1,4}')).str.zfill(4)
    ru['classification'] = np.where(ru.owned.eq(1), 'Co-owned', np.where(ru.whole_v2.eq(1), 'Wholly foreign', 'Other or unresolved'))
    ru['western_parent'] = ru.parent_country.isin(WEST).astype(int)
    ru['origin_group'] = np.select([ru.western_parent.eq(1), ru.parent_country.eq('RU'), ru.parent_country.eq('CN')], ['Western', 'Russia', 'China'], default='Other')
    ru['age21'] = (2021 - pd.to_numeric(ru.incorporation_date.astype(str).str[:4], errors='coerce')).clip(lower=0)  # year read from the date text, so dates before 1677 are kept
    n = pd.to_numeric(ru.nace2, errors='coerce')
    ru['kind21'] = np.select([n.between(1, 33) | n.eq(35), n.between(45, 47), n.notna()], ['producing', 'trade', 'services'], default='unknown')
    return ru


def build(group, out, prior=None, decile_hosts=None):
    P = OC / 'processed' / group
    new = pd.read_csv(P / 'country_panel.csv', **READ)
    if (P / 'ownership_paths.csv').exists():
        paths = pd.read_csv(P / 'ownership_paths.csv')
        new = new.drop(columns=[x for x in paths if x != 'bvd' and x in new], errors='ignore').merge(paths, on='bvd', validate='many_to_one')
    parts = [russia()] + ([prior] if prior is not None else []) + [new]
    df = pd.concat(parts, ignore_index=True, sort=False)
    for v in ['nace2', 'parent_country']:
        df[v] = df[v].fillna('Unknown').replace('', 'Unknown').astype(str)
    df.loc[~df.nace2.str.fullmatch(r'\d{1,2}'), 'nace2'] = 'Unknown'
    df = df[df.comparison_ok.eq(1) & df.year.between(2018, 2024)].copy()
    assert not df.duplicated(['bvd', 'year']).any()
    df['post'] = df.year.gt(2021).astype(int)
    df['ownpost'] = df.owned * df.post
    w = df.pivot(index='bvd', columns='year', values='revenue_local_m')
    firms = df[df.year.eq(2021)].set_index('bvd').copy()
    firms['rev21'] = w[2021]
    df['positive2021'] = df.bvd.map(firms.rev21.gt(0)).astype(int)
    lw = np.log(w.where(w.gt(0)))
    pre_size = lw[[2018, 2019, 2020]].mean(axis=1)
    df['pre_size'] = df.bvd.map(pre_size)
    df['sdec'] = -1
    for h in (decile_hosts or sorted(df.host.unique())):
        ids = sorted(firms.index[firms.host.eq(h) & firms.rev21.gt(0)])
        dec = pd.qcut(pre_size.reindex(ids), 10, labels=False, duplicates='drop').fillna(-1)
        df.loc[df.host.eq(h), 'sdec'] = df.loc[df.host.eq(h), 'bvd'].map(dec).fillna(-1)
    df['sdec'] = df.sdec.astype(int)
    # Deciles of prewar USD revenue for the currency check (hosts other than Russia).
    df['usd_cohort'] = 0
    df['sdec_usd'] = np.nan
    if 'revenue_reported_usd_m' in df:
        for h in sorted(set(df.host) - {'RU'}):
            x = df[df.host.eq(h)]
            wide = x.pivot(index='bvd', columns='year', values='revenue_reported_usd_m')
            cohort = wide.index[wide[2021].gt(0)]
            size = np.log(wide.where(wide.gt(0)))[[2018, 2019, 2020]].mean(axis=1)
            dec = pd.qcut(size.reindex(sorted(cohort)), 10, labels=False, duplicates='drop').fillna(-1)
            df.loc[df.host.eq(h), 'usd_cohort'] = df.loc[df.host.eq(h), 'bvd'].isin(cohort).astype(int)
            df.loc[df.host.eq(h), 'sdec_usd'] = df.loc[df.host.eq(h), 'bvd'].map(dec)
    df.to_csv(P / f'{out}.csv', index=False)
    cols = ['bvd', 'year', 'host', 'parent', 'parent_country', 'parent_type21', 'parent_guo_country21', 's_P', 's_P_direct', 'nace2', 'nace4',
            'kind21', 'western_parent', 'age21', 'owned', 'whole_v2', 'comparison_ok', 'classification', 'cohort', 'post', 'ownpost',
            'revenue_local_m', 'log_revenue', 'ihs_revenue', 'positive2021', 'pre_size', 'sdec', 'company_name', 'parent_name']
    if 'revenue_reported_usd_m' in df:
        cols += ['revenue_reported_usd_m', 'usd_cohort', 'sdec_usd']
    save_dta(df, P / f'{out}.dta', [c for c in cols if c in df])
    print(group, out, len(df), df.groupby('host').bvd.nunique().to_dict(), flush=True)
    return df


build('belarus_hungary', 'three_country_panel', decile_hosts=['RU', 'BY', 'HU'])
three = pd.read_csv(OC / 'processed/belarus_hungary/three_country_panel.csv', **READ)
build('poland_czechia_romania', 'six_country_panel', prior=three[three.host.isin(['BY', 'HU'])])
