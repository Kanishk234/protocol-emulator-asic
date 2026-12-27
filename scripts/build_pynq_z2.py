#!/usr/bin/env python3
"""Build the PYNQ-Z2 overlay (.bit and .hwh) and check its routed internal clock timing."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_basys3 import CMD_EXE, WINDOWS_DRIVE, windows_argument, windows_vivado
from check_basys3_synthesis import ROOT, project_sources

BOARD = ('host_stream.v', 'peer_devices.v', 'replay.v', 'text_screen.v', 'text_font.mem',
         'tripwire_pynq_core.v', 'tripwire_pynq_z2.v', 'tripwire_pynq_z2.xdc',
         'build.tcl')
RESULTS = ('*.bit', '*.hwh', '*.rpt', '*.dcp')


def windows_temp():
    """Vivado block designs need a local Windows path, so a WSL build is staged on that drive."""
    text = subprocess.check_output([str(CMD_EXE), '/d', '/c', 'echo %TEMP%'], cwd=WINDOWS_DRIVE, text=True)
    return Path(subprocess.check_output(['wslpath', '-u', text.strip()], text=True).strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--patch', type=Path, help='apply this diff to the staged copy, for testing a proposed fix')
    patch = parser.parse_args().patch
    vivado = shutil.which('vivado')
    batch = windows_vivado() if vivado is None else None
    if vivado is None and batch is None:
        raise SystemExit('Vivado with Zynq-7000 support is required')
    _, sources = project_sources()
    (ROOT / 'build').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='pynq-z2-vivado-', dir=ROOT / 'build'))
    print(f'Vivado run directory: {out}', flush=True)

    stage = Path(tempfile.mkdtemp(prefix='trw-', dir=windows_temp() if batch else out))
    board = [f'fpga/pynq-z2/{name}' for name in BOARD]
    headers = [str(path.relative_to(ROOT)) for path in (ROOT / 'src').glob('*.vh')]
    for name in [*sources, *headers, *board]:
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, stage / name)
    if patch:
        subprocess.run(['patch', '-p1', '--no-backup-if-mismatch', '-i', str(patch.resolve())], cwd=stage, check=True)
    run = stage / 'r'
    run.mkdir()

    verilog = [*sources, *(name for name in board if name.endswith('.v'))]
    script = stage / 'fpga/pynq-z2/build.tcl'
    arguments = [stage, run, *(stage / name for name in verilog)]
    if batch is not None:
        command = [str(CMD_EXE), '/d', '/c', windows_argument(batch, '-w'), '-mode', 'batch', '-nojournal',
                   '-nolog', '-source', windows_argument(script), '-tclargs', *map(windows_argument, arguments)]
        cwd = WINDOWS_DRIVE
    else:
        command = [vivado, '-mode', 'batch', '-nojournal', '-nolog', '-source', str(script),
                   '-tclargs', *map(str, arguments)]
        cwd = run
    with (out / 'vivado.log').open('w') as stream:
        status = subprocess.run(command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT).returncode
    for pattern in RESULTS:
        for path in run.glob(pattern):
            shutil.copy2(path, out)
    if status or not (out / 'tripwire_pynq_z2.bit').is_file():
        raise SystemExit(f'Build failed. Log: {out}/vivado.log  Staged files: {stage}')

    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()
    lines = [f'commit {commit}{" (uncommitted changes)" if dirty else ""}']
    lines += [f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}'
              for path in (out / 'tripwire_pynq_z2.bit', out / 'tripwire_pynq_z2.hwh')]
    if patch:
        lines.insert(1, f'with {patch.name} {hashlib.sha256(patch.read_bytes()).hexdigest()}')
    (out / 'manifest.txt').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    shutil.rmtree(stage)


if __name__ == '__main__':
    main()
