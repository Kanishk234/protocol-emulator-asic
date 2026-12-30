#!/usr/bin/env python3
"""Prove the channel rules for all nine senders to all nine receivers (formal/props/channel_all.sv). No time limit.

For each sender one proof, one reachability run and one planted fault: the fabric forgets one of its receivers.
Eight more planted faults change the shared receiver port and the sender itself.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import shutil
import sys

from formal_channels import ROOT, run, sha

sys.path.insert(0, str(ROOT/'tools'))
import tripwire_spec as S

RTL = ['trw_chan_prod.v', 'trw_chan_port.v', 'trw_fabric.v', 'trw_assert.vh']
SBY = '''[tasks]
proof
reach
[options]
proof: mode prove
reach: mode cover
reach: depth 12
[engines]
proof: abc pdr
reach: smtbmc bitwuzla
[script]
read -formal -sv -I. trw_chan_prod.v trw_chan_port.v trw_fabric.v channel_all.sv
chparam -set SOURCE {source} -set CODE 36'h{code:09x} -set WIRES 36'h{wires:09x} channel_all
prep -top channel_all -flatten
[files]
trw_assert.vh
trw_chan_prod.v
trw_chan_port.v
trw_fabric.v
channel_all.sv
'''


def code(sender):
    """Each receiver's `sel` value for this sender, 4 bits each, from the spec. 15 if they are not wired."""
    name, value = S.FABRIC_PRODUCERS[sender], 0
    for i, receiver in enumerate(S.FABRIC_CONSUMERS):
        legal = S.LEGAL_SOURCES[receiver]
        value |= (legal.index(name) if name in legal else 15) << 4*i
    return value


# How many senders each receiver can name, 4 bits each
WIRES = sum(len(S.LEGAL_SOURCES[receiver]) << 4*i for i, receiver in enumerate(S.FABRIC_CONSUMERS))


def forget(sender):
    """Remove the last receiver from the rule that tells this sender that everyone is done."""
    def change(text):
        rule = re.search(rf'assign all_taken\[{sender}\] = .*?;', text, re.S)[0]
        return text.replace(rule, rule[:rule.rindex('\n')] + ';')
    return 'trw_fabric.v', change


def swap(name, old, new):
    def change(text):
        if text.count(old) != 1:
            raise RuntimeError(f'{old!r} is not there exactly once')
        return text.replace(old, new)
    return name, change


def main():
    out = ROOT/'build/formal_channel_all'
    shutil.rmtree(out, ignore_errors=True)
    inputs = ['src/' + n for n in RTL] + ['formal/props/channel_all.sv', 'scripts/formal_channel_all.py', 'spec/tripwire.yaml']
    before = {p: sha(ROOT/p) for p in inputs}
    jobs = {}
    for i, name in enumerate(S.FABRIC_PRODUCERS):
        jobs[f'{name} proof'] = i, 'proof', None, 'PASS'
        jobs[f'{name} reach'] = i, 'reach', None, 'PASS'
        jobs[f'{name} fault: a receiver is forgotten'] = i, 'proof', forget(i), 'FAIL'
    for label, fault in {
        'a token is used up without a take': swap('trw_chan_port.v', 'wire took     = avail && take;', 'wire took     = avail;'),
        'a full sender is overwritten': swap('trw_chan_prod.v', 'assign load = load_req && free;', 'assign load = load_req;'),
        'new settings show the old token': swap('trw_chan_port.v', 'last_seq <= w_seq;', 'last_seq <= !w_seq;'),
        'a tap does not count what it missed': swap('trw_chan_port.v', 'assign dropped = missed ? count_incremented', "assign dropped = 1'b0 ? count_incremented"),
        'clearing beats a new miss': swap('trw_chan_port.v', 'missed ? count_incremented\n                   : pending_clear ? 8\'d0 : count_base;', 'pending_clear ? 8\'d0\n                   : missed ? count_incremented : count_base;'),
        'a port that is off offers tokens': swap('trw_chan_port.v', 'wire present  = en && s_valid', 'wire present  = s_valid'),
        'an unused sel value names a sender': swap('trw_chan_port.v', '<= ({28\'d0, cfg_sel} == sm);', '<= ({28\'d0, cfg_sel} == sm) || (cfg_sel == 4\'d14 && sm == 0);'),
        'the tag filter is off': swap('trw_chan_port.v', 'assign avail    = present && accepted;', 'assign avail    = present;'),
    }.items():
        jobs[f'fault: {label}'] = 8, 'proof', fault, 'FAIL'

    def one(name):
        source, task, fault, expected = jobs[name]
        folder = out/re.sub(r'\W+', '_', name)
        folder.mkdir(parents=True)
        for file in RTL:
            shutil.copyfile(ROOT/'src'/file, folder/file)
        shutil.copyfile(ROOT/'formal/props/channel_all.sv', folder/'channel_all.sv')
        if fault:
            path, change = folder/fault[0], fault[1]
            path.write_text(change(path.read_text()))
        (folder/'proof.sby').write_text(SBY.format(source=source, code=code(source), wires=WIRES))
        return run('proof.sby', folder, task, out/(folder.name + '-run'), expected,
                   'abc pdr' if task == 'proof' else 'smtbmc bitwuzla')

    with ThreadPoolExecutor(6) as pool:
        results = dict(zip(jobs, pool.map(one, jobs)))
    if before != {p: sha(ROOT/p) for p in inputs}:
        raise ValueError('an input changed while the proofs ran')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before, results=results), indent=2) + '\n')
    print('All nine senders:', len(results), 'checks as expected; receipt:', out/'result.json')


if __name__ == '__main__':
    main()
