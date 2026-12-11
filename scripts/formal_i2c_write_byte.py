#!/usr/bin/env python3
"""Research: native cold L1 pointer refresh, one write and eight-byte page wrap.

Supplied tokens and a one-write SRAM shadow; not wire/recovery composition.
"""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_first_cached_reply import prepare as cached,RTL
from formal_i2c_prefix_composition import configuration,replace_once
from formal_task_checkpoint import run_checkpoint


def narrow_mask_control(text):
    # Restrict only this counterexample search to a legal mask-sensitive case.
    # Pointer6 advances to7; the deliberately wrong mask6 instead retains6.
    return replace_once(text,'endmodule',
        "    always @* assume(pointer==8'd6 && write_byte==8'ha5 && publish);\nendmodule")


def prepare(folder):
    image=cached(folder)
    original=(folder/'service.sv').read_text()
    start=original.index('    reg [`TRW_SLOT_BITS-1:0] memory_image')
    end=original.index('    reg prior_active=0;',start)
    native=original[start:end]
    native=replace_once(native,'.my_slot(tnow[1:0]==1)', '.my_slot(rotation==1)')
    native=replace_once(native,'.dbg_rpc(),.dbg_rir_valid()',
        '.dbg_rpc(debug_rpc),.dbg_rir_valid(debug_rir_valid)')
    if len(image['sram'])!=304 or image['sram'][32:288]!=[255]*256:
        raise ValueError('Review changed initial EEPROM layout')
    rom='\n'.join(f"            9'd{i}: initial_word=16'h{w:04x};"
        for i,w in enumerate(image['sram']) if w and not 32<=i<288)
    text='''`include "trw_defs.vh"
module native_write_byte(input wire clk);
    reg [3:0] boot=0;
    always @(posedge clk) if(boot!=15) boot<=boot+1'b1;
    wire rst_n=boot>=4,active=boot>=10,running=active;
    (* anyseq *) reg [15:0] tnow;
    reg [1:0] rotation=0;
    always @(posedge clk) rotation<=rotation+1'b1;
    (* anyconst *) reg [7:0] pointer,write_byte;
    (* anyseq *) reg publish;
    reg pending=0;
    reg [2:0] stage=0;
    wire [7:0] next_pointer={pointer[7:3],3'd0} | ((pointer+8'd1)&8'd7);
    wire [17:0] token=stage==0 ? {`TRW_TAG_CTRL,16'h3009} :
        stage==1 ? {`TRW_TAG_DATA,16'd0} :
        stage==2 ? {`TRW_TAG_DATA,8'd0,pointer} : {`TRW_TAG_DATA,8'd0,write_byte};
    wire [1:0] release_mask=2'b11;
    wire [1:0] memory_take,memory_valid,memory_seq,memory_load;
    wire [35:0] memory_token;
    (* keep *) wire memory_en,memory_we;
    wire [8:0] memory_addr;
    wire [15:0] memory_wdata;
    reg [15:0] memory_data;
    wire [63:0] debug_regs;
    wire [3:0] debug_state,debug_flags;
    wire [8:0] debug_rpc;
    wire debug_rir_valid;
@NATIVE@
    function [15:0] initial_word;
        input [8:0] address;
        begin
            if(address>=32 && address<288) initial_word=16'hff;
            else case(address)
@ROM@
                default: initial_word=0;
            endcase
        end
    endfunction
    // Exact for at most one write: all other locations retain initial_word.
    // The address/count assertions below prove that restriction on native RTL.
    reg written=0;
    reg [15:0] stored=0;
    reg [4:0] accesses=0;
    reg queued_write=0;
    wire complete=stage==4 && accesses==16 && debug_state==4 && !debug_flags[3];
    wire cover_endpoint=complete && written && stored=={8'd0,write_byte} &&
        debug_regs=={16'hf8,13'd0,next_pointer[2:0],16'hff,8'd0,next_pointer} &&
        debug_flags==0 && debug_rpc==299 && !debug_rir_valid;
    always @(posedge clk) begin
        if(!active) begin
            pending<=0;stage<=0;written<=0;stored<=0;accesses<=0;queued_write<=0;
        end else begin
            assert(stage<=4 && accesses<=16);
            assert(memory_valid==0 && memory_seq==0 && memory_load==0);
            if(!pending && stage<4 && publish) pending<=1;
            if(pending && memory_take[1]) begin pending<=0;stage<=stage+1'b1;end
            if(pending && stage==3 && !memory_take[1] && debug_flags[3]) queued_write<=1;
            if(written) assert(stored=={8'd0,write_byte});
            if(memory_en) begin
                assert(memory_addr<304);
                assert(memory_we==(accesses==6));
                case(accesses)
                    0: assert(memory_addr==0);
                    1: assert(memory_addr==288);
                    2: assert(memory_addr==9'd32+{1'b0,pointer});
                    3: assert(memory_addr==289);
                    4: assert(memory_addr==1);
                    5: assert(memory_addr==290);
                    6: begin
                        assert(memory_addr==9'd32+{1'b0,pointer});
                        assert(memory_wdata=={8'd0,write_byte} && !written);
                    end
                    7: assert(memory_addr==291);
                    8: assert(memory_addr==292);
                    9: assert(memory_addr==293);
                    10: assert(memory_addr==294);
                    11: assert(memory_addr==295);
                    12: assert(memory_addr==296);
                    13: assert(memory_addr==297);
                    14: assert(memory_addr==9'd32+{1'b0,next_pointer});
                    15: assert(memory_addr==298);
                    default: assert(0);
                endcase
                accesses<=accesses+1'b1;
                if(memory_we) begin written<=1;stored<=memory_wdata;end
                else memory_data<=written && memory_addr==9'd32+{1'b0,pointer}
                    ? stored : initial_word(memory_addr);
            end
            if(complete) begin
                assert(written && stored=={8'd0,write_byte});
                assert(debug_regs=={16'hf8,13'd0,next_pointer[2:0],16'hff,8'd0,next_pointer});
                assert(debug_flags==0 && debug_rpc==299 && !debug_rir_valid);
            end
            cover(cover_endpoint && queued_write && pointer==7 && write_byte==8'ha5);
            cover(cover_endpoint && queued_write && pointer==6 && write_byte==8'h5a);
        end
    end
endmodule
'''.replace('@NATIVE@',native).replace('@ROM@',rom)
    (folder/'service.sv').write_text(text)
    config=configuration('native_write_byte',RTL,['memory_slots.hex','memory_regs.hex','memory_k.hex'],160)
    config=replace_once(config,'prep -top native_write_byte -flatten',
        'hierarchy -top native_write_byte\nproc -norom\nprep -top native_write_byte -flatten')
    (folder/'proof.sby').write_text(config)
    return image


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_write_byte';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent_path=ROOT/'docs/reports/phase4_i2c_first_cached_reply.json'
    parent=json.loads(parent_path.read_text())
    for n,h in parent['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native initialization prerequisite: '+n)
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_write_byte.py',str(parent_path.relative_to(ROOT)),
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py'}
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';prepare(folder)
    seed=os.environ.get('TRIPWIRE_WRITE_RESUME_RUN')
    if seed is not None and not seed.isdecimal():raise ValueError('Invalid checkpoint seed run')
    seed=int(seed) if seed is not None else None
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,checkpoint_seed_ci_run=seed,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Native pointer/write/page-wrap prepared; no solver acceptance')
        return
    proofs={t:run_checkpoint('proof.sby',folder,t,out/t,'PASS',e,timeout_seconds=900)
        for t,e in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [
        ('bad_store_offset',"9'd290: initial_word=16'hdc20;","9'd290: initial_word=16'hdc21;"),
        ('bad_page_mask',"9'd293: initial_word=16'h1d47;","9'd293: initial_word=16'h1d46;")]:
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        p=fault/'service.sv';text=replace_once(p.read_text(),old,new)
        if name=='bad_page_mask':text=narrow_mask_control(text)
        p.write_text(text)
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 160').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed native write inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,checkpoint_seed_ci_run=seed,proofs=proofs,
        mutation_controls=controls,independent_review_pending=True,phase4_gate_complete=False,
        scope='Cold compiled native L1: supplied CTRL/write-direction/arbitrary 8-bit pointer/arbitrary byte, queued byte during refresh, exact sixteen SRAM accesses including one write, eight-byte page increment and cached next byte. Fixed four-clock grants and one-clock SRAM with one-write shadow whose count/address restriction is asserted. No actual wire/fabric delivery, STOP/recovery/repeated writes, arbitrary initial memory, compiler timing composition or whole L5b.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
