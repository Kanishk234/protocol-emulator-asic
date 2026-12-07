#!/usr/bin/env python3
"""Cold native L1: immediate delimiter/direction takes and first cached reply.

Ends at first response visibility (or write-direction consumption). No later
routine/SRAM or repeated-transaction claim. Output release may be delayed.
"""
import json
from pathlib import Path
from formal_channels import ROOT,run,sha
from formal_i2c_first_ack import generate
from formal_i2c_prefix_composition import configuration,replace_once
from tripc.response import compiled_image_hash

RTL=['trw_lane.v','trw_alu.v','trw_defs.vh','trw_assert.vh']


def prepare(folder):
    image,_=generate(folder)
    original=(folder/'service.sv').read_text()
    a=original.index('    reg [`TRW_SLOT_BITS-1:0] memory_image')
    b=original.index('    reg prior_running=0;',a)
    native=original[a:b]
    native=replace_once(native,'.in_avail(available[3:2]),.in_head(heads[71:36])',
        ".in_avail({pending,1'b0}),.in_head({token,18'd0})")
    native=replace_once(native,'.out_all_taken(released[7:6])','.out_all_taken(release_mask)')
    native=replace_once(native,'.dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend()',
        '.dbg_regs(debug_regs),.dbg_state(debug_state),.dbg_flags(debug_flags),.dbg_pend()')
    # The first cache endpoint precedes any SRAM access. The actual CALL may
    # enter EXEC at that boundary; no later behavior is silently substituted.
    text='''`include "trw_defs.vh"
module first_cached_reply(input wire clk);
    reg [3:0] boot=0;
    always @(posedge clk) if(boot!=15) boot<=boot+1'b1;
    wire rst_n=boot>=4,active=boot>=10;
    reg [15:0] tnow=0;
    always @(posedge clk) if(!rst_n) tnow<=0; else tnow<=tnow+1'b1;
    (* anyseq *) reg publish;
    (* anyconst *) reg direction;
    (* anyseq *) reg [1:0] release_mask;
    reg pending=0;
    reg [1:0] stage=0;
    reg due=0,expected_reply=0;
    wire finished=direction ? expected_reply : stage==2;
    wire running=active && !finished;
    wire [17:0] token=stage==0 ? {`TRW_TAG_CTRL,16'h3009} : {`TRW_TAG_DATA,15'd0,direction};
    wire [1:0] memory_take,memory_valid,memory_seq,memory_load;
    wire [35:0] memory_token;
    wire memory_en,memory_we;
    wire [8:0] memory_addr;
    wire [15:0] memory_wdata;
    wire [15:0] memory_data=16'd0;
    wire [63:0] debug_regs;
    wire [3:0] debug_state,debug_flags;
@NATIVE@
    reg prior_active=0;
    reg [1:0] prior_release=0,prior_seq=0;
    always @(posedge clk) begin
        prior_active<=active; prior_release<=release_mask; prior_seq<=memory_seq;
        if(prior_active && active)
            assume(((prior_release & ~(memory_seq^prior_seq)) & ~release_mask)==0);
        if(!active) begin pending<=0;stage<=0;due<=0;expected_reply<=0; end
        else begin
            due<=running && pending && stage==1 && direction;
            if(due) expected_reply<=1;
            if(running) begin
                if(!pending && stage<2 && publish) pending<=1;
                if(pending) begin
                    assert(memory_take[1]);
                    pending<=0;stage<=stage+1'b1;
                end
                if(stage<2) begin assert(!debug_flags[3]);assert(debug_regs[31:16]==16'hff);end
            end
            assert(memory_valid=={1'b0,expected_reply});
            assert(memory_seq=={1'b0,expected_reply});
            if(memory_valid[0]) assert(memory_token[17:0]=={`TRW_TAG_DATA,16'hff});
            assert(!memory_en && !memory_we);
            cover(finished && !direction);
            cover(finished && direction && !release_mask[0]);
            cover(finished && direction && release_mask[0]);
        end
    end
endmodule
'''.replace('@NATIVE@',native)
    (folder/'service.sv').write_text(text)
    cfg=configuration('first_cached_reply',RTL,['memory_slots.hex','memory_regs.hex','memory_k.hex'],48)
    (folder/'proof.sby').write_text(cfg)
    return image


def main():
    out=ROOT/'build/formal_i2c_first_cached_reply';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    inputs=['src/'+n for n in RTL]+['scripts/formal_i2c_first_cached_reply.py','scripts/formal_i2c_first_ack.py',
        'scripts/formal_i2c_first_address.py','formal/props/i2c_first_address.sv',
        'scripts/formal_i2c_prefix_composition.py','scripts/formal_channels.py',
        'programs/i2c_target_eeprom_guard.trw','spec/tripwire.yaml','tools/tripwire_spec.py']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={n:sha(ROOT/n) for n in inputs}
    folder=out/'native';image=prepare(folder)
    proofs={task:run('proof.sby',folder,task,out/task,'PASS',engine)
        for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    fault=out/'wrong_reply-source';prepare(fault)
    path=fault/'trw_lane.v'
    path.write_text(replace_once(path.read_text(),
        '<= {ex_out_tag, alu_d};',"<= {ex_out_tag, alu_d ^ 16'd1};"))
    p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 32').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
    control=run('proof.sby',fault,'safety',out/'wrong_reply','FAIL','smtbmc z3')
    if before!={n:sha(ROOT/n) for n in inputs}:raise ValueError('Cache-prefix sources changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,
        compiled_image_sha256=compiled_image_hash(image),proofs=proofs,mutation_controls=dict(wrong_reply=control),
        scope='Cold initialized native L1, one CTRL3009 then one DATA direction, arbitrary publication gaps and monotone output release. Immediate input takes, first read DATA00FF response or no write response; endpoint precedes SRAM access. No later routine, memory, warm/repeated-transaction theorem.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
