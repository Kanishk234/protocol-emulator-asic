#!/usr/bin/env python3
"""The 7-clock reaction with anything else in the lane (formal/props/pin_reaction_busy.sv). No bound on time.

Four situations must be reachable, so that the proof is not empty. Three planted changes must break it: the same rule with an answer 100 clocks later, the rule without its urgent mark
(a routine step may then go first), and any rule in the slots before it.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha

sys.path.insert(0, str(ROOT/'tools'))
import tripwire_spec as S
from formal_pin_reaction import pack

RTL = ['trw_sync.v', 'trw_fabric.v', 'trw_chan_port.v', 'trw_chan_prod.v', 'trw_lane.v', 'trw_alu.v', 'trw_pin_io.v',
       'trw_pin_unit.v', 'trw_pin_rx.v', 'trw_pin_tx.v', 'trw_pin_bs.v', 'trw_pins.v', 'trw_defs.vh', 'trw_assert.vh']
PROPS = 'pin_reaction_busy.sv'
SBY = f"""[tasks]
proof
search
[options]
proof: mode prove
search: mode bmc
search: depth 20
aigsmt none
[engines]
proof: aiger rIC3 -e ic3
search: abc bmc3
[script]
read -formal -sv -I. {' '.join(n for n in RTL if n.endswith('.v'))} {PROPS}
prep -top pin_reaction_busy -flatten
techmap
opt -fast
setundef -anyseq
[files]
""" + '\n'.join(RTL + [PROPS, 'reaction_fixture.vh', 'slots.hex', 'pins.hex', 'k.hex']) + '\n'


def fixture(folder, target, urgent=1, delay=0, rival=0, reach=None):
    """The watched rule: on an edge of the pin, set the output pin to `target`."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in RTL:
        shutil.copyfile(ROOT/'src'/name, folder/name)
    shutil.copyfile(ROOT/'formal/props'/PROPS, folder/PROPS)
    (folder/'reaction_fixture.vh').write_text(
        f"`define REACTION_INITIAL_LEVEL 1'b{1 - target}\n`define REACTION_RESPONSE_LEVEL 1'b{target}\n"
        f"`define REACTION_RIVAL {rival}\n" + (f"`define REACTION_REACH {reach}\n" if reach is not None else ''))
    slot = pack(S.SLOT_FIELDS, dict(V=1, U=urgent, TE=1, TAG=S.TAGS['EVENT'], HE=1, HV=target, OP=S.OPS['MOVB'],
                                    DST=S.DST['O0'], ASRC=S.ASRC['I0'], DQ=1, BSEL=S.BSEL['k'], IMM=0, NSE=1, NS=1,
                                    OT=S.TAGS['CTRL']))
    (folder/'slots.hex').write_text(f'{slot:014x}\n' + '0\n'*11)
    pins = [pack(S.PIN_CFG_FIELDS, dict(pin_a=pin, pin_b=31, pin_c=31, pin_s=31, pin_n=31, period=256, idle=1 - target,
                                        ev_edge=edge, ev_qual=2)) for pin, edge in ((0, 1 if target else 2), (8, 0))]
    (folder/'pins.hex').write_text(''.join(f'{v:088x}\n' for v in pins))
    (folder/'k.hex').write_text(f"{(0x1800 if target else 0x1000) | delay:04x}\n")
    (folder/'proof.sby').write_text(SBY)


def main():
    out = ROOT/'build/formal_pin_reaction_busy'
    inputs = ['src/' + n for n in RTL] + ['formal/props/' + PROPS, 'scripts/formal_pin_reaction_busy.py',
                                          'spec/tripwire.yaml']
    before = {p: sha(ROOT/p) for p in inputs}
    jobs = {}
    for name, target in (('rising', 1), ('falling', 0)):
        jobs[f'{name} proof'] = dict(target=target), 'proof', 'PASS'
        for i in range(4):
            jobs[f'{name} reachable {i}'] = dict(target=target, reach=i), 'search', 'FAIL'      # found = reachable
        for label, change in {'late answer': dict(delay=100), 'not urgent': dict(urgent=0), 'rules before it': dict(rival=1)}.items():
            jobs[f'{name} fault: {label}'] = dict(target=target, **change), 'search', 'FAIL'

    def one(name):
        options, task, expected = jobs[name]
        folder = out/name.replace(': ', '-').replace(' ', '_')
        fixture(folder, **options)
        begin = time.monotonic()
        subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby', task], cwd=folder, capture_output=True, timeout=900)
        status = (folder/'run/status').read_text().split()[0]
        log = (folder/'run/logfile.txt').read_text()
        step = re.search(r'asserted in frame (\d+)', log)
        seconds = round(time.monotonic() - begin, 1)
        print(f'{name}: {status}{" in clock " + step[1] if step else ""}, {seconds} s', flush=True)
        if status != expected:
            raise RuntimeError(f'{name}: expected {expected}, got {status}')
        return dict(status=status, seconds=seconds, clock=int(step[1]) if step else None)

    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(jobs, pool.map(one, jobs)))
    if before != {p: sha(ROOT/p) for p in inputs}:
        raise ValueError('an input changed while the proof ran')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before, results=results), indent=2) + '\n')
    print('Busy-lane reaction:', len(results), 'checks as expected; receipt:', out/'result.json')


if __name__ == '__main__':
    main()
