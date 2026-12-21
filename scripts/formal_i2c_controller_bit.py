"""Bounded native ninth-clock controller ACK/NACK check."""
import json
import shutil
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_wire_rx import prepare, RTL
from formal_i2c_prefix_composition import configuration, replace_once
from formal_task_checkpoint import run_checkpoint

def main():
    receipt = ROOT / 'docs/reports/phase4_i2c_wire_rx.json'
    sources = set(json.loads(receipt.read_text())['source_sha256'])
    sources.update({str(receipt.relative_to(ROOT)), str(Path(__file__).resolve().relative_to(ROOT))})
    before = {name: sha(ROOT/name) for name in sorted(sources)}
    out=ROOT/'build/formal-i2c-controller-bit'
    native=out/'native'
    prepare(native)
    path=native/'service.sv'
    text=path.read_text()
    a=text.index('    (* anyconst *)')
    b=text.index('    wire [1:0] synced;',a)
    text=text[:a]+"""    (* anyconst *) reg nack;
    (* anyconst *) reg [7:0] payload;
    (* anyconst *) reg [1:0] extra_low,extra_high;
    reg [2:0] phase=0;
    reg [3:0] age=0,index=0;
    wire scl=phase!=2;
    wire release_sda=phase==0 || phase>=2 && (index!=8 || nack);
    wire tx_out,tx_oe,tx_take;
    wire raw_scl=scl;
    wire raw_sda=release_sda && !(tx_oe && !tx_out);
    reg sent=0;
    wire offered=running && phase==1 && !sent;
    always @(posedge clk) begin
        if(running) begin
            age<=age+1;
            if(tx_take) sent<=1;
            case(phase)
                0: if(age==5) begin phase<=1;age<=0;end
                1: if(age==5) begin phase<=2;age<=0;end
                2: if(age==5+extra_low) begin phase<=3;age<=0;end
                3: if(age==5+extra_high) begin
                    age<=0;
                    if(index==8) phase<=4;
                    else begin index<=index+1;phase<=2;end
                end
            endcase
        end
    end
"""+text[b:]
    text=replace_once(text,'.tx_avail(1\'b0), .tx_tag(2\'d0), .tx_data(16\'d0), .tx_take()',".tx_avail(offered), .tx_tag(`TRW_TAG_DATA), .tx_data({8'h70,payload}), .tx_take(tx_take)")
    text=replace_once(text,'.a_out(), .a_oe()', '.a_out(tx_out), .a_oe(tx_oe)')
    a=text.index('    reg previous_scl')
    text=text[:a]+"""    reg previous_seq=0;
    reg [1:0] received=0;
    always @(posedge clk) begin
        previous_seq<=seq;
        if(running && phase<=3) begin
            assert(!overrun && !late);
            if(phase==3) begin
                if(index<8) assert(raw_sda==payload[7-index]);
                else begin assert(!tx_oe);assert(raw_sda==nack);end
            end
            if(seq!=previous_seq) begin
                assert(valid && received<2);
                if(received==0) assert(token[17:15]=={`TRW_TAG_EVENT,1'b0});
                else assert(index==8 && phase==3 && token=={`TRW_TAG_DATA,15'd0,nack});
                received<=received+1;
            end
        end
        if(phase==4) assert(sent && received==2);
        cover(phase==4 && payload==8'ha5 && nack);
        cover(phase==4 && payload==8'h5a && !nack);
    end
endmodule
"""
    path.write_text(text)
    cfg=configuration('i2c_wire_rx',RTL,[],190)
    cfg=cfg.replace('proof: mode prove','proof: mode bmc\nproof: depth 190').replace('proof: abc pdr','proof: smtbmc z3')
    (native/'proof.sby').write_text(cfg)
    (out/'result.json').unlink(missing_ok=True)
    results = {task: run_checkpoint('proof.sby', native, task, out/task, 'PASS',
                                    'smtbmc z3', timeout_seconds=360)
               for task in ('safety', 'reachable')}
    fault = out/'missing-feedback-source'
    shutil.copytree(native, fault, dirs_exist_ok=True)
    path = fault/'service.sv'
    text = replace_once(path.read_text(), "(* anyconst *) reg [7:0] payload;", "wire [7:0] payload=8'ha5;")
    path.write_text(replace_once(text,
        'wire raw_sda=release_sda && !(tx_oe && !tx_out);',
        'wire raw_sda=release_sda;'))
    cfg = fault/'proof.sby'
    cfg.write_text(replace_once(cfg.read_text(), 'proof: depth 190', 'proof: depth 48'))
    control = run_checkpoint('proof.sby', fault, 'safety', out/'missing-feedback', 'FAIL',
                             'smtbmc z3', timeout_seconds=120)
    if before != {name: sha(ROOT/name) for name in before}:
        raise ValueError('Controller bit inputs changed during the run')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before, proofs=results,
        mutation_controls=dict(missing_feedback=control), phase4_gate_complete=False,
        scope='Bounded native U0 pad feedback and one read byte followed by controller ACK/NACK. '
              'Six through nine clocks per SCL phase, drained producer, fixed selection, and ready TX command. '
              'Checks transmitted payload, suppression of echoed own DATA, SDA release and controller DATA bit. '
              'Firmware timing composition and subsequent bytes remain open.'), indent=2)+'\n')


if __name__ == '__main__':
    main()
