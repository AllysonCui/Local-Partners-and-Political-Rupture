"""Reading the Orbis source files and running the byte-preserving filter (archive_filter.cpp).

Computer-specific settings (the two Orbis folders and the SQL Server container and database) are set in
master_script/master.do, which writes them to master_script/local_settings.txt on every run. Source files are
listed in source_paths.txt relative to the two Orbis folders. Extraction reads only the unpacked files;
master_script/unpack_archives.py makes and checks them."""
import json
import subprocess
from pathlib import Path

HELPERS = Path(__file__).resolve().parent
ROOT = HELPERS.parents[1]
FILTER = HELPERS / 'archive_filter'


SETTINGS_FILE = HELPERS.parent / 'local_settings.txt'


def setting(key):
    """A setting from the SETTINGS block of master.do (via master_script/local_settings.txt)."""
    if not SETTINGS_FILE.exists():
        raise SystemExit(f'{SETTINGS_FILE} is missing: edit the settings in master_script/master.do and run it')
    values = dict(line.split('\t', 1) for line in SETTINGS_FILE.read_text().splitlines() if '\t' in line)
    if not values.get(key):
        raise SystemExit(f'{key} is not set: edit the settings in master_script/master.do')
    return values[key]


def read_sources(path=ROOT / 'source_paths.txt'):
    """Return {key: [(unpacked path, archive path or None), ...]} from source_paths.txt."""
    unpacked, archives = Path(setting('ORBIS_UNPACKED')), Path(setting('ORBIS_ARCHIVES'))
    out = {}
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.split('\t')
        archive = str(archives / parts[2]) if len(parts) > 2 and parts[2] else None
        out.setdefault(parts[0], []).append((str(unpacked / parts[1]), archive))
    return out


def source(key):
    """Unpacked path for a key; a list of paths when the key is listed more than once."""
    v = [p for p, _ in read_sources()[key]]
    return v[0] if len(v) == 1 else v


def compile_filter():
    """Compile archive_filter.cpp once (needs a C++17 compiler, e.g. Xcode command line tools)."""
    if not FILTER.exists() or FILTER.stat().st_mtime < (HELPERS / 'archive_filter.cpp').stat().st_mtime:
        subprocess.run(['c++', '-O3', '-std=c++17', str(HELPERS / 'archive_filter.cpp'), '-o', str(FILTER)], check=True)
    return FILTER


def run_filter(src, dest, mode, selector, log, guo=None):
    """Filter one unpacked source file and return the last log line.
    mode is 'prefixes' (keep rows whose first two characters are listed) or 'ids' (keep rows whose first field is listed)."""
    if str(src).endswith(('.rar', '.zip')):
        raise ValueError(f'{src} is an archive: run master_script/unpack_archives.py and read the unpacked file')
    if not Path(src).exists():
        raise FileNotFoundError(f'{src} is missing: run master_script/unpack_archives.py')
    cmd = [str(compile_filter()), str(src), str(dest), mode, str(selector)]
    if guo:
        cmd.append(str(guo))
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    with open(log, 'w') as err:
        subprocess.run(cmd, stderr=err, check=True)
    last = Path(log).read_text().strip().splitlines()[-1]
    if not last.startswith('COMPLETE'):
        raise RuntimeError(f'incomplete scan of {src}: {last}')
    return last


def portable(folder):
    """Rewrite the paths in the JSON records under folder so that they do not depend on this computer:
    the package folder is dropped (paths become relative) and the two Orbis folders become
    <ORBIS_UNPACKED> and <ORBIS_ARCHIVES>."""
    subs = [(str(ROOT) + '/', ''),
            (setting('ORBIS_UNPACKED').rstrip('/') + '/', '<ORBIS_UNPACKED>/'),
            (setting('ORBIS_ARCHIVES').rstrip('/') + '/', '<ORBIS_ARCHIVES>/')]
    for p in Path(folder).rglob('*.json'):
        if p.name.startswith('._'):
            continue
        text = new = p.read_text()
        for a, b in subs:
            new = new.replace(a, b)
        if new != text:
            p.write_text(new)


def manifest(path, src, dest, verification, **extra):
    info = dict(full_file_scanned=True, source=str(src), source_bytes=Path(src).stat().st_size, output=str(dest),
                output_bytes=Path(dest).stat().st_size, verification=verification, **extra)
    Path(path).write_text(json.dumps(info, indent=2))
    return info
