#!/usr/bin/env python3
"""Conditional compiled-lane service lemmas for I2C ACK and SPI payloads.

Native producers/ports/lane, explicit entry state, always-ready output sinks.
These are delivery prerequisites, not full wire-level program acceptance.
"""
import json
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT, run, sha

sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S


HARNESS='''`include "trw_defs.vh"
module protocol_service(input wire clk);
    reg [2:0] boot=0;
    always @(posedge clk) if (boot!=7) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    wire running=boot>=6;
    reg [5:0] clock=0;
    always @(posedge clk) if (running && clock!=63) clock<=clock+1'b1;
    (* anyconst *) reg [7:0] value;
    (* anyconst *) reg competition;
    reg [`TRW_SLOT_BITS-1:0] image[0:11];
    reg [15:0] initregs[0:3];
    reg [15:0] constants[0:3];
    initial begin
        $readmemh("slots.hex",image);
        $readmemh("regs.hex",initregs);
        $readmemh("k.hex",constants);
    end
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar i;
    generate for (i=0;i<12;i=i+1) begin
        assign slots[i*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image[i];
    end endgenerate
    wire [1:0] available,take,loads,valid,seq;
    wire [35:0] heads,tokens;
    wire [1:0] producer_free;
    wire [1:0] publish=@PUBLISH@;
    wire [35:0] raw_tokens=@TOKENS@;
    generate for (i=0;i<2;i=i+1) begin
        wire v,s,l,last;
        wire [17:0] token;
        trw_chan_prod prod(.clk(clk),.rst_n(rst_n),.load_req(running&&publish[i]),
            .tok_in(raw_tokens[18*i +: 18]),.all_taken(last==s),.free(producer_free[i]),
            .load(l),.valid(v),.seq(s),.tok(token));
        trw_chan_port #(.N(1)) port(.clk(clk),.rst_n(rst_n),.cfg_we(boot==1),
            .cfg_en(1'b1),.cfg_tap(1'b0),.cfg_sel(4'd0),.cfg_accept(4'b1111),
            .clr_dropped(1'b0),.src_valid(v),.src_seq(s),.src_load(l),.src_tok(token),
            .take(take[i]),.avail(available[i]),.head(heads[18*i +: 18]),
            .en(),.tap(),.sel(),.accept(),.blocking(),.last_seq(last),.dropped());
    end endgenerate
    wire mem_en;
    wire [3:0] state,flags;
    trw_lane lane(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(slots),.k({constants[3],constants[2],constants[1],constants[0]}),
        .time_now(16'd0),.in_avail(available),.in_head(heads),.in_take(take),
        .out_all_taken(2'b11),.out_valid(valid),.out_seq(seq),.out_tok(tokens),
        .out_load(loads),.my_slot(1'b0),.mem_rdata(16'd0),.mem_en(mem_en),
        .mem_we(),.mem_addr(),.mem_wdata(),
        .host_we(boot>=1 && boot<=5),.host_sel(boot==5 ? 3'd4 : boot-1'b1),
        .host_wdata(boot==5 ? @STATE@ : initregs[(boot-1'b1)&3]),
        .dbg_regs(),.dbg_state(state),.dbg_flags(flags),.dbg_pend(),.dbg_rpc(),
        .dbg_rir_valid(),.dbg_rir(),.dbg_rz());
    reg tracking=0, observed=0, last_seq=0;
    reg [3:0] age=0;
    wire want=@WANT@;
    wire response=valid[0] && seq[0]!=last_seq;
    always @(posedge clk) if (running) begin
        assert(!mem_en);
        if (publish!=0) assert((producer_free & publish)==publish);
        last_seq<=seq[0];
        if (@START@ && !tracking) begin tracking<=1;age<=0;end
        if (tracking && want && !observed) begin
            assert(age<@BOUND@);
            if (age==@BOUND@-1) assert(response);
            age<=age+1'b1;
        end
        if (response) begin
            assert(tokens[17:16]==`TRW_TAG_DATA);
            assert(tokens[15:0]==@EXPECTED@);
            if (@TARGET@) begin
                assert(tracking && want && !observed);
                observed<=1;
            end
        end
        if (tracking && !want) assert(!response);
        @ENTRY@
        cover(observed);
        @COVERS@
    end
endmodule
'''


