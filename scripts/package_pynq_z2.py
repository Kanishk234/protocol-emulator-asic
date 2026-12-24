#!/usr/bin/env python3
"""Pack a PYNQ-Z2 build, host tools, programs and the notebook into one zip for Jupyter upload."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ('tripwire_pynq_z2.bit', 'tripwire_pynq_z2.hwh', 'manifest.txt')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path, help='a build/pynq-z2-vivado-* directory')
    parser.add_argument('--replays', type=Path, nargs='*', default=[], help='folders from record_replays.py')
    args = parser.parse_args()
    build = args.build
    files = [(build / name, name) for name in OVERLAY]
    files += [(path, path.name) for path in sorted((ROOT / 'fpga/pynq-z2').glob('*.ipynb'))]
    files += [(ROOT / 'tools/tripwire_spec.py', 'tools/tripwire_spec.py')]
    for package in ('host', 'tripc', 'tripsim'):
        files += [(path, str(path.relative_to(ROOT))) for path in sorted((ROOT / 'tools' / package).glob('*.py'))]
    files += [(path, str(path.relative_to(ROOT))) for path in sorted((ROOT / 'programs').glob('*.trw'))]
    files += [(path, f'replays/{path.name}') for folder in args.replays for path in sorted(folder.glob('*.rpl.gz'))]
    output = build / 'tripwire_pynq.zip'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path, name in files:
            archive.write(path, f'tripwire/{name}')
    print(output)


if __name__ == '__main__':
    main()
