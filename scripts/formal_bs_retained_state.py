#!/usr/bin/env python3
"""Native BITSYNC retained-word bounds and queue-load/dequeue exclusion."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_prefix_composition import configuration,replace_once
from formal_task_checkpoint import run_checkpoint

RTL=['trw_pin_bs.v','trw_defs.vh','trw_assert.vh']
PROPERTIES='''
    always @(posedge clk) if(rst_n) begin
        assert(wlen>=1 && wlen<=16);
        assert(wn<wlen && wn<16 && !wn[4]);
        assert((w>>wn)==0 && !w[15]);
        assert(!q_clash);
        cover(wn==15 && !restart && active);
        cover(rx_load && rx_tag==`TRW_TAG_DATA && rx_data[15] && wlen==16 && wn==15 && !restart);
    end
'''
HARNESS='''`include "trw_defs.vh"
module bs_retained_state(input wire clk);
    reg awake=0;always @(posedge clk) awake<=1;
    (* anyconst *) reg idle,order,tx_lentok,nrzi,oe_auto,resync_both;
    (* anyconst *) reg [1:0] delim,stuff_lvl;
    (* anyconst *) reg [23:0] period,sampleofs,sjw;
    (* anyconst *) reg [4:0] idle_bits,rx_nbits,crc_width,crc_skip;
    (* anyconst *) reg [3:0] nbits,stuff_n;
    (* anyconst *) reg [15:0] crc_poly,crc_init,crc_res,crc_xor;
    (* anyseq *) reg restart,live,active,a_in,a_prev,b_in,tx_avail,rx_free;
    (* anyseq *) reg [1:0] tx_tag;
    (* anyseq *) reg [15:0] tx_data;
    wire [24:0] sample_delta={1'b0,sampleofs}-{1'b0,period};
    trw_pin_bs #(.USE_SAMPLE_DELTA(1),.USE_LEVEL_CACHE(1)) native(
        .clk(clk),.rst_n(awake),.restart(restart),.live(live),.active(active),
        .idle_next(idle),.idle(idle),.order(order),.tx_lentok(tx_lentok),.nrzi(nrzi),
        .oe_auto(oe_auto),.delim(delim),.period(period),.sample_delta(sample_delta),
        .sampleofs(sampleofs),.sjw(sjw),.idle_bits(idle_bits),.resync_both(resync_both),
        .nbits(nbits),.rx_nbits(rx_nbits),.stuff_n(stuff_n),.stuff_lvl(stuff_lvl),
        .crc_width(crc_width),.crc_skip(crc_skip),.crc_poly(crc_poly),.crc_init(crc_init),
        .crc_res(crc_res),.crc_xor(crc_xor),.a_in(a_in),.a_prev(a_prev),.b_in(b_in),
        .tx_avail(tx_avail),.tx_tag(tx_tag),.tx_data(tx_data),.rx_free(rx_free));
endmodule
'''
CONTROLS={
    'bad_reset':("in_frame <= 1'b0;  w <= 16'd0;  wn <= 5'd0;  wlen_o <= 5'd0;",
                 "in_frame <= 1'b0;  w <= 16'd0;  wn <= 5'd16;  wlen_o <= 5'd0;"),
    'retain_completed_word':('if (wn1 == wlen) begin',"if (1'b0) begin")}


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for name in RTL:shutil.copyfile(ROOT/'src'/name,folder/name)
    p=folder/'trw_pin_bs.v';original=p.read_text()
    observed=replace_once(original,'endmodule',PROPERTIES+'\nendmodule')
    if observed.replace(PROPERTIES+'\n','',1)!=original:raise ValueError('Changed native BITSYNC functional text')
    p.write_text(observed);(folder/'service.sv').write_text(HARNESS)
    (folder/'proof.sby').write_text(configuration('bs_retained_state',RTL,[],32))


def main(prepare_only=False):
    out=ROOT/'build/formal_bs_retained_state';out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    paths=['src/'+n for n in RTL]+['scripts/formal_bs_retained_state.py','scripts/formal_channels.py',
        'scripts/formal_i2c_prefix_composition.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/bs-retained-state.yaml']
    before={n:sha(ROOT/n) for n in paths};native=out/'native';prepare(native)
    inputs=dict(source_sha256=before,ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),
        accepted=False,native_functional_text_unchanged=True,
        configuration='Arbitrary static configuration; native cached sample_delta/idle coherently bound; arbitrary pads/commands/restarts/activity/backpressure')
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    proofs={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        proofs[task]=run_checkpoint('proof.sby',native,task,out/task,'PASS',engine,timeout_seconds=1200)
    controls={}
    for name,(old,new) in CONTROLS.items():
        scratch=out/(name+'-source');shutil.copytree(native,scratch,dirs_exist_ok=True)
        p=scratch/'trw_pin_bs.v';p.write_text(replace_once(p.read_text(),old,new))
        p=scratch/'proof.sby';p.write_text(p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 32').replace('proof: abc pdr','proof: smtbmc z3'))
        controls[name]=run_checkpoint('proof.sby',scratch,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=1200)
    if before!={n:sha(ROOT/n) for n in paths}:raise ValueError('Native BITSYNC inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,proofs=proofs,mutation_controls=controls,phase4_gate_complete=False,
        scope='Reset-qualified native BITSYNC retained-word bounds and mutually exclusive TX queue load/dequeue. No protocol/I2C or whole-chip theorem; source/counter mapping and independent actual engine/cover/control acceptance required.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true');main(p.parse_args().prepare_only)
