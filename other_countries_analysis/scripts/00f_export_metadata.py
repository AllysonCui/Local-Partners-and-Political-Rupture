"""Industry (NACE Rev. 2) and incorporation date of each candidate company from the December 2021 SQL release.
Runs export_metadata2021.py for each country group against the SQL Server container set in master.do,
starting the container if it is stopped and stopping it again afterwards. Writes raw_data/other_countries/<group>/company_metadata2021.csv."""
import sys
import subprocess
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'master_script' / 'helpers'))
from orbis_io import setting
from country_utils import GROUPS

R = Path(__file__).resolve().parents[1]
container = setting('SQL_CONTAINER')
status = subprocess.check_output(['docker', 'inspect', '--format', '{{.State.Running}}', container], text=True).strip()
if status != 'true':
    subprocess.run(['docker', 'start', container], check=True)
    time.sleep(15)
try:
    for group in GROUPS:
        subprocess.run([sys.executable, str(R / 'scripts/export_metadata2021.py'), '--group', group, '--container', container,
                        '--database', setting('SQL_DATABASE')], check=True)
finally:
    if status != 'true':
        subprocess.run(['docker', 'stop', container], check=True)
