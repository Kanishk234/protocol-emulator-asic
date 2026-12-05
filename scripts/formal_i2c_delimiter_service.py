#!/usr/bin/env python3
"""Prove compiled I2C memory-lane delimiter consumption despite routine activity."""
import json
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT,run,sha
sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S

HARNESS='''`include "trw_defs.vh"
module delimiter_service(input wire clk);
    reg [2:0] boot=0;
    always @(posedge clk) if(boot!=7) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    wire running=boot>=5;
    reg [15:0] time_now=0;
    always @(posedge clk) if(!rst_n) time_now<=0;else time_now<=time_now+1'b1;
    (* anyseq *) reg publish;
    (* anyseq *) reg [17:0] word;
    (* anyseq *) reg [15:0] memory_data;
    (* anyseq *) reg [1:0] release_mask;
    wire valid,seq,load,free,pending,last;
    wire [17:0] stored,head;
    wire [1:0] take,out_valid,out_seq,out_load;
    wire [35:0] out_token;
    wire [3:0] flags;
    trw_chan_prod producer(.clk(clk),.rst_n(rst_n),.load_req(running&&publish),
        .tok_in(word),.all_taken(last==seq),.valid(valid),.seq(seq),.load(load),.free(free),.tok(stored));
    trw_chan_port #(.N(1)) consumer(.clk(clk),.rst_n(rst_n),.cfg_we(boot==1),
        .cfg_en(1'b1),.cfg_tap(1'b0),.cfg_sel(4'd0),.cfg_accept(4'b1111),.clr_dropped(1'b0),
        .src_valid(valid),.src_seq(seq),.src_load(load),.src_tok(stored),.take(take[1]),
        .avail(pending),.head(head),.last_seq(last),.en(),.tap(),.sel(),.accept(),.blocking(),.dropped());
    reg [`TRW_SLOT_BITS-1:0] image[0:11];
    reg [15:0] initregs[0:3];
    reg [15:0] k[0:3];
    initial begin $readmemh("slots.hex",image);$readmemh("regs.hex",initregs);$readmemh("k.hex",k);end
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar i;
    generate for(i=0;i<12;i=i+1) begin
        assign slots[i*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image[i];
    end endgenerate
    trw_lane lane(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(slots),.k({k[3],k[2],k[1],k[0]}),.time_now(time_now),
        .in_avail({pending,1'b0}),.in_head({head,18'd0}),.in_take(take),
        .out_all_taken(release_mask),.out_valid(out_valid),.out_seq(out_seq),
        .out_tok(out_token),.out_load(out_load),.my_slot(time_now[1:0]==1),
        .mem_rdata(memory_data),.mem_en(),.mem_we(),.mem_addr(),.mem_wdata(),
        .host_we(boot>=1&&boot<=4),.host_sel(boot-1'b1),.host_wdata(initregs[(boot-1'b1)&3]),
        .dbg_regs(),.dbg_state(),.dbg_flags(flags),.dbg_pend(),.dbg_rpc(),
        .dbg_rir_valid(),.dbg_rir(),.dbg_rz());
    wire control=pending && head[17:16]==`TRW_TAG_CTRL;
    reg past_valid=0;
    always @(posedge clk) begin
        past_valid<=1;
        if(running) assume(!publish||free);
        if(past_valid && $past(rst_n))
            assume((($past(release_mask)&~(out_seq^$past(out_seq)))&~release_mask)==0);
        if(rst_n && running && control) begin
            assert(take[1]);
            cover(head[0]);
            cover(!head[0]);
            cover(flags[3]);
            cover(out_valid[0] && !release_mask[0]);
        end
    end
endmodule
'''


def main():
    out=ROOT/'build/formal_i2c_delimiter_service';out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_lane.v','trw_alu.v','trw_chan_prod.v','trw_chan_port.v','trw_defs.vh','trw_assert.vh']
    inputs=['src/'+p for p in rtl]+['programs/i2c_target_eeprom_guard.trw','tools/tripwire_spec.py',
        'spec/tripwire.yaml','scripts/formal_channels.py','scripts/formal_i2c_delimiter_service.py']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    image,_=compile_file(str(ROOT/'programs/i2c_target_eeprom_guard.trw'));lane=image['lanes']['L1']
    words=[int(w,0) for w in lane['slots']]+[0]*(12-len(lane['slots']))
    def field(word,name):
        bit,width=S.SLOT_FIELDS[name];return word>>bit&((1<<width)-1)
    for i in range(2):
        expected=dict(V=1,U=1,SE=0,FM=0,TE=1,TAG=S.TAGS['CTRL'],HE=1,HS=1,
            HV=1-i,ASRC=S.ASRC['I1'],DST=S.DST['none'],DQ=1)
        if any(field(words[i],name)!=value for name,value in expected.items()):
            raise ValueError('Review changed delimiter priority/eligibility')
    native=out/'native';native.mkdir(exist_ok=True)
    for p in rtl:shutil.copyfile(ROOT/'src'/p,native/p)
    (native/'service.sv').write_text(HARNESS)
    for file,values,width in [('slots',words,14),('regs',lane['regs'],4),('k',lane['k'],4)]:
        (native/(file+'.hex')).write_text(''.join(f'{w:0{width}x}\n' for w in values))
    config='''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 48
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v trw_chan_prod.v trw_chan_port.v service.sv
prep -top delimiter_service -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+ '\n'.join(rtl)+'\nservice.sv\nslots.hex\nregs.hex\nk.hex\n'
    (native/'proof.sby').write_text(config)
    results={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        results[task]=run('proof.sby',native,task,out/task,'PASS',engine)
    fault=out/'no_dequeue';fault.mkdir(exist_ok=True)
    for name in rtl+['service.sv','regs.hex','k.hex']:shutil.copyfile(native/name,fault/name)
    mask=1<<S.SLOT_FIELDS['DQ'][0];wrong=[w&~mask if i<2 else w for i,w in enumerate(words)]
    (fault/'slots.hex').write_text(''.join(f'{w:014x}\n' for w in wrong))
    (fault/'proof.sby').write_text('[tasks]\nsafety\n[options]\nmode bmc\ndepth 16\n[engines]\nsmtbmc z3\n[script]'+config.split('[script]',1)[1])
    results['no_dequeue']=run('proof.sby',fault,'safety',out/'control','FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('Delimiter proof source changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,results=results,
        scope='Compiled I2C memory-lane L1 consumes either CTRL delimiter in the same '
        'EVAL clock it is available, independent of routine activity and output '
        'backpressure, with legal monotonic acknowledgements. Native lane and input '
        'producer/port, arbitrary memory return words at fixed rotation. No SRAM data '
        'correctness, full-fabric or wire ACK deadline claim.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
