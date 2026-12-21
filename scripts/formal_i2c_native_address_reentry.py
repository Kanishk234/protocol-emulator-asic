"""Prove all I2C address classes from an idle L0 with stale released outputs."""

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
    out = ROOT / 'build/formal-i2c-native-address-reentry'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    program = ROOT / 'programs/i2c_target_eeprom_guard.trw'
    parent = ROOT / 'scripts/formal_protocol_service.py'
    rtl = ['trw_lane.v', 'trw_alu.v', 'trw_chan_prod.v', 'trw_chan_port.v',
           'trw_defs.vh', 'trw_assert.vh']
    paths = [program, parent, Path(__file__).resolve(), ROOT / 'spec/tripwire.yaml',
             ROOT / 'tools/tripwire_spec.py', ROOT / 'scripts/formal_channels.py',
             ROOT / 'scripts/formal_i2c_prefix_composition.py', ROOT / 'scripts/formal_task_checkpoint.py']
    paths += [ROOT / 'src' / name for name in rtl]
    for package in ('tripc', 'tripsim'):
        paths += sorted((ROOT / 'tools' / package).rglob('*.py'))
    stamp = {str(path.relative_to(ROOT)): sha(path) for path in paths}
    image, report = compile_file(program)
    lane = image['lanes']['L0']
    if lane['states'] != dict(IDLE=0, ADDR=1, ACKQ=2, RW=3, XFER=4, FWD=5, RT=6):
        raise ValueError('Changed L0 entry state encoding')
    if lane['k'] != [0xfe, 0xa0, 0x3009, 0x3002] or lane['regs'] != [0x7000, 0, 0, 0]:
        raise ValueError('Changed L0 address or delimiter encoding')
    image_files(native, lane)
    for name in rtl:
        shutil.copyfile(ROOT / 'src' / name, native / name)
    lane_source = native / 'trw_lane.v'
    text = lane_source.read_text()
    entrance = '''    (* anyconst *) reg [2:0] entry_flags;
    (* anyconst *) reg [1:0] released_valid, released_seq;
    (* anyconst *) reg [35:0] released_data;
'''
    text = replace_once(text, '    // ---------------------------------------------------------------- registers',
                        entrance + '    // ---------------------------------------------------------------- registers')
    for before, after in (
        ("f         <= 3'd0;", 'f         <= entry_flags;'),
        ("out_valid <= 2'd0;", 'out_valid <= released_valid;'),
        ("out_seq   <= 2'd0;", 'out_seq   <= released_seq;'),
        ("out_tok   <= 36'd0;", 'out_tok   <= released_data;'),
    ):
        text = replace_once(text, before, after)
    lane_source.write_text(text)

    text = replace_once(HARNESS, '    (* anyconst *) reg competition;', '''
    (* anyseq *) reg offer_address;
    reg address_sent=0;
    reg [3:0] address_age=0;
    wire publish_address=clock>=6 && !address_sent && offer_address;
    always @(posedge clk) if(running) begin
        if(publish_address) address_sent<=1;
        else if(address_sent && address_age<12) address_age<=address_age+1'b1;
    end
    reg last_ctrl_seq=0;
    reg [1:0] ctrl_count=0;
    wire ctrl_response=valid[1] && seq[1]!=last_ctrl_seq;
    always @(posedge clk) begin last_seq<=seq[0]; last_ctrl_seq<=seq[1]; end
''')
    text = replace_once(text, '        last_seq<=seq[0];\n', '')
    substitutions = {
        'PUBLISH': "{1'b0,clock==2 || publish_address}",
        'TOKENS': "{18'd0,(clock==2 ? {`TRW_TAG_EVENT,16'd0} : {`TRW_TAG_DATA,8'd0,value})}",
        'STATE': "16'd0",
        'WANT': "((value & 8'hfe)==8'ha0)",
        'START': 'available[0] && heads[17:16]==`TRW_TAG_DATA',
        'BOUND': '4',
        'EXPECTED': "16'd0",
        'TARGET': "1'b1",
        'ENTRY': '''
        if(ctrl_response) begin
            if(ctrl_count==0) assert(tokens[35:18]=={`TRW_TAG_CTRL,16'h3009});
            else begin
                assert(ctrl_count==1 && tracking && want && observed);
                assert(tokens[35:18]=={`TRW_TAG_DATA,15'd0,value[0]});
            end
            ctrl_count<=ctrl_count+1'b1;
        end
        if(address_sent && address_age==12) begin
            assert(tracking && observed==want);
            assert(ctrl_count==(want ? 2 : 1));
            assert(state==(want ? 4'd4 : 4'd0));
        end
        ''',
        'COVERS': '''
        cover(address_sent && address_age==12 && observed && value==8'ha0);
        cover(address_sent && address_age==12 && observed && value==8'ha1);
        cover(address_sent && address_age==12 && tracking && !want);
        ''',
    }
    for key, value in substitutions.items():
        marker = f'@{key}@'
        if text.count(marker) != (2 if key == 'BOUND' else 1):
            raise ValueError(f'Changed protocol-service marker {key}')
        text = text.replace(marker, value)
    (native / 'service.sv').write_text(text)
    config = '''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 42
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
    proofs = {task: run_checkpoint('proof.sby', native, task, out / task, 'PASS', engine,
                                   timeout_seconds=180)
              for task, engine in (('safety','abc pdr'), ('reachable','smtbmc z3'))}
    if len(proofs['reachable']['cover_steps']) != 4:
        raise ValueError('Expected ACK plus read/write/mismatch endpoint covers')
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Address re-entry sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, compiled_image_sha256=compiled_image_hash(image),
        compiler_report=report, proofs=proofs, phase4_gate_complete=False,
        scope='Idle L0 with arbitrary retained flags and arbitrary already-released '
              'output storage. An actual input producer presents START then any address '
              'at least four clocks later, with arbitrary additional hold. With output subscribers ready, checks '
              'the START CTRL, native ACK within four clocks of eligible DATA, the exact '
              'forwarded direction on match and no reply or direction on mismatch.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
