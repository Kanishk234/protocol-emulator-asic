#!/usr/bin/env python3
"""First-address ACK delivery through native lanes, multicast fabric and guard.

The actual START event precedes one arbitrary address token. No initialized ADDR
state is assumed. Wire RX and later SRAM-backed transactions remain separate.
"""
import json
import argparse
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT,run,sha
from formal_i2c_ack_hold import HARNESS as ACK_HARNESS

sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S

HARNESS='''`include "trw_defs.vh"
module i2c_guard_service(input wire clk);
    reg [3:0] boot=0;
    always @(posedge clk) if(boot!=15) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    reg done=0;
    wire running=boot>=10 && !done;
    reg [6:0] clock=0;
    reg [15:0] tnow=0;
    always @(posedge clk) begin
        if(!rst_n) tnow<=0; else tnow<=tnow+1'b1;
        if(running && clock!=127) clock<=clock+1'b1;
    end
    (* anyconst *) reg [7:0] address;
    wire want=(address & 8'hFE)==@ADDRESS@;
    (* anyseq *) reg address_arrives;
    wire address_publish=running && @ARRIVAL_TIME@ && !packet;
    wire publish=running && (clock==2 || address_publish);
    wire [17:0] raw_token=clock==2 ? {`TRW_TAG_EVENT,16'd0} :
                                                  {`TRW_TAG_DATA,8'd0,address};
    wire rx_valid,rx_seq,rx_load,rx_free;
    wire [17:0] rx_token;
    wire [1:0] lvalid[0:1],lseq[0:1],lload[0:1],ltake[0:1];
    wire [35:0] ltoken[0:1];
    wire [1:0] memory;
    wire [8:0] pv={1'b0,lvalid[1],lvalid[0],3'd0,rx_valid};
    wire [8:0] ps={1'b0,lseq[1],lseq[0],3'd0,rx_seq};
    wire [8:0] pl={1'b0,lload[1],lload[0],3'd0,rx_load};
    wire [161:0] pt={18'd0,ltoken[1],ltoken[0],54'd0,rx_token};
    wire guard_take;
    wire [8:0] take={3'd0,guard_take,1'b1,ltake[1],ltake[0]};
    wire [8:0] available,released;
    wire [161:0] heads;
    wire [8:0] cfg_we=@CFG_WE@;
    wire [3:0] cfg_sel=@CFG_SEL@;
    wire [3:0] cfg_accept=@CFG_ACCEPT@;
    trw_fabric fabric(.clk(clk),.rst_n(rst_n),.p_valid(pv),.p_seq(ps),.p_load(pl),
        .p_tok(pt),.take(take),.avail(available),.head(heads),.all_taken(released),
        .cfg_we(cfg_we),.cfg_en(1'b1),.cfg_tap(1'b0),.cfg_sel(cfg_sel),
        .cfg_accept(cfg_accept),.clr_dropped(9'd0),.port_state(),.dropped());
    trw_chan_prod source(.clk(clk),.rst_n(rst_n),.load_req(publish),.tok_in(raw_token),
        .all_taken(released[0]),.free(rx_free),.load(rx_load),
        .valid(rx_valid),.seq(rx_seq),.tok(rx_token));
@LANES@
    localparam [`TRW_PC_BITS-1:0] CFG=@GUARD_CFG@;
    wire level,oe,late;
@GUARD@
    reg packet=0,observed=0,guard_went_low=0;
    reg [4:0] age=0;
    always @(posedge clk) if(boot>=10) begin
        if(publish) assert(rx_free);
        if(address_publish) packet<=1;
        if(!level) guard_went_low<=1;
        if(clock>=32) assert(level);
        // This prefix terminates at its first ACK. No SRAM service is needed
        // before that point; actual native rotation inputs are still connected.
        assert(memory==0);
        if(packet && want && !observed) begin
            assert(age<6);
            if(age==5) assert(available[@ACK_PORT@]);
        end
        if(packet && !observed && age!=31) age<=age+1'b1;
        if(available[@ACK_PORT@]) begin
            assert(packet && want && !observed);
            assert(heads[@ACK_HI@:@ACK_LO@]=={`TRW_TAG_DATA,16'd0});
            assert(level && guard_went_low);
            observed<=1;done<=1;
        end
        if(!want) begin
            assert(!available[@ACK_PORT@]);
            if(packet && age>=10) done<=1;
        end
        cover(observed && address==@WRITE_ADDRESS@);
        cover(observed && address==@READ_ADDRESS@);
        cover(done && !want && guard_went_low);
    end
endmodule
'''


