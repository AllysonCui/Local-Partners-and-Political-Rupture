"""Step 1 of 2: unpack the Orbis archives in ORBIS_ARCHIVES into the mirror folder ORBIS_UNPACKED
(both set in master_script/master.do).

Reads source_paths.txt (package folder). For every source with an archive, the unpacked member must
exist in ORBIS_UNPACKED at the listed path, next to an .extraction.json that records the archive volumes (size and
modification time), the member's size and CRC-32, and status "complete". For each source the script
  - keeps it when the record is complete, the archive volumes are unchanged and the member has the recorded size;
  - otherwise copies it from an earlier unpacked copy (--copy-from folders that hold the same files),
    computing the CRC-32 while copying and comparing it with the archive's own record;
  - otherwise extracts it with unar (or 7zz), which verifies the archive checksums, and checks the size.
Nothing in ORBIS_ARCHIVES is changed. Run master.do once first (it writes the settings). Usage:
  python3 master_script/unpack_archives.py            check, and unpack what is missing
  python3 master_script/unpack_archives.py --check    check only; exit code 1 if anything is missing
  python3 master_script/unpack_archives.py --copy-from "<folder with copies of the unpacked files>"
The SQL backup (DescriptiveData.bak) is restored into SQL Server once (README.txt); --check also confirms that the
database set in master.do answers in its Docker container."""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'master_script' / 'helpers'))
from orbis_io import read_sources, setting  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('--check', action='store_true')
p.add_argument('--copy-from', action='append', default=[], type=Path)
p.add_argument('--only', action='append', default=[], help='source key(s) to process')
a = p.parse_args()


def volumes(archive):
    """All volumes of a (possibly multi-part) archive."""
    archive = Path(archive)
    m = re.match(r'(.*)\.part0*1\.rar$', archive.name)
    if not m:
        return [archive] if archive.exists() else []
    vs = sorted(archive.parent.glob(m.group(1) + '.part*.rar'))
    return [v for v in vs if re.fullmatch(re.escape(m.group(1)) + r'\.part\d+\.rar', v.name)]


def listing(archive):
    """[(name, bytes, crc32 hex)] of the archive's members, from lsar -j (unar package) or 7zz l -slt."""
    if shutil.which('lsar'):
        j = json.loads(subprocess.run(['lsar', '-j', str(archive)], capture_output=True, text=True, check=True).stdout)
        out = []
        for e in j['lsarContents']:
            if e.get('XADIsDirectory'):
                continue
            crc = e.get('XADCRC32', e.get('RARCRC32', e.get('ZipCRC32')))
            out.append((e['XADFileName'], int(e['XADFileSize']), f'{crc:08X}' if crc is not None else None))
        return out
    seven = shutil.which('7zz') or shutil.which('7z')
    if seven:
        txt = subprocess.run([seven, 'l', '-slt', str(archive)], capture_output=True, text=True, check=True).stdout
        out = []
        for block in txt.split('\n\n'):
            f = dict(line.split(' = ', 1) for line in block.splitlines() if ' = ' in line)
            if 'Path' in f and 'Size' in f and f.get('Folder') != '+':
                out.append((f['Path'], int(f['Size']), f.get('CRC')))
        return out
    try:  # pure-Python header reader for RAR archives (pip install rarfile); lists members but cannot extract
        import rarfile
        return [(i.filename, i.file_size, f'{i.CRC:08X}') for i in rarfile.RarFile(str(archive)).infolist()
                if not i.is_dir()]
    except ImportError:
        pass
    raise SystemExit('Install unar (brew install unar) or 7-Zip (brew install sevenzip) to read the archives.')


def record(dest):
    f = Path(dest).parent / '.extraction.json'
    return json.loads(f.read_text()) if f.exists() else None