def main():
    out=ROOT/'build/formal_protocol_service';out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_lane.v','trw_alu.v','trw_chan_prod.v','trw_chan_port.v','trw_defs.vh','trw_assert.vh']
    inputs=['src/'+p for p in rtl]+['programs/spi_target.trw','programs/i2c_target_eeprom_guard.trw',
        'spec/tripwire.yaml','tools/tripwire_spec.py','scripts/formal_channels.py','scripts/formal_protocol_service.py']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    results={}
    for case in ['spi_payload','i2c_address','i2c_write']:
        spi=case=='spi_payload';write=case=='i2c_write'
        image,report=compile_file(str(ROOT/'programs'/('spi_target.trw' if spi else 'i2c_target_eeprom_guard.trw')))
        lane=image['lanes']['L0']
        cfg=dict(PUBLISH="{clock==2,competition && clock==2}" if spi else
                 "{1'b0,(clock==2 || clock==20)}" if write else "{1'b0,clock==2}",
            TOKENS="{{`TRW_TAG_DATA,8'd0,value},{`TRW_TAG_EVENT,16'd0}}" if spi else
                "{18'd0,`TRW_TAG_DATA,8'd0,(clock==2 ? 8'hA0 : value)}" if write else
                "{18'd0,`TRW_TAG_DATA,8'd0,value}",
            STATE="16'd0" if spi else str(lane['states']['ADDR']),
            WANT="1'b1" if spi or write else "((value & 8'hFE)==8'hA0)",
            START="available[1]" if spi else "available[0] && clock>=20" if write else 'available[0]',
            BOUND='3' if spi else '2' if write else '4',
            EXPECTED="(16'h7000 | {8'd0,value})" if spi else "16'd0",
            TARGET="clock>=20" if write else "1'b1",
            ENTRY=f"if (clock==20) begin assert(state==4'd{lane['states']['XFER']});assert(flags[1]);end" if write else '',
            COVERS="cover(observed && competition);cover(observed && !competition);" if spi else
                "cover(tracking && !want && clock>=15);" if not write else '')
        words=[int(w,0) for w in lane['slots']]+[0]*(12-len(lane['slots']))
        folder=out/case;folder.mkdir(exist_ok=True)
        for p in rtl:shutil.copyfile(ROOT/'src'/p,folder/p)
        source=HARNESS
        for key,value in cfg.items():source=source.replace('@'+key+'@',value)
        (folder/'service.sv').write_text(source)
        (folder/'slots.hex').write_text(''.join(f'{w:014x}\n' for w in words))
        for name,values in [('regs',lane['regs']),('k',lane['k'])]:
            (folder/(name+'.hex')).write_text(''.join(f'{v:04x}\n' for v in values))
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
prep -top protocol_service -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+ '\n'.join(rtl)+'\nservice.sv\nslots.hex\nregs.hex\nk.hex\n'
        (folder/'proof.sby').write_text(config)
        row=dict(compiler_report=report,initial_state=cfg['STATE'],bound_clocks=int(cfg['BOUND']))
        for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
            row[task]=run('proof.sby',folder,task,out/(case+'-'+task),'PASS',engine)
        fault=out/(case+'-wrong-response');fault.mkdir(exist_ok=True)
        for name in rtl+['service.sv','slots.hex','regs.hex','k.hex']:
            shutil.copyfile(folder/name,fault/name)
        if spi:
            changed=list(lane['k'])
            if changed[0]!=0x7000:raise ValueError('Review changed SPI length constant')
            changed[0]^=0x1000
            (fault/'k.hex').write_text(''.join(f'{v:04x}\n' for v in changed))
            changed_file='k.hex'
        else:
            def field(word,name):
                bit,width=S.SLOT_FIELDS[name]
                return word >> bit & ((1<<width)-1)
            state=lane['states']['XFER' if write else 'ACKQ']
            indices=[i for i,w in enumerate(words) if field(w,'SE') and
                     field(w,'SV')==state and field(w,'DST')==S.DST['O0'] and
                     field(w,'BSEL')==S.BSEL['imm'] and field(w,'IMM')==0]
            if len(indices)!=1:raise ValueError('Review changed I2C ACK instruction')
            changed=list(words);changed[indices[0]]|=1 << S.SLOT_FIELDS['IMM'][0]
            (fault/'slots.hex').write_text(''.join(f'{w:014x}\n' for w in changed))
            changed_file='slots.hex'
        control=('[tasks]\nsafety\n[options]\nmode bmc\ndepth 48\n'
                 '[engines]\nsmtbmc z3\n[script]'+config.split('[script]',1)[1])
        (fault/'proof.sby').write_text(control)
        row['wrong_response']=run('proof.sby',fault,'safety',
                                  out/(case+'-control'),'FAIL','smtbmc z3')
        row['wrong_response']['changed_image']=changed_file
        row['wrong_response']['image_sha256']=sha(fault/changed_file)
        results[case]=row
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('Program service inputs changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,results=results,
        scope='Conditional compiled L0 + native input producers/ports. Always-ready '
              'output sinks; one SPI peer event at most; I2C address entry and '
              'write prefix only. No full wire/guard/memory acceptance.',
        phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
