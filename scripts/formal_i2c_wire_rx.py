#!/usr/bin/env python3
"""Prove native sampled-pad RX publication and the configured 8/1 framing.

Selected throughout, no TX commands/restart, immediately drained producer.
This is a receive-side lemma, not the complete memory-target transaction proof.
"""
import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha, DEPTH1_LOAD, corrupt_depth1_token, replace_unique
from formal_i2c_prefix_composition import configuration, replace_once

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file


RTL = ['trw_sync.v', 'trw_pin_io.v', 'trw_pin_unit.v', 'trw_pin_tx.v',
       'trw_pin_rx.v', 'trw_pin_bs.v', 'trw_chan_prod.v', 'trw_defs.vh', 'trw_assert.vh']


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    image, _ = compile_file(ROOT / 'programs/i2c_target_eeprom_guard.trw')
    pin = image['pins']['U0']
    expected = dict(pin_a=16, pin_b=17, pin_c=15, c_active=1, c_oe=True,
                    rxmode='linked_rx', rx_edge='rise', order='msb',
                    rx_nbits=8, rx_nbits2=1, rx_echo=False, ev_edge='both',
                    ev_qual=1, ev_reset=True, idle=1, od=True, txmode='shift',
                    tx_edge='fall', tx_lentok=True)
    for key, value in expected.items():
        if pin.get(key) != value:
            raise ValueError('Review changed wire-RX premise: ' + key)
    cfg = sum(int(w, 16) << (16 * n) for n, w in enumerate(image['pin_regs']['U0']))
    for name in RTL:
        shutil.copyfile(ROOT / 'src' / name, folder / name)
    text = (ROOT / 'formal/props/i2c_wire_rx.sv').read_text()
    if text.count('trw_chan_prod producer(') != 1:
        raise ValueError('Review changed wire-RX producer proof instance')
    (folder / 'service.sv').write_text(text.replace('@CFG@', f"352'h{cfg:088x}"))
    config = configuration('i2c_wire_rx', RTL, [], 190)
    read = 'read -formal -sv -I. ' + ' '.join(RTL) + ' service.sv'
    config = replace_once(config, read, 'proof: ' + read + '\ncover: ' +
                          read.replace('-sv -I.', '-sv -DTRW_RX_FIXED_WITNESS -I.'))
    config = config.replace('cover: depth 190', 'cover: depth 190\ncover: skip 170')
    (folder / 'proof.sby').write_text(config)
    return image['pin_regs']['U0']


def inject_publication_fault(path):
    """Corrupt only the default, instantiated producer load arm."""
    text = path.read_text()
    path.write_text(replace_unique(text, DEPTH1_LOAD, corrupt_depth1_token, 'corrupt_publication'))


def prove_wire_rx(folder, out):
    # Wall-clock budget only. Retain the original unbounded PDR configuration
    # and all cover/mutation obligations; timeout is not a successful proof.
    from formal_task_runtime import run_task
    return {
        'safety': run_task('proof.sby', folder, 'safety', out / 'safety',
                           'PASS', 'abc pdr', timeout_seconds=1200),
        'reachable': run('proof.sby', folder, 'reachable', out / 'reachable',
                         'PASS', 'smtbmc z3'),
    }


def main():
    out = ROOT / 'build/formal_i2c_wire_rx'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    inputs = ['src/' + n for n in RTL] + ['src/trw_chip.v', 'programs/i2c_target_eeprom_guard.trw',
        'formal/props/i2c_wire_rx.sv', 'scripts/formal_i2c_wire_rx.py',
        'scripts/formal_channels.py', 'scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_runtime.py',
        'tools/tripwire_spec.py', 'spec/tripwire.yaml']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {p: sha(ROOT / p) for p in inputs}
    folder = out / 'native'
    registers = prepare(folder)
    proofs = prove_wire_rx(folder, out)
    controls = {}
    mutations = {
        'wrong_order': ('trw_pin_rx.v', 'if (order)\n', 'if (!order)\n'),
        'lose_ack_framing': ('trw_pin_rx.v', '(two ? !fph_b : fph_b)', 'fph_b'),
        'corrupt_publication': ('trw_chan_prod.v', 'tok   <= tok_in;', "tok   <= tok_in ^ 18'd1;"),
    }
    for name, (source, old, new) in mutations.items():
        fault = out / (name + '-source')
        prepare(fault)
        path = fault / source
        if name == 'corrupt_publication':
            inject_publication_fault(path)
        else:
            path.write_text(replace_once(path.read_text(), old, new))
        config = (fault / 'proof.sby').read_text().replace('proof: mode prove',
            'proof: mode bmc\nproof: depth 190').replace('proof: abc pdr', 'proof: smtbmc z3')
        config = config.replace('proof: read -formal -sv -I.',
                                'proof: read -formal -sv -DTRW_RX_FIXED_WITNESS -I.')
        (fault / 'proof.sby').write_text(config)
        controls[name] = run('proof.sby', fault, 'safety', out / name, 'FAIL', 'smtbmc z3')
    if before != {p: sha(ROOT / p) for p in inputs}:
        raise ValueError('Wire RX proof inputs changed during run')
    receipt = dict(source_sha256=before, pin_registers=registers, proofs=proofs,
        mutation_controls=controls, observer_publication_clocks=3,
        safety_schedule='arbitrary pauses; no fixed-witness define',
        witness_schedule='advance asserted; allowed fastest schedule, covers/control traces only',
        scope='Native two-flop synchronizer, pin I/O, full U0 and producer; '
        'arbitrary two bytes and one-bit ACK samples, START/STOP; high/low '
        'phases at least four sampled clocks, arbitrary longer waits. '
        'Continuously selected, no TX commands/echo, no restart, producer immediately '
        'drained. EVENT polarity only; timestamp unchecked. Not guard selection, '
        'TX-controlled framing/echo, memory service, analog timing or a full transaction theorem.',
        phase4_gate_complete=False)
    (out / 'result.json').write_text(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    main()