def unchanged(rec, vols):
    """True when every archive volume has the size and modification time recorded at extraction. Volumes are matched
    by file name, so the check does not depend on where the drives are mounted. Times are compared to the second."""
    old = {Path(v['path']).name: (v['bytes'], v['mtime_ns'] // 10**9) for v in rec.get('volumes', [])}
    return len(old) == len(vols) and all(old.get(v.name) == (v.stat().st_size, v.stat().st_mtime_ns // 10**9)
                                         for v in vols)


def status(dest, rec, vols):
    """Why an unpacked file cannot be used as it is, or None when it can."""
    if not dest.exists():
        return 'not unpacked'
    if not rec or rec.get('status') != 'complete':
        return 'no complete .extraction.json record'
    if not dest.stat().st_size == rec.get('written_bytes') == rec.get('expected_bytes'):
        return f'size {dest.stat().st_size:,} differs from the record ({rec.get("expected_bytes")})'
    if not vols:
        return 'archive not found in ORBIS_ARCHIVES'
    if not unchanged(rec, vols):
        return 'archive volumes changed since extraction'
    return None


def crc_copy(src, dest):
    crc = 0
    with open(src, 'rb') as i, open(dest, 'wb') as o:
        while True:
            b = i.read(64 << 20)
            if not b:
                break
            crc = zlib.crc32(b, crc)
            o.write(b)
    return f'{crc & 0xFFFFFFFF:08X}'


def write_record(dest, archive, vols, member, how, started):
    rec = dict(source=str(archive), destination=str(Path(dest).parent),
               volumes=[dict(path=str(v), bytes=v.stat().st_size, mtime_ns=v.stat().st_mtime_ns) for v in vols],
               members=[dict(name=member[0], bytes=member[1], crc32=member[2])], expected_bytes=member[1],
               written_bytes=Path(dest).stat().st_size, status='complete', method=how,
               started_utc=started, finished_utc=dt.datetime.now(dt.timezone.utc).isoformat())
    (Path(dest).parent / '.extraction.json').write_text(json.dumps(rec, indent=2))


missing = []
for key, rows in read_sources(ROOT / 'source_paths.txt').items():
    if a.only and key not in a.only:
        continue
    for dest, archive in rows:
        if archive is None:
            continue
        dest, archive = Path(dest), Path(archive)
        vols = volumes(archive)
        rec = record(dest)
        why = status(dest, rec, vols)
        if why is None:
            print(f'OK        {key}: {dest.name} ({dest.stat().st_size:,} bytes, unpacked {rec.get("finished_utc", "")[:10]})', flush=True)
            continue
        if a.check:
            print(f'MISSING   {key}: {dest} ({why})', flush=True)
            missing.append(key)
            continue
        members = [m for m in listing(archive) if m[0].split('/')[-1] == dest.name]
        assert len(members) == 1, (archive, dest.name, members)
        member = members[0]
        dest.parent.mkdir(parents=True, exist_ok=True)
        started = dt.datetime.now(dt.timezone.utc).isoformat()
        copy = next((d / dest.name for d in a.copy_from if (d / dest.name).exists()
                     and (d / dest.name).stat().st_size == member[1]), None)
        if copy is not None:
            print(f'COPY      {key}: {copy} -> {dest}', flush=True)
            part = dest.with_name(dest.name + '.partial')
            crc = crc_copy(copy, part)
            if member[2] and crc != member[2].upper():
                part.unlink()
                raise SystemExit(f'CRC mismatch for {copy}: {crc} against {member[2]} in {archive}')
            part.rename(dest)
            how = f'copied from {copy}, CRC-32 checked against the archive'
        else:
            print(f'EXTRACT   {key}: {archive} -> {dest}', flush=True)
            tmp = Path(tempfile.mkdtemp(dir=dest.parent))
            if shutil.which('unar'):
                subprocess.run(['unar', '-q', '-f', '-D', '-o', str(tmp), str(archive), member[0]], check=True)
                how = 'unar (archive checksums verified during extraction)'
            else:
                seven = shutil.which('7zz') or shutil.which('7z')
                subprocess.run([seven, 'x', '-y', f'-o{tmp}', str(archive), member[0]], check=True)
                how = '7-Zip (archive checksums verified during extraction)'
            got = next(tmp.rglob(dest.name))
            got.rename(dest)
            shutil.rmtree(tmp)
        if dest.stat().st_size != member[1]:
            raise SystemExit(f'{dest}: {dest.stat().st_size} bytes, archive lists {member[1]}')
        write_record(dest, archive, vols, member, how, started)
        print(f'DONE      {key}: {dest.stat().st_size:,} bytes', flush=True)

# SQL Server: the restored December 2021 descriptive database
container, database = setting('SQL_CONTAINER'), setting('SQL_DATABASE')
try:
    from sql_io import Container, query
    with Container():
        ok = query(f"SELECT name FROM sys.databases WHERE name = '{database}';").strip() == database
except Exception as e:  # docker missing or the container not created
    ok = False
    print('SQL check failed:', e, flush=True)
if ok:
    print(f'OK        SQL database {database} in container {container}', flush=True)
else:
    missing.append('sql_database')
    print(f'MISSING   SQL database {database} in container {container}. Restore it once from the backup listed as '
          f'sql_backup in source_paths.txt, e.g.\n'
          f"  RESTORE DATABASE [{database}] FROM DISK = '<backup path inside the container>' WITH MOVE ... (see README.txt)",
          flush=True)
if missing:
    print('Not ready:', ', '.join(missing), flush=True)
    sys.exit(1)
print('All unpacked sources are in place.', flush=True)
