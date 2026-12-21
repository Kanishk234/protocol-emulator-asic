"""Prove a native write commits through STOP/START or direct repeated START."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


CONTROLLER = """    (* anyconst *) reg [7:0] pointer, write_byte, next_byte;
    (* anyconst *) reg [3:0] delimiter_delay;
    (* anyconst *) reg [2:0] restart_gap;
    (* anyconst *) reg with_stop;
    wire [7:0] next_pointer={pointer[7:3],(pointer[2:0]+3'd1)};
    wire [8:0] write_addr=9'd32+{1'b0,pointer};
    wire [8:0] next_addr=9'd32+{1'b0,next_pointer};
    reg [2:0] phase=0;
    reg [6:0] age=0, total=0;
    reg wrote=0, interrupted_busy=0;
    wire pending=running && (
        phase==0 ||
        (phase==1 && age>=delimiter_delay) ||
        (phase==2 && age>=restart_gap) ||
        (phase==3 && age==64));
    wire [17:0] token=phase==0 ? {`TRW_TAG_DATA,8'd0,write_byte} :
        phase==1 && with_stop ? {`TRW_TAG_CTRL,16'h3002} :
        phase==1 || phase==2 ? {`TRW_TAG_CTRL,16'h3009} : {`TRW_TAG_DATA,16'd1};
    always @(posedge clk) if(running) begin
        assume(delimiter_delay>=4);
        if(total<127) total<=total+1;
        if(age<127) age<=age+1;
        if(pending) begin
            assert(memory_take==2'b10);
            age<=0;
            if(phase==1) interrupted_busy<=debug_flags[3];
            phase<=phase==1 && !with_stop ? 3 : phase+1;
            if(phase==3) begin
                assert(wrote && debug_state==1 && !debug_flags[3]);
                assert(debug_regs[31:0]=={8'd0,next_byte,8'd0,next_pointer});
                assert(!memory_en && !memory_valid[0]);
            end
        end
        if(phase==4 && age==1)
            assert(memory_valid[0] && memory_token[17:0]=={`TRW_TAG_DATA,8'd0,next_byte});
        if(total==110) begin
            assert(phase==4 && wrote && memory_valid[0] && memory_seq[0]);
            cover(interrupted_busy && with_stop && delimiter_delay==4);
            cover(interrupted_busy && !with_stop && delimiter_delay==4);
        end
    end
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('grant', type=int, choices=range(4))
    args = parser.parse_args()
    parent = ROOT / 'docs/reports/phase4_i2c_warm_reply.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Native write prerequisites changed')

    base = ROOT / 'build/formal-i2c-warm/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_warm_reply import main as prepare
        prepare()
    config = dump_config('proof.sby', base, 'safety')
    if snapshot_manifest(config, base) != receipt['proofs']['safety']['generated_inputs_sha256']:
        raise ValueError('Warm native entry snapshot changed')
    out = ROOT / f'build/formal-i2c-native-pending-store-{args.grant}'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    text = service.read_text()
    start = text.index('    (* anyconst *) reg nack;')
    stop = text.index('    wire [1:0] release_mask', start)
    text = text[:start] + CONTROLLER + text[stop:]
    # Keep all compiled routine and CALL entry words. The written data word and
    # its untouched page successor are the only symbolic SRAM data aliases.
    def omit_table_word(match):
        return '' if 32 <= int(match[1]) < 288 else match[0]

    text = re.sub(r"(?m)^            9'd(\d+): memory_word=.*;\n", omit_table_word, text)
    text = replace_once(text, '    always @(posedge clk) if(memory_en) memory_data<=memory_word(memory_addr);',
                        '''    always @(posedge clk) if(running && memory_en) begin
        if(memory_we) begin
            assert(!wrote && memory_addr==write_addr && memory_wdata=={8'd0,write_byte});
            wrote<=1;
        end else begin
            memory_data<=memory_addr==next_addr ? {8'd0,next_byte} :
                         memory_addr==write_addr ? (wrote ? {8'd0,write_byte} : 16'h00ff) :
                         memory_word(memory_addr);
        end
    end''')
    text = replace_once(text, '.my_slot(tnow[1:0]==1)', f'.my_slot(tnow[1:0]=={args.grant})')
    text = replace_once(text, "        .host_we(boot>=4 && boot<=7),.host_sel(boot-4'd4),"
                        ".host_wdata(memory_regs[(boot-4'd4)&3]),",
                        '''        .host_we(boot>=4 && boot<=8),.host_sel(boot-4'd4),
        .host_wdata(boot==8 ? 16'd4 : boot==4 ? {8'd0,pointer} : memory_regs[(boot-4'd4)&3]),''')
    text = text[:text.index('    always @(posedge clk) if(running && age<=control+3)')] + 'endmodule\n'
    service.write_text(text)
    proof_config = native / 'proof.sby'
    cfg = replace_once(proof_config.read_text(), 'proof: depth 90', 'proof: depth 123')
    cfg = replace_once(cfg, 'cover: depth 90', 'cover: depth 123')
    cfg = replace_once(cfg, 'proof: smtbmc z3', 'proof: abc bmc3')
    proof_config.write_text(cfg)
    proofs = {}
    for task, engine in (('safety', 'abc bmc3'), ('reachable', 'smtbmc z3')):
        proofs[task] = run_checkpoint('proof.sby', native, task, out / task, 'PASS',
                                      engine, timeout_seconds=240)
    if len(proofs['reachable']['witnesses_sha256']) != 2:
        raise ValueError('Missing pending-write STOP or repeated START endpoint')
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Native write proof sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, grant=args.grant, proofs=proofs, depth=123,
        phase4_gate_complete=False,
        scope='Compiled L1 at idle M_WRITE. Arbitrary write byte and eight-bit pointer. '
              'After data take, STOP or repeated START at delay 4–15; optional START is '
              '0–7 clocks after STOP. No further data until 64 clocks after START. '
              'Registered one-clock SRAM, one grant in four, ready output. Checks an '
              'exactly-once commit, page-wrapped pointer/cache and successful next read '
              'from coherent entry. Wire premises are separate.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
