"""Prove native RX publication spacing at a final-bit STOP boundary."""
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_wire_rx import prepare
from formal_task_checkpoint import run_checkpoint


def main():
    parent = ROOT/'docs/reports/phase4_i2c_wire_rx.json'
    required = json.loads(parent.read_text())['source_sha256']
    if any(sha(ROOT/name) != digest for name, digest in required.items()):
        raise ValueError('Wire RX proof source changed')
    sources = set(required) | {str(parent.relative_to(ROOT)), str(Path(__file__).resolve().relative_to(ROOT)),
                              'scripts/formal_task_checkpoint.py', 'scripts/formal_task_runtime.py'}
    stamp = {name: sha(ROOT/name) for name in sorted(sources)}
    out = ROOT/'build/formal-i2c-stop-spacing'
    native = out/'native'
    prepare(native)
    path = native/'service.sv'
    text = path.read_text()
    start = text.index('    (* anyconst *) reg [7:0] first_byte')
    stop = text.index('    wire [1:0] synced;', start)
    text = text[:start] + '''    (* anyconst *) reg [6:0] payload;
    wire [7:0] write_byte={payload,1'b0};
    (* anyseq *) reg advance;
`ifdef TRW_RX_FIXED_WITNESS
    always @(posedge clk) assume(advance);
`endif
    reg [2:0] phase=0, bit_index=0;
    reg [3:0] age=0;
    wire last_high=phase==3 && bit_index==7;
    wire [3:0] limit=last_high ? 12 : 3;
    wire raw_scl=phase!=2;
    wire raw_sda=phase==0 || phase==6 ? 1'b1 :
                 (phase==2 || phase==3) ? write_byte[7-bit_index] : 1'b0;
    always @(posedge clk) begin
        if(!running) begin phase<=0; age<=0; bit_index<=0; end
        else begin
            if(age<limit) age<=age+1'b1;
            if(advance && age==limit && phase!=6) begin
                age<=0;
                case(phase)
                    0: phase<=1;
                    1: phase<=2;
                    2: phase<=3;
                    3: if(bit_index==7) phase<=6;
                       else begin bit_index<=bit_index+1'b1; phase<=2; end
                    default: phase<=6;
                endcase
            end
        end
    end
''' + text[stop:]
    text = replace_once(text, '    reg [2:0] accepted = 0;',
        '    reg [2:0] accepted = 0;\n    reg [3:0] since_data=0;')
    text = replace_once(text, '            due <= {due[1:0],publish};',
        '''            if(since_data!=15) since_data<=since_data+1'b1;
            if(due[2] && token[17:16]==`TRW_TAG_DATA) begin
                assert(accepted==1 && token[15:0]=={8'd0,write_byte});
                since_data<=1;
            end
            if(due[2] && token[17:16]==`TRW_TAG_EVENT && token[15])
                assert(accepted==2 && since_data>=13);
            due <= {due[1:0],publish};''')
    start = text.index('            cover(accepted == 6')
    stop = text.index('        end\n    end\nendmodule',start)
    text = text[:start] + '''            cover(due[2] && token[17:16]==`TRW_TAG_EVENT &&
                  token[15] && accepted==2 && since_data==13);
''' + text[stop:]
    path.write_text(text)
    config = native/'proof.sby'
    config.write_text(replace_once(config.read_text(),'cover: depth 190\ncover: skip 170','cover: depth 105'))
    proofs = {task: run_checkpoint('proof.sby',native,task,out/task,'PASS',engine)
              for task, engine in (('safety','abc pdr'),('reachable','smtbmc z3'))}
    if len(proofs['reachable']['cover_steps']) != 1:
        raise ValueError('Missing minimum STOP spacing cover')
    fault = out/'early-stop'
    shutil.copytree(native,fault,dirs_exist_ok=True)
    path = fault/'service.sv'
    path.write_text(replace_once(path.read_text(),'last_high ? 12 : 3','last_high ? 11 : 3'))
    model = config.read_text().split('[script]',1)[1].replace(
        'proof: read -formal -sv -I.', 'read -formal -sv -DTRW_RX_FIXED_WITNESS -I.')
    model = '\n'.join(line for line in model.splitlines() if not line.startswith('cover:'))
    (fault/'proof.sby').write_text('''[tasks]
safety
[options]
mode bmc
depth 105
[engines]
smtbmc z3
[script]''' + model + '\n')
    control = run_checkpoint('proof.sby',fault,'safety',out/'control','FAIL','smtbmc z3')
    if stamp != {name: sha(ROOT/name) for name in stamp}:
        raise ValueError('STOP spacing proof input changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=stamp, proofs=proofs,
        early_stop_control=control, phase4_gate_complete=False,
        scope='Native selected RX and immediately drained producer. Arbitrary byte '
              'ending in zero, arbitrary longer pauses. A STOP at least 13 clocks '
              'after the final raw rise produces its EVENT at least 13 clocks after '
              'the completed DATA publication. TX echo and fabric backpressure are outside this lemma.'),
        indent=2)+'\n')


if __name__=='__main__':
    main()
