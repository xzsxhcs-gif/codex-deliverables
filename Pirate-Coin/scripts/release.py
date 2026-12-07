"""Assemble source and static releases, optionally exposing copies on the owner site."""
import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
VERSION = '1.0.0'
DOCS = ['README.md','AGENTS.md','GAME_DESIGN.md','ASSET_REQUIREMENTS.md','ASSET_LICENSES.md','TEST_REPORT.md']

def files_in(directory):
    for path in sorted(directory.rglob('*')):
        if path.is_file() and not any(part in {'__pycache__','downloads','results'} for part in path.relative_to(directory).parts):
            yield path

def pack(target, entries):
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for path, name in entries:
            item = zipfile.ZipInfo(name, date_time=(2026,12,7,0,0,0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            archive.writestr(item, path.read_bytes())
    with zipfile.ZipFile(target) as archive:
        failed = archive.testzip()
        if failed:
            raise ValueError('ZIP verification failed for '+failed)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--site-downloads', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    web = out / ('Pirate-Coin-Web-'+VERSION+'.zip')
    source = out / ('Pirate-Coin-'+VERSION+'.zip')
    static = list(files_in(DIST))
    if not (DIST / 'index.html').is_file():
        raise SystemExit('Run npm run offline before packaging.')
    pack(web, ((p, p.relative_to(DIST).as_posix()) for p in static))
    entries = [ROOT / n for n in DOCS+['.gitignore','index.html','style.css','package.json','tsconfig.json']]
    for name in ['src','scripts','public','test']:
        entries.extend(files_in(ROOT / name))
    entries.extend(static)
    pack(source, ((p, 'Pirate-Coin/'+p.relative_to(ROOT).as_posix()) for p in entries))
    outputs = [source,web]
    for file in [ROOT/'release'/'Pirate-Coin-Play.html',ROOT/'ASSET_REQUIREMENTS.md',ROOT/'TEST_REPORT.md']:
        dest=out/file.name
        if file.resolve()!=dest: shutil.copy2(file,dest)
        outputs.append(dest)
    if args.site_downloads:
        directory=DIST/'downloads'
        directory.mkdir(exist_ok=True)
        for file in outputs: shutil.copy2(file,directory/file.name)
    for file in outputs: print(file.name, file.stat().st_size)
if __name__=='__main__':
    main()

