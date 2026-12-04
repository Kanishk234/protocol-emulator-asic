#!/usr/bin/env python3
"""Native SPI target sample-validity prerequisite for one buffered byte."""
import json
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT,run,sha
from formal_i2c_ack_hold import HARNESS as ACK_HARNESS

sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S


def main():
    out=ROOT/'build/formal_spi_sample';out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_pin_tx.v','trw_sync.v','trw_defs.vh','trw_assert.vh']
    inputs=['src/'+p for p in rtl]+['programs/spi_target.trw','tools/tripwire_spec.py',
        'spec/tripwire.yaml','scripts/formal_spi_sample.py','scripts/formal_channels.py',
        'scripts/formal_i2c_ack_hold.py','scripts/ci/ack_cover_trace.py']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    image,_=compile_file(str(ROOT/'programs/spi_target.trw'))
    pin=image['pins']['U1']
    if any(pin.get(k)!=v for k,v in dict(txmode='shift',tx_edge='rise',order='msb',
        tx_preload=True,tx_lentok=True,idle=1).items()):
        raise ValueError('Review changed SPI transmit profile')
    cfg=sum(int(w,16) << (16*n) for n,w in enumerate(image['pin_regs']['U1']))
    for field in ['carrier','stretch']:
        bit,width,_=S.PIN_CFG_FIELDS[field]
        if (cfg >> bit)&((1 << width)-1):raise ValueError('Unsupported SPI proof premise')
    # Reuse only the port wiring, never the I2C driver/properties. Anchors must
    # remain unique so an interface change cannot silently alter this harness.
    start=ACK_HARNESS.index('    trw_pin_tx #(')
    end=ACK_HARNESS.index('    );',start)+len('    );')
    tx=ACK_HARNESS[start:end]
    for old,new in [('FULL(1)','FULL(0)'),('.tx_data({15\'d0,!ack})',".tx_data({4'd7,4'd0,value})")]:
        if tx.count(old)!=1:raise ValueError('Changed native TX interface anchor')
        tx=tx.replace(old,new)
    harness='''`include "trw_defs.vh"
module spi_sample(input wire clk);
    reg [1:0] boot=0;
    always @(posedge clk) if(boot!=3) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    wire running=boot>=2;
    localparam [`TRW_PC_BITS-1:0] CFG=@CFG@;
    (* anyconst *) reg [7:0] value;
    (* anyseq *) reg advance;
    reg [1:0] phase=0;
    reg [7:0] age=0;
    reg [3:0] samples=0;
    reg sent=0;
    wire command_available=running && !sent;
    wire scl=phase==1;
    wire synced_scl;
    reg previous_scl=0;
    trw_sync #(.W(1)) sync_scl(.clk(clk),.d(scl),.q(synced_scl));
    always @(posedge clk) previous_scl<=synced_scl;
    wire rise=synced_scl&&!previous_scl;
    wire fall=!synced_scl&&previous_scl;
    wire level,oe,take,late;
@TX@
    always @(posedge clk) begin
        if(!running) begin phase<=0;age<=0;samples<=0;sent<=0;end
        else begin
            if(take) begin assert(!sent);sent<=1;end
            assert(!late);
            if(age!=255) age<=age+1'b1;
            if(phase!=3 && advance && age>=(phase==0?7:1)) begin
                age<=0;
                if(phase==0 || phase==2) begin
                    assert(sent && oe);
                    assert(samples<8);
                    assert(level==value[7-samples]);
                    samples<=samples+1'b1;
                    phase<=1;
                end else phase<=samples==8?3:2;
            end
            cover(phase==3 && samples==8 && value==8'hA5);
            cover(phase==3 && samples==8 && value==8'h5A);
        end
    end
endmodule
'''.replace('@CFG@',f"352'h{cfg:088x}").replace('@TX@',tx)
    folder=out/'native';folder.mkdir(exist_ok=True)
    for p in rtl:shutil.copyfile(ROOT/'src'/p,folder/p)
    (folder/'spi_sample.sv').write_text(harness)
    config='''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 64
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_pin_tx.v trw_sync.v spi_sample.sv
prep -top spi_sample -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+ '\n'.join(rtl)+'\nspi_sample.sv\n'
    (folder/'proof.sby').write_text(config)
    results={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        results[task]=run('proof.sby',folder,task,out/task,'PASS',engine)
    mutant=out/'wrong_bit';mutant.mkdir(exist_ok=True)
    for p in rtl+['spi_sample.sv','proof.sby']:shutil.copyfile(folder/p,mutant/p)
    path=mutant/'trw_pin_tx.v';source=path.read_text();anchor='wire        bit_o = sreg[bi];'
    if source.count(anchor)!=1:raise ValueError('Changed bit fault anchor')
    path.write_text(source.replace(anchor,"wire        bit_o = !sreg[bi];"))
    (mutant/'proof.sby').write_text(config.replace('proof: mode prove','proof: mode bmc\nproof: depth 64').replace('proof: abc pdr','proof: smtbmc z3'))
    results['wrong_bit']=run('proof.sby',mutant,'safety',out/'control','FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('SPI proof inputs changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,results=results,
        scope='One buffered SPI target byte, native U1 TX and two-flop SCK sync. '
              'Default MISO_EDGE=rise, continuously selected, 8-clock first-sample '
              'setup, high/low >=2 clocks. All eight MSB-first bits checked at '
              'external rising samples; no analog/pad or multi-byte host-service claim.',
        phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
