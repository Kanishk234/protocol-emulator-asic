#!/usr/bin/env python3
"""Prove the original ACK timing gates with a nine-clock command window.

The conservative prefix delivery bound is six clocks after RX publication;
the assumed three-clock wire-to-RX path therefore needs availability by nine.
This proves that wider TX-side premise, not native wire RX composition.
"""
import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha
from formal_i2c_ack_hold import HARNESS
from formal_i2c_prefix_composition import configuration, replace_once

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file


def main():
    out = ROOT / 'build/formal_i2c_ack_command_window'
    out.mkdir(parents=True, exist_ok=True)
    rtl = ['trw_pin_tx.v', 'trw_sync.v', 'trw_defs.vh', 'trw_assert.vh']
    inputs = ['src/' + p for p in rtl] + ['programs/i2c_target_eeprom_guard.trw',
        'programs/analysis/i2c_memory_linked_budget.json', 'spec/tripwire.yaml',
        'tools/tripwire_spec.py', 'scripts/formal_channels.py',
        'scripts/formal_i2c_ack_hold.py', 'scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_i2c_ack_command_window.py']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {p: sha(ROOT / p) for p in inputs}
    image, _ = compile_file(ROOT / 'programs/i2c_target_eeprom_guard.trw')
    pin = image['pins']['U0']
    for key, value in dict(txmode='shift', tx_edge='fall', tx_lentok=True,
                           order='msb', od=True, idle=1).items():
        if pin.get(key) != value:
            raise ValueError('Review changed ACK transmitter')
    if any(pin.get(key, 0) for key in ['tx_preload', 'carrier', 'stretch']):
        raise ValueError('Unsupported ACK command window')
    cfg = sum(int(w, 16) << (16 * i) for i, w in enumerate(image['pin_regs']['U0']))
    profiles = json.loads((ROOT / 'programs/analysis/i2c_memory_linked_budget.json').read_text())['profiles']
    results = {}
    for label in ['fast_at_20ns', 'fast_plus_at_20ns']:
        p = profiles[label]
        folder = out / label
        folder.mkdir(exist_ok=True)
        for name in rtl:
            shutil.copyfile(ROOT / 'src' / name, folder / name)
        text = HARNESS.replace('@CFG@', f"352'h{cfg:088x}")
        text = replace_once(text, 'assume(command_delay<=8);', 'assume(command_delay<=9);')
        text = text.replace('command_delay==8', 'command_delay==9')
        for key, value in [('HIGH', p['response_edge_min']), ('LOW', p['sample_edge_min']),
                           ('SETUP', p['required_setup'])]:
            text = text.replace('@' + key + '@', str(value))
        (folder / 'service.sv').write_text(text)
        depth = 2 * p['response_edge_min'] + p['sample_edge_min'] + 32
        (folder / 'proof.sby').write_text(configuration('i2c_ack_hold', rtl, [], depth))
        results[label] = {'profile': p}
        for task, engine in [('safety', 'abc pdr'), ('reachable', 'smtbmc z3')]:
            results[label][task] = run('proof.sby', folder, task, out / (label + '-' + task), 'PASS', engine)
    folder = out / 'suppress-ack-source'
    folder.mkdir(exist_ok=True)
    base = out / 'fast_plus_at_20ns'
    for path in base.iterdir():
        if path.is_file():
            shutil.copyfile(path, folder / path.name)
    path = folder / 'trw_pin_tx.v'
    path.write_text(replace_once(path.read_text(), 'wire        bit_o = sreg[bi];',
                                "wire        bit_o = 1'b1;"))
    config = (folder / 'proof.sby').read_text()
    config = config.replace('proof: mode prove', 'proof: mode bmc\nproof: depth 80')
    config = config.replace('proof: abc pdr', 'proof: smtbmc z3')
    (folder / 'proof.sby').write_text(config)
    fault = run('proof.sby', folder, 'safety', out / 'suppress-ack', 'FAIL', 'smtbmc z3')
    if before != {p: sha(ROOT / p) for p in inputs}:
        raise ValueError('ACK window sources changed')
    result = dict(source_sha256=before, pin_registers=image['pin_regs']['U0'],
        max_command_availability_clocks=9, results=results, suppress_ack=fault,
        scope='Original declared 400 kHz/1 MHz digital ACK/NACK setup and hold gates, '
        'with command availability up to nine clocks into the initial high phase. '
        'Native transmitter and synchronizer; initially idle, continuously selected, '
        'one response. Wider command premise only; no native wire RX or full transaction claim.',
        phase4_gate_complete=False)
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
