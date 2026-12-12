#!/usr/bin/env python3
"""Check retained native RX framing bounds under arbitrary static configuration."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_prefix_composition import configuration,replace_once
from formal_task_checkpoint import run_checkpoint

RTL=['trw_pin_rx.v','trw_defs.vh']
PROPERTIES='''
    always @(posedge clk) if(rst_n) begin
        assert(n1>=1 && n1<=16);
        assert(!two || (n2>=1 && n2<=16));
        assert(!fo_v || (fo_n>=1 && fo_n<=16));
        assert(fc < (fo_v ? fo_n : (two && fph) ? n2 : n1));
        assert(fc<16 && !fc[4] && !fc_b[4]);
        assert((fw >> fc)==0);
        assert(!fw[15] && !fw_b[15]);
        cover(fc==15 && !restart);
        cover(rx_load && len==16 && !restart);
    end
'''
HARNESS='''`include "trw_defs.vh"
module rx_framing_state(input wire clk);
    reg awake=0;
    always @(posedge clk) awake<=1;
    (* anyconst *) reg [1:0] mode,ev_edge,ev_qual;
    (* anyconst *) reg order,idle,autorearm,rx_echo,rx_edge,ev_pin,ev_reset;
    (* anyconst *) reg [23:0] period,sampleofs;
    (* anyconst *) reg [7:0] presc;
    (* anyconst *) reg [3:0] nbits;
    (* anyconst *) reg [4:0] rx_nbits,rx_nbits2;
    (* anyseq *) reg restart,live,a,ap,b,br,bf,c,cp,sel,echo,rxset,smp,free;
    (* anyseq *) reg [4:0] rxset_n;
    trw_pin_rx #(.FRAC(8)) native(.clk(clk),.rst_n(awake),.restart(restart),.live(live),
        .rxmode(mode),.order(order),.idle(idle),.autorearm(autorearm),.rx_echo(rx_echo),
        .rx_edge(rx_edge),.ev_pin(ev_pin),.ev_edge(ev_edge),.ev_qual(ev_qual),.ev_reset(ev_reset),
        .period(period),.sampleofs(sampleofs),.presc(presc),.nbits(nbits),
        .rx_nbits(rx_nbits),.rx_nbits2(rx_nbits2),.a_in(a),.a_prev(ap),.b_in(b),
        .b_rise(br),.b_fall(bf),.c_in(c),.c_prev(cp),.sel(sel),.echo(echo),
        .rxset(rxset),.rxset_n(rxset_n),.smp(smp),.rx_free(free),
        .rx_load(),.rx_tag(),.rx_data(),.ovr_set());
endmodule
'''


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for name in RTL:shutil.copyfile(ROOT/'src'/name,folder/name)
    p=folder/'trw_pin_rx.v';original=p.read_text()
    observed=replace_once(original,'endmodule',PROPERTIES+'\nendmodule')
    if observed.replace(PROPERTIES+'\n','',1)!=original:raise ValueError('Changed native RX functional text')
    p.write_text(observed)
    (folder/'service.sv').write_text(HARNESS)
    (folder/'proof.sby').write_text(configuration('rx_framing_state',RTL,[],24))


def main(prepare_only=False):
    out=ROOT/'build/formal_rx_framing_state';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    paths=['src/'+n for n in RTL]+['scripts/formal_rx_framing_state.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/rx-framing-state.yaml']
    before={n:sha(ROOT/n) for n in paths}
    native=out/'native';prepare(native)
    inputs=dict(source_sha256=before,ci_run=os.environ.get('GITHUB_RUN_ID'),
        source_revision=os.environ.get('GITHUB_SHA'),configuration='arbitrary anyconst; native RX FRAC8',
        accepted=False,native_functional_text_unchanged=True)
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    proofs={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        proofs[task]=run_checkpoint('proof.sby',native,task,out/task,'PASS',engine,timeout_seconds=1200)
    controls={}
    for name,old,new in [('bad_reset',"fc <= 5'd0;  fph", "fc <= 5'd16;  fph"),
                         ('retain_completed_word','if (rst_fr || done) begin','if (rst_fr) begin')]:
        scratch=out/(name+'-source');shutil.copytree(native,scratch,dirs_exist_ok=True)
        p=scratch/'trw_pin_rx.v';p.write_text(replace_once(p.read_text(),old,new))
        p=scratch/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 24').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',scratch,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=1200)
    if before!={n:sha(ROOT/n) for n in paths}:raise ValueError('RX framing inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,proofs=proofs,mutation_controls=controls,
        phase4_gate_complete=False,scope='Retained native RX framing bounds in a reset-qualified static configuration with arbitrary pads/events/samples/restarts/SETN/backpressure. No full-chip or protocol composition claim. Coverage classification needs independent source/counter review.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
