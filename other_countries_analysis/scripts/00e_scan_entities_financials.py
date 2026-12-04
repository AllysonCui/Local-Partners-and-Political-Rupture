"""Full scans of the entity files (December 2021 and December 2025 releases), the worldwide industrial accounts in USD,
and the 2022-2024 ownership links. One pass per source file serves both country groups; the Russian rows of the accounts
are kept for the employment figures of the coverage analysis.
Writes to raw/extracts/: entities2021.tsv, entities2025.tsv, financials.tsv, links2022_BY_HU.tsv ... links2024_BY_HU.tsv,
each with a manifest."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from orbis_io import source, run_filter, manifest
from country_utils import GROUPS

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'other_countries'
X = RAW / 'extracts'
LOGS = R / 'logs'
hosts = [h for g in GROUPS.values() for h in g['hosts']]
needed = set()
for group in GROUPS:
    needed |= set((RAW / group / 'prefixes.txt').read_text().splitlines())
needed -= {''}
(X / 'entity_selector.txt').write_text('\n'.join(hosts) + '\n' + '\n'.join(sorted(needed - set(hosts))) + '\n')
(X / 'financial_prefixes.txt').write_text('\n'.join(hosts + ['RU']) + '\n')
(X / 'later_link_prefixes.txt').write_text('\n'.join(GROUPS['belarus_hungary']['hosts']) + '\n')
jobs = [('entities2021', X / 'entities2021.tsv', X / 'entity_selector.txt'),
        ('entities2025', X / 'entities2025.tsv', X / 'entity_selector.txt'),
        ('industry_financials_usd', X / 'financials.tsv', X / 'financial_prefixes.txt')]
jobs += [(f'links{y}', X / f'links{y}_BY_HU.tsv', X / 'later_link_prefixes.txt') for y in [2022, 2023, 2024]]
for key, dest, selector in jobs:
    if (dest.parent / (dest.stem + '_manifest.json')).exists() and '--force' not in sys.argv:
        print('already complete:', dest.name, flush=True)
        continue
    src = source(key)
    print('SCAN', key, src, flush=True)
    last = run_filter(src, dest, 'prefixes', selector, LOGS / f'scan_{key}.log')
    manifest(dest.parent / (dest.stem + '_manifest.json'), src, dest, last)
    print('COMPLETE', key, last, flush=True)
