#!/usr/bin/env python3
"""UART compiled lane through the full fabric and registered host consumer.

The previous reply must be consumed before the next frame arrives. Host reads
may otherwise stall arbitrarily; no always-ready ideal sink is substituted.
"""
import json
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT,run,sha
from formal_uart_program_service import HARNESS

sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S


FABRIC='''    (* anyseq *) reg host_read;
    wire [8:0] pv,ps,pl,ftake,favailable,released;
    wire [161:0] pt,fh;
    assign pv={3'd0,valid,2'd0,rx_valid,1'b0};
    assign ps={3'd0,seq,2'd0,rx_seq,1'b0};
    assign pl={3'd0,loads,2'd0,rx_load,1'b0};
    assign pt={54'd0,tokens,36'd0,rx_token,18'd0};
    assign ftake={host_read,6'd0,take};
    assign pending=favailable[1];
    assign token=fh[35:18];
    trw_chan_prod producer(.clk(clk),.rst_n(rst_n),
        .load_req(running&&arrival),.tok_in({`TRW_TAG_DATA,raw_frame}),
        .all_taken(released[1]),.free(rx_free),.load(rx_load),
        .valid(rx_valid),.seq(rx_seq),.tok(rx_token));
    trw_fabric fabric(.clk(clk),.rst_n(rst_n),.p_valid(pv),.p_seq(ps),.p_load(pl),
        .p_tok(pt),.take(ftake),.avail(favailable),.head(fh),.all_taken(released),
        .cfg_we(boot==1?9'd2:boot==2?9'd256:9'd0),.cfg_en(1'b1),.cfg_tap(1'b0),
        .cfg_sel(boot==1?4'd@RX_SEL@:4'd@HOST_SEL@),.cfg_accept(4'b1111),.clr_dropped(9'd0),
        .port_state(),.dropped());
    reg [4:0] host_stall_age=0;
    always @(posedge clk) if(running) begin
        // A consumption acknowledgement remains valid until the next sequence.
        // This is a service requirement on the external host, not RX readiness.
        assume(!arrival || !valid[1] || released[5]);
        if(valid[1]&&!released[5]) begin
            if(host_stall_age!=31) host_stall_age<=host_stall_age+1'b1;
        end else host_stall_age<=0;
        if(check_output) begin
            assert(favailable[8]);
            assert(fh[161:144]==expected);
        end
        cover(host_stall_age>=10 && host_read && favailable[8]);
    end
'''


def main():
    out=ROOT/'build/formal_uart_fabric_service';out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_lane.v','trw_alu.v','trw_fabric.v','trw_chan_prod.v','trw_chan_port.v',
         'trw_defs.vh','trw_assert.vh']
    inputs=['src/'+p for p in rtl]+['programs/uart.trw','tools/tripwire_spec.py',
        'spec/tripwire.yaml','scripts/formal_channels.py','scripts/formal_uart_program_service.py',
        'scripts/formal_uart_fabric_service.py']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    image,_=compile_file(str(ROOT/'programs/uart.trw'));lane=image['lanes']['L0']
    if (set(image['lanes'])!={'L0'} or image['routines'] or len(lane['slots'])!=4 or
        lane['regs']!=[0,512,0,0] or lane['k']!=[513,512,0,0] or
        len(S.PIN_UNIT_FEATURES)!=4 or len(S.FABRIC_CONSUMERS)!=9 or
        image['connect']!=[['L0.I0','HOST_IN','blocking',15],['L0.I1','U1.rx','blocking',15],
                           ['U0.tx','L0.O0','blocking',15],['HOST_OUT','L0.O1','blocking',15]]):
        raise ValueError('Review changed UART image/routing/initialization')
    for p in rtl:shutil.copyfile(ROOT/'src'/p,out/p)
    start=HARNESS.index('    trw_chan_prod producer (')
    end=HARNESS.index('    trw_lane dut (',start)
    wiring=FABRIC.replace('@RX_SEL@',str(S.LEGAL_SOURCES['L0.I1'].index('U1.rx')))
    wiring=wiring.replace('@HOST_SEL@',str(S.LEGAL_SOURCES['HOST_OUT'].index('L0.O1')))
    source=HARNESS[:start]+wiring+'\n'+HARNESS[end:]
    if source.count('wire running = boot >= 2;')!=1:raise ValueError('Changed initialization epoch')
    source=source.replace('wire running = boot >= 2;','wire running = boot >= 3;')
    anchor='.out_all_taken(2\'b11)'
    if source.count(anchor)!=1:raise ValueError('Changed sink wiring anchor')
    source=source.replace(anchor,'.out_all_taken(released[5:4])')
    (out/'service.sv').write_text(source)
    (out/'slots.hex').write_text(''.join(f'{int(w,0):014x}\n' for w in lane['slots'])+'0\n'*8)
    (out/'proof.sby').write_text('''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 40
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v trw_fabric.v trw_chan_prod.v trw_chan_port.v service.sv
prep -top uart_program_service -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+ '\n'.join(rtl)+'\nservice.sv\nslots.hex\n')
    results={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        results[task]=run('proof.sby',out,task,out/task,'PASS',engine)
    # A wrong subscription mask must reject ERR replies with a real witness.
    fault=out/'wrong_accept_mask';fault.mkdir(exist_ok=True)
    for name in rtl+['slots.hex','proof.sby']:
        shutil.copyfile(out/name,fault/name)
    anchor=".cfg_accept(4'b1111)"
    if source.count(anchor)!=1:raise ValueError('Changed tag-mask control anchor')
    (fault/'service.sv').write_text(source.replace(anchor,".cfg_accept(4'b0001)"))
    control = ('[tasks]\nsafety\n[options]\nmode bmc\ndepth 24\n'
               '[engines]\nsmtbmc z3\n[script]' +
               (fault/'proof.sby').read_text().split('[script]',1)[1])
    (fault/'proof.sby').write_text(control)
    results['wrong_accept_mask']=run('proof.sby',fault,'safety',out/'wrong_mask_control',
                                     'FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('UART routing inputs changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,results=results, pin_registers=image['pin_regs']['U1'],
        minimum_boot_for_arrival=3,
        scope='Compiled receive-only UART L0 with native full fabric, U1 RX producer '
        'and HOST_OUT consumer. Arbitrary raw frames >=9 clocks apart; previous '
        'reply consumed before next arrival. Registered host-read pulses may stall '
        'arbitrarily between replies. No always-ready host assumption. RX timing '
        'and physical host SPI remain separate obligations.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
