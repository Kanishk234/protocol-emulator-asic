"""Independently decode finite native ACK-to-next-read-command witnesses."""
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


FIELDS = {'active', 'controller_done', 'second_command_done', 'memory_valid',
          'memory_seq', 'memory_token', 'memory_take', 'lane_take',
          'command_take', 'native_reply_word', 'l0_reply_word', 'next_command_word'}


def reply_frames(path):
    scope, names, values, rows = [], {}, {}, []
    now = None

    def number(bits):
        return int(bits, 2) if bits and set(bits) <= {'0', '1'} else None

    def save():
        if now is None or now % 10:
            return
        row = {n: number(values.get(c, 'x')) for n, c in names.items() if n != 'heads'}
        bits = values.get(names['heads'], 'x').rjust(162, 'x')
        for n, offset in [('l0_reply_head', 18), ('controller_head', 54), ('tx_head', 72)]:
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
        elif words[0] == '$var' and scope == ['i2c_first_ack'] and words[4] in FIELDS | {'heads'}:
            names[words[4]] = words[3]
        elif line.startswith('#'):
            save()
            now = int(line[1:])
        elif line.startswith('b'):
            bits, code = line[1:].split()
            values[code] = bits
    if set(names) != FIELDS | {'heads'}:
        raise ValueError('Missing native next-command observations')
    save()
    return rows


def validate_reply(rows):
    rows = [r for r in rows if r.get('active') == 1]
    ends = [i for i, r in enumerate(rows) if r.get('second_command_done') == 1]
    if not ends:
        raise ValueError('Missing next-command endpoint')
    rows = rows[:ends[0]+1]
    if any(type(r.get(n)) is not int for r in rows for n in FIELDS):
        raise ValueError('Unknown native reply/control observation')
    ctl = [i for i, r in enumerate(rows) if r.get('controller_done') == 1]
    if not ctl or ctl[0] == 0:
        raise ValueError('Missing controller history')
    start = ctl[0]-1
    if rows[start].get('memory_take') != 2 or rows[start].get('controller_head') != 0:
        raise ValueError('Missing actual native controller ACK take')
    published, consumed, commands = [], [], []
    for i, r in enumerate(rows):
        if r.get('command_take') == 1:
            commands.append((i, r.get('tx_head')))
        if i <= start:
            continue
        # The functional producer sequence identifies publication. The cover
        # optimizer can drop the unused load observer after the first endpoint.
        if (rows[i-1].get('memory_seq', 0) & 1) != (r.get('memory_seq', 0) & 1):
            if (r.get('memory_seq', 0) & 1 != 0 or r.get('memory_valid', 0) & 1 != 1
                    or r.get('memory_token') & 0x3ffff != 255):
                raise ValueError('Wrong native cached reply publication')
            published.append(i)
        if r.get('lane_take', 0) & 2:
            if (r.get('memory_valid', 0) & 1 != 1 or r.get('memory_seq', 0) & 1 != 0
                    or r.get('memory_token') & 0x3ffff != 255 or r.get('l0_reply_head') != 255):
                raise ValueError('Wrong actual fabric/L0 reply take')
            consumed.append(i)
    if len(published) != 1 or len(consumed) != 1 or published[0] > consumed[0]:
        raise ValueError('Missing or repeated native reply publication/consumption')
    if [word for _, word in commands] != [0, 0x70ff, 0x70ff]:
        raise ValueError('Wrong actual TX command sequence')
    finish = commands[-1][0]
    if not start < published[0] <= consumed[0] < finish < len(rows)-1:
        raise ValueError('Wrong reply/command ordering')
    if finish-start > 8:
        raise ValueError('ACK-to-command exceeds eight clocks')
    end = rows[-1]
    if any(end.get(n) != v for n, v in [('native_reply_word', 255),
            ('l0_reply_word', 255), ('next_command_word', 0x70ff)]):
        raise ValueError('Wrong saved next-command words')
    return dict(controller_take_clock=start, publication_clock=published[0],
                l0_take_clock=consumed[0], tx_command_clock=finish,
                ack_to_command_clocks=finish-start, commands=commands)


def main(folder):
    folder = Path(folder)
    out = folder/'finite_review.json'
    out.unlink(missing_ok=True)
    receipt = folder/'stage-witness.json'
    proof = json.loads(receipt.read_text())
    revision = proof.get('source_revision', '')
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Missing historical source revision')
    for name, digest in proof['source_sha256'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe source path')
        data = subprocess.check_output(['git', 'show', revision+':'+name], cwd=ROOT)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Historical source differs: '+name)
    record = proof['proofs']['reachable']
    if record['status'] != 'PASS' or len(record['witnesses_sha256']) != 1:
        raise ValueError('Missing complete next-command cover')
    verify_record(folder/'reachable', record)
    covers = {}
    for name in record['witnesses_sha256']:
        path = folder/'reachable'/name
        wire = frames(path)
        covers[name] = dict(wire=validate(wire), native=validate_native(wire, native_frames(path)),
                           mux=validate_mux(mux_frames(path)), next_command=validate_reply(reply_frames(path)))
    sources = {n: sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_next_read_command.py',
        'scripts/ci/phase4_i2c_controller_response.py', 'scripts/ci/phase4_i2c_native_controller.py',
        'scripts/ci/phase4_i2c_owner_witness.py', 'scripts/ci/phase4_i2c_read_byte_witness.py',
        'scripts/ci/phase4_i2c_advance_read.py', 'scripts/ci/phase4_coverage.py']}
    result = dict(ci_run=proof['ci_run'], source_revision=revision,
        source_sha256=proof['source_sha256'], decoder_source_sha256=sources,
        proof_receipt_sha256=sha(receipt), covers=covers,
        finite_next_read_command_witness_accepted=True, unbounded_acceptance=False,
        second_wire_byte_accepted=False, phase4_gate_complete=False,
        scope='Finite cold read FF/controller ACK/actual native next cached FF to TX70FF command only. No second wire byte or full I2C acceptance; failed diagnostic/induction remain separate.')
    out.write_text(json.dumps(result, indent=2)+'\n')
    print('Finite native next-read command independently decoded; no unbounded acceptance')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder', type=Path, required=True)
    main(p.parse_args().folder)
