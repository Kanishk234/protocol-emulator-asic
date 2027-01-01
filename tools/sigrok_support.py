"""Independent decoder invocation, with pinned upstream libsigrokdecode decoders.

Only subprocesses using a vendored decoder receive that directory's
SIGROKDECODE_DIR. Capture samples and external protocol timings are never
changed to accommodate a decoder.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]
PS2_VENDOR = ROOT / 'test_internal/vendor/libsigrokdecode_ps2'
ISSUE61_VENDOR = ROOT / 'test_internal/vendor/libsigrokdecode_issue61'


def verify_vendor(vendor_dir):
    provenance = json.loads((vendor_dir/'PROVENANCE.json').read_text(encoding='utf-8'))
    for name, info in provenance['files'].items():
        if hashlib.sha256((vendor_dir/name).read_bytes()).hexdigest() != info['sha256']:
            raise ValueError(f'Pinned decoder source/license changed ({vendor_dir.name}): {name}')
    return provenance


def decoder_environment(decoder):
    env = dict(os.environ)
    names = {part.split(':',1)[0] for part in decoder.split(',')}
    if 'ps2' in names:
        verify_vendor(PS2_VENDOR)
        env['SIGROKDECODE_DIR'] = str(PS2_VENDOR)
    elif names & {'sbus_futaba', 'cjtag'}:
        verify_vendor(ISSUE61_VENDOR)
        env['SIGROKDECODE_DIR'] = str(ISSUE61_VENDOR)
    return env


def decode(vcd, decoder, annotation=None, *, required=False, sample_numbers=False):
    if os.environ.get('TRIPWIRE_SKIP_SIGROK') == '1' or shutil.which('sigrok-cli') is None:
        if required:
            raise RuntimeError('Required independent sigrok decoding unavailable or disabled')
        return None
    command = ['sigrok-cli','-i',str(vcd),'-I','vcd','-P',decoder]
    if annotation:
        command += ['-A',annotation]
    if sample_numbers:
        command.append('--protocol-decoder-samplenum')
    return subprocess.run(command,env=decoder_environment(decoder),
                          capture_output=True,text=True,check=True).stdout
