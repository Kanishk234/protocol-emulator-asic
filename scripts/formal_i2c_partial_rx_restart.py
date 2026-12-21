"""Prove RX clears a partial byte on STOP or repeated START."""
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_wire_rx import prepare
from formal_task_checkpoint import run_checkpoint


def main():
    parent = ROOT/'docs/reports/phase4_i2c_stop_spacing.json'
    required = json.loads(parent.read_text())['source_sha256']
    if any(sha(ROOT/name) != digest for name, digest in required.items()):
        raise ValueError('Native RX proof inputs changed')
    names = set(required) | {str(parent.relative_to(ROOT)),
                             str(Path(__file__).resolve().relative_to(ROOT))}
    stamp = {name: sha(ROOT/name) for name in sorted(names)}
    out = ROOT/'build/formal-i2c-partial-rx-restart'
    native = out/'native'
    prepare(native)
    path = native/'service.sv'
    text = path.read_text()
    start = text.index('    (* anyconst *) reg [7:0] first_byte')
    end = text.index('    wire [1:0] synced;',start)
    text = text[:start] + '''    (* anyconst *) reg [2:0] prefix_length;
    (* anyconst *) reg [7:0] prefix_bits, stimulus_byte;
    (* anyconst *) reg repeated_start;
    (* anyseq *) reg advance;
    always @(posedge clk) assume(prefix_length>=1);
`ifdef TRW_RX_FIXED_WITNESS
    always @(posedge clk) assume(advance);
`endif
    reg [3:0] phase=0;
    reg [2:0] bit_index=0;
    reg [3:0] age=0;
    wire final_prefix=bit_index==prefix_length-1'b1;
    wire [3:0] limit=(phase==3 && final_prefix) || phase==4 || phase==5 ? 12 : 3;
    wire raw_scl=phase!=2 && phase!=6 && phase!=8;
    wire raw_sda=phase==0 || (phase==4 && !repeated_start) ? 1'b1 :
        phase==2 || phase==3 ? (final_prefix ? repeated_start : prefix_bits[7-bit_index]) :
        phase==6 || phase==7 ? stimulus_byte[7-bit_index] : 1'b0;
    always @(posedge clk) begin
        if(!running) begin phase<=0; age<=0; bit_index<=0; end
        else begin
            if(age<limit) age<=age+1'b1;
            if(advance && age>=limit && phase!=8) begin
                age<=0;
                case(phase)
                    0: phase<=1;
                    1: phase<=2;
                    2: phase<=3;
                    3: if(final_prefix) begin phase<=4;bit_index<=0;end
                       else begin phase<=2;bit_index<=bit_index+1'b1;end
                    4: phase<=repeated_start ? 6 : 5;
                    5: phase<=6;
                    6: phase<=7;
                    7: if(bit_index==7) phase<=8;
                       else begin phase<=6;bit_index<=bit_index+1'b1;end
                    default: phase<=8;
                endcase
            end
        end
    end
''' + text[end:]
    start = text.index('            cover(accepted == 6')
    end = text.index('        end\n    end\nendmodule',start)
    text = text[:start] + '''            if(due[2] && token[17:16]==`TRW_TAG_DATA) begin
                assert(accepted==(repeated_start ? 2 : 3));
                assert(token[15:0]=={8'd0,stimulus_byte});
            end
            if(phase==8 && age>=3) assert(accepted==(repeated_start ? 3 : 4));
            cover(phase==8 && age>=3 && repeated_start && prefix_length==7 && stimulus_byte==8'ha1);
            cover(phase==8 && age>=3 && !repeated_start && prefix_length==7 && stimulus_byte==8'ha0);
''' + text[end:]
    path.write_text(text)
    cfg=native/'proof.sby'
    cfg.write_text(replace_once(cfg.read_text(),'cover: depth 190\ncover: skip 170','cover: depth 175'))
    proofs = {task: run_checkpoint('proof.sby',native,task,out/task,'PASS',engine,timeout_seconds=1500)
              for task, engine in (('safety','abc pdr'),('reachable','smtbmc z3'))}
    if len(proofs['reachable']['cover_steps']) != 2:
        raise ValueError('Missing seven-bit abort cover')
    if stamp != {name: sha(ROOT/name) for name in stamp}:
        raise ValueError('Native RX proof inputs changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=stamp,proofs=proofs,
        phase4_gate_complete=False,scope='Native continuously selected RX and immediately '
            'drained producer with no TX commands. One to seven prefix bits, STOP and fresh '
            'START or repeated START, then a symbolic complete byte; arbitrary longer holds.'),
        indent=2)+'\n')


if __name__=='__main__':
    main()