def main(arbitrary_gap=False):
    out=ROOT/('build/formal_i2c_guard_service_arbitrary' if arbitrary_gap else
              'build/formal_i2c_guard_service');out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_lane.v','trw_alu.v','trw_fabric.v','trw_chan_prod.v','trw_chan_port.v',
         'trw_pin_tx.v','trw_defs.vh','trw_assert.vh']
    inputs=['src/'+p for p in rtl]+['programs/i2c_target_eeprom_guard.trw','tools/tripwire_spec.py',
        'spec/tripwire.yaml','scripts/formal_channels.py','scripts/formal_i2c_ack_hold.py',
        'scripts/formal_i2c_guard_service.py']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    image,report=compile_file(str(ROOT/'programs/i2c_target_eeprom_guard.trw'))
    if len(S.FABRIC_PRODUCERS)!=9 or len(S.FABRIC_CONSUMERS)!=9 or set(image['lanes'])!={'L0','L1'}:
        raise ValueError('Review changed qualified topology')
    connections=image['connect']
    if len(connections)!=5 or any(mode!='blocking' for _,_,mode,_ in connections):
        raise ValueError('Review changed I2C subscriptions')
    def config_value(kind):
        expression="9'd0" if kind=='we' else "4'd0"
        for i,(consumer,producer,_,accept) in reversed(list(enumerate(connections))):
            value=(1 << S.FABRIC_CONSUMERS.index(consumer) if kind=='we' else
                   S.LEGAL_SOURCES[consumer].index(producer) if kind=='sel' else accept)
            expression=f"boot=={5+i}?{9 if kind=='we' else 4}'d{value}:({expression})"
        return expression
    native=out/'native';native.mkdir(exist_ok=True)
    lane_text=[]
    for k in range(2):
        lane=image['lanes']['L'+str(k)]
        if lane['states'].get('IDLE' if k==0 else 'M_IDLE')!=0:
            raise ValueError('Review changed reset-state premise')
        words=[int(w,0) for w in lane['slots']]+[0]*(12-len(lane['slots']))
        for suffix,words,width in [('slots',words,14),('regs',lane['regs'],4),('k',lane['k'],4)]:
            (native/f'l{k}_{suffix}.hex').write_text(''.join(f'{w:0{width}x}\n' for w in words))
        lane_text.append(f'''    reg [`TRW_SLOT_BITS-1:0] image{k}[0:11];
    reg [15:0] regs{k}[0:3],k{k}[0:3];
    initial begin
        $readmemh("l{k}_slots.hex",image{k});
        $readmemh("l{k}_regs.hex",regs{k});
        $readmemh("l{k}_k.hex",k{k});
    end
    wire [12*`TRW_SLOT_BITS-1:0] slots{k};
    genvar g{k};
    generate for(g{k}=0;g{k}<12;g{k}=g{k}+1) begin
        assign slots{k}[g{k}*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image{k}[g{k}];
    end endgenerate
    trw_lane lane{k}(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(slots{k}),.k({{k{k}[3],k{k}[2],k{k}[1],k{k}[0]}}),.time_now(tnow),
        .in_avail(available[{2*k+1}:{2*k}]),.in_head(heads[{36*k+35}:{36*k}]),
        .in_take(ltake[{k}]),.out_all_taken(released[{5+2*k}:{4+2*k}]),
        .out_valid(lvalid[{k}]),.out_seq(lseq[{k}]),.out_load(lload[{k}]),.out_tok(ltoken[{k}]),
        .my_slot(tnow[1:0]==2'd{k}),.mem_rdata(16'd0),.mem_en(memory[{k}]),
        .mem_we(),.mem_addr(),.mem_wdata(),
        .host_we(boot>=1 && boot<=4),.host_sel(boot-1'b1),.host_wdata(regs{k}[(boot-1'b1)&3]),
        .dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend(),.dbg_rpc(),
        .dbg_rir_valid(),.dbg_rir(),.dbg_rz());
''')
    cfg=sum(int(w,16) << (16*i) for i,w in enumerate(image['pin_regs']['U1']))
    pin=image['pins']['U1']
    if pin!=dict(pin_a=S.PADS['uo7'],txmode='clkgen',idle=1,period=2):
        raise ValueError('Review changed I2C guard image')
    start=ACK_HARNESS.index('    trw_pin_tx #(');end=ACK_HARNESS.index('    );',start)+len('    );')
    guard=ACK_HARNESS[start:end];gp=S.FABRIC_CONSUMERS.index('U1.tx')
    changes=[('FULL(1)','FULL(0)'),('.live(running)', '.live(boot>=10)'),
        ('.b_rise(rise), .b_fall(fall)',".b_rise(1'b0), .b_fall(1'b0)"),
        ('.tx_avail(command_available)',f'.tx_avail(available[{gp}])'),
        ('.tx_tag(`TRW_TAG_DATA)',f'.tx_tag(heads[{18*gp+17}:{18*gp+16}])'),
        ('.tx_data({15\'d0,!ack})',f'.tx_data(heads[{18*gp+15}:{18*gp}])'),
        ('.tx_take(take)', '.tx_take(guard_take)')]
    for old,new in changes:
        if guard.count(old)!=1:raise ValueError('Changed guard anchor '+old)
        guard=guard.replace(old,new)
    ackp=S.FABRIC_CONSUMERS.index('U0.tx');address=image['params']['ADDR']<<1
    source=HARNESS
    values=dict(ARRIVAL_TIME='clock>=42 && address_arrives' if arbitrary_gap else 'clock==42',ADDRESS=f"8'd{address}",WRITE_ADDRESS=f"8'd{address}",READ_ADDRESS=f"8'd{address|1}",
        CFG_WE=config_value('we'),CFG_SEL=config_value('sel'),CFG_ACCEPT=config_value('accept'),
        LANES='\n'.join(lane_text),GUARD_CFG=f"352'h{cfg:088x}",GUARD=guard,
        ACK_PORT=str(ackp),ACK_HI=str(18*ackp+17),ACK_LO=str(18*ackp))
    for key,value in values.items():source=source.replace('@'+key+'@',value)
    (native/'service.sv').write_text(source)
    for name in rtl:shutil.copyfile(ROOT/'src'/name,native/name)
    hex_files=[f'l{k}_{suffix}.hex' for k in range(2) for suffix in ['slots','regs','k']]
    config='''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 96
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v trw_fabric.v trw_chan_prod.v trw_chan_port.v trw_pin_tx.v service.sv
prep -top i2c_guard_service -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+ '\n'.join(rtl+hex_files)+'\nservice.sv\n'
    (native/'proof.sby').write_text(config)
    results={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        results[task]=run('proof.sby',native,task,out/task,'PASS',engine)
    # Filtering the guard's CTRL subscription must break the observed guard
    # history instead of passing with a constant selected signal.
    fault=out/'missing_guard';fault.mkdir(exist_ok=True)
    for name in rtl+hex_files+['service.sv']:
        shutil.copyfile(native/name,fault/name)
    anchor="    wire [3:0] cfg_accept="+config_value('accept')+";"
    if source.count(anchor)!=1:raise ValueError('Changed guard filter control anchor')
    changed=anchor.replace("boot==5?4'd2","boot==5?4'd0")
    if changed==anchor:raise ValueError('Changed CTRL mask value')
    (fault/'service.sv').write_text(source.replace(anchor,changed))
    control=('[tasks]\nsafety\n[options]\nmode bmc\ndepth 80\n[engines]\nsmtbmc z3\n[script]'+
             config.split('[script]',1)[1])
    (fault/'proof.sby').write_text(control)
    results['missing_guard']=run('proof.sby',fault,'safety',out/'control','FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('Guard service source changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,results=results,
        compiler_report=report,arbitrary_gap=arbitrary_gap,scope='Compiled L0/L1, native full fabric, RX token producer '
        'and U1 guard transmitter. Reset/compiled register init, one START EVENT followed '
        'by one arbitrary address DATA (fixed 40-clock event gap in the default mode). '
        'Matching A0/A1 first ACK DATA '
        'reaches U0.tx within six clocks of RX publication, guard has run and returned '
        'selected, no SRAM access needed in prefix. Nonmatching address gives no ACK. '
        'Wire RX, START-to-address minimum proof, U0 ACK waveform, later transactions '
        'and SRAM-backed data remain separate obligations.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arbitrary-gap',action='store_true')
    main(arbitrary_gap=parser.parse_args().arbitrary_gap)
