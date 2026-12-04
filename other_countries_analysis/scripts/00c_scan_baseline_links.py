"""Full scan of the December 2021 ownership links (Links_2021, December 2025 release) for Belarus, Hungary, Poland,
Czechia and Romania. The same pass writes the worldwide ultimate-owner (GUO 50) pairs dated up to December 2021.
Writes raw/extracts/links2021_hosts.tsv, raw/global_guo2021.tsv, and for each country group
raw/<group>/links2021_complete.tsv with its manifest."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from orbis_io import source, run_filter, manifest
from country_utils import GROUPS

R = Path(__file__).resolve().parents[1]
RAW = R.parent / 'raw_data' / 'other_countries'
X = RAW / 'extracts'
X.mkdir(parents=True, exist_ok=True)
hosts = [h for g in GROUPS.values() for h in g['hosts']]
(X / 'host_prefixes.txt').write_text('\n'.join(hosts) + '\n')
src = source('links2021')
dest = X / 'links2021_hosts.tsv'
last = run_filter(src, dest, 'prefixes', X / 'host_prefixes.txt', R / 'logs/scan_links2021.log', guo=RAW / 'global_guo2021.tsv')
manifest(X / 'links2021_manifest.json', src, dest, last)
# Split by country group, keeping the header and the bytes of every row.
outs = {}
for group, g in GROUPS.items():
    (RAW / group).mkdir(exist_ok=True)
    outs[group] = (set(g['hosts']), open(RAW / group / 'links2021_complete.tsv', 'wb'))
with open(dest, 'rb') as f:
    header = f.readline()
    for _, out in outs.values():
        out.write(header)
    for line in f:
        for prefixes, out in outs.values():
            if line[:2].decode('ascii', 'replace') in prefixes:
                out.write(line)
for group, (_, out) in outs.items():
    out.close()
    manifest(RAW / group / 'links2021_complete_manifest.json', src, RAW / group / 'links2021_complete.tsv', last)
print('LINKS 2021 SCANNED', last, flush=True)
