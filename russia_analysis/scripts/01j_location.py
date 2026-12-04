"""Registered location of the Russian companies (appendix Table A10; Table 4, row 15).

Reads raw_data/russia/russia_location2021.tsv (December 2021 Contact_info). Region_in_country reads
'<federal district>|<federal subject>'. Companies are grouped into the eight federal districts, with Moscow city and
Moscow oblast ('moscow') and St Petersburg and Leningrad oblast ('spb') kept apart from the rest of their districts.
Crimea and Sevastopol, annexed by Russia in 2014, carry no district and form their own group ('crimea'); Baikonur and
companies without a region are left unassigned, except that a missing region is taken from the city when the city is
Moscow or St Petersburg.
Writes processed/location.dta (bvd, subject, dist, area3, loc10)."""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
import numpy as np
import pandas as pd
from dta import save_dta

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'russia'
log = open(R / 'logs/01j_location.log', 'w')


def say(*a):
    print(*a, flush=True)
    print(*a, file=log, flush=True)


DISTRICT_OF = {'central federal region': 'central', 'northwest federal region': 'northwestern',
               'south federal region': 'southern', 'north caucasian federal district': 'north_caucasian',
               'volga federal region': 'volga', 'ural federal region': 'ural', 'siberian federal region': 'siberian',
               'far eastern federal region': 'far_eastern'}
MOSCOW_CITY = {'moscow', 'moskau', 'moscou', 'moskou', 'moskva', 'mosca'}
SPB_CITY = {'st. petersburg', 'st petersburg', 'saint petersburg', 'sankt-peterburg', 'sankt peterburg',
            'saint-petersburg', 'st.petersburg'}


def place(region, city):
    """Return (federal subject, location group)."""
    if isinstance(region, str) and region.strip():
        parts = [x.strip() for x in region.split('|')]
        if len(parts) == 1:
            r = parts[0].lower()
            if 'crimea' in r or 'sevastopol' in r:
                return parts[0], 'crimea'
            return parts[0], None
        dist, subj = DISTRICT_OF.get(parts[0].lower()), parts[1]
        assert dist, f'unknown federal district {parts[0]}'
        sl = re.sub(r'\s+', ' ', subj.lower())
        if sl in ('moscow', 'moscow region'):
            return subj, 'moscow'
        if sl in ('saint petersburg', 'leningrad region'):
            return subj, 'spb'
        return subj, dist
    c = city.strip().lower() if isinstance(city, str) else ''
    if c in MOSCOW_CITY:
        return 'Moscow (from city)', 'moscow'
    if c in SPB_CITY:
        return 'Saint Petersburg (from city)', 'spb'
    return None, None


loc = pd.read_csv(RAW / 'russia_location2021.tsv', sep='\t', dtype=str, keep_default_na=False,
                  na_values=['', 'NULL'], quoting=3)
loc = loc.drop_duplicates('bvd').set_index('bvd')
m = [place(r, c) for r, c in zip(loc.Region_in_country, loc.City)]
loc['subject'] = [x[0] for x in m]
loc['dist'] = [x[1] for x in m]
say('companies', len(loc), '| assigned', int(loc.dist.notna().sum()))
say(loc.dist.value_counts(dropna=False).to_string())
loc['area3'] = np.where(loc.dist.isin(['moscow', 'spb']), loc.dist, np.where(loc.dist.notna(), 'other', None))
loc['loc10'] = loc.dist
save_dta(loc.reset_index(), R / 'processed/location.dta', ['bvd', 'subject', 'dist', 'area3', 'loc10'])
log.close()
