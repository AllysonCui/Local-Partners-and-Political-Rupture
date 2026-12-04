"""Companies with a foreign investor in December 2021, by country and ownership group (Table A1, Panel A).
Reads the rosters built by russia_analysis/scripts/01a_rosters.py and 02d_country_definition.py.
Writes other_countries_analysis/tables/poland_czechia_romania/ownership_counts.csv."""
from pathlib import Path
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parents[2]
OC = D / 'other_countries_analysis'
READ = dict(keep_default_na=False, na_values=[''], low_memory=False)

ru = pd.read_csv(D / 'russia_analysis/processed/company_roster_private.csv', **READ)
ru = ru[ru.population.eq('corporate')].copy()
ru['classification'] = np.select([ru.independent10.eq(1), ru.whole_v2.eq(1), ru.independent_any.eq(1), ru.affiliate_control.eq(1)],
                                 ['Co-owned', 'Wholly foreign', 'Independent local below 10%', 'Same-parent domestic affiliates'],
                                 default='Other or unresolved')
ru['comparison_ok'] = (ru.independent10.eq(1) | ru.whole_v2.eq(1)).astype(int)
eu = pd.read_csv(OC / 'processed/poland_czechia_romania/country_roster.csv', **READ)
eu.loc[eu.whole_v2.eq(1), 'classification'] = 'Wholly foreign'
cols = ['bvd', 'host', 'classification', 'comparison_ok']
c = pd.concat([ru[cols], eu[cols]], ignore_index=True)
assert c.bvd.is_unique

rows = []
for h in ['RU', 'PL', 'CZ', 'RO']:
    x = c[c.host.eq(h)]
    rows.append(dict(host=h, foreign_investor_companies=len(x), co_owned=int(x.classification.eq('Co-owned').sum()),
                     wholly_foreign=int(x.classification.eq('Wholly foreign').sum()),
                     other_classified=int((x.comparison_ok.eq(0) & x.classification.ne('Other or unresolved')).sum()),
                     other_or_unresolved=int(x.classification.eq('Other or unresolved').sum()),
                     comparison_companies=int(x.comparison_ok.eq(1).sum())))
out = pd.DataFrame(rows)
out.to_csv(OC / 'tables/poland_czechia_romania/ownership_counts.csv', index=False)
print(out.to_string(index=False))
