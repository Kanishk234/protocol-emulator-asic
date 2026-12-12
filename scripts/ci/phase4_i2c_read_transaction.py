"""Decode a complete finite native cold two-byte read/NACK/STOP transaction."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from phase4_coverage import ROOT, sha
from phase4_i2c_controller_response import frames, validate
from phase4_i2c_native_controller import native_frames, validate_native
from phase4_i2c_owner_witness import mux_frames, validate_mux
from phase4_i2c_read_byte_witness import verify_record
from phase4_i2c_advance_read import READS


FIELDS = {'transaction_done', 'guard_level', 'guard_oe', 'guard_take', 'available',
          'total_reads', 'command_count', 'lane_take', 'heads',
          'memory_seq', 'memory_valid', 'memory_token'}


def suffix_frames(path):
    scope, names, values, rows = [], {}, {}, []
    now = None

    def number(bits):
        return int(bits, 2) if bits and set(bits) <= {'0', '1'} else None

    def save():
        if now is None or now % 10:
            return
        row = {('lane_take_full' if n == 'lane_take' else n): number(values.get(c, 'x'))
               for n, c in names.items() if n != 'heads'}
        bits = values.get(names['heads'], 'x').rjust(162, 'x')
        for n, offset in [('head1', 18), ('head5', 90)]:
            row[n] = number(bits[162-offset-18:162-offset])
        rows.append(row)

    for line in Path(path).read_text().splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == '$scope':
            scope.append(words[2])
        elif words[0] == '$upscope':
            scope.pop()
        elif words[0] == '$var' and scope == ['i2c_first_ack'] and words[4] in FIELDS:
            names[words[4]] = words[3]
        elif line.startswith('#'):
            save()
            now = int(line[1:])
        elif line.startswith('b'):
            bits, code = line[1:].split()
            values[code] = bits
    if set(names) != FIELDS:
        raise ValueError('Missing native transaction observations: '+str(FIELDS-set(names)))
    save()
    return rows


def validate_transaction(rows):
    rows = [r for r in rows if r.get('active') == 1]
    ends = [i for i, r in enumerate(rows) if r.get('transaction_done') == 1]
    if not ends:
        raise ValueError('Missing completed transaction')
    rows = rows[:ends[0]+1]
    rises, falls, samples, starts, stops, publications = [], [], [], [], [], []
    commands, lane, replies, memory, guard, reads = [], [], [], [], [], []
    command_clocks, memory_clocks, reply_clocks, producer_changes = [], [], [], []
    pscl = psda = 1
    for i, r in enumerate(rows):
        for n in ['raw_scl', 'raw_sda', 'master_sda', 'target_out', 'target_oe', 'target_low',
                  'rx_load', 'command_take', 'lane_take', 'memory_take', 'guard_take', 'memory_en', 'memory_we']:
            if type(r.get(n)) is not int or r[n] not in [0, 1]:
                raise ValueError('Unknown transaction wire/control')
        scl, sda = r['raw_scl'], r['raw_sda']
        if r['target_low'] != int(bool(r['target_oe'] and not r['target_out'])) or sda != int(bool(r['master_sda'] and not r['target_low'])):
            raise ValueError('Broken native open-drain bus')
        if scl and pscl and sda != psda:
            (stops if sda else starts).append(i)
        if scl and not pscl:
            rises.append(i)
            samples.append(sda)
        if pscl and not scl:
            falls.append(i)
        if r['rx_load']:
            publications.append((i, r.get('rx_tag'), r.get('rx_data')))
        if r['command_take']:
            commands.append(r.get('head4'))
            command_clocks.append(i)
        if r['lane_take']:
            lane.append(r.get('head0'))
        if r.get('lane_take_full', 0) & 2:
            replies.append(r.get('head1'))
            reply_clocks.append(i)
        if r['memory_take']:
            memory.append(r.get('head3'))
            memory_clocks.append(i)
        if i and r.get('memory_seq') != rows[i-1].get('memory_seq'):
            producer_changes.append((i, r.get('memory_seq'), r.get('memory_valid'), r.get('memory_token')))
        if r['guard_take']:
            guard.append(r.get('head5'))
        if r['memory_we']:
            raise ValueError('Unexpected write during read transaction')
        if r['memory_en']:
            if r.get('tnow') % 4 != 1 or i+1 >= len(rows):
                raise ValueError('Invalid native SRAM grant/return')
            reads.append((r.get('memory_addr'), rows[i+1].get('memory_data')))
        pscl, psda = scl, sda
    expected_samples = [int(b) for b in '10100001']+[0]+[1]*8+[0]+[1]*8+[1]+[0]
    if len(starts) != 1 or len(stops) != 1 or len(rises) != 28 or len(falls) != 28 or samples != expected_samples:
        raise ValueError('Wrong complete read/STOP wire framing')
    if falls[0]-starts[0] < 40 or stops[0]-rises[-1] < 8 or falls[18]-rises[17] < 13:
        raise ValueError('Invalid START/ACK-delivery/STOP setup interval')
    if any(b-a < 8 for a, b in zip(sorted(rises[18:27]+falls[18:28]), sorted(rises[18:27]+falls[18:28])[1:])):
        raise ValueError('Short second-byte clock phase')
    if ([tag for _, tag, _ in publications] != [2, 0, 0, 0, 2]
            or publications[0][2] & 0x8000 or not publications[-1][2] & 0x8000
            or [v for _, _, v in publications[1:4]] != [161, 0, 1]):
        raise ValueError('Wrong native RX data/event sequence')
    if commands != [0, 0x70ff, 0x70ff] or replies != [255, 255]:
        raise ValueError('Wrong native reply/TX command sequence')
    if ([row[1:] for row in producer_changes] != [(1, 1, 255), (0, 1, 255)]
            or len(reply_clocks) != 2 or any(pub[0] > take for pub, take in zip(producer_changes, reply_clocks))):
        raise ValueError('Wrong actual native producer sequence/publication')
    if lane != [0x20000, 161, 0, 1, 0x28000]:
        raise ValueError('Wrong projected-event/data L0 takes')
    if memory != [0x13009, 1, 0, 1, 0x13002] or guard != [0x13009, 0x13002]:
        raise ValueError('Wrong native L1/guard multicast delivery')
    ack_to_command = command_clocks[2]-memory_clocks[2]
    if not 0 < ack_to_command <= 8 or not memory_clocks[2] < reply_clocks[1] < command_clocks[2]:
        raise ValueError('Invalid actual ACK/reply/next-command latency')
    expected_reads = READS+[(34 if address == 33 else address, value) for address, value in READS]
    if reads != expected_reads:
        raise ValueError('Wrong fourteen native SRAM requests/returns')
    end = rows[-1]
    expected_end = dict(memory_debug_state=0, memory_debug_flags=0, memory_debug_pending=0,
        memory_debug_regs=0x000000ff00ff0002, memory_debug_rpc=304, memory_debug_rir_valid=0,
        lane_state=0, available=0, guard_level=1, guard_oe=1, total_reads=14, command_count=3,
        raw_scl=1, raw_sda=1, target_oe=0, memory_en=0, memory_we=0)
    if any(end.get(n) != value for n, value in expected_end.items()):
        raise ValueError('Transaction did not return to drained native idle')
    return dict(address=161, read_bytes=[255, 255], controller_bits=[0, 1],
        start_clock=starts[0], stop_clock=stops[0], completion_clock=len(rows)-1,
        rx_publications=publications, l0_takes=lane, l1_takes=memory, guard_takes=guard,
        native_replies=replies, tx_commands=commands, sram_reads=reads,
        native_publications=producer_changes, ack_to_next_command_clocks=ack_to_command,
        final_pointer=2, final_cache=255, final_lanes_idle=True)


def main(folder):
    folder = Path(folder)
    out = folder/'finite_review.json'
    out.unlink(missing_ok=True)
    receipt = folder/'stage-witness.json'
    proof = json.loads(receipt.read_text())
    revision = proof.get('source_revision', '')
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Missing historical source identity')
    for name, digest in proof['source_sha256'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe source path')
        if hashlib.sha256(subprocess.check_output(['git', 'show', revision+':'+name], cwd=ROOT)).hexdigest() != digest:
            raise ValueError('Changed historical source input: '+name)
    record = proof['proofs']['reachable']
    if record['status'] != 'PASS' or len(record['witnesses_sha256']) != 1:
        raise ValueError('Missing whole transaction cover')
    verify_record(folder/'reachable', record)
    decoded = {}
    for name in record['witnesses_sha256']:
        path = folder/'reachable'/name
        wire, native, suffix = frames(path), native_frames(path), suffix_frames(path)
        if len({len(wire), len(native), len(suffix)}) != 1:
            raise ValueError('Different transaction observation clocks')
        rows = [dict(w, **n, **s) for w, n, s in zip(wire, native, suffix)]
        decoded[name] = dict(first_controller=validate(wire), native_prefix=validate_native(wire, native),
            owner_mux=validate_mux(mux_frames(path)),
            transaction=validate_transaction(rows))
        # These reject corrupted evidence; they are separate from the HDL
        # mutation controls and cannot replace those design checks.
        refusals = {}
        active = [i for i, row in enumerate(rows) if row.get('active') == 1]
        end = next(i for i in active if rows[i].get('transaction_done') == 1)
        for fault in ['sram_return', 'missing_read', 'stop_delivery', 'reply', 'tx_word',
                      'stop_polarity', 'final_state', 'read_counter']:
            bad = [dict(row) for row in rows]
            if fault in ['sram_return', 'missing_read']:
                i = next(i for i in active if bad[i].get('memory_en') and bad[i].get('memory_addr') == 34)
                if fault == 'sram_return':
                    bad[i+1]['memory_data'] ^= 1
                else:
                    bad[i]['memory_en'] = 0
            elif fault == 'stop_delivery':
                i = next(i for i in active if bad[i].get('memory_take') and bad[i].get('head3') == 0x13002)
                bad[i]['head3'] ^= 1
            elif fault == 'reply':
                i = next(i for i in active if bad[i].get('lane_take_full', 0) & 2)
                bad[i]['head1'] ^= 1
            elif fault == 'tx_word':
                i = [i for i in active if bad[i].get('command_take')][-1]
                bad[i]['head4'] ^= 1
            elif fault == 'stop_polarity':
                i = [i for i in active if bad[i].get('rx_load')][-1]
                bad[i]['rx_data'] ^= 0x8000
            elif fault == 'final_state':
                bad[end]['memory_debug_state'] = 7
            else:
                bad[end]['total_reads'] = 13
            try:
                validate_transaction(bad)
            except ValueError:
                refusals[fault] = 'REJECTED'
            else:
                raise ValueError('Decoder accepted corrupt transaction evidence: '+fault)
        decoded[name]['decoder_corruption_checks'] = refusals
    sources = ['scripts/ci/phase4_i2c_read_transaction.py', 'scripts/ci/phase4_i2c_controller_response.py',
        'scripts/ci/phase4_i2c_native_controller.py',
        'scripts/ci/phase4_i2c_owner_witness.py', 'scripts/ci/phase4_i2c_read_byte_witness.py',
        'scripts/ci/phase4_i2c_advance_read.py', 'scripts/ci/phase4_coverage.py']
    out.write_text(json.dumps(dict(ci_run=proof['ci_run'], source_revision=revision,
        source_sha256=proof['source_sha256'], proof_receipt_sha256=sha(receipt),
        decoder_source_sha256={n: sha(ROOT/n) for n in sources}, covers=decoded,
        finite_cold_read_transaction_accepted=True, unbounded_acceptance=False,
        phase4_gate_complete=False,
        scope='Finite cold two-FF-byte read, ACK/NACK, STOP multicast and drained idle; fourteen real SRAM returns. Preserves the proved EVENT timestamp projection, literal initial FF/read-only SRAM and named digital schedule. No generic read/write/recovery or whole L5b acceptance.'), indent=2)+'\n')
    print('Complete finite cold read/STOP transaction independently decoded; no unbounded acceptance')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder', type=Path, required=True)
    main(p.parse_args().folder)
