"""Write and CRC-check the CodecLab source release archive."""
import argparse
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
DIRECTORIES = ('av1', 'core', 'decoder_sources', 'docs', 'hm', 'notices', 'tests', 'tools', 'ui')
FILES = (
    'main.py', 'README.md', 'VERSION', 'requirements.txt', 'CodecLab.spec',
    'package_source.py', 'build.ps1', 'build_exe.bat', 'CHANGELOG.md',
    'TEST_RESULTS.txt', 'BETA.md', 'CABAC.md', 'FINAL.md', 'RC2.md', 'RC2B.md', 'STABLE.md',
)


def package(destination):
    files = [ROOT / name for name in FILES]
    for dirname in DIRECTORIES:
        directory = ROOT / dirname
        if not directory.is_dir():
            raise FileNotFoundError(directory)
        files.extend(p for p in sorted(directory.rglob('*')) if p.is_file() and not any(
            part.startswith('.') or part == '__pycache__' for part in p.relative_to(directory).parts))
    temporary = destination.with_suffix('.zip.tmp')
    try:
        with ZipFile(temporary, 'w', ZIP_DEFLATED, compresslevel=4) as output:
            for path in files:
                output.write(path, 'CodecLab-V4.0/' + path.relative_to(ROOT).as_posix())
        with ZipFile(temporary, 'r') as archive:
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f'Archive validation failed: {bad}')
            print(f'{len(archive.infolist())} files passed archive CRC verification')
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip', type=Path)
    package(parser.parse_args().zip.resolve())
