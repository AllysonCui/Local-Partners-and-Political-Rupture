"""Queries against the December 2021 descriptive SQL database (restored from DescriptiveData.bak; see README.txt).
The database runs in the SQL Server Docker container set in master_script/master.do (SQL_CONTAINER, SQL_DATABASE). Company lists are loaded into a
session-local table with BULK INSERT, so a query reads the source table once."""
import shlex
import subprocess
import time
import uuid
from pathlib import Path

from orbis_io import setting

CONTAINER = setting('SQL_CONTAINER')
DATABASE = setting('SQL_DATABASE')
SQLCMD = '/opt/mssql-tools18/bin/sqlcmd'


class Container:
    """Start the container if it is stopped, and stop it again on exit."""

    def __enter__(self):
        state = subprocess.check_output(['docker', 'inspect', '--format', '{{.State.Running}}', CONTAINER], text=True).strip()
        self.started = state != 'true'
        if self.started:
            subprocess.run(['docker', 'start', CONTAINER], check=True)
        return self

    def __exit__(self, *exc):
        if self.started:
            subprocess.run(['docker', 'stop', CONTAINER], check=True)


def query(sql, out=None, width=4000):
    """Run sql (a string) with sqlcmd in the container; tab-separated rows go to the open file out, or are returned.
    Retries for up to two minutes while the server is still accepting logins after a start."""
    shell = ('export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"; exec ' +
             shlex.join([SQLCMD, '-d', DATABASE, '-S', 'localhost', '-U', 'sa', '-C', '-b', '-r', '0', '-W', '-h', '-1',
                         '-w', str(width), '-s', '\t', '-t', '0', '-i', '/dev/stdin']))
    for attempt in range(12):
        r = subprocess.run(['docker', 'exec', '-i', CONTAINER, 'bash', '-lc', shell], input='SET NOCOUNT ON;\n' + sql,
                           text=True, stdout=out if out is not None else subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode == 0:
            return r.stdout
        if 'login' in r.stderr.lower() or 'timeout' in r.stderr.lower():
            time.sleep(10)
            continue
        raise RuntimeError(r.stderr)
    raise RuntimeError('SQL Server did not accept logins')


def copy_ids(ids):
    """Copy a list of company identifiers into the container and return its path there."""
    ids = sorted(set(ids))
    assert ids and all(i and "'" not in i and '\t' not in i for i in ids)
    local = Path('/tmp') / f'ids_{uuid.uuid4().hex}.txt'
    local.write_text('\n'.join(ids) + '\n')
    inside = f'/tmp/{local.name}'
    subprocess.run(['docker', 'cp', str(local), f'{CONTAINER}:{inside}'], check=True)
    local.unlink()
    return inside


def ids_table(inside):
    """SQL that creates #ids (bvd) from a file copied with copy_ids."""
    return ("CREATE TABLE #ids (bvd nvarchar(50) COLLATE DATABASE_DEFAULT PRIMARY KEY);\n"
            f"BULK INSERT #ids FROM '{inside}' WITH (ROWTERMINATOR = '0x0a');\n")


def columns(table):
    out = query(f"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '{table}' ORDER BY ORDINAL_POSITION;")
    return [c.strip() for c in out.splitlines() if c.strip()]
