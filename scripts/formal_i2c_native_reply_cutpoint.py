"""Bound native L0 reply take even with a temporarily occupied TX producer."""

import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import image_files, replace_once
from formal_protocol_service import HARNESS
from formal_task_checkpoint import run_checkpoint

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash


def main():
    out = ROOT / 'build/formal-i2c-native-reply-cutpoint'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    program = ROOT / 'programs/i2c_target_eeprom_guard.trw'
    rtl = ['trw_lane.v', 'trw_alu.v', 'trw_chan_prod.v', 'trw_chan_port.v',
           'trw_defs.vh', 'trw_assert.vh']
    paths = [program, Path(__file__).resolve(), ROOT / 'scripts/formal_protocol_service.py',
             ROOT / 'scripts/formal_channels.py', ROOT / 'scripts/formal_task_checkpoint.py',
             ROOT / 'scripts/formal_i2c_prefix_composition.py', ROOT / 'spec/tripwire.yaml',
             ROOT / 'tools/tripwire_spec.py']
    paths += [ROOT / 'src' / name for name in rtl]
    for package in ('tripc', 'tripsim'):
        paths += sorted((ROOT / 'tools' / package).rglob('*.py'))
    stamp = {str(path.relative_to(ROOT)): sha(path) for path in paths}
    image, report = compile_file(program)
    lane = image['lanes']['L0']
    if lane['states']['XFER'] != 4 or lane['states']['RT'] != 6 or lane['regs'][0] != 0x7000:
        raise ValueError('Changed read reply cutpoint')
    image_files(native,lane)
    for name in rtl:
        shutil.copyfile(ROOT / 'src' / name, native / name)
    lane_source = native / 'trw_lane.v'
    lane_source.write_text(replace_once(lane_source.read_text(), "out_valid <= 2'd0;",
                                        "out_valid <= 2'b01;"))
    text = replace_once(HARNESS, '    (* anyconst *) reg competition;', '''
    (* anyconst *) reg [2:0] free_delay;
    wire tx_free = clock>=6'd2+{3'd0,free_delay};
    always @(posedge clk) assume(free_delay<=6);
''')
    text = replace_once(text, ".out_all_taken(2'b11)", ".out_all_taken({1'b1,tx_free})")
    substitutions = {
        'PUBLISH': "{clock==2,1'b0}",
        'TOKENS': "{`TRW_TAG_DATA,8'd0,value,18'd0}",
        'STATE': "16'd4",
        'WANT': "1'b1",
        'START': 'take[1]',
        'BOUND': '2',
        'EXPECTED': "{8'h70,value}",
        'TARGET': "1'b1",
        'ENTRY': '''
        if(available[1]) begin
            assert(heads[35:18]=={`TRW_TAG_DATA,8'd0,value});
            assert(take[1]==tx_free && !take[0]);
        end
        if(clock==9) assert(producer_free[1] && tracking);
        if(clock==12) assert(state==6 && observed && producer_free[1]);
        ''',
        'COVERS': "cover(observed && free_delay==6 && value==0);"
                  "cover(observed && free_delay==0 && value==8'hff);",
    }
    for key,value in substitutions.items():
        marker = f'@{key}@'
        if text.count(marker) != (2 if key=='BOUND' else 1):
            raise ValueError(f'Changed protocol-service marker {key}')
        text = text.replace(marker,value)
    (native / 'service.sv').write_text(text)
    config = '''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 24
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v trw_chan_prod.v trw_chan_port.v service.sv
prep -top protocol_service -flatten
techmap
opt -fast
setundef -anyseq
[files]
''' + '\n'.join(rtl) + '\nservice.sv\nslots.hex\nregs.hex\nk.hex\n'
    (native / 'proof.sby').write_text(config)
    proofs = {task: run_checkpoint('proof.sby',native,task,out/task,'PASS',engine,
                                   timeout_seconds=90)
              for task,engine in (('safety','abc pdr'),('reachable','smtbmc z3'))}
    if len(proofs['reachable']['cover_steps']) != 3:
        raise ValueError('Missing reply and backpressure witnesses')
    if any(sha(ROOT / key) != digest for key,digest in stamp.items()):
        raise ValueError('Reply cutpoint sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', compiled_image_sha256=compiled_image_hash(image),
        compiler_report=report, proofs=proofs, release_edge_bound=7, phase4_gate_complete=False,
        scope='Actual compiled L0 in read XFER with no intervening I0 token. An arbitrary '
              'L1 byte uses the native depth-one producer and blocking L0 cursor. '
              'The prior L0 TX producer is busy initially and becomes reusable zero to '
              'six intervals after reply load. Checks stable head, first eligible take, '
              'producer release within seven load-edge intervals, and correct TX command.',
    ),indent=2)+'\n')


if __name__=='__main__':
    main()
