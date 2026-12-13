#!/usr/bin/env python3
"""Prove the full TX carrier timer stays in its documented 24-bit range."""
import json
import shutil
import subprocess
from pathlib import Path

from formal_channels import ROOT, run, sha

RTL = ['trw_pin_tx.v', 'trw_defs.vh']
HARNESS = '''`include "trw_defs.vh"
module full_carrier_bound(input wire clk);
    reg awake=0;
    always @(posedge clk) awake<=1'b1;
    (* anyseq *) reg [23:0] carrier;
    wire carrier_active=|carrier[23:9];
    wire [24:0] formal_ct;
    trw_pin_tx #(.FULL(1),.USE_LEVEL_CACHE(1),.FRAC(8)) native(
        .clk(clk),.rst_n(awake),.restart(1'b0),.live(1'b0),
        .txmode(3'd0),.order(1'b0),.idle(1'b0),.idle_next(1'b0),
        .tx_lentok(1'b0),.tx_preload(1'b0),.stretch(1'b0),.tx_edge(2'd0),
        .period(24'd0),.presc(8'd0),.nbits(4'd0),
        .sym0_t1(12'd0),.sym0_first(1'b0),.sym0_t2(12'd0),
        .sym1_t1(12'd0),.sym1_first(1'b0),.sym1_t2(12'd0),
        .carrier(carrier),.carrier_active(carrier_active),.a_in(1'b0),
        .b_rise(1'b0),.b_fall(1'b0),.sel(1'b0),.sel_fall(1'b0),
        .tx_avail(1'b0),.tx_tag(2'd0),.tx_data(16'd0),.tx_take(),
        .lvl(),.oe(),.echo(),.rxset(),.rxset_n(),.smp(),.lvl_next(),
        .late_set(),.formal_ct(formal_ct));
    always @(posedge clk) if (awake) assert(!formal_ct[24]);
endmodule
'''


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name in RTL:
        shutil.copyfile(ROOT/'src'/name, folder/name)
    tx=folder/'trw_pin_tx.v'
    source=tx.read_text()
    old='    output wire        late_set\n'
    new='    output wire        late_set,\n    output wire [24:0] formal_ct\n'
    if source.count(old)!=1:
        raise ValueError('Changed pin TX observer insertion point')
    source=source.replace(old,new)
    anchor='    wire m_shift ='
    if source.count(anchor)!=1:
        raise ValueError('Changed pin TX observer assignment point')
    source=source.replace(anchor,'    assign formal_ct=ct;\n'+anchor)
    tx.write_text(source)
    (folder/'service.sv').write_text(HARNESS)
    (folder/'proof.sby').write_text('''[tasks]\nsafety\n[options]\nsafety: mode prove\n[engines]\nsafety: abc pdr\n[script]\nread -formal -sv -I. trw_pin_tx.v service.sv\nprep -top full_carrier_bound -flatten\ntechmap\nopt -fast\nsetundef -anyseq\n[files]\ntrw_pin_tx.v\ntrw_defs.vh\nservice.sv\n''')


def main(output):
    output=Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    source_names=['src/'+name for name in RTL]+['scripts/formal_full_carrier_bound.py']
    before={name:sha(ROOT/name) for name in source_names}
    positive=output/'positive-source'
    prepare(positive)
    proof=run('proof.sby',positive,'safety',output/'positive','PASS','abc pdr')

    fault=output/'bad-reset-source'
    prepare(fault)
    tx=fault/'trw_pin_tx.v'
    text=tx.read_text()
    old="pt <= 12'd0;  ps <= 8'd0;  pl_ph <= 1'b0;  ct <= 25'd0;"
    new="pt <= 12'd0;  ps <= 8'd0;  pl_ph <= 1'b0;  ct <= 25'h1000000;"
    if text.count(old)!=1:
        raise ValueError('Changed reset control anchor')
    tx.write_text(text.replace(old,new))
    control=run('proof.sby',fault,'safety',output/'bad-reset','FAIL','abc pdr')
    if before!={name:sha(ROOT/name) for name in source_names}:
        raise ValueError('Carrier proof source changed during run')
    record=dict(source_sha256=before, parameters=dict(FULL=1,USE_LEVEL_CACHE=1,FRAC=8),
        input_relation='carrier_active == |carrier[23:9], exactly the native P-G25 cached predicate; carrier may vary arbitrarily each cycle',
        property='after synchronous reset, native 25-bit carrier timer ct[24] is always zero',
        proof=proof, mutation_control=control,
        tool_versions=dict(yosys=subprocess.check_output(['yosys','-V'],text=True).strip(),
            sby=subprocess.check_output(['sby','--version'],text=True).strip(),
            abc=subprocess.check_output(['yosys-abc','-c','version'],text=True).splitlines()[-1].strip()),
        native_sources_unchanged=True,
        scope='Native full TX component only. The proof assumes the exact coherent carrier_active predicate and reset, but abstracts pin configuration storage and instance hierarchy; coverage mapping must separately verify native cfg/unit wiring. No chip-wide transfer, exercised-hit credit, physical or L5b claim.',
        phase4_gate_complete=False)
    (output/'result.json').write_text(json.dumps(record,indent=2)+'\n')
    print('Full carrier bound proof and reset control passed')


if __name__=='__main__':
    main(ROOT/'build/formal_full_carrier_bound')
