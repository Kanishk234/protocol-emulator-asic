#!/usr/bin/env python3
"""Check whether native BITSYNC three-source status overlap can occur."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_prefix_composition import configuration,replace_once
from formal_task_checkpoint import run_checkpoint

RTL=['trw_pin_bs.v','trw_defs.vh','trw_assert.vh']
PROPERTY='''
    always @(posedge clk) if(rst_n) begin
        assert(!st_third);
    end
'''
HARNESS='''`include "trw_defs.vh"
module bs_status_exclusion(input wire clk);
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

def prepare(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for name in RTL:shutil.copyfile(ROOT/'src'/name,folder/name)
    p=folder/'trw_pin_bs.v';original=p.read_text()
    observed=replace_once(original,'endmodule',PROPERTY+'\nendmodule')
    if observed.replace(PROPERTY+'\n','',1)!=original:raise ValueError('Changed native BITSYNC functional text')
    p.write_text(observed);(folder/'service.sv').write_text(HARNESS)
    (folder/'proof.sby').write_text(configuration('bs_status_exclusion',RTL,[],32))

def main(prepare_only=False):
    out=ROOT/'build/formal_bs_status_exclusion';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True);native=out/'native';prepare(native)
    paths=['src/'+n for n in RTL]+['scripts/formal_bs_status_exclusion.py','scripts/formal_channels.py',
        'scripts/formal_i2c_prefix_composition.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/bs-status-exclusion.yaml']
    before={n:sha(ROOT/n) for n in paths}
    inputs=dict(source_sha256=before,ci_run=os.environ.get('GITHUB_RUN_ID'),
        source_revision=os.environ.get('GITHUB_SHA'),accepted=False,native_functional_text_unchanged=True,
        property='st_third (simultaneous readback, sync and refused-listen status events) is unreachable after reset under arbitrary static native configuration and arbitrary operational inputs')
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    result=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','abc pdr',timeout_seconds=1200)
    if before!={n:sha(ROOT/n) for n in paths}:raise ValueError('Native BITSYNC inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,proof=result,phase4_gate_complete=False,
        scope='Native reset-qualified event-source exclusion only. No coverage credit, protocol claim or chip theorem until separate counter/identity mapping review.'),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true');main(p.parse_args().prepare_only)
