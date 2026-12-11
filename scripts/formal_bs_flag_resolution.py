#!/usr/bin/env python3
"""Native P27 pending-decision safety on a staged source."""
import argparse
import json
from pathlib import Path
import shutil
from formal_channels import ROOT,sha
from formal_i2c_prefix_composition import configuration,replace_once
from formal_task_checkpoint import run_checkpoint

PROPERTIES='''
    reg formal_seen=0;
    always @(posedge clk) begin
        formal_seen<=1;
        if(!formal_seen) assume(!rst_n);
        else begin
            assume(rst_n);
            assume($stable({idle,order,tx_lentok,nrzi,oe_auto,delim,period,
                sampleofs,sjw,idle_bits,resync_both,nbits,rx_nbits,stuff_n,
                stuff_lvl,crc_width,crc_skip,crc_poly,crc_init,crc_res,crc_xor}));
            assert(!q_clash);
            assert(!(f6 && (s_bit || six_s)));
            if($past(rst_n && !restart && active && fbit && f6 &&
                !f_start_ungated && !o_start && !goes_idle && !se0_s)) begin
                if($past(run_eq)) begin
                    assert(!words_on && !fr_v && hbn==0);
                end else begin
                    assert(words_on && stuff_on && !post);
                    assert(w==0 && wn==0 && hbn==0 && lcnt==0 && dcnt==0);
                end
            end
            cover(stuff_n==15 && fl_s && !f_start_ungated && !o_start);
            cover(stuff_n==15 && ab_s && !f_start_ungated && !o_start);
        end
    end
'''


def prepare(folder,rtl):
    folder.mkdir(parents=True,exist_ok=True)
    for name in ['trw_pin_bs.v','trw_defs.vh','trw_assert.vh']:shutil.copyfile(rtl/name,folder/name)
    path=folder/'trw_pin_bs.v';native=path.read_text()
    observed=replace_once(native,'endmodule',PROPERTIES+'\nendmodule')
    if replace_once(observed,PROPERTIES+'\n','')!=native:raise ValueError('Properties changed native function')
    path.write_text(observed)
    cfg=configuration('trw_pin_bs',['trw_pin_bs.v','trw_defs.vh','trw_assert.vh'],[],64)
    cfg=cfg.replace(' service.sv','')
    cfg=cfg.replace('service.sv\n','')
    (folder/'proof.sby').write_text(cfg)


def main(rtl):
    rtl=rtl.resolve();out=ROOT/'build/bs-flag-candidate/formal-resolution';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    bindings={str(path.relative_to(ROOT)):sha(path) for path in [rtl/'trw_pin_bs.v',rtl/'trw_defs.vh',rtl/'trw_assert.vh',
        ROOT/'scripts/formal_bs_flag_resolution.py',ROOT/'scripts/formal_task_checkpoint.py',ROOT/'scripts/formal_task_runtime.py',
        ROOT/'scripts/formal_channels.py',ROOT/'scripts/formal_i2c_prefix_composition.py']}
    native=out/'native';prepare(native,rtl)
    proofs={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        proofs[task]=run_checkpoint('proof.sby',native,task,out/task,'PASS',engine,timeout_seconds=180)
    controls={}
    for name,old,new in [('original_due','wire        s_due    = !f6 &&','wire        s_due    ='),
        ('bad_word_reset',"w <= 16'd0;  wn <= 5'd0;  words_on <= 1'b1;", "w <= 16'h8000;  wn <= 5'd0;  words_on <= 1'b1;")]:
        folder=out/(name+'-source');prepare(folder,rtl)
        path=folder/'trw_pin_bs.v';path.write_text(replace_once(path.read_text(),old,new))
        # A fixed legal configuration narrows only counterexample search, never
        # the unbounded safety theorem. Sensed previous/current levels agree.
        text=path.read_text();control='''
    reg [6:0] formal_fault_clock=0;
    always @(posedge clk) if(formal_fault_clock<127) formal_fault_clock<=formal_fault_clock+1;
    always @* begin
        assume(live && active && !restart && !tx_avail);
        assume(period==512 && sampleofs==256 && sjw==0 && idle_bits==17);
        assume(delim==1 && stuff_n==15 && !nrzi && idle);
        assume(idle_next && !order && !tx_lentok && !oe_auto && !resync_both);
        assume(nbits==15 && rx_nbits==16 && stuff_lvl==3);
        assume(crc_width==0 && crc_skip==0 && crc_poly==0 && crc_init==0 && crc_res==0 && crc_xor==0);
        assume(sample_delta==0 && b_in && rx_free && tx_tag==0 && tx_data==0);
        assume(a_in==!((formal_fault_clock>=40 && formal_fault_clock<44) ||
                      (formal_fault_clock>=76 && formal_fault_clock<80)));
    end
    always @(posedge clk) if(formal_seen) assume(a_prev==$past(a_in));
'''
        path.write_text(replace_once(text,'endmodule',control+'\nendmodule'))
        config=folder/'proof.sby';text=config.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 96').replace('proof: abc pdr','proof: smtbmc z3')
        config.write_text(text)
        controls[name]=run_checkpoint('proof.sby',folder,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=180)
    if any(sha(ROOT/name)!=digest for name,digest in bindings.items()):raise ValueError('Changed proof inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=bindings,proofs=proofs,mutation_controls=controls,
        native_functional_text_unchanged=True,scope='Native BITSYNC with static arbitrary configuration, common initial synchronous reset then arbitrary restart/active/live/sensed pins/stream/free. Unbounded pending flag/abort resolution and TX queue exclusion. Two native covers and original-due/bad-flag-reset actual controls. Storage bounds are a separate, unaccepted research task. Not a legal-wire, whole-program or physical theorem.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--rtl-dir',type=Path,required=True)
    main(parser.parse_args().rtl_dir)
